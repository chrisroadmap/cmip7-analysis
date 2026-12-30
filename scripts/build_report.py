"""Build the HTML report from outputs/*.csv and figures/*.png. Every number on the page is
read from the computed outputs; none is typed in.

  python -I scripts/build_report.py             ->  docs/index.html (+ docs/figures/*.png), the GitHub Pages site
  python -I scripts/build_report.py --artifact  ->  report/index.html, the retired claude.ai copy with a pointer
                                                    to the Pages site (report/ is not tracked)
"""
import html, json, pathlib, re, shutil, sys
import numpy as np
import json
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
ARTIFACT = "--artifact" in sys.argv
OUT, FIG = ROOT / "outputs", ROOT / "figures"
REP = ROOT / ("report" if ARTIFACT else "docs")
REPO = "https://github.com/chrisroadmap/cmip7-analysis"
SITE = "https://cjsmith.eu/cmip7-analysis/"
UPSTREAM_SITE = "https://hausfath.github.io/cmip7-analysis/"
BRANCH = "chris"  # the branch GitHub Pages serves
# snapshot date = date of the newest dated manifest
SNAPSHOT = max(p.stem.removeprefix("manifest_") for p in (ROOT / "inventory").glob("manifest_20*.csv"))
AR6_ECS_LIK, AR6_ECS_VL, AR6_TCR_LIK, AR6_TCR_VL = (2.5, 4.0), (2.0, 5.0), (1.4, 2.2), (1.2, 2.4)
TRACK = {"historical": "Concentration-driven", "esm-hist": "Emissions-driven"}


def f1(x):
    """One decimal with an explicit sign (true minus)."""
    return f"{x:+.1f}".replace("-", "−")


def f2(x, d=2):
    return "–" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def esc(s):
    return html.escape(str(s))


