#!/bin/bash
# Run the whole pipeline (README "Pipeline" table) in this clone, in order, stopping at the first failure.
# No git operations: review and commit the results yourself.
#
# Usage: scripts/run_all.sh [--no-download] [--with-cmip6] [--accept-stale] [--insecure-host HOST]... [--force]
#   --no-download   skip steps 1-2 and the CO2 manifest/acquisition (rerun from the committed derived files)
#   --with-cmip6    also run the CMIP6 steps (3, 5b, sensitivity.py cmip6); step 3 reads from Pangeo
#   --accept-stale, --insecure-host HOST   passed through to acquire_global_means.py
#   --force         recompute every global mean from a fresh download (all data, including CO2)
# Logs: logs/run_all_<timestamp>/<step>.txt
set -euo pipefail

cd "$(dirname "$0")/.."
VENV=.venv   # step 3 switches to .venv-acq (zarr v2), as the README says
DOWNLOAD=1 CMIP6=0 ACQ_ARGS=() FORCE=()
while [ $# -gt 0 ]; do
  case "$1" in
    --no-download) DOWNLOAD=0 ;;
    --with-cmip6) CMIP6=1 ;;
    --force) FORCE=(--force) ;;
    --accept-stale) ACQ_ARGS+=("$1") ;;
    --insecure-host) ACQ_ARGS+=("$1" "${2:?--insecure-host needs a host}"); shift ;;
    -h|--help) sed -n '2,10p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

[ $DOWNLOAD -eq 1 ] || [ ${#FORCE[@]} -eq 0 ] || { echo "--force needs downloading; drop --no-download" >&2; exit 2; }
[ -x .venv/bin/python ] || { echo "no .venv (see README, Pipeline)" >&2; exit 2; }
[ $CMIP6 -eq 0 ] || [ -x .venv-acq/bin/python ] || { echo "--with-cmip6 needs .venv-acq (see README, Pipeline)" >&2; exit 2; }

LOG="logs/run_all_$(date +%Y%m%d_%H%M%S)"
mkdir -p "$LOG"

step() {   # step <label> <script> [args...], run with $VENV/bin/python
  local label="$1"; shift
  echo "=== $(date '+%T') $label: scripts/$*"
  if ! "$VENV/bin/python" -I scripts/"$@" > "$LOG/$label.txt" 2>&1; then
    echo "FAILED: $label (log: $LOG/$label.txt)"; tail -20 "$LOG/$label.txt"; exit 1
  fi
  tail -2 "$LOG/$label.txt"
}

if [ $DOWNLOAD -eq 1 ]; then
  step 01_manifest build_manifest.py
  if grep -q "failed to return a response" "$LOG/01_manifest.txt"; then
    echo "WARNING: an ESGF index did not respond, so the manifest may be incomplete; rerun step 1 before trusting it"
  fi
  # Acquisition is resumable; a second pass retries transient failures
  for pass in 1 2; do
    f=(); [ $pass -eq 1 ] && f=(${FORCE[@]+"${FORCE[@]}"})   # pass 2 resumes what pass 1 queued
    step 02_acquire_$pass acquire_global_means.py ${ACQ_ARGS[@]+"${ACQ_ARGS[@]}"} ${f[@]+"${f[@]}"}
    "$VENV/bin/python" -I scripts/status.py | tee "$LOG/02_status.txt" | grep -q "all complete" && break
  done
  grep -q "all complete" "$LOG/02_status.txt" || { echo "WARNING: some manifest files are still missing:"; cat "$LOG/02_status.txt"; }
fi

if [ $CMIP6 -eq 1 ]; then
  VENV=.venv-acq
  step 03_cmip6_validation acquire_cmip6_validation.py
  step 03_cmip6_backfill acquire_cmip6_validation.py --backfill-attrs
  VENV=.venv
  step 04_sensitivity_cmip6 sensitivity.py cmip6
fi
step 04_sensitivity_cmip7 sensitivity.py cmip7
step 05_gmst gmst.py
if [ $CMIP6 -eq 1 ]; then step 05b_cmip6_historical cmip6_historical.py; fi
step 05c_eei eei.py
step 05d_projection projection_diagnostics.py
if [ $DOWNLOAD -eq 1 ]; then
  step 05f_manifest_co2 build_manifest_co2.py
  step 05f_acquire_co2 acquire_co2.py ${FORCE[@]+"${FORCE[@]}"}
fi
step 05f_export_co2 export_co2.py
step 05e_anomalies export_anomalies.py   # after 5f: esm-* files take their co2 column from it
step 06_figures_gmst figures_gmst.py
step 06_figures_sensitivity figures_sensitivity.py
step 06_figures_eei figures_eei.py
if [ $DOWNLOAD -eq 1 ]; then step 06_acquire_prescribed_co2 acquire_prescribed_co2.py; fi
step 06_figures_co2 figures_co2.py
step 07_dataset_table dataset_table.py
step 08_report build_report.py

echo "=== $(date '+%T') done; logs in $LOG. Update the numbers in README.md and METHODS.md if they changed."
grep '^ACTION NEEDED' "$LOG/04_sensitivity_cmip7.txt" || true   # models missing from the ECS/TCR table
