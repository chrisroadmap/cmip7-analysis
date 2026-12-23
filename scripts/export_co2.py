"""Dump annual global-mean atmospheric CO2 concentration (ppm) of the CMIP7 emissions-driven runs
(esm-hist, esm-piControl, esm-scen7-*) in the folder layout of the CMIP6 cmip_data tree:

  <out>/<model>/<experiment>/<model>_<experiment>_<member>_co2.csv     columns: year,co2   (ppm)
  <out>/co2_export_index.csv                                           one row per file: source, years

Inputs: derived/co2/ from scripts/acquire_co2.py. Annual means are month-length weighted, complete
years only (cmiplib.annual). Values are absolute (not anomalies). Historical and scenario runs
are separate files, as in CMIP6 (esm-hist to 2021, esm-scen7-* from 2022). Post-2100 <scenario>-ext runs
are appended to their parent scenario's file (checked against the declared parent and branch date).

Two sources, chosen per run by --source (default auto = mass where available):
  mass     co2mass (total atmospheric CO2 mass, kg) / (7.802e12 kg per ppm): the global-mean mole
           fraction of the whole atmosphere. 1 ppm = M_dry_atm / M_dry_air * M_CO2 * 1e-6, with
           M_dry_atm = 5.1352e18 kg (Trenberth & Smith 2005), M_dry_air = 28.965 g/mol,
           M_CO2 = 44.009 g/mol. Assumes a constant atmospheric mass.
  surface  co2 (near-surface mole fraction, 1e-6), area-weighted global mean. Files labelled 1e-6 whose
           values are plainly mol/mol (below 0.01) are multiplied by 1e6.
Runs with neither complete are skipped.

  python -I scripts/export_co2.py [--out DIR] [--source auto|mass|surface] [--model M ...]
Default --out is outputs/cmip7_co2/cmip_data.
"""
import argparse, json, pathlib, sys
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script dir
import cmiplib as L  # noqa: E402

D = L.ROOT / "derived" / "co2"
KG_PER_PPM = 5.1352e18 / 28.965 * 44.009 * 1e-6    # kg of CO2 per ppm (mole fraction) of the dry atmosphere
SURF = "tavg-h2m-hxy-u"


def complete_keys():
    m = pd.read_csv(L.ROOT / "inventory" / "manifest_co2_latest.csv")
    m["done"] = [(D / "monthly" / k / (f[:-3] + ".csv")).exists() for k, f in zip(m.dskey, m.filename)]
    return set(m.groupby("dskey").done.all().pipe(lambda s: s[s].index))


def annual_ppm(dskey, var):
    mon = pd.concat([pd.read_csv(f) for f in sorted((D / "monthly" / dskey).glob("*.csv"))]).sort_values("time")
    at = json.loads((D / "attrs" / f"{dskey}.json").read_text())
    L.check_midmonth(mon, at["time_units"], at["calendar"], dskey)
    a = L.annual(mon, var, at["calendar"], dskey)
    if var == "co2mass":
        if at["units"] != "kg":
            raise ValueError(f"{dskey}: co2mass units {at['units']!r}, expected kg")
        return a / KG_PER_PPM
    if at["units"] not in ("1E-06", "1e-06"):
        raise ValueError(f"{dskey}: co2 units {at['units']!r}, expected 1e-06")
    if a.max() < 0.01:    # labelled 1e-06 but stored as mol/mol (CNRM-ESM2-1e)
        print(f"{dskey}: values are mol/mol despite units {at['units']!r}; multiplied by 1e6")
        a = a * 1e6
    if not (a.min() > 100 and a.max() < 10000):
        raise ValueError(f"{dskey}: implausible CO2 {a.min():.3g}-{a.max():.3g} ppm")
    return a


def co2_runs(models=None):
    """{(model, exp, member): {"mass": dskey, "surface": dskey}} for fully acquired runs."""
    runs = {}
    for k in sorted(complete_keys()):
        p = k.split(".")
        model, exp, mem, var, br = p[4], p[5], p[6], p[9], p[10]
        if models and model not in models:
            continue
        if var == "co2mass":
            runs.setdefault((model, exp, mem), {})["mass"] = k
        elif var == "co2" and br == SURF:
            runs.setdefault((model, exp, mem), {})["surface"] = k
    return runs


def co2_series(src, source="auto"):
    """Annual global-mean CO2 (ppm) for one run's {"mass","surface"} dict, or None."""
    use = {"auto": "mass" if "mass" in src else "surface"}.get(source, source)
    if use not in src:
        return None, use
    return annual_ppm(src[use], "co2mass" if use == "mass" else "co2").rename("co2"), use


def co2_series_ext(runs, model, exp, mem, source="auto"):
    """co2_series of a scenario run, continued by its <exp>-ext run where one is fully acquired and
    branches from this member on 1 January after the scenario's last year."""
    x, use = co2_series(runs[(model, exp, mem)], source)
    ek = (model, exp + "-ext", mem)
    if x is not None and ek in runs:
        e, _ = co2_series(runs[ek], source)
        src = runs[ek].get("mass" if use == "mass" else "surface")
        if e is not None and src and L.ext_branches_here(
                json.loads((D / "attrs" / f"{src}.json").read_text()), exp, mem, int(x.index.max()), int(e.index.min())):
            x = pd.concat([x, e]).rename("co2")
    return x, use


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(L.ROOT / "outputs" / "cmip7_co2" / "cmip_data"))
    ap.add_argument("--source", choices=["auto", "mass", "surface"], default="auto")
    ap.add_argument("--model", nargs="*")
    a = ap.parse_args()
    out = pathlib.Path(a.out)
    runs = co2_runs(a.model)
    rows = []
    for (model, exp, mem), src in sorted(runs.items()):
        if exp.endswith("-ext"):
            continue   # folded into its parent scenario file by co2_series_ext
        x, use = co2_series_ext(runs, model, exp, mem, a.source)
        if x is None or not len(x):
            continue
        path = out / model / exp / f"{model}_{exp}_{mem}_co2.csv"
        path.parent.mkdir(parents=True, exist_ok=True)
        x.round(6).to_csv(path, index_label="year")
        rows.append({"model": model, "experiment": exp, "member": mem, "source": use,
                     "first_year": int(x.index.min()), "last_year": int(x.index.max()), "n_years": len(x),
                     "other_source_available": ",".join(s for s in src if s != use)})
    out.mkdir(parents=True, exist_ok=True)
    idx = pd.DataFrame(rows)
    idx.to_csv(out / "co2_export_index.csv", index=False)
    print(f"{len(idx)} files under {out}")
    print(idx.groupby(["model", "experiment", "source"]).agg(n=("member", "size"), first=("first_year", "min"),
                                                           last=("last_year", "max")).to_string())


if __name__ == "__main__":
    main()
