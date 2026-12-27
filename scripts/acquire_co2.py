"""Stream the CMIP7 esm-* atmospheric CO2 files listed in inventory/manifest_co2_latest.csv
(scripts/build_manifest_co2.py), reduce each to a global monthly series, and delete the raw file.

Reuses acquire_global_means.py unchanged (download with resume, sha256 check, host limits, resumable
skip, log) and redirects its paths, so nothing here touches the tas / radiation derived data:

  inputs : inventory/manifest_co2_latest.csv
  outputs: derived/co2/monthly/<dskey>/<filename>.csv   time, year, month, <variable>
           derived/co2/attrs/<dskey>.json
           derived/co2/acquire_log.csv

  co2      2-D near-surface field -> area-weighted global mean (acquire_global_means.reduce_file)
  co2mass  already a global scalar series (dims: time) -> stored as is, in kg

Usage: python -I scripts/acquire_co2.py [--sources A,B] [--exclude C] [--accept-stale] [--insecure-host H] [--force]
"""
import pathlib, sys
import numpy as np
import pandas as pd
import netCDF4
import cftime
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))  # -I drops the script dir
import acquire_global_means as A  # noqa: E402

D = A.ROOT / "derived" / "co2"
A.MAN, A.OUT, A.ATTR, A.LOG = A.ROOT / "inventory" / "manifest_co2_latest.csv", D / "monthly", D / "attrs", D / "acquire_log.csv"
A.HOST_LIMIT["crd-esgf-drc.ec.gc.ca"] = 2   # the CanESM5-1 node drops connections (SSLEOFError) at 5 parallel
_reduce_field = A.reduce_file


def reduce_any(path, var, cella=None):
    with A._nc_lock:    # netCDF4 / HDF5 are not thread-safe (segfault with parallel readers)
        return _reduce_any(path, var, cella)


def _reduce_any(path, var, cella):
    with netCDF4.Dataset(path) as ds:
        v = ds.variables[var]
        scalar = v.dimensions == ("time",)
        if not scalar:
            return _reduce_field(path, var, cella)
        attrs = {k: str(ds.getncattr(k)) for k in A.ATTR_KEYS if k in ds.ncattrs()}
        t = ds.variables["time"]
        units, cal = t.units, getattr(t, "calendar", "standard")
        tv = np.asarray(t[:], dtype=float)
        dates = cftime.num2date(tv, units, cal)
        x = np.ma.asarray(v[:], dtype=float)
        if np.ma.getmaskarray(x).any() or not np.isfinite(x.filled(np.nan)).all():
            raise ValueError("masked/NaN values in a global series")
        attrs.update(time_units=units, calendar=cal, weight_kind="global-scalar", units=getattr(v, "units", ""))
    df = pd.DataFrame({"time": tv, "year": [d.year for d in dates], "month": [d.month for d in dates],
                       var: np.asarray(x, dtype=float)})
    return df, attrs


A.reduce_file = reduce_any

if __name__ == "__main__":
    A.main()
