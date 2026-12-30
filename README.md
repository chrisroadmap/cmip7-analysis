# CMIP7 analysis: warming and climate sensitivity

**Report: <https://cjsmith.eu/cmip7-analysis/>**

Maintained by Chris Smith, based on the [original analysis by Zeke Hausfather](https://hausfath.github.io/cmip7-analysis/).

A first look at the CMIP7 output published on ESGF as of **2026-12-21**: historical and projected
global surface air temperature compared with the GSAT ensemble, and effective climate sensitivity
(ECS) and transient climate response (TCR) compared with CMIP6. CMIP7 publication is ongoing, so every
number here belongs to that snapshot. Full conventions, checks and caveats are in [METHODS.md](METHODS.md).

## Pipeline

```
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
```
CMIP6 validation data come from the Pangeo cloud archive and need a separate venv with zarr v2
(`python3.13 -m venv .venv-acq && .venv-acq/bin/pip install -r requirements-acq.txt`), used only in step 3.

| Step | Script | Output |
|---|---|---|
| 1. File manifest from the ESGF CMIP7 STAC indexes | `scripts/build_manifest.py` | `inventory/manifest_<date>.csv` |
| 2. Stream each file, verify sha256, reduce to an area-weighted global monthly mean, delete raw | `scripts/acquire_global_means.py` (`--accept-stale` for files rewritten after indexing: CanESM5-1 piControl, KACE-2-0-G historical and scen7-vl r1; `--insecure-host <host>` if a data node's TLS certificate has expired, which still requires an exact sha256 match; no file in the current manifest needs it; `--force` recomputes every dataset from a fresh download, also available as `scripts/run_all.sh --force`). Weights are `areacella` where published | `derived/monthly/`, `derived/attrs/`, `derived/acquire_log.csv` |
| 3. CMIP6 validation + predecessor runs (Pangeo) | `scripts/acquire_cmip6_validation.py` (then `--backfill-attrs`) | `derived/cmip6_validation/` |
| 4. ECS / TCR; CMIP6 first, as a check against published values | `scripts/sensitivity.py cmip6`, then `cmip7` | `outputs/cmip6_sensitivity.csv`, `outputs/cmip7_sensitivity.csv`, `derived/gregory/` |
| 5. Historical and projected GSAT vs the GSAT ensemble | `scripts/gmst.py` (obs from `data/obs/`; `--obs <file>` rebuilds it from the full ensemble) | `derived/gmst/`, `outputs/historical_metrics.csv`, `projection_metrics.csv`, `splice_*.csv`, `drift_check.csv` |
| 5b. CMIP6 historical metrics from the H22 supporting data (descriptive) | `scripts/cmip6_historical.py` | `outputs/cmip6_historical_metrics.csv`, `cmip6_splice_sensitivity.csv`, `cmip6_h22_checks.txt` |
| 5c. Earth's energy imbalance vs observations (obs inputs vendored once by `scripts/obs_eei.py`) | `scripts/eei.py` | `derived/eei/`, `outputs/eei_metrics.csv`, `eei_obs.csv`, `eei_tests.csv`, `eei_control.csv`, `eei_sensitivity.csv` |
| 5d. Future-scenario diagnostics: control-corrected EEI (`eei.py` also writes `derived/eei/<model>.<scenario>.csv`) and GSAT warming, per decade and per year to the end of each scenario | `scripts/projection_diagnostics.py` | `outputs/projection_decadal.csv`, `projection_annual.csv`, `eei_scenario_runs.csv` |
| 5e. Annual anomalies vs piControl in the CMIP6 `cmip_data` layout (CSV); esm-* files also carry a `co2` column (ppm, absolute) from step 5f | `scripts/export_anomalies.py [--out DIR]` | `outputs/cmip7_anomalies/cmip_data/<model>/<experiment>/<model>_<experiment>_<member>_anomalies.csv` |
| 5f. Atmospheric CO2 of the emissions-driven runs (esm-*): manifest, global-mean reduction, annual ppm export in the CMIP6 `cmip_data` layout | `scripts/build_manifest_co2.py`, `scripts/acquire_co2.py`, `scripts/export_co2.py [--out DIR] [--source auto\|mass\|surface]` | `inventory/manifest_co2_latest.csv`, `derived/co2/`, `outputs/cmip7_co2/cmip_data/<model>/<experiment>/<model>_<experiment>_<member>_co2.csv` |
| 6. Figures | `scripts/figures_gmst.py`, `scripts/figures_sensitivity.py`, `scripts/figures_eei.py` | `figures/fig01–fig08`, `fig02b` (PNG + PDF), `outputs/lineage_pairs.csv` |
| 6b. esm-* atmospheric CO2 against the CMIP7 prescribed concentrations (input4MIPs `CR-*` annual global means, downloaded once by `acquire_prescribed_co2.py`) | `scripts/acquire_prescribed_co2.py`, `scripts/figures_co2.py` | `derived/prescribed_co2/`, `figures/fig09_co2_esm` (PNG + PDF), `outputs/co2_esm_vs_prescribed.csv` |
| 7. Dataset citation table | `scripts/dataset_table.py` | `outputs/cmip7_dataset_table.csv` |
| 8. Report (GitHub Pages) | `scripts/build_report.py` | `docs/index.html`, `docs/figures/` |
| One-off | `scripts/oneoff_esmhist_scen7m.py`: every emissions-driven run to 2026 vs observations (not in the report) | `figures/oneoff_esmhist_scen7m` |

Run every script from the repository root with `.venv/bin/python -I scripts/<name>.py`. Steps 4–8 need
only the derived files committed here (about 200 MB), so every number, figure and the report regenerate
without downloading anything. Steps 1–2 move about 475 GB over ESGF and are resumable. ESGF holdings
change daily, so a fresh step 1 will not reproduce the 2026-12-21 manifest; `inventory/manifest_2026-12-21.csv`
records exactly what was used.

`scripts/run_all.sh` runs the steps above in order and stops at the first failure, writing one log per
step to `logs/run_all_<timestamp>/`. By default it runs steps 1–2 (twice for acquisition, to retry
transient failures), the CO2 pipeline (5f, before 5e) and steps 4–8 except the CMIP6-only parts.
`--no-download` skips the ESGF steps (1, 2 and the CO2 manifest/acquisition) and regenerates everything from the
committed derived files. `--with-cmip6` adds step 3 (in `.venv-acq`), `sensitivity.py cmip6` and 5b.
`--accept-stale` and `--insecure-host <host>` go to `acquire_global_means.py`. It does not touch git
and does not update the numbers in README.md and METHODS.md, so review the diff and do both yourself.

### Weekly refresh

`scripts/weekly/refresh.sh` runs every Sunday night (launchd) from a separate clone:

1. It rebuilds the manifest and compares it with the last committed one (`scripts/weekly/scan.py`).
   The scan also lists models that have abrupt-4xCO2 or 1pctCO2 on ESGF but not yet the variables
   needed for ECS/TCR. If nothing is new, the run stops there.
2. Otherwise it acquires the new files and reruns steps 4–8.
3. `scripts/weekly/check.py` then flags anything that needs a person to look at it:
   - a new model;
   - withdrawn or re-versioned datasets;
   - incomplete acquisition or a stale checksum;
   - a failed area-weighting check;
   - a scenario join that is not under the metadata rule, or has an unusual offset;
   - a large change in an existing model's metrics.
4. Claude, headless and limited to editing README.md and METHODS.md, updates the numbers in those
   two files and gives a verdict (prompt: `scripts/weekly/claude_prompt.md`).
5. A clean run is pushed to `main`, which updates the report. Anything else goes to a
   `weekly-refresh` pull request for review.

### Daily refresh

`scripts/daily/daily_refresh.sh` runs every morning (launchd, on a Mac) from its own clone in `~/cmip7-daily`
and opens pull requests into `chris` on the `chrisroadmap` fork. It never merges.

1. It creates a branch `daily/<date>` from `chris`, or from the newest daily pull request that is still open.
2. It checks that every ESGF index responds, retrying for up to an hour, because a missing index
   leaves datasets out of the manifest. Then it runs `scripts/run_all.sh`.
3. If anything changed in `derived/`, `outputs/`, `figures/` or `docs/`, it commits, pushes and opens a pull
   request that lists warnings, missing files and changed tables. The manifests and acquisition logs
   change on every run and do not count. The numbers in README.md and METHODS.md are not updated.

Finished downloads from a stopped or failed run are reused if their checksum is still the one in the index
(`scripts/daily/keep_downloads.py`). A file that has failed its checksum twice is skipped until the index lists
a new checksum (`scripts/daily/skip_bad.py`); to retry all of them, run
`python3 ~/cmip7-daily/skip_bad.py retry ~/cmip7-daily/known_bad.json`.

`scripts/daily/install.sh` installs it and sets the schedule (`--at HH:MM`, default 07:00). The job runs from the
installed copy, so rerun `install.sh` after changing anything in `scripts/daily/`. The result of each run is in
`~/cmip7-daily/logs/history.tsv`.

fig02b and `cmip6_historical.py` are a descriptive side analysis (CMIP6 models from the
Hausfather et al. 2022 supporting data, one member each). They are not part of the report.

## Inputs and licences

- CMIP7 model output: ESGF, all 2,745 datasets CC-BY-4.0. Cite per the
  [CMIP7 terms of use](https://wcrp-cmip.github.io/cmip7-guidance/docs/CMIP7/Guidance_for_users/#2-terms-of-use-and-citations-requirements);
  dataset IDs, versions and tracking IDs are in `outputs/cmip7_dataset_table.csv`.
- CMIP6 output: Pangeo `gs://cmip6`. The seven models used (ACCESS-ESM1-5, CanESM5, CNRM-ESM2-1,
  FGOALS-g3, HadGEM3-GC31-LL/MM, UKESM1-0-LL) are all CC BY 4.0 per the
  [CMIP6 source_id registry](https://github.com/WCRP-CMIP/CMIP6_CVs/blob/main/CMIP6_source_id.json).
- CMIP7 experiment definitions in `reference/cmip7_cv/`: WCRP CVs (CC BY 4.0).
- Observations: summary statistics of a 10,000-member GSAT ensemble (`data/obs/`; see METHODS §1.2).
  The full ensemble is not public; its component datasets keep their own licences.
- Energy imbalance observations (`data/obs/eei/`, annual series derived from the sources): Wu et al. 2025
  (Zenodo 15395211, CC BY 4.0), Minière et al. 2026 (Zenodo 18485246, CC BY 4.0), Hakuba et al. 2021
  (Zenodo 5104970, "other-open"; three published values), CERES EBAF-TOA Ed4.2.1 (NASA Langley ASDC,
  freely available with citation).
- CMIP6 reference ECS/TCR and CMIP6 historical/SSP global-mean temperature series: Hausfather et al. (2022) supporting data,
  [Zenodo 6476375](https://zenodo.org/records/6476375); Zelinka et al. (2020) v2.2,
  [GitHub](https://github.com/mzelinka/cmip56_forcing_feedback_ecs) (no licence file, so `sensitivity.py`
  downloads it by tag instead of shipping it); IPCC AR6 WGI Table 7.SM.5
  (values transcribed into `reference/*.csv`, source noted in each header). The H22 workbook is CC-BY-4.0.
- CAS-ESM2-0 annual anomalies (`reference/fredriksen2023/`): [Fredriksen et al. (2023)](https://doi.org/10.1029/2023GL102916),
  [GitHub](https://github.com/Hegebf/CMIP6-forcing), MIT licence (included there). See METHODS §2.8 for the caveats.

Code: [MIT licence](LICENSE). Derived model data keep the licences of the CMIP6/CMIP7 output they come from.
