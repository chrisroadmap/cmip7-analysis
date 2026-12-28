"""Dump annual CMIP7 anomalies relative to piControl, in the layout of the CMIP6 files in
non-co2-forcing/data/cmip6-hbf/cmip_data:

  <out>/<model>/<experiment>/<model>_<experiment>_<member>_anomalies.csv
  columns: year,tas,rlut,rsut,rsdt[,co2]   (tas in K, fluxes in W m-2; year is the run's own calendar year)

Anomaly = annual global mean minus the parent control's OLS line (fitted over the control's full
record, per variable) evaluated at the run's contemporaneous control years. The CMIP6 piControl
files are zero-mean and zero-slope, i.e. detrended against their own line, so a control run's own
file is its series minus its own line. Same convention as eei.py (METHODS 2.9).

  historical, 1pctCO2, abrupt-4xCO2, scen7-*  -> piControl
  esm-hist, esm-scen7-*                       -> esm-piControl
Contemporaneous control years: parent branch year (cmiplib.branch_year) + years since the run's
start. Scenario runs have no control parent of their own: they use the historical parent member
that outputs/splice_check.csv verified (parent year at 2022 = its branch year + 172), so
they continue the line their historical run used. Scenario runs whose parent was rejected there
are skipped and listed. Where the aligned years run past the control's end the line is
extrapolated (counted in the printed summary).

esm-* experiments (esm-hist, esm-piControl, esm-scen7-*) also get a `co2` column: the run's own
annual global-mean atmospheric CO2 in ppm, absolute rather than an anomaly (scripts/export_co2.py:
co2mass-derived where published, else near-surface; needs scripts/acquire_co2.py to have run).
Runs without CO2 output, or whose years it does not cover, are left without or with a blank value.

Radiation columns (rlut, rsut, rsdt) are written only when all three are fully acquired for both
the run and its control; otherwise the file has tas alone. Control member: the run's
parent_variant_label if published, else the first member.

  python -I scripts/export_anomalies.py [--out DIR] [--model M ...]
Default --out is outputs/cmip7_anomalies/cmip_data. Copy it over, or point --out at the CMIP6 tree.
"""
import argparse, pathlib, sys
import numpy as np
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script dir
import cmiplib as L  # noqa: E402
import eei as E  # noqa: E402  (module level only defines; main is guarded)
import export_co2 as C  # noqa: E402

CONTROL = {"historical": "piControl", "1pctCO2": "piControl", "abrupt-4xCO2": "piControl",
           "scen7-m": "piControl", "scen7-h": "piControl", "scen7-vl": "piControl",
           "SSP2-com-CMIP7": "piControl", "vl-cf": "piControl",
           "esm-SSP2-com-CMIP7": "esm-piControl", "esm-vl-cf": "esm-piControl",
           "esm-hist": "esm-piControl", "esm-scen7-m": "esm-piControl", "esm-scen7-h": "esm-piControl",
           "esm-scen7-vl": "esm-piControl", "piControl": "piControl", "esm-piControl": "esm-piControl"}
HIST_OF = {"piControl": "historical", "esm-piControl": "esm-hist"}   # track of a scenario's parent
RAD = ("rlut", "rsut", "rsdt")
VARS = ("tas",) + RAD
GRID = {"tas": "tavg-h2m-hxy-u"}
HIST_START, HIST_END = 1850, 2021   # scenario year 2022 = 172nd year after 1850


def complete(model, exp, mem, var):
    try:
        return L.dskey(model, exp, mem, var) in E.COMPLETE
    except FileNotFoundError:
        return False


def series(model, exp, mem):
    """{var: annual series} for the variables fully acquired; tas first, radiation all-or-none."""
    out, attrs = {}, None
    for v in VARS:
        if complete(model, exp, mem, v):
            out[v], a = L.load_cmip7(model, exp, mem, v)
            attrs = attrs or a
    if not all(v in out for v in RAD):
        out = {"tas": out["tas"]} if "tas" in out else {}
    return out, attrs


def series_ext(model, exp, mem, s, a, notes):
    """Append the <exp>-ext run (same variables, fully acquired, branching from this member) to a scenario."""
    if not complete(model, exp + "-ext", mem, "tas"):
        return s
    e, ea = series(model, exp + "-ext", mem)
    if set(e) != set(s) or not L.ext_branches_here(ea, exp, mem, int(s["tas"].index.max()), int(e["tas"].index.min())):
        notes.append(f"{model} {exp} {mem}: {exp}-ext not appended (variables differ or branch mismatch)")
        return s
    return {v: pd.concat([s[v], e[v]]) for v in s}


def pick_control(model, cexp, want):
    mems = L.members_cmip7(model, cexp, "tas")
    mems = [m for m in mems if complete(model, cexp, m, "tas")]
    if not mems:
        return None
    mem = want if want in mems else mems[0]
    s, a = series(model, cexp, mem)
    fits = {v: np.polyfit(x.index.to_numpy(float), x.to_numpy(), 1) for v, x in s.items()}
    return {"member": mem, "series": s, "attrs": a, "fit": fits}


