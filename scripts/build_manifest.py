"""Build a file-level manifest (URLs, sizes, checksums) of the CMIP7 monthly
datasets used in this assessment, from the ESGF CMIP7 STAC indexes.

Output: inventory/manifest_<YYYY-MM-DD>.csv and inventory/manifest_latest.csv
        inventory/areacella_latest.csv (cell areas, used as global-mean weights)
"""
import datetime, json, pathlib
import pandas as pd
from intake_esgf import ESGFCatalog

ROOT = pathlib.Path(__file__).resolve().parents[1]
INV = ROOT / "inventory"

# Experiments for tas and TOA radiation (rsdt, rsut, rlut): warming, Gregory regression
# (piControl, abrupt-4xCO2), TCR (1pctCO2), and Earth energy imbalance (historical runs,
# their controls, and all scenario runs)
EXPS = ["historical", "esm-hist", "piControl", "esm-piControl", "abrupt-4xCO2", "1pctCO2",
        "scen7-h", "scen7-hl", "scen7-m", "scen7-ml", "scen7-l", "scen7-vl", "scen7-ln",
        "esm-scen7-h", "esm-scen7-hl", "esm-scen7-m", "esm-scen7-ml", "esm-scen7-l",
        "esm-scen7-vl", "esm-scen7-ln"]
# PolMIP scenarios, concentration- and emissions-driven
EXPS += ["SSP2-com-CMIP7", "vl-cf", "esm-SSP2-com-CMIP7", "esm-vl-cf"]
# Post-2100 extensions of each scenario (<scenario>-ext)
EXPS += [e + "-ext" for e in EXPS if "scen7" in e or e.endswith("vl-cf")]

KEYF = ["drs_specs", "project", "activity_id", "institution_id", "source_id", "experiment_id",
        "variant_label", "region", "frequency", "variable_id", "branding", "grid_label"]


def query(**search):
    cat = ESGFCatalog()
    cat.search(project="CMIP7", **search)
    rows = []
    for i in cat._get_file_info(quiet=True):
        urls = sorted(set(i.get("HTTPServer", [])))
        row = dict(zip(KEYF, i["key"].split(".")))
        row.update(version=i["dataset_id"].split("|")[0].split(".")[-1], filename=pathlib.Path(i["path"]).name,
                   size=i.get("size"), checksum=i.get("checksum"), checksum_type=i.get("checksum_type"),
                   file_start=str(i.get("file_start")), file_end=str(i.get("file_end")),
                   urls=json.dumps(urls))
        rows.append(row)
    return pd.DataFrame(rows)


def latest_only(df):
    """Keep only the latest version of each dataset."""
    df["dskey"] = df[KEYF].agg(".".join, axis=1)
    latest = df.groupby("dskey").version.transform("max")
    return df[df.version == latest].drop_duplicates(["dskey", "filename"]).sort_values(["dskey", "filename"])


if __name__ == "__main__":
    monthly = dict(frequency="mon", region="glb", experiment_id=EXPS)
    df = latest_only(pd.concat([
        query(variable_id="tas", variable_branding_suffix="tavg-h2m-hxy-u", **monthly),
        query(variable_id=["rsdt", "rsut", "rlut"], variable_branding_suffix="tavg-u-hxy-u", **monthly)],
        ignore_index=True))
    # Cell areas, any experiment (acquire_global_means.py matches on source_id and grid_label)
    latest_only(query(variable_id="areacella")).to_csv(INV / "areacella_latest.csv", index=False)
    today = datetime.date.today().isoformat()
    df.to_csv(INV / f"manifest_{today}.csv", index=False)
    df.to_csv(INV / "manifest_latest.csv", index=False)
    print(len(df), "files;", df.dskey.nunique(), "datasets;", round(df["size"].sum() / 1e9, 1), "GB")
