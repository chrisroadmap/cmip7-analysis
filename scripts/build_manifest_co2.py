"""File-level manifest of the CMIP7 monthly atmospheric CO2 output of the emissions-driven (esm-*)
experiments, from the ESGF CMIP7 STAC indexes. Kept apart from build_manifest.py so the weekly
scan (which compares against inventory/manifest_latest.csv) is unaffected.

Variables
  co2      near-surface CO2 mole fraction (tavg-h2m-hxy-u), a 2-D lat-lon field, reduced to an
           area-weighted global mean. The all-levels (tavg-al-hxy-u, ~180 GB for UKESM1-3-LL alone)
           and pressure-level (tavg-p19-hxy-air) fields are 3-D and not used.
  co2mass  total atmospheric CO2 mass (tavg-u-hm-u), a global scalar series.

Output: inventory/manifest_co2_<YYYY-MM-DD>.csv and inventory/manifest_co2_latest.csv
"""
import datetime, pathlib, sys
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script dir
import build_manifest as B  # noqa: E402  (query() and KEYF; main is guarded)

ESM_EXPS = ["esm-hist", "esm-piControl", "esm-scen7-h", "esm-scen7-hl", "esm-scen7-m", "esm-scen7-ml",
            "esm-scen7-l", "esm-scen7-vl", "esm-scen7-ln"]
ESM_EXPS += [e + "-ext" for e in ESM_EXPS if "scen7" in e]
QUERIES = [("co2", "tavg-h2m-hxy-u"), ("co2mass", "tavg-u-hm-u")]

if __name__ == "__main__":
    df = pd.concat([B.query(v, b, ESM_EXPS) for v, b in QUERIES], ignore_index=True)
    df["dskey"] = df[B.KEYF].agg(".".join, axis=1)
    latest = df.groupby("dskey").version.transform("max")
    df = df[df.version == latest].drop_duplicates(["dskey", "filename"]).sort_values(["dskey", "filename"])
    today = datetime.date.today().isoformat()
    df.to_csv(B.INV / f"manifest_co2_{today}.csv", index=False)
    df.to_csv(B.INV / "manifest_co2_latest.csv", index=False)
    print(len(df), "files;", df.dskey.nunique(), "datasets;", round(df["size"].sum() / 1e9, 1), "GB")
    print(df.groupby(["source_id", "variable_id", "branding", "experiment_id"]).dskey.nunique().to_string())
