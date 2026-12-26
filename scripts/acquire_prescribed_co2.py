"""Download the CMIP7 prescribed (concentration-driven) atmospheric CO2 from input4MIPs: the annual
global-mean files (frequency yr, grid gm) of the historical dataset (CR-CMIP) and of each ScenarioMIP
scenario (CR-<scenario>) and its post-2100 extension (CR-<scenario>-ext). The files are tiny (< 1 MB).

For each source_id the latest published version on ESGF is used; every file is sha256-verified.
If a mirror fails, the others listed by ESGF are tried, over a few rounds.

Output: derived/prescribed_co2/<source_id>.csv   columns: year, co2 (ppm)
        derived/prescribed_co2/sources.csv       source, version, files, first/last year, units, urls

  python -I scripts/acquire_prescribed_co2.py
"""
import hashlib, pathlib, re, tempfile, time
import cftime
import netCDF4
import numpy as np
import pandas as pd
import requests
from intake_esgf import ESGFCatalog

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "derived" / "prescribed_co2"
SCEN = ["h", "hl", "m", "ml", "l", "vl", "ln"]
WANT = re.compile(r"^CR-(CMIP|(" + "|".join(SCEN) + r")(-ext)?)-\d+-\d+-\d+$")


def version_key(source_id):
    return tuple(int(x) for x in source_id.rsplit("-", 3)[1:])


def fetch(urls, checksum, rounds=3):
    """Return (content, url) from the first mirror that serves a file with the right sha256."""
    for attempt in range(rounds):
        for url in urls:
            try:
                r = requests.get(url, timeout=120)
                r.raise_for_status()
                if hashlib.sha256(r.content).hexdigest() != checksum:
                    raise ValueError("sha256 mismatch")
                return r.content, url
            except (requests.RequestException, ValueError) as e:
                print(f"failed ({type(e).__name__}): {url}", flush=True)
        if attempt < rounds - 1:
            time.sleep(5 * 2**attempt)
    raise RuntimeError(f"no mirror could serve {urls}")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cat = ESGFCatalog()
    cat.search(project="input4MIPs", mip_era="CMIP7", variable_id="co2", frequency="yr", grid_label="gm")
    cat.df = cat.df[cat.df.source_id.map(lambda s: bool(WANT.match(s)))]
    # latest release of each scenario (e.g. CR-h-1-1-0 supersedes CR-h-1-0-0)
    base = cat.df.source_id.str.replace(r"-\d+-\d+-\d+$", "", regex=True)
    keep = cat.df.groupby(base).source_id.agg(lambda s: max(s, key=version_key))
    cat.df = cat.df[cat.df.source_id.isin(set(keep))]
    rows = []
    for i in cat._get_file_info(quiet=True):
        sid = i["dataset_id"].split("|")[0].split(".")[4]
        content, url = fetch(i["HTTPServer"], i["checksum"])
        with tempfile.TemporaryDirectory() as td:
            raw = pathlib.Path(td) / pathlib.Path(url).name
            raw.write_bytes(content)
            with netCDF4.Dataset(raw) as nc:
                v = nc["co2"]
                t = nc["time"]
                yrs = np.array([d.year for d in cftime.num2date(t[:], t.units, t.calendar)])
                vals = np.ma.filled(v[:], np.nan).reshape(len(yrs), -1)[:, 0]
                units = v.units
        rows.append(pd.DataFrame({"source": sid, "year": yrs, "co2": vals, "units": units,
                                  "version": i["dataset_id"].split("|")[0].split(".")[-1], "url": url}))
    allr = pd.concat(rows)
    if not set(allr.units) <= {"1e-06", "1E-06", "ppm", "1e-6"}:
        raise ValueError(f"unexpected units {set(allr.units)}")
    summ = []
    for sid, g in allr.groupby("source"):
        g = g.drop_duplicates("year").sort_values("year")
        g[["year", "co2"]].round(6).to_csv(OUT / f"{sid}.csv", index=False)
        summ.append({"source": sid, "version": g.version.iloc[0], "first_year": int(g.year.min()),
                     "last_year": int(g.year.max()), "units": g.units.iloc[0], "n_years": len(g),
                     "urls": ";".join(sorted(set(allr[allr.source == sid].url)))})
    pd.DataFrame(summ).drop(columns="urls").to_csv(OUT / "sources.csv", index=False)
    print(pd.DataFrame(summ).drop(columns="urls").to_string(index=False))


if __name__ == "__main__":
    main()
