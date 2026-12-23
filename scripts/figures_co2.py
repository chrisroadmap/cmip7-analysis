"""Atmospheric CO2 of the emissions-driven (esm-*) runs against the CMIP7 prescribed concentrations.

  python -I scripts/figures_co2.py

fig09_co2_esm   one panel per model: annual global-mean CO2 (ppm) of every esm-hist (black) and
                esm-scen7-<s> (colour = scenario) member (thin) and model mean (solid), and the input4MIPs CMIP7
                prescribed concentration that drives the concentration-driven runs (dotted). Models with
                esm-hist but no esm-scen7 run yet have the historical period only.

Inputs: outputs/cmip7_co2/cmip_data (scripts/export_co2.py), derived/prescribed_co2
(scripts/acquire_prescribed_co2.py) and outputs/splice_check.csv (scenario -> historical parent).
Also writes outputs/co2_esm_vs_prescribed.csv: per model and scenario, the ensemble-mean difference
from the prescribed concentration in 2021, 2050 and 2100 (and 2150, 2200 where published).
"""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import figstyle as S  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
CO2 = ROOT / "outputs" / "cmip7_co2" / "cmip_data"
PRE = ROOT / "derived" / "prescribed_co2"
OUT, FIG = ROOT / "outputs", ROOT / "figures"
SCEN = [("vl", "Very low (vl)"), ("l", "Low (l)"), ("ln", "Low, negative emissions (ln)"),
        ("ml", "Medium-to-low (ml)"), ("m", "Medium (m)"), ("hl", "High-to-low (hl)"), ("h", "High (h)")]
CHECK_YEARS = (2021, 2050, 2100, 2150, 2200)


def read(model, exp, mem):
    f = CO2 / model / exp / f"{model}_{exp}_{mem}_co2.csv"
    return pd.read_csv(f, index_col="year").co2 if f.exists() else None


def prescribed(scen):
    """CMIP historical (to 2021) + the scenario and its extension, as one annual series."""
    p = pd.read_csv(PRE / "CR-CMIP-1-0-0.csv", index_col="year").co2.loc[1850:2021]
    parts = [p]
    for f in sorted(PRE.glob(f"CR-{scen}-1-*.csv")) + sorted(PRE.glob(f"CR-{scen}-ext-1-*.csv")):
        parts.append(pd.read_csv(f, index_col="year").co2)
    s = pd.concat(parts)
    return s[~s.index.duplicated(keep="first")].sort_index()


def esm_members(sc):
    """{scenario: {model: DataFrame(year x member)}} joining each esm-scen7 member to its esm-hist parent."""
    out = {}
    rows = sc[sc.used & sc.scenario.str.startswith("esm-scen7-") & ~sc.scenario.str.endswith("-ext")
              & (sc.parent_experiment == "esm-hist")]
    for r in rows.itertuples():
        x = read(r.model, r.scenario, r.member)
        h = read(r.model, "esm-hist", r.parent_member)
        if x is None:
            continue
        s = pd.concat([h.loc[:2021], x]) if h is not None else x
        out.setdefault(r.scenario.removeprefix("esm-scen7-"), {}).setdefault(r.model, {})[r.member] = s
    return {k: {m: pd.DataFrame(v) for m, v in d.items()} for k, d in out.items()}


def hist_members():
    """{model: DataFrame(year x member)} of every exported esm-hist member, with or without a continuation."""
    out = {}
    for f in sorted(CO2.glob("*/esm-hist/*_co2.csv")):
        model = f.parents[1].name
        mem = f.name.removeprefix(f"{model}_esm-hist_").removesuffix("_co2.csv")
        out.setdefault(model, {})[mem] = read(model, "esm-hist", mem).loc[:2021]
    return {m: pd.DataFrame(v) for m, v in out.items()}