def add_co2(df, co2_runs, model, exp, mem):
    """Append the run's annual CO2 (ppm) for esm-* experiments, aligned on year; blank where absent."""
    if not exp.startswith("esm-") or (model, exp, mem) not in co2_runs:
        return df
    x, _ = C.co2_series_ext(co2_runs, model, exp, mem)
    return df if x is None else df.join(x, how="left")


def write(path, df):
    path.parent.mkdir(parents=True, exist_ok=True)
    df.round(8).to_csv(path, index_label="year")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(L.ROOT / "outputs" / "cmip7_anomalies" / "cmip_data"))
    ap.add_argument("--model", nargs="*")
    args = ap.parse_args()
    out = pathlib.Path(args.out)
    E.COMPLETE = E._complete()
    co2_runs = C.co2_runs(args.model) if (L.ROOT / "derived" / "co2").exists() else {}
    sc = pd.read_csv(L.ROOT / "outputs" / "splice_check.csv")
    parent = {(r.model, r.scenario, r.member): r for r in sc.itertuples()}
    models = sorted({p.name.split(".")[4] for p in L.MONTHLY.glob("MIP-DRS7.CMIP7.*.tas.*")})
    n_files, notes = 0, []
    for model in models:
        if args.model and model not in args.model:
            continue
        ctl = {}
        for exp, cexp in CONTROL.items():
            for mem in L.members_cmip7(model, exp, "tas"):
                if not complete(model, exp, mem, "tas"):
                    notes.append(f"{model} {exp} {mem}: tas not fully acquired")
                    continue
                s, a = series(model, exp, mem)
                if exp in CONTROL.values() and exp == cexp:   # a control run: its own line
                    x = pd.DataFrame({v: s[v] - np.polyval(np.polyfit(s[v].index.to_numpy(float), s[v].to_numpy(), 1),
                                                           s[v].index.to_numpy(float)) for v in s})
                    x = add_co2(x[[v for v in VARS if v in x]], co2_runs, model, exp, mem)
                    write(out / model / exp / f"{model}_{exp}_{mem}_anomalies.csv", x)
                    n_files += 1
                    continue
                # contemporaneous control years
                if L.is_scenario(exp):
                    r = parent.get((model, exp, mem))
                    if r is None or not r.used:
                        notes.append(f"{model} {exp} {mem}: parent join rejected or absent, skipped")
                        continue
                    s = series_ext(model, exp, mem, s, a, notes)
                    hexp, hmem = r.parent_experiment, r.parent_member
                    if r.rule == "relabel-same-label":
                        s = {v: x.set_axis(np.arange(HIST_END + 1, HIST_END + 1 + len(x))) for v, x in s.items()}
                    if not complete(model, hexp, hmem, "tas"):
                        notes.append(f"{model} {exp} {mem}: parent {hexp} {hmem} not fully acquired, skipped")
                        continue
                    ha = series(model, hexp, hmem)[1]
                    hs = L.load_cmip7(model, hexp, hmem, "tas")[0]
                    pa, h0 = ha, int(hs.index.min())
                else:
                    pa, h0 = a, int(s["tas"].index.min())
                if cexp not in ctl:
                    ctl[cexp] = {}
                key = pa.get("parent_variant_label")
                if key not in ctl[cexp]:
                    ctl[cexp][key] = pick_control(model, cexp, key)
                c = ctl[cexp][key]
                if c is None:
                    notes.append(f"{model} {exp} {mem}: no {cexp} published, skipped")
                    continue
                by, off, _ = L.branch_year(pa, c["attrs"])
                if abs(off) > 15:
                    notes.append(f"{model} {exp} {mem}: branch offset {off:.0f} d")
                cols = {}
                for v, x in s.items():
                    if v not in c["fit"]:
                        continue
                    cy = by + (x.index.to_numpy(float) - h0)
                    ext = int((cy > c["series"][v].index.max()).sum() + (cy < c["series"][v].index.min()).sum())
                    if ext:
                        notes.append(f"{model} {exp} {mem} {v}: {ext} yr beyond control {cexp} {c['member']} (extrapolated)")
                    cols[v] = x - np.polyval(c["fit"][v], cy)
                if not cols or "tas" not in cols:
                    continue
                df = pd.DataFrame(cols)
                df = df[[v for v in VARS if v in df]]
                if "rlut" not in df:
                    notes.append(f"{model} {exp} {mem}: tas only (no radiation for run or control)")
                df = add_co2(df.dropna(), co2_runs, model, exp, mem)
                write(out / model / exp / f"{model}_{exp}_{mem}_anomalies.csv", df)
                n_files += 1
    print(f"{n_files} files under {out}")
    summary = pd.Series([n.split(": ")[-1].split(" (")[0] if ":" in n else n for n in notes]).str.replace(r"\d+", "N", regex=True)
    print(summary.value_counts().to_string())
    (out.parent / "export_notes.txt").write_text("\n".join(notes) + "\n")
    print(f"details: {out.parent / 'export_notes.txt'}")


if __name__ == "__main__":
    main()
