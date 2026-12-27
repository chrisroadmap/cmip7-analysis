"""Completeness of derived global means vs the manifest, per model × experiment × variable."""
import pathlib, pandas as pd
ROOT = pathlib.Path(__file__).resolve().parents[1]
m = pd.read_csv(ROOT / "inventory" / "manifest_latest.csv")
m["done"] = [(ROOT / "derived" / "monthly" / k / (f[:-3] + ".csv")).exists() for k, f in zip(m.dskey, m.filename)]
g = m.groupby(["source_id", "experiment_id", "variable_id"]).agg(files=("done", "size"), done=("done", "sum"))
g["pct"] = (100 * g.done / g.files).round(0).astype(int)
pd.set_option("display.max_rows", 300)
pending = [d.name for d in (ROOT / "derived" / "recompute").glob("*") if d.name in set(m.dskey)]
if len(g[g.pct < 100]):
    print(g[g.pct < 100].to_string())
if pending:
    print(f"{len(pending)} dataset(s) still to be recomputed")
if not len(g[g.pct < 100]) and not pending:
    print("all complete")
print(f"\nTOTAL {m.done.sum()}/{len(m)} files; {m.loc[m.done,'size'].sum()/1e9:.1f}/{m['size'].sum()/1e9:.1f} GB")