def main():
    S.setup()
    FIG.mkdir(exist_ok=True)
    sc = pd.read_csv(OUT / "splice_check.csv")
    data = esm_members(sc)
    scens = [(k, lab) for k, lab in SCEN if k in data]
    hist = hist_members()
    models = sorted(set(hist) | {m for d in data.values() for m in d},
                    key=lambda m: (list(S.MODEL_COLOR).index(m) if m in S.MODEL_COLOR else 99, m))
    p_hist = pd.read_csv(PRE / "CR-CMIP-1-0-0.csv", index_col="year").co2.loc[1850:2021]
    pre = {k: prescribed(k) for k, _ in scens}
    ncol = 2 if len(models) > 1 else 1
    nr = -(-(len(models) + 1) // ncol)    # one spare cell for the legend
    ratios = [1] * nr
    if nr * ncol - len(models) == ncol:    # the spare row holds only the legend: make it shorter
        ratios[-1] = 0.65
    fig, axs = plt.subplots(nr, ncol, figsize=(S.WIDTH, (24 + 55 * sum(ratios)) * S.MM), sharex=True, sharey=True,
                            squeeze=False, gridspec_kw={"height_ratios": ratios})
    spare = axs.flat[len(models):]
    for ax in spare:
        ax.set_visible(False)
    rows, xmax = [], 2100
    for ax, m in zip(axs.flat, models):
        ax.plot(p_hist.index, p_hist, color=S.OBS, lw=1.3, ls=(0, (1, 1.6)), zorder=5)
        if m in hist:
            ax.plot(hist[m].index, hist[m].values, color=S.OBS, lw=0.35, alpha=0.2)
            ax.plot(hist[m].index, hist[m].mean(axis=1), color=S.OBS, lw=1.2, zorder=6)
        for k, _ in scens:
            if m not in data[k]:
                continue
            df, c = data[k][m], S.SCEN_COLOR.get(k, "#777")
            end = int(df.index.max())
            xmax = max(xmax, end)    # axes are shared: one limit for all panels
            p = pre[k].loc[2021:end]                                                   # history drawn in black
            ax.plot(p.index, p, color=c, lw=1.3, ls=(0, (1, 1.6)), zorder=3)           # prescribed: dotted
            fut = df.loc[2021:]                                                        # 2021: joins the black line
            ax.plot(fut.index, fut.values, color=c, lw=0.35, alpha=0.2)                # members
            mean = df.mean(axis=1)
            ax.plot(mean.loc[2021:].index, mean.loc[2021:], color=c, lw=1.2, zorder=4)  # esm-*: solid
            for y in CHECK_YEARS:
                if y in mean.index and y in pre[k].index:
                    rows.append({"model": m, "scenario": f"esm-scen7-{k}", "year": y, "n_members": int(df.loc[y].count()),
                                 "model_ppm": mean.loc[y], "prescribed_ppm": pre[k].loc[y],
                                 "difference_ppm": mean.loc[y] - pre[k].loc[y]})
        n = {k: data[k][m].shape[1] for k, _ in scens if m in data[k]}
        if m in hist:
            n = {"hist": hist[m].shape[1], **n}
        ax.set_title(m, loc="left", fontweight="bold", pad=3)
        ax.text(0.03, 0.95, "Members\n" + ", ".join(f"{k} {v}" for k, v in n.items()), transform=ax.transAxes,
                va="top", fontsize=6, color=S.INK2, linespacing=1.4)
        ax.axvline(2021.5, color=S.INK2, lw=0.4, ls=":")
    for ax in axs.flat[:len(models)]:
        ax.set_xlim(1850, xmax)
        if xmax > 2100:
            ax.axvline(2100, color=S.INK2, lw=0.4, ls=":")
        ax.tick_params(labelbottom=True)
    for ax in axs[:, 0]:
        ax.set_ylabel("CO$_2$ (ppm)")
    handles = [Line2D([], [], color=S.OBS, lw=1.6, label="Historical (to 2021)")]
    handles += [Line2D([], [], color=S.SCEN_COLOR.get(k, "#777"), lw=1.6, label=f"scen7-{k}: {lab}") for k, lab in scens]
    handles += [Line2D([], [], color="#777", lw=1.2, label="Emissions-driven (esm-*): model mean"),
                Line2D([], [], color="#777", lw=1.3, ls=(0, (1, 1.6)), label="Prescribed (input4MIPs CMIP7)")]
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    if len(spare):
        b0, b1 = spare[0].get_position(), spare[-1].get_position()
        fig.legend(handles=handles, loc="center", ncol=1, frameon=False,
                   bbox_to_anchor=(b0.x0, b0.y0, b1.x1 - b0.x0, b0.height), bbox_transform=fig.transFigure)
    S.titles(fig, "Atmospheric CO$_2$ in the emissions-driven runs against the prescribed concentrations",
             "One panel per model. Solid: esm-hist (black) continued with esm-scen7-<scenario> (colour); members thin, mean bold.\n"
             "Dotted: CMIP7 concentration prescribed in the concentration-driven runs. Dotted vertical lines: 2022 and 2100.",
             gap=0.04)
    S.save(fig, FIG / "fig09_co2_esm")
    pd.DataFrame(rows).round(3).to_csv(OUT / "co2_esm_vs_prescribed.csv", index=False)
    print(pd.DataFrame(rows).round(1).query("year in [2021, 2100]").to_string(index=False))


if __name__ == "__main__":
    main()