def table(head, rows, cls=""):
    nb = lambda h: h.replace("W m⁻²", "W\u00a0m⁻²").replace("m⁻² °C⁻¹", "m⁻²\u00a0°C⁻¹")  # keep units on one line
    th = "".join(f"<th>{nb(h)}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def figure(name, caption, narrow=False):
    return (f'<figure{" class=narrow" if narrow else ""}><div class="plate"><img src="figures/{name}.png" alt="{esc(caption)}" loading="lazy"></div>'
            f"<figcaption>{caption}</figcaption></figure>")


def main():
    REP.mkdir(exist_ok=True)
    (REP / "figures").mkdir(exist_ok=True)

    man = pd.read_csv(ROOT / "inventory" / "manifest_latest.csv")
    dst = pd.read_csv(OUT / "cmip7_dataset_table.csv")
    c6 = pd.read_csv(OUT / "cmip6_sensitivity.csv")
    c7 = pd.read_csv(OUT / "cmip7_sensitivity.csv")
    lp = pd.read_csv(OUT / "lineage_pairs.csv")
    cs1 = lp.set_index("model").loc["CanESM5-1"]
    hm = pd.read_csv(OUT / "historical_metrics.csv")
    pm = pd.read_csv(OUT / "projection_metrics.csv")
    sp = pd.read_csv(OUT / "splice_sensitivity.csv")
    sc = pd.read_csv(OUT / "splice_check.csv")
    ref = pd.read_csv(ROOT / "reference" / "hausfather2022_cmip6_ecs_tcr.csv", comment="#")
    ref = ref[~ref.copy_of_other_model]

    n_models = man.source_id.nunique()
    used = set(hm[hm.track != "obs"].model) | set(lp.model)
    n_used = len(used)
    pending = sorted(set(man.source_id) - used)
    def why(m):
        ex = set(man[man.source_id == m].experiment_id)
        if ex <= {"piControl", "esm-piControl"}:
            return "only a control run so far"
        if not ex & {"historical", "esm-hist", "abrupt-4xCO2", "1pctCO2"}:
            return "only scenario runs whose declared parent historical run is not yet published"
        if ex == {"1pctCO2"}:
            return "only 1pctCO2 radiation fields (no tas, and no control or abrupt-4xCO2 run), so no ECS or TCR can be computed"
        if man[(man.source_id == m)].experiment_id.isin(["historical", "esm-hist"]).any():
            return "historical output acquired but not yet added to the analysis"
        return "no usable run yet"
    reasons = {}
    for m in pending:
        reasons.setdefault(why(m), []).append(m)
    pend_txt = "".join(f" {', '.join(ms)} {'has' if len(ms) == 1 else 'have'} {r}." for r, ms in reasons.items())
    if pending:
        pend_txt += (f" {'It is' if len(pending) == 1 else 'These are'} listed in the holdings table but not analysed.")
    n_files = len(man)
    n_got = int(dst.files_sha256_ok.sum() + dst.files_ok_stale_index.sum())
    gb = man["size"].sum() / 1e9
    n_missing = n_files - n_got
    # missing files whose latest download attempt failed the sha256 check (the rest could not be fetched)
    last = pd.read_csv(ROOT / "derived" / "acquire_log.csv").sort_values("utc").drop_duplicates(
        ["dskey", "filename"], keep="last").merge(man[["dskey", "filename"]], on=["dskey", "filename"])
    bad = last[(last.status == "fail") & last.msg.astype(str).str.contains("checksum mismatch")]
    n_bad = len(bad)
    bad_txt = (f" Another {n_bad} ({esc(', '.join(sorted(set(bad.dskey.str.split('.').str[4]))))}) were downloaded but "
               "do not match the sha256 in the index, so they are not used.") if n_bad else ""
    n_stale = int(dst.files_ok_stale_index.sum())
    st = dst[dst.files_ok_stale_index > 0].groupby(["source_id", "experiment_id"]).files_ok_stale_index.sum()
    stale_txt = "; ".join(f"{s} {e}: {n}" for (s, e), n in st.items())
    # files fetched with TLS certificate checks off (acquire_global_means.py --insecure-host); each must match
    # its index sha256, which acquisition enforces
    alog = pd.read_csv(ROOT / "derived" / "acquire_log.csv").groupby("filename").tail(1)
    tls = alog[alog.msg.fillna("").str.contains("tls-unverified") & alog.filename.isin(man.filename)]
    tls_models = sorted(man[man.filename.isin(tls.filename)].source_id.unique())
    tls_hosts = sorted({json.loads(u)[0].split("/")[2] for u in man[man.filename.isin(tls.filename)].urls})
    # scenario joins made by a documented exception to the parent-metadata rule (gmst.py, METHODS §1.1)
    sc_used = sc[sc.used]
    exc = sc_used[sc_used.rule != "metadata"].groupby(["model", "rule"]).size()
    off_typ, off_sd = sc_used.offset_5yr.median(), sc_used.offset_5yr.std()
    big = sc_used[(sc_used.offset_5yr - off_typ).abs() > 0.5]
    exc_html = ""
    if ("KACE-2-0-G", "placeholder-branch") in exc.index:
        kc = sc_used[(sc_used.model == "KACE-2-0-G") & (sc_used.rule == "placeholder-branch")]
        kp = sorted({m.split("i")[0] for m in kc.parent_member})
        if len(kp) == 1:
            parent_txt = f"name historical {kp[0]} as parent, so they are joined to it"
        else:
            parent_txt = (f"each names the historical run with its own member label ({', '.join(kp)}) as parent, "
                          "so each is joined to that run")
        exc_html += (f"<li>KACE-2-0-G: its {len(kc)} scenario runs give "
                     "<code>branch_time_in_parent</code> = 0 (1850), apparently a placeholder. They start in 2022 and "
                     f"{parent_txt}.</li>")
    if ("FGOALS-g3-5", "relabel-same-label") in exc.index:
        fg = sc_used[(sc_used.model == "FGOALS-g3-5") & (sc_used.rule == "relabel-same-label")]
        # runs whose metadata name another member as parent (or a non-2022 branch) need the same-number assumption
        odd = fg[(fg.declared_parent_member != fg.member) | ~fg.branch_decoded.astype(str).str.startswith("2022")]
        ok = fg.drop(odd.index)
        rng = lambda d: ", ".join(sorted(d.member.str.split("i").str[0].unique(), key=lambda r: int(r[1:])))
        fy = sorted(fg.first_year_in_file.unique())
        span = ("cover 2022–2100" if fy == [2022] else   # first scenario year (historical ends 2021)
                f"are 79 years long with time axes starting in {', '.join(map(str, fy))}; the values clearly run "
                "2022–2100, so each is relabelled to 2022–2100")
        decl = sorted(odd.branch_decoded.astype(str).str[:4].unique())
        fg_txt = (f"<li>FGOALS-g3-5: all {len(fg)} scen7 runs {span}. The {len(odd)} runs of members {rng(odd)} name "
                  f"historical r1 as parent with a branch date in {', '.join(decl)}, so their parent cannot be read from "
                  "the metadata; each is joined to the historical member with the same number. That pairing is "
                  "an assumption: neither monthly continuity at the join nor matching scen7-h with scen7-vl runs "
                  "identifies the true parent. Their 2022–2026 mean is "
                  f"{odd.offset_5yr.mean():+.2f} °C (SD {odd.offset_5yr.std():.2f}) relative to the parent's 2017–2021, "
                  f"close to the {off_typ:+.2f} °C median of all joins")
        if len(ok):
            fg_txt += (f" and to the {ok.offset_5yr.mean():+.2f} °C of the {len(ok)} runs of members {rng(ok)}, whose "
                       "metadata name their own-numbered historical run as parent with a branch in 2022")
        exc_html += fg_txt + ".</li>"
    # the scenario that continues each member in the headline metrics (gmst.py preference m > h > vl > hl > ml > l > ln)
    def headline_scen(model, member):
        have = set(sc_used[(sc_used.model == model) & (sc_used.member == member)].scenario)
        for suffix in ("m", "h", "vl", "hl", "ml", "l", "ln"):
            for x in (f"scen7-{suffix}", f"esm-scen7-{suffix}"):
                if x in have:
                    return x

    def effect(r):
        hs = headline_scen(r.model, r.member)
        if hs == r.scenario:
            return "so it pulls down the model's 2015–2024 value and early projection years"
        return (f"so it pulls down the early years of the model's <code>{esc(r.scenario)}</code> projection; the "
                f"2015–2024 value continues this member with <code>{esc(hs)}</code>")
    big_html = "".join(
        f"<li>{esc(r.model)} <code>{esc(r.scenario)}</code> {esc(r.member)}: its 2022–2026 mean is "
        f"{r.offset_5yr:+.2f} °C relative to its declared parent's 2017–2021 mean, against a median of "
        f"{off_typ:+.2f} °C (SD {off_sd:.2f}) across all {len(sc_used)} joins, although its branch metadata are "
        f"consistent. It is kept under the metadata rule, {effect(r)}.</li>" for r in big.itertuples())
    tls_html = (f"<li>{len(tls)} {esc(', '.join(tls_models))} files were downloaded with TLS certificate checking "
                f"switched off for {esc(', '.join(tls_hosts))}, whose certificate had expired. All of them match the "
                "sha256 in the ESGF index.</li>") if len(tls) else ""

    # ---- validation
    val = c6[c6.validation_set]
    dE = val.dECS_vs_zelinka.abs().max()
    dF = val.dF2x_vs_zelinka.abs().max()
    dL = val.dlambda_vs_zelinka.abs().max()
    dT_ar6 = val.dTCR_linear_vs_AR6.abs().max()
    dT_h22 = val.dTCR_linear_vs_H22.abs().max()
    dT_rm = val.dTCR_rm21_vs_H22.abs().max()
    allE = c6.dECS_vs_zelinka.abs().max()

    # ---- sensitivity
    lp = lp.sort_values("ECS", ascending=False)
    n7 = len(lp)
    starred = ~lp.pred_source.isin(["recomputed", "none"])   # predecessor anomalies computed by others
    ext_note = ""
    if starred.any():
        e = lp[starred].iloc[0]
        ext_note = (f"* {esc(e.predecessor)}: from global annual anomalies published by "
                    "<a href=\"https://doi.org/10.1029/2023GL102916\">Fredriksen et al. (2023)</a>, not computed by our code, "
                    "because its radiation fields are not in the Pangeo archive. Its branch year in the control run is not "
                    "known, and some of its experiments, including <code>1pctCO2</code>, were retracted. The ECS "
                    "difference holds for all the branch years tested; the TCR is less certain (METHODS §2.8).")
    n_pair = int(lp.predecessor.notna().sum())   # read back from CSV, "no predecessor" is NaN
    n_lower = int((lp.ECS_change == "lower").sum())
    n_lower1 = int((lp.ECS_change_single_range == "lower").sum())
    n_untested = int((lp.ECS_change == "untested").sum())
    n_above_lik = int((lp.ECS > AR6_ECS_LIK[1]).sum())
    n_above_vl = int((lp.ECS > AR6_ECS_VL[1]).sum())
    tcr = lp.dropna(subset=["TCR"])
    n_tcr_above_lik = int((tcr.TCR > AR6_TCR_LIK[1]).sum())
    e6 = ref.ECS150.dropna()
    t6 = ref.TCR.dropna()
    frac6_above_vl = (e6 > AR6_ECS_VL[1]).mean()
    frac6_above_lik = (e6 > AR6_ECS_LIK[1]).mean()

    # ---- historical
    obs = hm[hm.track == "obs"].iloc[0]
    mh = hm[hm.track != "obs"]
    t = mh.dropna(subset=["dT_2012_2021_z"]).groupby("model").dT_2012_2021_z
    n_tested = t.ngroups
    n_hot = int((t.min() > 1.645).sum())
    hot_models = sorted(t.min()[t.min() > 1.645].index)
    split = sorted(t.min()[(t.max() > 1.645) & (t.min() <= 1.645)].index)
    cons = sorted(t.max()[t.max().abs() <= 1.645].index)
    untested = sorted(set(mh.model) - set(t.groups))
    mem_siv = sorted(set(mh[(mh.dT_2012_2021_sigma_iv_src == "members") & mh.dT_2012_2021_z.notna()].model))
    ts = mh.dropna(subset=["dT_2012_2021_driftcorr_seg_z"]).groupby("model").dT_2012_2021_driftcorr_seg_z
    n_hot_seg = int((ts.min() > 1.645).sum())
    drop_seg = sorted(set(hot_models) & set(ts.groups) - set(ts.min()[ts.min() > 1.645].index))
    no_ctl_hot = sorted(set(hot_models) - set(ts.groups))
    tf = mh.dropna(subset=["dT_2012_2021_driftcorr_z"]).groupby("model").dT_2012_2021_driftcorr_z
    n_hot_full = int((tf.min() > 1.645).sum())
    tt = mh.dropna(subset=["trend_1980_2021_z"]).groupby("model").trend_1980_2021_z
    n_trend_hot = int((tt.min() > 1.645).sum())

    # ---- projections
    beyond = {}   # model -> {scenario: last year} for runs that continue past 2100
    for f in sorted((ROOT / "derived" / "gmst").glob("*.csv")):
        mod, scn = f.name[:-4].split(".", 1)
        if "scen7" not in scn:
            continue
        last = int(pd.read_csv(f, usecols=["year"]).year.max())
        if last > 2100:
            beyond.setdefault(mod, {})[scn] = last
    ext_used = sc[sc.scenario.str.endswith("-ext") & sc.used]
    beyond_txt = "; ".join(f"{m} ({', '.join(sorted(d))}, to {min(d.values())}" + (f"–{max(d.values())}" if min(d.values()) != max(d.values()) else "") + ")"
                           for m, d in sorted(beyond.items()))
    cd = pd.read_csv(OUT / "co2_esm_vs_prescribed.csv")
    cd100 = cd[cd.year == 2100]
    cd21 = cd[cd.year == 2021]
    cx = pd.read_csv(OUT / "cmip7_co2" / "cmip_data" / "co2_export_index.csv")
    co2_hist_only = sorted(set(cx[cx.experiment == "esm-hist"].model) - set(cd.model))
    co2_surface = sorted(set(cx[cx.source == "surface"].model) & (set(cd.model) | set(co2_hist_only)))
    proj = pm.copy()
    p_h = proj[proj.scenario.str.endswith("scen7-h")]
    p_vl = proj[proj.scenario.str.endswith("scen7-vl")]
    n_proj = proj.model.nunique()
    warm_any = set(t.max()[t.max() > 1.645].index)
    n_proj_warm = len(set(proj.model) & warm_any)
    n_late_larger = int((lp.ECS_21_150 > lp.ECS).sum())
    inst = man[man.source_id.isin(used)].drop_duplicates("source_id").institution_id
    n_ukcaau = int(inst.isin(["CCCma", "UKNCSP", "MOHC", "NERC", "ACCESS-Consortium", "CSIRO"]).sum())
    _rng = sp.groupby(["model", "track"]).agg(r=("dT_2015_2024", lambda x: x.max() - x.min()), n=("n_common", "min"))
    sp_rng = _rng.r.max()
    _top = _rng.r.idxmax()
    sp_who = (f" ({_top[0]}, a single member; at most {_rng[_rng.n >= 2].r.max():.3f} °C for models with two or more)"
              if _rng.loc[_top, "n"] == 1 else f" ({_top[0]}, {_rng.loc[_top, 'n']} members)")

    pol = pm[pm.scenario.isin(["SSP2-com-CMIP7", "vl-cf"])]
    polmip_txt = ""
    if len(pol):
        polmip_txt = (f"<p>{esc(', '.join(sorted(pol.model.unique())))} also publishes PolMIP scenarios, shown with the "
                      "ScenarioMIP ones: <code>SSP2-com-CMIP7</code> (a pathway built on national 2030 and 2035 climate "
                      "targets and net-zero commitments, branching in 2022) and <code>vl-cf</code> (a counterfactual "
                      "pathway aiming for warming to peak at 1.5 °C, branching in 2016). Both are concentration-driven. "
                      "They are projections only: the 2022–2024 continuation of the historical runs uses ScenarioMIP "
                      "scenarios.</p>")

    # ---------------------------------------------------------------- tables
    sens_rows = []
    for _, r in lp.iterrows():
        c = c7[c7.model == r.model].iloc[0]
        sens_rows.append([
            f"<b>{esc(r.model)}</b>", esc(r.member),
            f"{f2(r.ECS)} <span class='rng'>{f2(r.ECS_p05)}–{f2(r.ECS_p95)}</span>",
            f2(r.ECS_21_150), f2(r.F2x), f2(r["lambda"]), f2(r.TCR),
            esc(r.predecessor) + ("" if r.pred_source == "recomputed" else "*") if isinstance(r.predecessor, str) else "none", f2(r.pred_ECS), f2(r.pred_TCR),
            f"<span class='chip {'lo' if r.ECS_change == 'lower' else ('hi' if r.ECS_change == 'higher' else 'nc')}'>"
            f"{f2(r.dECS, 2) if np.isfinite(r.dECS) else '–'}</span>"])
    sens_tab = table(["CMIP7 model", "Member", "ECS (5–95%)", "ECS yr 21–150", "ERF₂ₓ (W m⁻²)", "λ (W m⁻² °C⁻¹)", "TCR",
                      "CMIP6 predecessor", "ECS", "TCR", "ΔECS"], sens_rows, "num")

    val_rows = []
    for _, r in c6.iterrows():
        val_rows.append([f"<b>{esc(r.model)}</b> {esc(r.member)}" + (" <span class='tag'>validation</span>"
                         if r.validation_set else ""),
                         f2(r.ECS_rm21, 3), f2(r.ECS_zelinka, 3), f2(r.dECS_vs_zelinka, 3),
                         f2(r.F2x_rm21, 3), f2(r.dF2x_vs_zelinka, 3),
                         f2(r.TCR_linear, 3), f2(r.TCR_AR6, 2), f2(r.dTCR_linear_vs_AR6, 3),
                         f2(r.TCR_rm21, 3), f2(r.dTCR_rm21_vs_H22, 3)])
    val_tab = table(["CMIP6 run", "ECS (ours)", "ECS Zelinka v2.2", "Δ", "ERF₂ₓ", "Δ", "TCR linear",
                     "TCR AR6", "Δ", "TCR rm21", "Δ vs H22"], val_rows, "num")

    hist_rows = [["<b>GSAT ensemble</b>", "obs", f"{int(obs.n_members):,}",
                  f"{f2(obs.dT_2012_2021)} <span class='rng'>{f2(obs.dT_2012_2021_p05)}–{f2(obs.dT_2012_2021_p95)}</span>",
                  "", f"{f2(obs.dT_2015_2024)}", f"{f2(obs.trend_1980_2021, 3)}", "", f"{f2(obs.trend_1950_2021, 3)}",
                  ""]]
    for _, r in mh.sort_values("dT_2012_2021", ascending=False).iterrows():
        z = r.dT_2012_2021_z
        zc = "hi" if z > 1.645 else ("lo" if z < -1.645 else "nc")
        zs = f"<span class='chip {zc}'>{f2(z, 1)}</span>" if np.isfinite(z) else "<span class='muted'>n/a</span>"
        zt = r.trend_1980_2021_z
        ztc = "hi" if zt > 1.645 else ("lo" if zt < -1.645 else "nc")
        zts = f"<span class='chip {ztc}'>{f2(zt, 1)}</span>" if np.isfinite(zt) else "<span class='muted'>n/a</span>"
        hist_rows.append([f"<b>{esc(r.model)}</b>", TRACK[r.track], int(r.n_members),
                          f"{f2(r.dT_2012_2021)} <span class='rng'>{f2(r.dT_2012_2021_min)}–{f2(r.dT_2012_2021_max)}</span>",
                          zs, f2(r.dT_2015_2024), f2(r.trend_1980_2021, 3), zts, f2(r.trend_1950_2021, 3),
                          f2(r.get("dT_2012_2021_driftcorr", np.nan))])
    hist_tab = table(["Model", "Track", "n", "2012–2021 (°C, range)", "z", "2015–2024 (°C)",
                      "Trend 1980–2021 (°C/dec)", "z", "Trend 1950–2021", "2012–2021 drift-corr."], hist_rows, "num")

    proj_rows = []
    for _, r in proj.sort_values(["scenario", "dT_2081_2100"], ascending=[True, False]).iterrows():
        proj_rows.append([f"<b>{esc(r.model)}</b>", esc(r.scenario), int(r.n_members),
                          f"{f2(r.dT_2041_2060)} <span class='rng'>{f2(r.dT_2041_2060_min)}–{f2(r.dT_2041_2060_max)}</span>",
                          f"{f2(r.dT_2081_2100)} <span class='rng'>{f2(r.dT_2081_2100_min)}–{f2(r.dT_2081_2100_max)}</span>"])
    proj_tab = table(["Model", "Scenario", "n", "2041–2060 (°C)", "2081–2100 (°C)"], proj_rows, "num")

    # ---- Earth's energy imbalance (scripts/eei.py)
    em = pd.read_csv(OUT / "eei_metrics.csv")
    eo = pd.read_csv(OUT / "eei_obs.csv")
    et = pd.read_csv(OUT / "eei_tests.csv")
    ec = pd.read_csv(OUT / "eei_control.csv")
    ov = eo.set_index(["source", "metric"])
    eei_models = sorted(em.model.unique())
    eei_excl = sorted(set(mh.model) - set(eei_models))
    ev = et.drop_duplicates(["model", "track", "metric"])

    def eei_count(metric, word):
        """Run sets (model x track) with this verdict: count, total, names."""
        g = ev[ev.metric == metric]
        hit = g[g.verdict == word]
        return len(hit), len(g), [f"{m} {TRACK[t].lower()}" for m, t in zip(hit.model, hit.track)]
    lo19, n19, lo19_m = eei_count("rate_2005_2019", "lower than all tested")
    hi19, _, hi19_m = eei_count("rate_2005_2019", "higher than all tested")
    lo24, n24, lo24_m = eei_count("rate_2015_2024", "lower than all tested")
    hi24, _, hi24_m = eei_count("rate_2015_2024", "higher than all tested")
    loch, nch, loch_m = eei_count("change", "lower than all tested")
    hich, _, hich_m = eei_count("change", "higher than all tested")
    def single(metric, src):
        """Ensembles beyond z = ±Z against one estimate alone: (n below, n above, total)."""
        g = et[(et.metric == metric) & (et.obs == src)]
        return int((g.z < -1.645).sum()), int((g.z > 1.645).sum()), len(g)
    ch_ce_lo, ch_ce_hi, ch_ce_n = single("change", "ceres")
    ch_mi_lo, ch_mi_hi, _ = single("change", "miniere")
    ch_ce_out = sorted(f"{m} {TRACK[t].lower()}" for m, t, z in
                       et[(et.metric == "change") & (et.obs == "ceres")][["model", "track", "z"]].itertuples(index=False) if z >= -1.645)
    hi24_rng = em.set_index(["model", "track"]).rate_2015_2024
    hi24_vals = [hi24_rng[(m, t)] for m, t in zip(ev[(ev.metric == "rate_2015_2024") & (ev.verdict == "higher than all tested")].model,
                                                   ev[(ev.metric == "rate_2015_2024") & (ev.verdict == "higher than all tested")].track)]
    m19 = ev[ev.metric == "rate_2005_2019"]
    m19_ok = m19.model.nunique() - m19[m19.verdict != "consistent with at least one"].model.nunique()
    # sensitivities: largest shift of a run-set mean or an observational estimate from the main choice
    es = pd.read_csv(OUT / "eei_sensitivity.csv")
    em_i = em.set_index(["model", "track"])
    def sens_shift(variant):
        d = es[(es.variant == variant) & (es.kind == "model")].set_index(["model", "track"])
        return max(abs(d[k] - em_i.loc[d.index, k]).max() for k in ["rate_2005_2019", "rate_2015_2024", "change"])
    def obs_shift(variant):
        d = es[(es.variant == variant) & (es.kind == "obs")].set_index(["source", "metric"])
        return abs(d.value - ov.loc[d.index, "value"]).max()
    leak = ec.dropna(subset=["control_mean_N"]).groupby(["model", "control"]).control_mean_N.first()
    def ob(src, met):
        return ov.loc[(src, met), "value"] if (src, met) in ov.index else np.nan
    def names(ms):
        return f" ({esc(', '.join(ms))})" if ms else ""
    eei_rows = []
    for _, r in em.sort_values(["model", "track"]).iterrows():
        def cell(k, d=2):
            if not np.isfinite(r[k]):
                return "–"
            neg = lambda x: f2(x, d).replace("-", "−")
            rng = f" ({neg(r[k + '_min'])} to {neg(r[k + '_max'])})" if r[k + "_n"] > 1 else ""
            nn = f", n={int(r[k + '_n'])}" if r[k + "_n"] != r.n_members else ""
            return f"{neg(r[k])}{rng}{nn}"
        short = {"consistent with at least one": "consistent", "lower than all tested": "lower", "higher than all tested": "higher"}
        verd = {m: short.get(v, v) for m in ["rate_2005_2019", "rate_2015_2024", "change"]
                for v in [(ev[(ev.model == r.model) & (ev.track == r.track) & (ev.metric == m)].verdict.tolist() or ["–"])[0]]}
        eei_rows.append([f"<b>{esc(r.model)}</b>", TRACK[r.track].split("-")[0], int(r.n_members), cell("rate_2005_2019"),
                         esc(verd["rate_2005_2019"]), cell("rate_2015_2024"), esc(verd["rate_2015_2024"]),
                         cell("change"), esc(verd["change"])])
    eei_tab = table(["Model", "Track", "n", "2005–2019 (W m⁻²)", "Test", "2015–2024 (W m⁻²)", "Test",
                     "Change (W m⁻²)", "Test"], eei_rows, "num")

    hold = []
    for src, g in dst.groupby("source_id"):
        def n(e, var="tas"):
            x = g[(g.experiment_id == e) & g.variable.str.startswith(var + "_")]
            return x.variant_label.nunique()
        sc = "/".join(str(n(f"scen7-{s}") or "–") for s in ("h", "hl", "m", "ml", "l", "vl", "ln"))
        esc_ = "/".join(str(n(f"esm-scen7-{s}") or "–") for s in ("h", "hl", "m", "ml", "l", "vl", "ln"))
        pc = "/".join(str(n(e) or "–") for e in ("SSP2-com-CMIP7", "vl-cf"))
        hold.append([f"<b>{esc(src)}</b>", esc(g.institution_id.iloc[0]), n("historical") or "–", n("esm-hist") or "–",
                     sc, esc_, pc, "✓" if n("abrupt-4xCO2", "rlut") else "–", "✓" if n("1pctCO2") else "–"])
    hold_tab = table(["Model", "Institution", "historical", "esm-hist", "scen7 h/hl/m/ml/l/vl/ln", "esm-scen7 h/hl/m/ml/l/vl/ln",
                      "PolMIP SSP2-com/vl-cf", "abrupt-4xCO2 radiation", "1pctCO2"], hold, "num")

    hot_txt = ", ".join(hot_models)
    head = ('<meta name="claude:viewport-fit-sides" content="cover">' if ARTIFACT else
            '<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            '<meta name="description" content="CMIP7 historical warming and climate sensitivity compared with '
            'observations and CMIP6.">')
    moved = (f'<div class="moved">This page has moved to <a href="{SITE}">{SITE}</a>, with code and data at '
             f'<a href="{REPO}">{REPO}</a>. This copy is no longer updated.</div>' if ARTIFACT else "")
    page = f"""{head}
<title>CMIP7 First Look</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Condensed:wght@500;600&family=IBM+Plex+Sans:ital,wght@0,400;0,500;0,600;1,400&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
/* Layout: single reading column (~72ch) for prose; figures and tables break out to a wider measure. */
:root {{
  --bg: #f6f7f8; --surface: #ffffff; --ink: #14171a; --ink-2: #4a525a; --ink-3: #737b83;
  --rule: #dde1e5; --accent: #1f63b8; --hot: #b9471c; --hot-bg: #fbe9e1; --cool: #1d6b8f; --cool-bg: #e3f0f6;
  --nc-bg: #eceef0; --plate: #ffffff;
  --display: "IBM Plex Sans Condensed", "Arial Narrow", system-ui, sans-serif;
  --body: "IBM Plex Sans", system-ui, -apple-system, "Segoe UI", sans-serif;
  --mono: "IBM Plex Mono", ui-monospace, "SF Mono", Menlo, monospace;
}}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{
  --bg: #111417; --surface: #181c20; --ink: #e8ebee; --ink-2: #b3bac1; --ink-3: #8a9299;
  --rule: #2b3137; --accent: #6fa8f0; --hot: #f08a5d; --hot-bg: #3a2219; --cool: #6cc0e0; --cool-bg: #16303b;
  --nc-bg: #252a2f; --plate: #f4f5f6; color-scheme: dark }} }}
:root[data-theme="dark"] {{
  --bg: #111417; --surface: #181c20; --ink: #e8ebee; --ink-2: #b3bac1; --ink-3: #8a9299;
  --rule: #2b3137; --accent: #6fa8f0; --hot: #f08a5d; --hot-bg: #3a2219; --cool: #6cc0e0; --cool-bg: #16303b;
  --nc-bg: #252a2f; --plate: #f4f5f6; color-scheme: dark }}
body {{ background: var(--bg); color: var(--ink); font: 16px/1.6 var(--body);
  padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)); }}
main {{ max-width: 1080px; margin: 0 auto; padding-block: 40px 72px; display: grid;
  grid-template-columns: minmax(0, 1fr); gap: 56px; }}
section {{ display: grid; gap: 18px; min-width: 0; }}
.prose {{ max-width: 72ch; display: grid; gap: 12px; }}
.prose p, .prose li {{ margin: 0; }}
h1, h2, h3 {{ font-family: var(--display); font-weight: 600; text-wrap: balance; margin: 0; line-height: 1.15; }}
h1 {{ font-size: clamp(2rem, 4.5vw, 3rem); letter-spacing: -0.01em; }}
h2 {{ font-size: 1.6rem; padding-top: 18px; border-top: 1px solid var(--rule); }}
h3 {{ font-size: 1.15rem; }}
.eyebrow {{ font: 500 0.78rem/1 var(--mono); letter-spacing: 0.08em; text-transform: uppercase; color: var(--ink-3); }}
.lede {{ font-size: 1.15rem; color: var(--ink-2); max-width: 66ch; margin: 0; }}
header {{ display: grid; gap: 14px; }}
.meta {{ display: flex; flex-wrap: wrap; gap: 8px 22px; font: 0.85rem/1.4 var(--mono); color: var(--ink-3); }}
.findings {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr)); gap: 14px; }}
.finding {{ background: var(--surface); border: 1px solid var(--rule); border-radius: 6px; padding: 16px 18px;
  display: grid; gap: 6px; align-content: start; min-width: 0; }}
.finding .k {{ font: 600 1.7rem/1.1 var(--display); font-variant-numeric: tabular-nums; }}
.finding p {{ margin: 0; color: var(--ink-2); font-size: 0.95rem; }}
figure {{ margin: 0; display: grid; gap: 10px; min-width: 0; }}
figure.narrow {{ max-width: 680px; }}
.plate {{ background: var(--plate); border-radius: 6px; padding: 10px; border: 1px solid var(--rule); }}
.plate img {{ display: block; width: 100%; height: auto; }}
figcaption {{ font-size: 0.9rem; color: var(--ink-2); max-width: 90ch; }}
.tw {{ overflow-x: auto; border: 1px solid var(--rule); border-radius: 6px; background: var(--surface); }}
table {{ border-collapse: collapse; width: 100%; font-size: 0.86rem; }}
th, td {{ padding: 7px 10px; text-align: left; border-bottom: 1px solid var(--rule); white-space: nowrap; vertical-align: top; }}
th {{ font: 500 0.74rem/1.3 var(--mono); letter-spacing: 0.02em; color: var(--ink-3);
  background: var(--bg); white-space: normal; min-width: 60px; }}
tbody tr:last-child td {{ border-bottom: 0; }}
table.num td {{ font-variant-numeric: tabular-nums; }}
.rng {{ color: var(--ink-3); font-size: 0.8rem; }}
.muted {{ color: var(--ink-3); }}
.chip {{ display: inline-block; padding: 1px 7px; border-radius: 10px; font-weight: 500; background: var(--nc-bg); }}
.chip.hi {{ background: var(--hot-bg); color: var(--hot); }}
.chip.lo {{ background: var(--cool-bg); color: var(--cool); }}
.tag {{ font: 500 0.7rem/1 var(--mono); padding: 2px 6px; border-radius: 3px; background: var(--nc-bg); color: var(--ink-2);
  text-transform: uppercase; letter-spacing: 0.05em; }}
code {{ font: 0.88em var(--mono); background: var(--nc-bg); padding: 1px 4px; border-radius: 3px; }}
a {{ color: var(--accent); }}
a:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
ul {{ margin: 0; padding-left: 1.2em; display: grid; gap: 6px; }}
.note {{ font-size: 0.88rem; color: var(--ink-2); }}
.moved {{ border: 1px solid var(--accent); border-radius: 4px; padding: 10px 14px; margin-bottom: 20px; font-size: 0.95rem; }}
</style>
{"" if ARTIFACT else "</head>\n<body>"}
<main>
<header>
  {moved}
  <div class="eyebrow">Working note · ESGF snapshot {SNAPSHOT}</div>
  <h1>CMIP7 first look: warming and climate sensitivity</h1>
  <p class="lede">{n_used} of the {n_models} CMIP7 models on ESGF so far have usable output. They are compared with the GSAT ensemble over the historical
  period and with CMIP6 for effective climate sensitivity (ECS) and transient climate response (TCR). The sample is
  small ({n_ukcaau} of the {n_used} models analysed are from UK, Canadian and Australian centres), so these are model-by-model results, not an ensemble
  assessment.{esc(pend_txt)}</p>
  <div class="meta"><span>{n_used} models analysed ({n_models} on ESGF)</span><span>{n_got:,} of {n_files:,} files · {gb:.0f} GB streamed</span>
  <span>{len(dst):,} datasets · all CC-BY-4.0</span><span>temperatures in °C vs 1850–1900</span>
  <span><a href="{REPO}">Code and data</a></span></div>
  <p class="note">Maintained by Chris Smith, based on the <a href="{UPSTREAM_SITE}">original analysis by Zeke Hausfather</a>.</p>
</header>

<section>
  <h2>Key results</h2>
  <div class="findings">
    <div class="finding"><span class="eyebrow">ECS vs CMIP6 predecessor</span><span class="k">{n_lower} of {n_pair} lower</span>
      <p>{n_lower} of {n_pair} CMIP7 models with a CMIP6 predecessor have a lower 150-yr Gregory ECS than it, with
      non-overlapping 5–95% regression ranges ({n_lower1} under the looser test that only the predecessor's value lies
      outside the CMIP7 range{f"; {n_untested} untested" if n_untested else ""}). CMIP7 ECS spans
      {f2(lp.ECS.min())}–{f2(lp.ECS.max())} °C.</p></div>
    <div class="finding"><span class="eyebrow">ECS vs AR6</span><span class="k">{n_above_lik} of {n7} above likely</span>
      <p>{n_above_lik} of {n7} remain above the AR6 likely range (2.5–4 °C) and {n_above_vl} above very likely (2–5 °C).
      For comparison, {frac6_above_lik:.0%} of CMIP6 models were above 4 °C and {frac6_above_vl:.0%} above 5 °C.</p></div>
    <div class="finding"><span class="eyebrow">Historical warming 2012–2021</span><span class="k">{n_hot} of {n_tested} too warm</span>
      <p>The GSAT ensemble gives {f2(obs.dT_2012_2021)} °C. {n_hot} of {n_tested} testable models warm significantly
      more in every published track ({esc(hot_txt)}).{(' ' + esc(', '.join(split)) + ' does so in one track only.') if split else ''}
      Removing the control-run drift leaves {n_hot_full} of {tf.ngroups}; removing each member's contemporaneous
      control-run trend, which also contains centennial variability, gives {n_hot_seg} of {ts.ngroups}{(' (' + esc(', '.join(drop_seg)) + (' drops' if len(drop_seg) == 1 else ' drop') + ' out)') if drop_seg else ''}.{(' ' + esc(', '.join(no_ctl_hot)) + (' has' if len(no_ctl_hot) == 1 else ' have') + ' no control run, so ' + ('it is' if len(no_ctl_hot) == 1 else 'they are') + ' not in the drift-corrected counts.') if no_ctl_hot else ''}</p></div>
    <div class="finding"><span class="eyebrow">Code validation</span><span class="k">≤ {dE:.3f} °C</span>
      <p>The same code reproduces published CMIP6 ECS (Zelinka et al. 2020) to ≤ {dE:.3f} °C and TCR (AR6 Table 7.SM.5)
      to ≤ {dT_ar6:.3f} °C on the three validation models.</p></div>
  </div>
</section>

<section>
  <h2>Climate sensitivity</h2>
  <div class="prose">
    <p>ECS is the 150-year Gregory estimate from <code>abrupt-4xCO2</code>, with anomalies taken against a 21-yr running
    mean of the contemporaneous <code>piControl</code> (Zelinka et al. 2020 convention). TCR is the mean of years 61–80 of
    <code>1pctCO2</code>, with the control drift removed by a linear fit (the ESMValTool convention behind AR6 Table 7.SM.5).
    Each CMIP7 model is paired with its nearest CMIP6 predecessor by model family, where there is a clear one. The pairings are our judgement, not
    an official lineage, and the predecessors are recomputed with the same code so the differences are method-consistent{f", except {esc(lp[starred].iloc[0].predecessor)} (marked *)" if starred.any() else ""}.
    CanESM5-1 is CanESM5.1-p2 (<a href="https://doi.org/10.5194/gmd-16-6553-2023">Sigmond et al. 2023</a>), whose atmosphere
    was retuned to an effective climate sensitivity of 4.09 K (their value; {cs1.ECS:.2f} °C here) and which is
    also a CMIP6 model (CMIP6 source_id <code>CanESM5-1</code>, release year 2022). Its lower ECS against CanESM5 ({cs1.pred_ECS:.2f} °C) therefore dates from that retuning, not from CMIP7.</p>
    <p>Across CMIP6, {len(e6)} models had a median ECS of {e6.median():.2f} °C and {len(t6)} a median TCR of {t6.median():.2f} °C
    (Hausfather et al. 2022 compilation). {n_tcr_above_lik} of {len(tcr)} CMIP7 models with a 1pctCO2 run have TCR above
    the AR6 likely range (1.4–2.2 °C).</p>
  </div>
  {figure("fig04_ecs_tcr_vs_cmip6", "ECS and TCR for each CMIP7 model (blue) with its CMIP6 predecessor (hollow; * = anomalies from Fredriksen et al. 2023, see the table note) and the CMIP6 distribution (grey). Shading: AR6 likely and very likely ranges; dashed line: AR6 best estimate.")}
  {sens_tab}
  <p class="note">λ = −ERF₂ₓ/ECS, the net climate feedback parameter. ECS range: fixed-design circular block bootstrap of the regression residuals (10-yr blocks, 2,000
  resamples); it reflects regression sampling only. "ECS yr 21–150" is the fit excluding the first 20 years; it is larger
  for {n_late_larger} of {n7} models, the usual pattern-effect curvature. ΔECS is coloured only when the two models' 5–95% ranges do not
  overlap. The ranges come from one realisation each and exclude realisation-to-realisation spread in ECS, so they
  understate the true uncertainty of each difference.{" " + ext_note if ext_note else ""}</p>
  {figure("fig05_gregory", "Gregory plots: annual ΔN against ΔT for years 1–150, CMIP7 (blue) and CMIP6 predecessor (grey; * = anomalies from Fredriksen et al. 2023, see the table note).")}
  {figure("fig06_ecs_tcr_scatter", "ECS against TCR for CMIP7 models on the CMIP6 distribution.", narrow=True)}
</section>

<section>
  <h2>Historical warming</h2>
  <div class="prose">
    <p>Each member is expressed relative to its own 1850–1900 mean, and each model is summarised by the mean of its
    members' metrics. Concentration-driven (<code>historical</code>) and emissions-driven (<code>esm-hist</code>) runs are
    kept separate. Runs end in 2021; 2022–2024 come from each member's own scenario continuation, joined by the parent
    metadata in the scenario files. The choice of scenario changes ensemble-mean 2015–2024 warming by at most
    {sp_rng:.3f} °C{sp_who}.</p>
    <p><b>z</b> compares the model ensemble mean with the observations, given observational uncertainty (spread of the
    10,000-member GSAT ensemble) and internal variability (member spread with ≥ 5 members, otherwise the control run).
    A model counts as warmer than observed if z &gt; 1.645 (one-sided 5%) in every published track. Models consistent with
    observations in all tracks: {esc(', '.join(cons))}. Not tested (fewer than 5 members and no control run): {esc(', '.join(untested))}.
    For the 1980–2021 trend, {n_trend_hot} of {tt.ngroups} testable models warm faster than observed
    ({f2(obs.trend_1980_2021, 3)} °C per decade).</p>
  </div>
  {figure("fig01_historical_small_multiples", "Annual tas for each CMIP7 model against the GSAT ensemble (black, 5–95% grey).")}
  {figure("fig02_historical_metrics", "2012–2021 warming and 1980–2021 trend, model ensemble mean and member range.")}
  {hist_tab}
  <p class="note">No blending or masking adjustment is applied to model tas (project convention: the GSAT ensemble is compared
  directly with model tas). Any such adjustment would lower model warming, so it can only shrink the warm biases shown here.
  <code>historical_metrics.csv</code> lists the fractional reduction in model warming that would make each warm model
  consistent. The drift-corrected column removes the full-record control-run trend (the drift itself). Removing each member's
  contemporaneous 172-yr control trend instead, which mixes drift with centennial variability, is a second sensitivity
  (<code>_driftcorr_seg</code> columns).</p>
</section>

<section>
  <h2>Projections</h2>
  <div class="prose"><p>{n_proj} models have scenario runs joined to a published historical parent so far, through 2100 for the scen7-h,
  scen7-m and scen7-vl scenarios (all metrics below are to 2100), with scen7-hl, -ml, -l and -ln also included where published{(' (' + esc(' and '.join(sorted(set(m for m, _ in exc.index)))) + ' only through documented metadata exceptions; see Validation and data checks)') if len(exc) else ''}.
  Under scen7-h, 2081–2100 warming ranges from {f2(p_h.dT_2081_2100.min())} to {f2(p_h.dT_2081_2100.max())} °C across
  models and tracks; under scen7-vl, from {f2(p_vl.dT_2081_2100.min())} to {f2(p_vl.dT_2081_2100.max())} °C. {n_proj_warm} of
  these {n_proj} warm more than observed over 2012–2021 in at least one track, so they should not be read as a CMIP7
  projection range.</p>
  {polmip_txt}
  {('<p>Some runs continue past 2100: ' + esc(beyond_txt) + '. ' + (f"{ext_used.model.nunique()} models ({esc(', '.join(sorted(ext_used.model.unique())))}) publish post-2100 <code>-ext</code> experiments, appended to the member they branch from after checking the declared parent and a 1 January 2101 branch date. " if len(ext_used) else '') + 'These continuations are shown in the figure but are not part of any metric or table here; the energy-imbalance, anomaly and CO2 exports include them where the required control or data exist.</p>') if beyond else ''}</div>
  {figure("fig03_projections", "One panel per model: ensemble-mean tas by scenario (colour), concentration-driven solid and emissions-driven dashed; shading is the member range. The dotted line marks 2100; runs continuing past it are post-2100 extensions.")}
  {proj_tab}
</section>

<section>
  <h2>CO<sub>2</sub> in the emissions-driven runs</h2>
  <div class="prose"><p>The concentration-driven runs (<code>historical</code>, <code>scen7-*</code>) are given the CMIP7 prescribed
  concentrations (input4MIPs <code>CR-CMIP</code> and <code>CR-&lt;scenario&gt;</code>, with <code>-ext</code> beyond 2100). The
  emissions-driven runs (<code>esm-hist</code>, <code>esm-scen7-*</code>) compute their own CO<sub>2</sub> from emissions, so the
  gap between the two is a measure of how each model's carbon cycle differs from the concentration pathway. Atmospheric CO<sub>2</sub>
  is available for {cd.model.nunique()} models ({esc(', '.join(sorted(cd.model.unique())))}). In 2021 their ensemble means are
  {f1(cd21.difference_ppm.min())} to {f1(cd21.difference_ppm.max())} ppm from the prescribed {cd21.prescribed_ppm.iloc[0]:.1f} ppm; in 2100 the difference ranges from {f1(cd100.difference_ppm.min())} to {f1(cd100.difference_ppm.max())} ppm
  across models and scenarios. {(esc(', '.join(co2_hist_only)) + ' so far publish' + ('es' if len(co2_hist_only) == 1 else '') + ' CO<sub>2</sub> for <code>esm-hist</code> only; the figure shows that historical period, and these numbers exclude it. ') if co2_hist_only else ''}Where available the figure continues to 2200 with the <code>-ext</code> runs.
 Model CO<sub>2</sub> is the global-mean atmospheric mass (<code>co2mass</code>) converted to ppm where published, otherwise the
  area-weighted near-surface field (<code>co2</code>){(', the latter for ' + esc(', '.join(co2_surface))) if co2_surface else ''}, so the
  models are not necessarily on exactly the same basis. Values are in <code>outputs/co2_esm_vs_prescribed.csv</code>.</p></div>
  {figure("fig09_co2_esm", "One panel per model: annual global-mean CO2 of the emissions-driven runs, esm-hist in black and esm-scen7 coloured by scenario (members thin, model mean solid), against the CMIP7 prescribed concentration (dotted).")}
</section>

<section>
  <h2>Earth's energy imbalance</h2>
  <div class="prose">
    <p>Model energy imbalance is the net top-of-atmosphere flux (<code>rsdt − rsut − rlut</code>) of the concentration- and
    emissions-driven historical runs, continued to 2024 with the same scenario joins as above. Most models do not conserve
    energy exactly, so each member has the linear fit to its control run's net flux removed at the contemporaneous control
    years. That correction is mostly a constant leak: control-run mean net flux ranges from {f2(leak.min()).replace("-", "−")} to
    {f2(leak.max())} W m⁻² across the {len(eei_models)} models with published control radiation. Without control radiation,
    {esc(', '.join(eei_excl)) or 'none'} {'is' if len(eei_excl) == 1 else 'are'} not analysed.</p>
    <p>The observational estimates are rates of heat gain per m² of Earth's surface. For the ocean heat content records
    (<a href="https://doi.org/10.1073/pnas.2408839122">Wu et al. 2025</a>, 72 members;
    <a href="https://doi.org/10.5194/essd-2026-106">Minière et al. 2026</a>, preprint, {int(ov.loc[("miniere", "rate_2005_2019"), "n"])} products),
    the 0–2000 m rate is an OLS slope over the window, the ocean below 2000 m adds 0.06 W m⁻² from 1992 and the total is
    divided by the ocean's 89% share of Earth's heat gain (<a href="https://doi.org/10.5194/essd-15-1675-2023">von Schuckmann et al. 2023</a>).
    <a href="https://doi.org/10.1029/2021GL093624">Hakuba et al. (2021)</a> is used as published. Models are compared with
    these through the OLS slope of their cumulative heat, the same estimator. CERES EBAF window means are shown for
    reference: their level is set to an in-situ ocean heating value for July 2005–June 2015
    (<a href="https://doi.org/10.1175/JCLI-D-17-0208.1">Loeb et al. 2018</a>), so they are not tested as an independent
    level, but the change between windows is independent of that anchor and is tested.</p>
    <p>For 2005–2019 the estimates are {f2(ob("wu", "rate_2005_2019"))} (Wu), {f2(ob("miniere", "rate_2005_2019"))} (Minière),
    {f2(ob("hakuba_hydrography", "rate_2005_2019"))} and {f2(ob("hakuba_geodetic", "rate_2005_2019"))} (Hakuba,
    hydrographic and geodetic) W m⁻²; CERES averages {f2(ob("ceres", "mean_2005_2019"))}. {n19 - lo19 - hi19} of {n19}
    model ensembles ({m19_ok} of {m19.model.nunique()} models) agree with at least one{f"; {lo19} {'is' if lo19 == 1 else 'are'} lower than all{names(lo19_m)}" if lo19 else ""}{f"; {hi19} higher than all{names(hi19_m)}" if hi19 else ""}.
    For 2015–2024, Minière gives {f2(ob("miniere", "rate_2015_2024"))} and CERES {f2(ob("ceres", "mean_2015_2024"))} W m⁻²;
    {n24 - lo24 - hi24} of {n24} ensembles with runs to 2024 agree with Minière, the only tested estimate for this window{f"; {lo24} {'is' if lo24 == 1 else 'are'} lower{names(lo24_m)}" if lo24 else ""}{f"; {hi24} {'is' if hi24 == 1 else 'are'} higher{names(hi24_m)}" if hi24 else ""}{" but below the untested CERES level" if hi24 and max(hi24_vals) < ob("ceres", "mean_2015_2024") else ""}.
    The increase from 2005–2014 to 2015–2024 is {f2(ob("ceres", "change"))} W m⁻² in CERES and
    {f2(ob("miniere", "change"))} in Minière; {loch} of {nch} ensembles gain less than both{names(loch_m)}{f" and {hich} more than both{names(hich_m)}" if hich else ""}.
    Taken one estimate at a time, the answers differ: {ch_ce_lo} of {ch_ce_n} ensembles gain less than CERES at the 5% level{f" (all but {esc(', '.join(ch_ce_out))})" if ch_ce_out else ""},
    while {'none' if ch_mi_lo + ch_mi_hi == 0 else ch_mi_lo + ch_mi_hi} differ{'s' if ch_mi_lo + ch_mi_hi == 1 else ''} from Minière. The CERES test counts only model internal
    variability (σ_obs = 0, instrument stability not included), so it is the stricter of the two.</p>
    <p>A model differs from an estimate if |z| &gt; 1.645, with σ combining the estimate's uncertainty and internal
    variability of the same statistic in the model's control run, σ_iv²(1 + 1/n). It is reported as lower or higher only
    if it differs, in the same direction, from every tested estimate for that window (in the table, "consistent" means it
    agrees with at least one). An ensemble is one model's concentration- or emissions-driven runs.</p>
  </div>
  {figure("fig07_eei_timeseries", "Energy imbalance over centred 10-yr windows for each model (blue: concentration-driven, orange dashed: emissions-driven; shading: member range) with ocean-heat-based estimates (Wu, Minière) and CERES EBAF.")}
  {figure("fig08_eei_windows", "Energy imbalance for 2005–2019 and 2015–2024 and the change between 2005–2014 and 2015–2024: model ensemble means and members against observational estimates.")}
  {eei_tab}
  <p class="note">Sensitivities in <code>outputs/eei_sensitivity.csv</code> (largest shift from the main choice): control
  mean ({f2(sens_shift("control_mean"))} W m⁻²) or quadratic fit ({f2(sens_shift("control_quadratic"))}) instead of the
  linear fit; 91% instead of 89% ocean share (AR6; {f2(obs_shift("f_ocean_0.91"))}); Minière's quasi-global mask
  (60°S–60°N, excluding water shallower than 300 m) instead of each product's native domain ({f2(obs_shift("miniere_GCOS_mask"))}).
  Where fewer members reach 2024 than the full ensemble, the table gives n for that window. The ±0.03 W m⁻² deep-ocean
  uncertainty is taken as 1σ, the wider reading.</p>
</section>

<section>
  <h2>Validation and data checks</h2>
  <div class="prose">
    <p>Before any CMIP7 numbers were computed, the code was run on three CMIP6 models with published values. The
    pre-registered tolerance was ±0.05 °C. ECS matched Zelinka et al. (2020) v2.2 to ≤ {dE:.3f} °C (ERF₂ₓ ≤ {dF:.3f} W m⁻²,
    λ ≤ {dL:.3f} W m⁻² K⁻¹); across all {len(c6)} recomputed CMIP6 runs the largest ECS difference is {allE:.3f} °C. TCR with
    the linear control fit matched AR6 Table 7.SM.5 to ≤ {dT_ar6:.3f} °C and Hausfather et al. (2022) to ≤ {dT_h22:.3f} °C. With a
    running-mean control instead, TCR was up to {dT_rm:.3f} °C high, so the linear convention is used for TCR.</p>
  </div>
  {val_tab}
  <div class="prose"><ul>
    <li>{n_got - n_stale:,} of {n_got:,} acquired files ({n_missing - n_bad} of the {n_files:,} in the manifest could not be fetched: a data
    node refuses the connection or returns 404 for files its index lists) matched their ESGF sha256 checksum.{bad_txt} The other {n_stale} ({esc(stale_txt)})
    differ from the index but match the size the data node serves, consistent with files rewritten after indexing. They are
    complete and readable but cannot be checksum-verified, so CanESM5-1's ECS rests on the server copy of its control.</li>
    <li>Scenario runs are joined to their historical parent by metadata, not variant label: some UKESM1-3-LL esm-scen7 f1
    members branch from f2 esm-hist members. Runs whose declared parent is unpublished are not used
    (<code>splice_check.csv</code>).</li>
    {exc_html}{big_html}{tls_html}
    <li>AWI-ESM3-4-2-veg-HR (all files) and the native-grid IPSL-CM7A files are on unstructured grids. Their global means use
    cell areas computed from the vertex polygons (cell areas sum to the sphere within 0.1%). For IPSL-CM7A the regular
    lon-lat copy (g245) is used in the analysis; the two grids' global means agree to better than 3×10⁻⁷ in every monthly value.</li>
    <li>Version tags: CanESM5-1 datasets carry <code>v20190429</code>, but their global attributes identify CMIP7 output
    created in 2026. UKESM1-3-LL <code>historical</code> is forcing variant f2, while its control and idealised runs are f1.</li>
    <li>Some datasets in the ESGF inventory are daily-maximum or daily-minimum brandings (<code>tmaxavg</code>,
    <code>tmax</code>) rather than means, and are excluded. This removes an apparent CNRM-ESM2-1e <code>esm-hist</code>.
    CAS-ESM2-1-CSM <code>scen7-vl</code> tas is published only as 3-hourly output, not as monthly means, so it is not used.</li>
  </ul></div>
  {hold_tab}
</section>

<section>
  <h2>Caveats</h2>
  <div class="prose"><ul>
    <li>The sample is early and non-random. Counts and ranges here describe these {n_used} models, not CMIP7.</li>
    <li>150-yr Gregory ECS is an effective sensitivity and understates the long-run equilibrium for models with strong
    pattern effects.</li>
    <li>CMIP7 forcing differs from CMIP6, so CMIP6→CMIP7 differences in historical warming mix model and forcing changes.
    ECS and TCR come from idealised CO₂ runs and are not affected.</li>
    <li>Emissions-driven runs simulate their own CO₂, so differences between their warming and that of the
    concentration-driven runs partly reflect CO₂.</li>
    <li>The consistency test assumes realistic model internal variability. It uses the larger of the member spread
    (with at least 5 members) and the control-run variability, which is the more cautious choice for a "too warm"
    finding{(f'; the member spread is the larger in at least one track for {esc(", ".join(mem_siv))}' if mem_siv else '')}. Models with fewer
    than 5 members and no control run are not tested.</li>
  </ul></div>
</section>

<section>
  <h2>Sources</h2>
  <div class="prose note"><ul>
    <li>CMIP7 output via ESGF, per the <a href="https://wcrp-cmip.github.io/cmip7-guidance/docs/CMIP7/Guidance_for_users/">CMIP7 user guidance</a>.
    Dataset IDs, versions and tracking IDs: <code>outputs/cmip7_dataset_table.csv</code>.</li>
    <li>Hausfather, Marvel, Schmidt, Nielsen-Gammon &amp; Zelinka (2022), <a href="https://doi.org/10.1038/d41586-022-01192-2">Nature 605, 26–29</a>;
    data <a href="https://zenodo.org/records/6476375">Zenodo 6476375</a>.</li>
    <li>Zelinka et al. (2020), GRL; values v2.2 from <a href="https://github.com/mzelinka/cmip56_forcing_feedback_ecs">github.com/mzelinka/cmip56_forcing_feedback_ecs</a>.</li>
    <li>Fredriksen et al. (2023), <a href="https://doi.org/10.1029/2023GL102916">GRL</a>; CAS-ESM2-0 anomalies from
    <a href="https://github.com/Hegebf/CMIP6-forcing">github.com/Hegebf/CMIP6-forcing</a> (MIT licence).</li>
    <li>Sigmond et al. (2023), <a href="https://doi.org/10.5194/gmd-16-6553-2023">GMD 16, 6553</a>.</li>
    <li>IPCC AR6 WGI Chapter 7 and Table 7.SM.5; SPM A.1.2 for 2011–2020 warming.</li>
    <li>CMIP6 model output from the Pangeo <code>gs://cmip6</code> archive.</li>
  </ul>
  <p>Full methods, parameter choices and sensitivity tests: <a href="{REPO}/blob/{BRANCH}/METHODS.md">METHODS.md</a>.
  Code, derived data and the pipeline to reproduce every number and figure: <a href="{REPO}">{REPO}</a>.</p></div>
</section>
</main>
{"" if ARTIFACT else "</body>\n</html>"}
"""
    for name in sorted(set(re.findall(r'src="figures/([\w-]+\.png)"', page))):
        shutil.copy(FIG / name, REP / "figures" / name)
    (REP / "index.html").write_text(page)
    print("wrote", REP / "index.html")


if __name__ == "__main__":
    main()
