"""Future-scenario diagnostics: GSAT warming and Earth's energy imbalance over the whole scenario run.

Reads derived/gmst/<model>.<scenario>.csv (dT vs 1850-1900, from gmst.py) and
derived/eei/<model>.<scenario>.csv (control-corrected net TOA flux, W m-2, from eei.py).
Both are per member, annual, 1850 to the end of the scenario (2100; ACCESS-ESM1-6 2150).

Outputs
  outputs/projection_decadal.csv   one row per model x scenario x decade (2020s ... 2140s):
                                   dT and EEI ensemble means with member min / max and member counts.
                                   Decades with a missing year in a member are dropped for that member (the 2020s means
                                   cover 2022-2029; the vl-cf 2010s cover 2016-2019). Radiation is published to 2029 / 2049 only for some models,
                                   so eei_* is blank after that; tas is complete to the scenario end.
  outputs/projection_annual.csv    one row per model x scenario x year: ensemble-mean dT and EEI,
                                   member counts. (Where members come and go mid-run the count says so.)

  python -I scripts/projection_diagnostics.py
"""
import pathlib, sys
import numpy as np
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script dir
import cmiplib as L  # noqa: E402

GD, ED, OUT = L.ROOT / "derived" / "gmst", L.ROOT / "derived" / "eei", L.ROOT / "outputs"


def read(d, model, scen):
    p = d / f"{model}.{scen}.csv"
    return pd.read_csv(p, index_col=0).loc[L.first_year(scen):] if p.exists() else None


def decadal(df, first):
    """Per-member decade means over complete decades -> (mean, min, max, n)."""
    g = df.groupby(df.index // 10 * 10)
    need = pd.Series({d: (10 if d != first // 10 * 10 else first // 10 * 10 + 10 - first) for d in g.count().index})
    full = g.count().eq(need, axis=0)   # the first decade is partial (2022-2029; vl-cf 2016-2019)
    m = g.mean().where(full)
    return pd.DataFrame({"mean": m.mean(axis=1), "min": m.min(axis=1), "max": m.max(axis=1), "n": m.count(axis=1)})


def main():
    scens = sorted(tuple(p.name.split(".")[:2]) for p in GD.glob("*.csv")
                   if L.is_scenario(p.name.split(".")[1]))   # (model, scenario)
    dec, ann = [], []
    for model, scen in scens:
        t, e = read(GD, model, scen), read(ED, model, scen)
        parts = {"dT": t, "eei": e}
        for var, df in parts.items():
            if df is None:
                continue
            d = decadal(df, L.first_year(scen))
            d.columns = [f"{var}_{c}" for c in d.columns]
            parts[var] = (df, d)
        keys = [v for v in parts.values() if isinstance(v, tuple)]
        if not keys:
            continue
        d_all = pd.concat([k[1] for k in keys], axis=1)
        d_all.insert(0, "decade", d_all.index)
        dec.append(d_all.assign(model=model, scenario=scen))
        a = pd.concat({var: pd.DataFrame({"mean": v[0].mean(axis=1), "n": v[0].count(axis=1)})
                       for var, v in parts.items() if isinstance(v, tuple)}, axis=1)
        a.columns = [f"{x}_{y}" for x, y in a.columns]
        a.index.name = "year"
        ann.append(a.reset_index().assign(model=model, scenario=scen))
    cols = ["model", "scenario"]
    d = pd.concat(dec)
    d = d[d.filter(like="_mean").notna().any(axis=1)]   # drop decades with no complete member (e.g. the lone year 2100)
    d = d[cols + [c for c in d.columns if c not in cols]].round(4)
    d.to_csv(OUT / "projection_decadal.csv", index=False)
    a = pd.concat(ann)
    a = a[cols + [c for c in a.columns if c not in cols]].round(4)
    a.to_csv(OUT / "projection_annual.csv", index=False)
    with pd.option_context("display.width", 220, "display.max_rows", 60):
        print(d[d.decade.isin([2030, 2050, 2090])][["model", "scenario", "decade", "dT_mean", "dT_n", "eei_mean", "eei_n"]].to_string(index=False))


if __name__ == "__main__":
    main()
