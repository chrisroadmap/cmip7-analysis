"""Skip files that keep failing their checksum (used by daily_refresh.sh).

A file is known-bad once it has downloaded and failed the sha256 check MIN_FAILS times against the
same index checksum. It is tried again when its checksum in the ESGF index changes.

  skip_bad.py collect <repo> <known_bad.json>
      Before the clone is reset: record the checksum failures in the acquire logs.
  skip_bad.py apply <repo> <known_bad.json> <skip.json>
      After a new manifest is built: write the current skip list, and make the clone's (uncommitted)
      copy of acquire_global_means.py honour it. daily_refresh.sh restores the script before committing.
  skip_bad.py retry <known_bad.json>
      Forget all failures so far, so that the next run tries every file again.
"""
import csv, json, pathlib, re, subprocess, sys, time

MIN_FAILS = 2
SETS = [("derived", "manifest"), ("derived/co2", "manifest_co2")]   # (derived directory, manifest prefix)
SCRIPT = "scripts/acquire_global_means.py"
MARK = 'if __name__ == "__main__":\n'
PATCH = '''# --- added by daily_refresh.sh, never committed: skip files that keep failing their checksum
_SKIP = {tuple(x) for x in json.loads(pathlib.Path(%r).read_text())}
_process = process


def process(row):
    if (row.dskey, row.filename, row.checksum) in _SKIP:
        return row.dskey, row.filename, "skip", "known-bad"
    return _process(row)


'''


def checksums(path):
    with open(path, newline="") as f:
        return {(r["dskey"], r["filename"]): r["checksum"] for r in csv.DictReader(f)}


def load(path):
    return json.loads(path.read_text()) if path.exists() else {}


def collect(repo, known_path):
    known, new = load(known_path), 0
    since = known.get("_since", "")   # set by retry
    for d, prefix in SETS:
        log = repo / d / "acquire_log.csv"
        if not log.exists():
            continue
        dated = sorted((m[1], p) for p in (repo / "inventory").glob(f"{prefix}_2*.csv")
                       if (m := re.fullmatch(prefix + r"_(\d{4}-\d\d-\d\d)\.csv", p.name)))
        sums = {}
        with open(log, newline="") as f:
            for r in csv.DictReader(f):
                k, fn = r["dskey"], r["filename"]
                if r["status"] != "fail" or "checksum mismatch" not in (r["msg"] or "") or r["utc"] < since:
                    continue
                if (repo / d / "monthly" / k / (fn[:-3] + ".csv")).exists():
                    continue
                # the manifest in use at the time gives the checksum that the file failed against
                man = [p for day, p in dated if day <= r["utc"][:10]]
                if not man:
                    continue
                if man[-1] not in sums:
                    sums[man[-1]] = checksums(man[-1])
                c = sums[man[-1]].get((k, fn))
                if c:
                    times = known.setdefault(f"{k}/{fn}", {}).setdefault(c, [])
                    if r["utc"] not in times:
                        times.append(r["utc"])
                        new += 1
    tmp = known_path.with_suffix(".tmp")
    tmp.write_text(json.dumps(known, indent=1))
    tmp.replace(known_path)
    print(f"recorded {new} new checksum failure(s)")


def apply(repo, known_path, skip_path):
    known, skip = load(known_path), []
    for d, prefix in SETS:
        for (k, fn), c in checksums(repo / "inventory" / f"{prefix}_latest.csv").items():
            if (len(known.get(f"{k}/{fn}", {}).get(c, [])) >= MIN_FAILS
                    and not (repo / d / "monthly" / k / (fn[:-3] + ".csv")).exists()):
                skip.append([k, fn, c])
    skip_path.write_text(json.dumps(skip))
    src = subprocess.run(["git", "show", f"HEAD:{SCRIPT}"], cwd=repo, check=True, capture_output=True, text=True).stdout
    if skip:
        if src.count(MARK) != 1 or "def process(row):" not in src:
            print(f"WARNING: {SCRIPT} has changed, so known-bad files cannot be skipped and will be retried")
            skip_path.write_text("[]")
            return
        src = src.replace(MARK, PATCH % str(skip_path) + MARK)
    (repo / SCRIPT).write_text(src)
    print(f"skipping {len(skip)} known-bad file(s)")


def retry(known_path):
    known_path.write_text(json.dumps({"_since": time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())}))


if __name__ == "__main__":
    {"collect": collect, "apply": apply, "retry": retry}[sys.argv[1]](*map(pathlib.Path, sys.argv[2:]))
