"""Carry finished downloads from one daily run to the next (used by daily_refresh.sh).

  keep_downloads.py save <repo> <keep dir> <base ref>
      Before the clone is reset: copy the reduced files that are not in <base ref> to <keep dir>,
      with the checksum of the source file each one was made from.
  keep_downloads.py restore <repo> <keep dir>
      After a new manifest is built: put back the files whose checksum is still the one in the
      manifest, then empty <keep dir>. Existing files are never overwritten.
"""
import csv, json, pathlib, shutil, subprocess, sys

# (derived directory, its manifest)
SETS = [("derived", "inventory/manifest_latest.csv"), ("derived/co2", "inventory/manifest_co2_latest.csv")]


def checksums(repo, manifest):
    with open(repo / manifest, newline="") as f:
        return {(r["dskey"], r["filename"][:-3] + ".csv"): r["checksum"] for r in csv.DictReader(f)}


def read_attrs(path):
    """Attributes of a dataset, or None if missing or cut short by an interrupted run."""
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


def save(repo, keep, base):
    tracked = set(subprocess.run(["git", "ls-tree", "-r", "-z", "--name-only", base, "--", "derived"], cwd=repo,
                                 check=True, capture_output=True, text=True).stdout.split("\0"))
    n = 0
    for d, manifest in SETS:
        sums = checksums(repo, manifest)
        for p in (repo / d / "monthly").glob("*/*.csv"):
            k, rel = p.parent.name, p.relative_to(repo)
            if str(rel) in tracked or not sums.get((k, p.name)):
                continue
            attrs = repo / d / "attrs" / f"{k}.json"
            if read_attrs(attrs) is None:
                continue
            for src in (p, attrs):
                dst = keep / src.relative_to(repo)
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
            (keep / rel).with_suffix(".checksum").write_text(sums[(k, p.name)])
            n += 1
    print(f"kept {n} finished download(s) from the previous run")


def restore(repo, keep):
    n = dropped = 0
    for d, manifest in SETS:
        sums = checksums(repo, manifest)
        for p in sorted((keep / d / "monthly").glob("*/*.csv")):
            k, rel = p.parent.name, p.relative_to(keep)
            new, old = keep / d / "attrs" / f"{k}.json", repo / d / "attrs" / f"{k}.json"
            a, b = read_attrs(new), read_attrs(old)
            stamp = p.with_suffix(".checksum")
            if (repo / rel).exists():
                continue   # already merged
            if (a is None or not stamp.exists() or stamp.read_text() != sums.get((k, p.name))
                    or (b is not None and b.get("weight_kind") != a.get("weight_kind"))):
                dropped += 1
                continue
            (repo / rel).parent.mkdir(parents=True, exist_ok=True)
            old.parent.mkdir(parents=True, exist_ok=True)
            if b is None:
                shutil.copy2(new, old)
            shutil.copy2(p, repo / rel)
            n += 1
    if keep.exists():
        shutil.rmtree(keep)
    print(f"reusing {n} finished download(s); {dropped} no longer current")


if __name__ == "__main__":
    cmd, repo, keep = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
    save(repo, keep, sys.argv[4]) if cmd == "save" else restore(repo, keep)
