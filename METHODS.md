# CMIP7 analysis: warming and climate sensitivity (methods)

Status: snapshot of ESGF holdings taken **2026-12-21** (13,637 of 13,646 manifest files acquired; the 9 missing are listed in §1.1). CMIP7 publication
is ongoing daily; every number here is specific to that snapshot and will change.

## 1. Data

### 1.1 CMIP7 model output (ESGF)
- Discovery: ESGF CMIP7 STAC indexes (`discovery.east.esgf.io`, `discovery.west.esgf.io`) via
  `intake-esgf` 2026.9.28, per the [CMIP7 user guidance](https://wcrp-cmip.github.io/cmip7-guidance/docs/CMIP7/Guidance_for_users/#1-accessing-cmip7-data).
  Script: `scripts/build_manifest.py` → `inventory/manifest_2026-12-21.csv` (file-level: URLs,
  sizes, sha256 checksums, versions; latest version per dataset only). Both indexes responded when this
  manifest was built, and no dataset in the previous manifest is missing from this one.
- Branded variables: `tas_tavg-h2m-hxy-u` (monthly, region `glb`); `rsdt`, `rsut`, `rlut`
  `_tavg-u-hxy-u` (monthly) for piControl and abrupt-4xCO2 (ECS), 1pctCO2, and for historical, esm-hist,
  esm-piControl and the scen7/esm-scen7 files that start by 2024 (energy imbalance, §2.10). Sub-monthly output is not used:
  CAS-ESM2-1-CSM `scen7-vl` publishes `tas` only as 3-hourly fields, so it is absent here.
- Experiments: `historical`, `esm-hist`, `piControl`, `esm-piControl`, `abrupt-4xCO2`, `1pctCO2`,
  and the ScenarioMIP `scen7-*` / `esm-scen7-*` scenarios h, m and vl. The `hl` scenario is acquired but
  not analysed: EC-Earth3-ESM-1-1 `esm-scen7-hl` r1 (`tas`, 2022–2100), ACCESS-ESM1-6 `esm-scen7-hl`
  (10 members, `tas`, 2022–2100) and ICON-XPP-1-1 `scen7-hl` (5 members, `tas`).
  The post-2100 extensions `<scenario>-ext` (2101 onward) are in the manifests. Only ICON-XPP-1-1
  (`scen7-h/hl/m/vl-ext`, 2101–2150), EC-Earth3-ESM-1-1 (`esm-scen7-h/vl-ext` r1, 2101–2200) and
  MRI-ESM3-4 (`scen7-h/vl-ext` r1, 2101–2150, without the parent scenarios) publish them so far.
  Each is appended to the scenario member it declares as parent, only if `parent_experiment_id`,
  `parent_variant_label` and a `branch_time_in_parent` of 1 January 2101 all match (`cmiplib.ext_branches_here`;
  rejected joins appear in `outputs/splice_check.csv`). All 2081–2100 and earlier metrics are unchanged.
  Not extended: ICON and EC-Earth have no published piControl / esm-piControl, so the energy-imbalance and
  anomaly outputs do not exist for them (the code appends `-ext` there when a control appears; ACCESS-ESM1-6 and
  others already publish their scenarios past 2100 inside the main experiment). The EC-Earth
  `esm-scen7-h/vl-ext` near-surface `co2` files fail to reduce, so the CO2 export uses `co2mass` (2101–2200).
  Experiment definitions (WCRP-universe CV, saved in `reference/cmip7_cv/`): `historical` and
  `esm-hist` run 1850–2021; `scen7-*` run 2022–2100. `scen7-h` = "High emission scenario … expected
  to result in forcings below SSP5-8.5"; `scen7-m` = "Medium … extending current policies";
  `scen7-vl` = "Very Low … limiting warming to 1.5C by the end of the century".
- **PolMIP scenarios** (added 2026-12-28): `SSP2-com-CMIP7` (branches from `historical` on
  2022-01-01) and `vl-cf` (2016-01-01), both concentration-driven and ending in 2100. FGOALS-g3-5 has
  r1–r4 of each (`tas` and radiation, all checksum-verified). Each declares as parent historical r8, r7,
  r3 and r9 (for r1–r4), so member numbers do not match; all joins follow the metadata rule. r3's parent
  branches outside the published control (§1.1, control and branch times). FGOALS-f3-L also publishes
  r1–r3 of each, but all 24 files fail the sha256 check against the index, and the model has no
  `historical` or control run, so it has no PolMIP data here. `esm-SSP2-com-CMIP7`, `esm-vl-cf` and the
  `vl-cf-ext` runs are in the manifest search but none is published yet (the `esm-vl-cf` join assumes a
  2016 branch, like `vl-cf`). PolMIP runs are projections only: they never continue a historical run in
  the historical metrics or enter the splice sensitivity. The PolMIP rows were appended to the
  2026-12-27 manifest, so other holdings are as of that date.
- Acquisition: `scripts/acquire_global_means.py`. Each file is downloaded over HTTPS (dropped
  connections resume with an HTTP Range request where the node supports it), sha256-verified
  against the index checksum (13,624 of 13,637 acquired files pass; see stale-index note below), reduced to an area-weighted global mean per month, and deleted. No raw
  field is retained (peak raw footprint ≈ workers × one file). Outputs: `derived/monthly/<dataset>/`,
  global attributes in `derived/attrs/`, per-file log in `derived/acquire_log.csv`.
- Not acquired (9 files): CanESM6-0-MR `1pctCO2` `rlut`/`rsdt`/`rsut` (3 files, the second file of each; the Canadian node drops the TLS connection on
  every attempt), and EC-Earth3-ESM-1-1 `esm-scen7-h`/`-vl` r4 radiation (6 files; the BSC node returns HTTP 404 for files its
  index lists). The same r4 `co2mass` file is also missing.
- TLS: `--insecure-host <host>` turns off certificate checking for one host only (provided for the
  CAS node `esg-earthlab.iap.ac.cn`, whose certificate expired on 2026-11-22). Files fetched that way
  must match the index sha256 exactly (the stale-index exception does not apply to them). No file in
  this snapshot was fetched that way: every FGOALS-g3-5 attribute file records `checksum_status: sha256-ok`.
- Area weights: the model's `areacella` (matched on `source_id` and `grid_label`, listed in
  `inventory/areacella_latest.csv`) for every dataset first reduced after 2026-12-27; the dataset's
  `derived/attrs` then records `weight_kind = areacella`. Without `areacella` the fallback below is used
  (`areacella = unavailable`), and the dataset is recomputed once the index has it. Datasets reduced
  earlier (no `areacella` entry in their attributes) keep the fallback weights, also for files added later,
  until `scripts/run_all.sh --force` (or `acquire_global_means.py --force`) recomputes everything.
  Fallback: exact spherical band areas from `lat_bnds`, |sin φ₂ − sin φ₁|, for rectilinear lon-lat
  grids with bounds (every model). IPSL-CM7A also publishes each historical and 1pctCO2 variable on its
  native icosahedral grid, g243 (36,002 cells, dims `time, cell`, with cell-vertex coordinates). For such
  files the weights are cell areas on the sphere, from triangles (centre, vertex k, vertex k+1) with the
  Van Oosterom & Strackee (1983) solid-angle formula; the run is refused unless the areas sum to 4π to
  within 10⁻³ (relative); for g243 they do to machine precision. When a run is published on both kinds of
  grid, the lon-lat one is used (`cmiplib.dskey`), as for every other model, and `outputs/grid_check.csv`
  compares the two: IPSL-CM7A g245 (135 × 270) and g243 monthly global means agree to ≤ 2.5 × 10⁻⁷ K for
  `tas` and ≤ 2.1 × 10⁻⁷ W m⁻² for the radiation terms. Check vs cos(lat) on the first time step of every lon-lat file:
  |difference| ≤ 0.011 (native units; K or W m⁻²) for every model except FGOALS-g3-5 (up to 1.23 K for
  `tas` and 3.43 W m⁻² for `rsdt`). Its
  GAMIL grid has unevenly spaced latitudes (2.0° in the tropics to 5.2° near the poles), so
  centre-point cos(lat) weights are wrong for it. Its bounds are contiguous, span ±90° and give band
  weights summing to 2; cos(lat) × Δlat weights agree with the bounds weights to 0.04 K (historical
  r1, first month).
- Holdings snapshot (members with `tas_tavg-h2m-hxy-u`, i.e. what was acquired; the raw inventory
  `inventory/cmip7_mon_member_counts.csv` also counts `tmaxavg`/`tminavg`/`tmax` brandings, which are
  monthly means of daily extremes and are **not** used):

| Model | Institution | hist | esm-hist | scen7 (h/m/vl) | esm-scen7 (h/m/vl) | piCtl+4xCO2 rad | 1pctCO2 |
|---|---|---|---|---|---|---|---|
| CanESM6-0-MR | CCCma | 25 | 25 | 25/25/25 | 25/25/25 | ✓ | ✓ |
| CanESM5-1 | CCCma | 25 | 25 | – | 25/25/25 | ✓ | ✓ |
| UKESM1-3-LL | UKNCSP | 6 (f2) | 8 | 4/–/4 | 8/8/8 | ✓ | ✓ |
| UKCM2-0-LL | UKNCSP | 21 | – | 4/5/1 | – | ✓ | ✓ |
| UKCM2a-0-HH | UKNCSP | 3 | – | 2/–/2 | – | ✓ | ✓ |
| ACCESS-ESM1-6 | ACCESS-Consortium | 10 | 30 | 10/–/10 | 30/–/30 | ✓ | ✓ |
| CAS-ESM2-1-CSM | CAS | 1 | – | – (vl `tas` 3-hourly only) | – | ✓ (4xCO2 r3) | – |
| EC-Earth3-ESM-1-1 | EC-Earth-Consortium | – | 2 | – | 2/–/2 | – | – |
| CNRM-ESM2-1e | CNRM-CERFACS | 1 (r2) | – (r6 has tmaxavg/tminavg only) | – | – | – | – |
| KACE-2-0-G | NIMS-KMA | 3 | – | 3/–/3 | – | – | – |
| FGOALS-g3-5 | CAS | 12 | – | 12/–/12 | – | ✓ (4xCO2 r1, r2) | – |
| FGOALS-f3-L | CAS | – | – | 3/–/3 | – | – | – |
| GFDL-ESM4p5 | NOAA-GFDL | 1 | – | – | – | piCtl only | – |
| ICON-XPP-1-1 | DWD | 1 | – | 5/5/5 | – | 4xCO2 only (r1) | ✓ |
| IPSL-CM7A | IPSL | 1 | – | – | – | – | ✓ |
| MRI-ESM3-4 | MRI | 4 | 5 | – (`-ext` only) | – | ✓ | ✓ |

- Data-quality notes:
  - **CanESM5-1** datasets carry version `v20190429` (impossible for scen7 experiments). Global
    attributes confirm genuine CMIP7 output (`mip_era: CMIP7`, `creation_date: 2026-06-30`, CCCma runid
    `v51p2-c7a4xco2-r1`, parent `piControl` in CMIP7). Treated as a metadata error; included. Physics
    variant p2.
  - **UKESM1-3-LL** `historical` is forcing index f2 while its piControl/abrupt/1pct are f1.
  - **FGOALS-f3-L** has only `scen7-h`/`scen7-vl` (r1–r3). Each declares parent `historical r1i1p1f1`,
    which is not published, and there is no control run, so the model is listed but not analysed.
  - **GFDL-ESM4p5** has one `historical` member, r1i1p1f1 (`tas`, `rsdt`, `rsut`, `rlut`, 1850–2021,
    regular 1° × 1.25° grid with bounds), and a 1,000-year `piControl` r1i1p1f1 (model years 1–1000,
    `tas` and radiation), all checksum-verified. The historical run declares that control as parent and
    branches at control year 101. It has no scenario or idealised runs. Its energy imbalance is in the
    EEI analysis (2005–2019 only, as the run ends in 2021). In the GSAT analysis its 2012–2021 warming is
    1.23 °C vs 1850–1900 (z = 0.79 with the control σ_iv of 0.086 °C; drift corrections change it by
    ≤ 0.007 °C) and its 1980–2021 trend 0.24 °C/decade (z = 0.89), so it is consistent with observations.
  - **ICON-XPP-1-1** (DWD) has one `historical` member, r1i1p1f1 (`tas`, `rsdt`, `rsut`, `rlut`,
    1850–2021, regular 1° grid with bounds), acquired and checksum-verified. Its declared parent
    `piControl r1i1p1f1` is not published. `scen7-h`, `scen7-m` and `scen7-vl` have r1–r5 (`tas` and
    radiation); each declares the historical member with its own number as parent, branching at
    2022-01-01. Only r1 has a published parent, so r2–r5 are not spliced (rule `rejected` in
    `splice_check.csv`) and each scenario has one member in the projections. `abrupt-4xCO2` r1 (`tas` and
    radiation) and `1pctCO2` r1 (`tas`) are acquired, but with no published control there is no ECS or TCR.
    It is shown in the GSAT figures and tables (2012–2021 warming 1.35 °C vs 1850–1900, 1980–2021 trend
    0.21 °C/decade; 2015–2024 warming 1.38 °C vs 1850–1900 with `scen7-m`) but, with one member and no
    control, not tested against observations. Its energy imbalance needs a control correction, so it is
    not in the EEI analysis.
  - **MRI-ESM3-4** (MRI) has `historical` r1–r4 and `esm-hist` r1–r5 (`tas`, `rsdt`, `rsut`, `rlut`,
    1850–2021), `piControl` (1850–2400), `esm-piControl` (1850–2600), `abrupt-4xCO2` (1950–2250) and
    `1pctCO2` (1950–2100), all r1i1p1f1 with the same four variables, checksum-verified. Its only scenario
    runs are `scen7-h-ext` and `scen7-vl-ext` r1 (2101–2150). Their declared parents `scen7-h` and
    `scen7-vl` are not in the manifest, so they cannot be joined to the historical run and the model is
    absent from the projections. ECS is 3.46 °C and TCR 1.85 °C, both higher than for MRI-ESM2-0 (3.13 and
    1.64 °C; `outputs/lineage_pairs.csv`). Its 2012–2021 warming vs 1850–1900 is 1.27 °C (`historical`,
    z = 1.37) and 1.33 °C (`esm-hist`, z = 1.82). It counts as warmer than observed only with the
    segment drift correction (§2.6), where both tracks exceed the threshold. It is in the EEI analysis
    (2005–2019, as the runs end in 2021) and is consistent with observations there.
  - **CAS-ESM2-1-CSM** (CAS) has `abrupt-4xCO2` as r3i1p1f1 only (300 years; `tas`, `rsdt`, `rsut`, `rlut`,
    checksum-verified). It declares `piControl` r1i1p1f1 (model years 1–550) as parent and branches at
    control year 200. ECS is 3.71 °C (5–95 % range 3.65–3.77). There is no `1pctCO2`, so no TCR.
  - **IPSL-CM7A** (IPSL) has `historical` r1i1p1f1 (`tas`, `rsdt`, `rsut`, `rlut`, 1850–2021) and
    `1pctCO2` r1i1p1f1 (`tas`, 1850–1999), each on grids g245 (lon-lat, used) and g243 (native
    icosahedral, cross-check; area weights, above), all acquired and checksum-verified. The historical
    run declares parent `piControl r1i1p1f1`, which is not published. It is shown in the GSAT figures and
    tables (2012–2021 warming 1.59 °C vs 1850–1900, 1980–2021 trend 0.33 °C/decade) but, with one member
    and no control, not tested against observations, and it is not in the EEI analysis.
  - **FGOALS-g3-5 control and branch times.** `piControl` r1i1p1f1 covers model years 1400–2399
    (`tas` and radiation). Historical r7–r12 branch from it at years 1850–2200. Historical r1–r6 declare
    a branch at year 6 (offset 25 days), outside the published control, so their drift and
    energy-imbalance corrections use the full-record control fit, extrapolated by about 1,400 years
    (2005–2019 correction 1.863 W m⁻² for r1–r6 against 1.917–1.927 W m⁻² for r7–r12,
    `outputs/eei_control.csv`). Kept in all tracks; as a sensitivity, r7–r12 alone give 2012–2021 warming
    of 1.43 °C against 1.47 °C for all 12 members, z = 2.78 / 2.88 / 3.03 (raw / full-record / segment
    correction; still above 1.645 in every track), and a 2005–2019 mean imbalance of 0.82 against
    0.85 W m⁻² (`outputs/historical_metrics.csv` `*_branch_in_control*`, `outputs/eei_sensitivity.csv`
    variant `branch_in_control_only`). `abrupt-4xCO2` r1 and r2 branch at control years 1850 and 1950 and run
    300 years, inside the published control. ECS uses r1; r2 gives the same value to within 0.01 °C. The
    control's net TOA imbalance is +1.91 W m⁻², steady enough that it cancels in the Gregory anomalies
    (contemporaneous control, §2.3). There is no `1pctCO2`, so no TCR.
  - **FGOALS-g3-5 scenario metadata.** All 24 `scen7-h`/`scen7-vl` runs (r1–r12) cover 2022–2100.
    r7–r12 declare their own-numbered historical member as parent with a branch at 2022-01-01.
    r1–r6 (version v20261126) do not. The version before v20261126 carried the same r1–r6 values on
    time axes starting in 1972–2272 depending on the member; v20261126 corrects only the time axis
    (global means identical). Each of r1–r6
    still declares parent `historical r1i1p1f1` with `branch_time_in_parent` 1850 days after 1850-01-01
    (1855), and the parent cannot be identified from the data. Monthly Dec 2021 → Jan 2022 jumps of r1–r6 to historical r1–r6 (0.00–0.40 K) are no
    smaller than ordinary month-to-month changes (median 0.07 K, 90th percentile 0.20 K). No r1–r6
    `scen7-h` run tracks any r1–r6 `scen7-vl` run over its first six months (smallest RMS difference 0.05 K),
    as two runs branched from the same state would. Following a user decision, `gmst.py` joins each run
    to the historical member with the same number (rule `relabel-same-label` in `splice_check.csv`; it
    also sets the years to 2022–2100, which matches the files). r7–r12 carry the same rule label, and
    for them the pairing is also the one their metadata declare. For r1–r6 the pairing is an assumption. Every metric is linear in the
    member values, so any other one-to-one pairing gives the same ensemble means. It does change the
    member ranges and the member-spread σ_iv of the spliced metrics (2015–2024 warming, 1980–2024 trend),
    and so their z. The 2012–2021 test uses only years up to 2021 and is unaffected. The joins look ordinary: 2022–2026 minus parent 2017–2021 is +0.15 °C (SD 0.05) over the 24 runs
    against a median of +0.19 °C (SD 0.11) over all 431 scenario joins. Worth reporting to CAS / ESGF errata.
  - **KACE-2-0-G scenario branch time.** `scen7-h` and `scen7-vl` (r1, r2 and r7) give `branch_time_in_parent` = 0
    (1850-01-01), apparently a placeholder. Their time axes start 2022-01 and each names the historical
    run with its own member label (r1, r2 or r7) as parent; 2021→2022 jumps (`scen7-h`, `scen7-vl`) are
    0.05 and 0.02 K for r1, −0.03 and 0.07 K for r2, and 0.09 and 0.02 K for r7. Each is joined to its named parent (rule `placeholder-branch`: branch time
    exactly 0, run starts in 2022, declared parent published).
  - **EC-Earth3-ESM-1-1 `esm-scen7-h` and `esm-scen7-vl` r4** have consistent metadata (parent
    `esm-hist r4i1p1f1`, branch 2022-01-01), but their 2022–2026 means are 0.65 °C (`esm-scen7-h`) and
    0.61 °C (`esm-scen7-vl`) below the parent's 2017–2021 mean (median over all scenario joins +0.19 °C, SD 0.11),
    and their first years are 0.93 and 0.97 °C below the parent's 2021. Both are kept under the metadata
    rule, as is any other r4 scenario join. The model is not tested (2 members, no control), but these
    joins lower its 2015–2024 value (which continues r4 with `esm-scen7-h`) and the low end of both
    scenario ranges (2081–2100 vs 1850–1900: r4 3.24 vs r1 3.44 °C under `esm-scen7-h`, r4 1.51 vs r1
    1.73 °C under `esm-scen7-vl`).
    `splice_check.csv` has `jump_2021_2022` and `offset_5yr` for every join; the report flags any
    `offset_5yr` more than 0.5 °C from the median.
  - **Stale index checksums.** CanESM5-1 piControl: 8 files (all 4 `tas` files; 2 each of `rsut`, `rlut`) on the
    CCCma node were rewritten on 2026-08-19 under the same dataset version. The served files are
    complete (size equals the server `Content-Length`; e.g. 26,589,888 vs 26,612,556 bytes in the index),
    readable, and contiguous (1,200 months per file), but neither size nor sha256 matches the ESGF index.
    Accepted with `--accept-stale` and logged as `ok-stale` in `derived/acquire_log.csv`. CanESM5-1 ECS
    therefore rests on the server copy of its piControl, which cannot be checksum-verified. The
    KACE-2-0-G `historical` r1 `tas` file and its four `scen7-vl` r1 files (`tas`, `rsdt`, `rsut`, `rlut`) are in
    the same state (size equals the server `Content-Length`, sha256 differs from the index); their global means
    are complete and contiguous (2,064 months, 1850–2021; 948 months, 2022–2100). Worth
    reporting to CCCma, NIMS-KMA / [ESGF errata](https://errata.esgf.io/).
  - **Scenario parents are matched by metadata, not variant label.** UKESM1-3-LL `esm-scen7-*` r7/r8
    and `scen7-h`/`scen7-vl` r2 are `…f1` but declare an f2 parent (`esm-hist r7i1p1f2`/`r8i1p1f2`,
    `historical r2i1p1f2`), which is published, so they are spliced. UKESM1-3-LL `scen7-h`/`scen7-vl`
    r1, r3 and r4 declare parent `historical r1i1p1f1`/`r3i1p1f1`/`r4i1p1f1`, and `esm-scen7-m` r8 declares
    `esm-hist r8i1p1f1`; none of these is published (the historical members are f2, esm-hist r8 is
    f2), so they are not spliced (`outputs/splice_check.csv`). Every splice used under the metadata rule branches at 2022-01-01 in
    the parent's time axis; the two exceptions are the FGOALS-g3-5 and KACE-2-0-G cases above.

### 1.2 Observations
- GSAT ensemble (10,000 members, 1850–2025, anomalies vs 1850–1900 by construction), the build of
  2026-09-24 (HadCRUT5 5.2.0.0). The full ensemble is not public. `data/obs/` vendors the only obs
  statistics this analysis uses: the annual median, 5 %, 95 % and mean (`annual_summary.csv`), and each
  metric's median, 5 %, 95 % and SD over the members (`metric_summary.csv`). `scripts/gmst.py --obs <file>`
  regenerates both from the full ensemble. Run with the vendored files, it reproduces every output
  exactly (checked on 2026-11-02). The 2026-11-02 ensemble update (Berkeley Earth → BEST-HR beta) changes
  the annual median by at most 0.008 °C (1852), and by ≤ 0.001 °C for 2011–2020, 2012–2021 and each year
  2022–2025. It is not used here.
- Sanity check: obs 2011–2020 vs 1850–1900 = 1.088 °C [5–95 %: 0.979–1.230] vs AR6 SPM A.1.2
  1.09 [0.95–1.20] °C.
- The ensemble is anomalised so that the *cross-member* mean over 1850–1900 is zero; individual
  members are not, so per-member warming metrics include baseline uncertainty (intended).
- Naming: following the chapter convention from the SOD onward, the observational ensemble is called the
  GSAT ensemble and treated as equivalent to GSAT (Ch. 2 finds the GSAT-product median matches the
  GMST-product median over 1950–2021 and 1980–2021). It is compared directly with model `tas`, with
  **no** blended-tas/masking correction. Direction of the omitted effect: to the extent the observations
  reflect SST rather than air temperature over the ocean, and model blended warming is smaller than model
  `tas` warming, comparing `tas` with the observations makes models look *warmer* relative to obs, so "too warm" findings
  are, if anything, overstated and "too cool" findings understated. Rather than assume a size for the
  effect, `historical_metrics.csv` reports `<metric>_reduction_to_consistent`: the fractional reduction
  of model warming that would bring a too-warm model to the one-sided 5 % consistency threshold.

- Pangeo CMIP6 validation data (§2.5) have no latitude bounds in the zarr stores; band edges are
  taken as midpoints between grid latitudes (poles at ±90°), unlike the `lat_bnds` path used for CMIP7.
  The effect is bounded by the validation itself: ECS, ERF₂ₓ and λ reproduce Zelinka et al. (2020) to
  within the tolerances in §2.5, so the weighting difference is below that level.
- Pangeo time units can differ between variables of the same run (CanESM5 r1i1p1f1 abrupt-4xCO2 `tas`
  uses `hours since 1850-01-16 12:00`; its radiation stores use `days since 1850-01-01`). Units are
  therefore stored per variable (`time_units_<var>`).
- **Energy imbalance observations** (`data/obs/eei/`, built by `scripts/obs_eei.py` from the downloaded
  sources; raw files not kept):
  - Wu, Gregory, Zanna & Khatiwala (2025, PNAS, [10.1073/pnas.2408839122](https://doi.org/10.1073/pnas.2408839122)),
    Zenodo [15395211](https://doi.org/10.5281/zenodo.15395211) (CC BY 4.0; the latest version of the record
    11107298): annual 0–2000 m global ocean heat content, 72 members, 1870–2020 (`gohc`, ZJ), and the
    authors' 20-yr energy imbalance `Nm`/`Nd` (validation only). The earlier record's `dohu_dt` is a
    20-yr running trend of the 0–2000 m layer, not an annual full-depth value, so it is not used.
  - Minière, von Schuckmann & Speich (2026, ESSD Discussions,
    [10.5194/essd-2026-106](https://doi.org/10.5194/essd-2026-106), preprint), Zenodo
    [18485246](https://doi.org/10.5281/zenodo.18485246) (CC BY 4.0): monthly 0–2000 m global ocean heat
    content from 13 gridded products (EN4 once; its four XBT-correction variants are not used), annual
    means of complete years only. Primary: each product's native ocean domain (`no_mask`), the basis of
    the paper's 2005–2020 headline; sensitivity: their reference mask (60°S–60°N, deeper than 300 m),
    which excludes heat gain the models include.
  - Hakuba, Frederikse & Landerer (2021, GRL, [10.1029/2021GL093624](https://doi.org/10.1029/2021GL093624)),
    Zenodo [5104970](https://doi.org/10.5281/zenodo.5104970): published energy imbalance and 5–95 % for
    2005–2019 from hydrography (0.76) and from sea level minus ocean mass (0.94 W m⁻², the abstract value),
    `trends_global.xlsx`. Their non-ocean and deep terms are already included.
  - CERES EBAF-TOA Ed4.2.1 global monthly net flux (ceres-tool.larc.nasa.gov), annual means 2001–2025.
    Its net flux was adjusted once so that July 2005–June 2015 matches an in-situ ocean heating value of
    0.71 W m⁻² ([Loeb et al. 2018](https://doi.org/10.1175/JCLI-D-17-0208.1)), kept in Ed4.2 (Data
    Quality Summary V6). Its level is therefore not independent of the ocean heat estimates; its
    changes are.

### 1.3 CMIP6 reference values
- Primary: Hausfather, Marvel, Schmidt, Nielsen-Gammon & Zelinka (2022), *Nature* 605, 26–29,
  [doi:10.1038/d41586-022-01192-2](https://doi.org/10.1038/d41586-022-01192-2); supporting data
  [Zenodo 6476375](https://zenodo.org/records/6476375), sheet ECSTCR ("Summary of Mark Zelinka and IPCC
  calculations (Table 7.SM5) for ECS and TCR"). Columns ECS150, TCR. Extracted to
  `reference/hausfather2022_cmip6_ecs_tcr.csv`. Two rows that copy another model's values
  (CanESM5-CanOE, E3SM-1-1) are excluded → 53 models with ECS150, 52 with TCR.
  Mean ± SD: ECS 3.75 ± 1.07 °C, TCR 1.99 ± 0.41 °C.
- Cross-checks: Zelinka et al. (2020) v2.2 JSON ([GitHub](https://github.com/mzelinka/cmip56_forcing_feedback_ecs));
  IPCC AR6 WGI Ch. 7 SM Table 7.SM.5 (transcribed from the PDF page images to
  `reference/ar6_table7sm5_cmip6_ecs_tcr.csv`; transcription reproduces the printed CMIP6 mean/SD
  to within 0.02, residual from the table's own rounding/model set).
- AR6 assessed ranges (AR6 WGI Ch. 7, Table 7.13): ECS best 3.0, likely 2.5–4.0, very likely
  2–5 °C; TCR best 1.8, likely 1.4–2.2, very likely 1.2–2.4 °C.

## 2. Methods

### 2.1 Annual means
Calendar-aware: monthly global means weighted by days in month for each model calendar
(360_day, 365_day, proleptic_gregorian/standard). Only complete years (12 months) are used.

### 2.2 Branch alignment
Each abrupt-4xCO2 / 1pctCO2 run is aligned to its parent piControl using `branch_time_in_parent`
(converted to a parent model year with `parent_time_units` and the parent calendar) and rounded to the
nearest 1 January. Child year *k* (k = 1 … N) is paired with parent year (branch year + k − 1). Checks
(`cmiplib.anomalies`, all fail loudly): the rounding offset is recorded (0 days for every run used);
the child's first year must equal `branch_time_in_child` decoded in the child's own units; child years
must be contiguous; the parent must cover every contemporaneous year. Monthly timestamps must fall
mid-month (day 10–20) at both ends of each series, so end-of-interval stamps cannot shift years.

### 2.3 Effective climate sensitivity (Gregory)
- Anomalies: Δx(k) = x_4x(k) − x̃_pi(k), where x̃_pi is the **21-yr centred running mean** of the
  contemporaneous piControl (Zelinka et al. 2020, following Caldwell et al. 2016: "we compute
  anomalies relative to a 21-year running average from piControl"). At segment ends where the
  centred window would leave the published piControl, the window is truncated (sensitivity below).
- N = rsdt − rsut − rlut (net downward TOA).
- OLS ΔN = F + λ ΔT over years 1–150. ERF₂ₓ = F/2, ECS = −F/(2λ) (Gregory et al. 2004; AR6 Ch. 7 SM 7.SM.4).
- Sensitivity tests: (a) anomalies vs a linear fit to the contemporaneous 150-yr piControl segment;
  (b) vs the contemporaneous 150-yr piControl mean (no drift removal); (c) parent alignment shifted by
  ±1 yr (−1 is not computable where the branch is at the control's first year); (d) fit over years
  21–150 and 1–20 only (pattern-effect curvature).
- Uncertainty on the fit: fixed-design circular moving-block bootstrap of the regression *residuals*
  (ΔT held fixed; residual blocks of 10 yr wrap around the series end, so early high-leverage years
  are not undersampled; 2,000 resamples) → 5–95 % range of ECS. Describes regression sampling within one
  realisation only: it excludes realisation-to-realisation spread in ECS and structural uncertainty.

### 2.4 TCR
**Primary: linear convention (b) below**, chosen because it reproduces AR6 Table 7.SM.5 (§2.5).
1pctCO2 minus contemporaneous piControl, mean of years 61–80 (AR6 7.SM.4: "years 60 to 79",
zero-indexed). Two reference conventions are reported: (a) the 21-yr running mean (as for ECS), and
(b) an OLS line fitted to the contemporaneous piControl over the full 1pctCO2 length (≤150 yr), as in
ESMValTool `climate_metrics/tcr.py`, which underlies AR6 Table 7.SM.5 via Meehl et al. (2020). ±1 yr
branch-shift sensitivity as for ECS.

### 2.5 Validation (before applying to CMIP7)
Reproduce the published CMIP6 ECS/TCR for CanESM5 (r1i1p1f1), UKESM1-0-LL (r1i1p1f2), and
ACCESS-ESM1-5 (r1i1p1f1) from Pangeo `gs://cmip6` output (`scripts/acquire_cmip6_validation.py`,
identical downstream code). Pre-registered pass criteria: |ECS − Zelinka v2.2| ≤ 0.05 °C,
|ERF₂ₓ| ≤ 0.05 W m⁻², |λ| ≤ 0.02 W m⁻² K⁻¹, and |TCR − published| ≤ 0.05 °C, checked before any CMIP7 number
was computed.

**Result (`outputs/cmip6_sensitivity.csv`): passes.**
- ECS (rm21) matches Zelinka v2.2 to ≤ 0.014 °C on the three validation models (ERF₂ₓ ≤ 0.003 W m⁻²,
  λ ≤ 0.001 W m⁻² K⁻¹), and to ≤ 0.020 °C across all eight recomputed CMIP6 runs (including the
  predecessors CanESM5 p2, HadGEM3-GC31-LL/MM, CNRM-ESM2-1 and FGOALS-g3).
- TCR with the linear control fit matches AR6 Table 7.SM.5 to ≤ 0.004 °C on the validation models and to
  ≤ 0.007 °C on all seven p1 runs with an AR6 value; it matches H22 to ≤ 0.027 °C on the
  validation models. H22 differs from AR6 for HadGEM3-GC31-LL (2.49 vs 2.55 °C); our value agrees with AR6.
- TCR with the 21-yr running-mean control is up to 0.067 °C higher than H22 and fails the criterion, so the
  linear convention is the headline TCR and rm21 is reported as a sensitivity.
- The ±1 yr branch shifts move CMIP7 ECS by ≤ 0.01 °C and TCR by ≤ 0.004 °C (`outputs/cmip7_sensitivity.csv`).

### 2.6 Historical warming (`scripts/gmst.py`)
- Models: every model with an acquired `historical` or `esm-hist` `tas` file (found from the files, as
  in `eei.py`), so a newly published model enters without a code change.
- Per member: annual tas → anomaly vs that member's own 1850–1900 mean. Historical runs are truncated
  at 2021 (one UKCM2a-0-HH member extends to December 2022, CAS-ESM2-1-CSM to November 2022).
- Per model: the value is the **mean of per-member metrics** over members covering the window
  (`<metric>_n` columns), never the metric of a skipna ensemble-mean series (which would change
  composition mid-window). One value per model × track in all cross-model statements.
  `historical` (concentration-driven) and `esm-hist` (emissions-driven) are separate tracks, never
  pooled.
- Extension past 2021: each scenario run is joined to the historical run named in its own
  `parent_experiment_id`/`parent_variant_label`, required to branch at 2022-01-01 (exceptions for
  FGOALS-g3-5 and KACE-2-0-G, §1.1). Preference scen7-m > scen7-h > scen7-vl (esm- analogues for
  esm-hist). PolMIP scenarios are never used for this extension (§1.1).
- Splice sensitivity (`outputs/splice_sensitivity.csv`): ensemble-mean metric with each scenario over
  the members continued in all of them. Max range across scenarios: 0.035 °C (2015–2024 warming) and
  0.010 °C/decade (1980–2024 trend), both ICON-XPP-1-1 (n = 1, `scen7-vl` against `scen7-m`/`scen7-h`);
  EC-Earth3-ESM-1-1 (n = 2) 0.029 °C and 0.008 °C/decade; UKCM2a-0-HH (n = 2) 0.021 °C and
  0.006 °C/decade; UKCM2-0-LL (n = 1) 0.013 °C and 0.004 °C/decade; ≤ 0.011 °C and ≤ 0.003 °C/decade for the others. Per-member differences are larger (chaotic divergence after the branch) and are not a splice
  error.
- Metrics vs GSAT ensemble:
  1. Warming 2012–2021 vs 1850–1900 (every model; no splice needed). Also 2011–2020 for AR6 comparison.
  2. Warming 2015–2024 vs 1850–1900 (spliced models only).
  3. OLS trends 1980–2021, 1950–2021 (Ch. 2 GMST-vs-GSAT comparison periods) and 1980–2024 (spliced).
- Obs uncertainty: distribution of each metric across the 10,000 GSAT-ensemble members (median,
  5–95 %, SD).
- **Consistency test** (`<metric>_z`): z = (model value − obs median) / σ, with
  σ² = σ_obs² + σ_iv² (1 + 1/n). The model value is an n-member mean; obs is one realisation, hence
  the (1 + 1/n). σ_iv is the larger of the SD of the metric across members (if ≥ 5 members) and the
  σ from the detrended parent control (σ of overlapping 10-yr and 51-yr means combined in quadrature
  for warming metrics, treating the two windows as independent; σ of overlapping 42/45/72-yr OLS trends
  for trends); either alone where only one exists. Taking the larger is conservative toward the "too
  warm" finding: a spread from 5–25 members is itself uncertain, and a small one can make a model look
  inconsistent with no change in its warming. Where both exist (60 model × track × metric cases), the
  control σ is the larger in 43. The previous rule (member spread whenever ≥ 5 members) is kept as a
  sensitivity (`<metric>_z_n5rule`) and does not change any headline count.
  "Warmer than observed" = z > 1.645 (one-sided 5 %). Models with fewer than 5 members and no control
  run (EC-Earth3-ESM-1-1, CNRM-ESM2-1e, ICON-XPP-1-1, IPSL-CM7A, KACE-2-0-G) are not tested. FGOALS-g3-5 (n = 12) is tested
  with its member spread (σ_iv = 0.077 °C, larger than the control's 0.071 °C; z = 3.13 for 2012–2021).
  For UKESM1-3-LL `historical` (n = 6) the member spread (0.152 °C) is also the larger (z = 0.88 for
  2012–2021; the control's 0.127 °C would give 1.00). The rule matters most for UKCM2-0-LL 2015–2024
  warming: only 5 of its 21 members reach 2024, and their spread (0.039 °C) is far below the control's
  0.204 °C, which is used (z = 1.09; the previous rule gave 2.85). That metric is not part of any headline
  count; the 2015–2024 count of models warmer than observed is 4 of 7 (5 of 7 under the previous rule).
  Headline counts are conservative toward the
  "too warm" claim: a model counts only if every published track exceeds the threshold.
- **Control drift** (`outputs/drift_check.csv`, sensitivity only). Two corrections, each converted
  to its spurious contribution to 2012–2021 minus 1850–1900 (slope × 141.5 yr) and tested with the same σ:
  - `<metric>_driftcorr`: removes the parent control's **full-record** OLS slope, i.e. the drift itself.
  - `<metric>_driftcorr_seg`: removes each member's **contemporaneous 1850–2021 segment** slope
    (branch-aligned as §2.2; full-record where the segment is incomplete, as for 12 of the 25 CanESM5-1
    `historical` members (r14–r25), which branch at control years 6731–6841 while the published piControl `tas`
    covers 6500–6900, and for FGOALS-g3-5 r1–r6, which branch at year 6 of a control covering 1400–2399). Over 172 yr this mixes drift
    with centennial variability, which the member spread already samples, so it is the weaker test.
  Headline count of models warmer than observed over 2012–2021: 4 of 10 raw, 4 of 10 with the full-record
  correction, 5 of 10 with the segment correction (the fifth is MRI-ESM3-4). Notable cases (raw / full-record /
  segment, °C): UKCM2-0-LL 1.38 / 1.36 / 1.28, whose control has strong centennial variability
  (century means 12.95–13.47 °C; segment slopes −0.034 to 0.037 °C/decade for branches at control years
  2100–2500, full-record 0.002). Its members branch every 20 control years, so the members sample that
  variability: the segment trend adds +0.18 °C on average to 2012–2021 warming for the first ten members
  (branches 2100–2280) and +0.10 °C across all 21; UKCM2a-0-HH 1.48 / 1.63 / 1.63, a genuine cooling drift
  in a 250-yr control (−0.011 °C/decade), so correction *raises* its warming; CAS-ESM2-1-CSM
  1.13 / 0.99 / 0.94; FGOALS-g3-5 1.47 / 1.48 / 1.49. Control runs are not published for EC-Earth3-ESM-1-1, CNRM-ESM2-1e,
  ICON-XPP-1-1, IPSL-CM7A and KACE-2-0-G.

### 2.7 Projections
Per model ensemble mean (and member range) of ΔGSAT vs 1850–1900 for each scenario; 2041–2060 and
2081–2100 means. Too few models for a meaningful multi-model distribution; reported model by model.
Every scenario run used ends in 2100, including the ACCESS-ESM1-6 `scen7-*` and `esm-scen7-*` versions
in this manifest (2022–2100). PolMIP runs are reported the same way; for `vl-cf` the series switches from
historical to the scenario in 2016, and its 2010s decade mean covers 2016–2019.

### 2.8 Comparison with CMIP6
Place each CMIP7 ECS/TCR on the CMIP6 distribution (H22), with AR6 assessed ranges. Lineage
predecessors present in the CMIP6 table are marked for context (CanESM5 → CanESM5-1, CanESM6-0-MR;
UKESM1-0-LL → UKESM1-3-LL; HadGEM3-GC31-LL/MM → UKCM2-0-LL / UKCM2a-0-HH; ACCESS-ESM1-5 → ACCESS-ESM1-6;
CNRM-ESM2-1 → CNRM-ESM2-1e; FGOALS-g3 → FGOALS-g3-5; MRI-ESM2-0 → MRI-ESM3-4; CAS-ESM2-0 → CAS-ESM2-1-CSM). With ≤ 9 CMIP7 models, no inferential test of a CMIP6→CMIP7 shift is
attempted.
- A CMIP7 model with no clear predecessor (not listed in `LINEAGE`) is still shown with its ECS and TCR,
  without a comparison, and is left out of the predecessor counts.
- Pairings are our judgement by model family, not an official lineage. The least certain is
  UKCM2a-0-HH ← HadGEM3-GC31-MM: HH is the high-resolution configuration, but CMIP6 HadGEM3-GC31-HH has
  no abrupt-4xCO2, so MM is the nearest relative with an ECS. CanESM6-0-MR is a substantially new model
  (CanAM6/GEM atmosphere, NEMO4.2) paired with CanESM5 p1 for context only.
- CanESM5-1 r1i1p2f1 is CanESM5.1-p2 ([Sigmond et al. 2023](https://doi.org/10.5194/gmd-16-6553-2023)),
  whose atmosphere was retuned to lower its effective climate sensitivity to 4.09 K (their value). The model
  is in the CMIP6 CVs as source_id `CanESM5-1` (release year 2022), and ESGF has CMIP6 output for it, including
  p2 abrupt-4xCO2. It is not in H22. So its lower ECS relative to CanESM5 dates from that CMIP6-era retuning,
  not from development for CMIP7. CanESM5 stays its predecessor here because CanESM5 is the CCCma model
  in the CMIP6 ensembles (H22, AR6). Our CMIP7 value agrees with Sigmond et al. to within 0.05 °C (see
  `outputs/lineage_pairs.csv`). The pairing uses CanESM5 r1i1p2f1, which is CanESM5.0-p2 and unrelated to
  CanESM5.1-p2 despite the shared label. Its ECS is within 0.03 °C of r1i1p1f1 (`outputs/cmip6_sensitivity.csv`).
- CAS-ESM2-1-CSM ← CAS-ESM2-0 is the one comparison that does not rest on our own global means, and is marked * in
  the figures and the report. The Pangeo archive has no `rsdt` or `rsut` for CAS-ESM2-0, and neither Zelinka v2.2 nor
  H22 gives an ECS. We use the global annual anomalies of
  [Fredriksen et al. (2023)](https://doi.org/10.1029/2023GL102916), copied to `reference/fredriksen2023/` (r1i1p1f1),
  with our Gregory fit and TCR definition (`outputs/cmip6_external_sensitivity.csv`): ECS 3.42 °C (5–95 % range
  3.36–3.50) and TCR 2.12 °C, against 3.51 and 2.04 °C in AR6 Table 7.SM.5. CAS-ESM2-1-CSM therefore counts as higher
  (3.71 °C, 3.65–3.77). Caveats:
  - The control correction is the authors' (a linear fit to the whole piControl), not §2.3. For the nine CMIP6 runs in
    `outputs/cmip6_sensitivity.csv`, their anomalies give ECS within 0.06 °C and TCR within 0.06 °C of our values.
  - The branch year is not known. The CMIP6 files give a default branch time (0 in both parent and child), which the
    anomalies take as control year 1. Recomputing from the same authors' annual means with branch years 1, 100, 200,
    300 and 400 gives ECS 3.38–3.48 °C, with no 5–95 % range above 3.57 °C, so "higher" does not depend on it. TCR
    is less certain (1.98–2.14 °C).
  - H22 notes that some CAS-ESM2-0 experiments were retracted, including `1pctCO2`. We have not established whether
    `abrupt-4xCO2` or `piControl` are affected.
- The other predecessor values are recomputed with the same code (`outputs/lineage_pairs.csv`).
- "Lower ECS" (headline) requires the two models' 5–95 % regression ranges not to overlap; the
  looser test (predecessor's central value outside the CMIP7 range) is the sensitivity. A missing
  predecessor is "untested". Both ranges are within-realisation regression ranges and exclude
  realisation-to-realisation ECS spread, so they understate the uncertainty of each difference.
- FGOALS-g3-5 (2.79 °C, 2.75–2.82) against FGOALS-g3 (2.88 °C, 2.82–2.94) is a borderline case: the two
  ranges overlap by 0.001 °C, so it counts as "no clear change" in the headline and "lower" in the looser
  test. FGOALS-g3 reproduces Zelinka v2.2 (2.87 °C) to 0.005 °C and AR6 TCR (1.54 °C) exactly.

### 2.9 CMIP6 historical warming (`scripts/cmip6_historical.py`, fig02b)
Descriptive counterpart to fig02 for CMIP6, from the H22 supporting data (Zenodo 6476375, sheets
`Historical` 1850–2014 and `SSP126/245/370/585` 2015–2100; 37 models, annual means).
- **What the series are.** Neither the Comment nor the Zenodo record states the member or the
  variable ("global mean surface temperature anomalies"). Each column is a single realisation, not an
  ensemble mean: interannual noise (SD of 1850–1950 first differences / √2) is 0.054–0.128 °C across
  models, including CanESM5 (0.080) and MIROC6 (0.115), which have ~50 members each; a 50-member mean
  would be ~0.012 °C (`outputs/cmip6_h22_checks.txt`).
  Which member is unknown. Treated as tas, consistent with the no-blending convention (§1.2).
- **Baseline.** H22 anomalies are relative to 1850–1899 (column means 1.4e-10). Re-baselined to
  1850–1900 to match the obs and CMIP7 rows; this shifts models by −0.0033 to +0.0074 °C.
- **Splice.** Historical ends in 2014, so both metrics need a scenario. Primary: SSP2-4.5 (the only
  sheet with all 37 models). Sensitivity: SSP1-2.6, SSP3-7.0, SSP5-8.5 where present (10 model × SSP
  gaps; 2–4 joins per model). The range across joins is the bar in fig02b. Spread in 2012–2021 warming:
  median 0.067 °C, max 0.150 °C (IPSL-CM6A-LR); in the 1980–2021 trend: median 0.020, max
  0.041 °C/decade. Forced differences between SSPs are small by 2021; most of this spread is chaotic
  divergence of the scenario branches after 2015, which decorrelates annual noise within a year or two
  even from a common initial state (the same effect seen in the CMIP7 per-member splices, §2.6). It
  therefore measures splice-choice sensitivity and says nothing about member identity. The 2014→2015 joins to SSP2-4.5 are within each
  model's own 1985–2014 year-to-year changes (|z| > 2 for 3 of 37, ~1.7 expected by chance), so a
  hist/SSP member mismatch is not detectable but cannot be excluded.
- **Read check.** The workbook's `CMIP6 MMM` "50th Percentile" columns equal the across-model *mean*
  of the SSP sheets to ≤ 7e-7 °C for 2015–2099 (SSP1-2.6, 2-4.5, 3-7.0; SSP5-8.5 differs by up to
  0.058, presumably a different model set). Its 5th/95th columns match no simple statistic of the 37
  columns (quantiles, min/max, mean ± 1.645 SD), so they are not used. This confirms the columns are
  read correctly; it is not an external validation of the series.
- **Descriptive only.** One member and no control run per model, so no σ_iv and no z-test or count
  of "too warm" models (user choice). Results (1850–1900 baseline): CMIP6 median 2012–2021 warming
  1.10 °C (5–95 % across models 0.85–1.71) vs obs 1.11 °C; median 1980–2021 trend 0.241 °C/decade
  (0.165–0.411) vs obs 0.191; 29 of 37 members exceed the observed median trend.
- **Predecessors.** CanESM5, UKESM1-0-LL, HadGEM3-GC31-LL and ACCESS-ESM1-5 are highlighted (§2.8
  pairings). HadGEM3-GC31-MM (UKCM2a-0-HH) is not in H22. Comparisons with CMIP7 mix one CMIP6
  member against CMIP7 member means, and CMIP6 vs CMIP7 historical forcing.
- Outputs: `outputs/cmip6_historical_metrics.csv` (obs row copied from `historical_metrics.csv`),
  `outputs/cmip6_splice_sensitivity.csv`, `outputs/cmip6_h22_checks.txt`.

### 2.10 Earth's energy imbalance (`scripts/eei.py`, fig07–fig08)
- Model EEI: net TOA flux N = rsdt − rsut − rlut (global, annual, W m⁻²) for every member of historical
  and esm-hist with all three variables, continued to 2024 with the scenario member used for GSAT
  (`splice_check.csv`, preference m > h > vl). Members without scenario radiation end in 2021.
- Control correction: the OLS line fitted to the full control N record (historical → piControl,
  esm-hist → esm-piControl; the member named as parent, else the first) is subtracted at each member's
  contemporaneous control years (§2.2 branch year). The correction is almost entirely a constant energy
  leak; per-model control means and slopes are in `outputs/eei_control.csv`. Models without published
  control radiation are not analysed. Sensitivities (`eei_sensitivity.csv`): control mean only, and a
  quadratic fit (relevant where the control N curves, e.g. CAS-ESM2-1-CSM). A leak that changes as the
  climate warms cannot be detected by any control-based correction.
- Observations as W m⁻² of Earth's surface (radius 6,371 km; Minière's own tables use a TOA area with
  +20 km, 0.6 % smaller values). Ocean heat records: rate = OLS slope of the annual 0–2000 m heat content
  over the window, plus 0.06 W m⁻² for the ocean below 2000 m from 1992 (zero before; von Schuckmann et
  al. 2023, ±0.03 taken as 1σ, the wider reading), divided by f_ocean = 0.89, the ocean share of Earth's
  heat gain for 1971–2020 and 2006–2020 in von Schuckmann et al. (2023). Sensitivity: 0.91 (AR6 SPM
  A.4.2). Wu: mean and SD over the 72 members; Minière: mean and SD over the products that cover the
  whole window (13 for 2005–2019, 7 for 2015–2024; the shading in fig07 is the product range).
- Estimators: models are compared with the ocean heat estimates through the OLS slope of their
  cumulative heat (annual-mean integral of N) over the same years, and with CERES through the window
  mean of N. The two differ by a few hundredths of a W m⁻² for 10–15-yr windows.
- Fixed windows, chosen before the comparison: 2005–2019 (the Hakuba window; Wu, Minière and Hakuba
  tested, CERES shown), 2015–2024 (Minière tested, CERES shown), and the change from 2005–2014 to
  2015–2024 (CERES and Minière tested). The change cancels both a constant model leak and the CERES
  anchor. fig07 shows centred 10-yr running rates for description only.
- Test: z = (model ensemble mean − estimate) / σ, σ² = σ_obs² + σ_iv²(1 + 1/n), with σ_iv the SD of the
  same statistic over overlapping windows of the control run's residual about its linear fit (all
  analysed models have a control by construction). σ_obs: member/product SD (Wu, Minière), the published
  5–95 % / 3.29 (Hakuba), zero for the CERES change (instrument stability uncertainty not included).
  A model is "lower" or "higher" only if |z| > 1.645 in the same direction against every tested
  estimate for that window; otherwise it is consistent with at least one.
  The report also gives the count against the CERES change alone, since CERES and Minière disagree on
  the 2005–2014 to 2015–2024 increase and the "every estimate" rule hides that.
- Validation: Minière OLS rates reproduce their published trend table (FIG4) to 0.0001 W m⁻² for 2005–2020
  and 1960–2020 under both masks (e.g. 0.5741 native domain, 0.5417 reference mask, TOA area). Wu: our
  20-yr rate converted with their conventions (+0.07, ÷ 0.90) is 0.772–0.780 W m⁻² depending on the window
  ends, against their 0.775 for 2000–2020. CERES 2001–2024 trend 0.447 W m⁻² per decade (Mauritsen et al.
  2025: 0.45). Model side: the control-corrected ensemble-mean N averages −0.11 to +0.02 W m⁻² over
  1850–1900 across the 13 model ensembles. UKESM1-3-LL, the one model with both controls, has similar
  piControl and esm-piControl means (0.098 and 0.087 W m⁻²).
- Members reaching 2024: only members with a scenario join have 2022–2024, so some 2015–2024 and change
  statistics rest on fewer members than the 2005–2019 ones (UKCM2-0-LL 5 of 21, UKESM1-3-LL historical
  1 of 6, UKCM2a-0-HH 2 of 3); the report table gives n per window where it differs.
- Largest leak: FGOALS-g3-5, whose piControl net flux averages 1.91 W m⁻² (`eei_control.csv`). The
  quadratic control fit raises its 2005–2019 and 2015–2024 values by 0.07 W m⁻² (the change between
  them by less than 0.01), the largest quadratic-fit shift of any model in `eei_sensitivity.csv`.

### 2.11 CO2 of the emissions-driven runs against the prescribed concentrations (`scripts/figures_co2.py`, fig09)

Annual global-mean CO2 (ppm) from `outputs/cmip7_co2` (§ `export_co2.py`: `co2mass` converted at 7.802e12 kg ppm⁻¹ where
published, else the area-weighted near-surface `co2`; CNRM-ESM2-1e labels its `co2` 1e-6 but stores mol/mol, so it is
multiplied by 1e6), each `esm-scen7-<s>` member joined to its `esm-hist` parent
member through `splice_check.csv` (2021/2022), with `-ext` runs appended as for temperature. The reference is the CMIP7
prescribed concentration used by the concentration-driven runs: input4MIPs annual global-mean `co2` (grid `gm`) of
`CR-CMIP-1-0-0` to 2021, then the latest release of `CR-<scenario>` (2022–2100, `1-1-0`) and `CR-<scenario>-ext`
(2101 onward), downloaded and sha256-verified by `scripts/acquire_prescribed_co2.py`. The model-minus-prescribed
ensemble-mean difference in 2021, 2050, 2100, 2150 and 2200 is in `outputs/co2_esm_vs_prescribed.csv`. Descriptive only:
no test is applied. fig09 draws the historical period (to 2021) in black, using every exported `esm-hist` member, and
also shows models that have no `esm-scen7` run yet; the CSV covers only the joined scenario runs. Model mass-based and near-surface CO2 are not strictly the same quantity.

## 3. Caveats
- Early and non-random sample: CMIP7 holdings are dominated by UK, Canadian and Australian centres;
  CMIP7 ensemble statistics are not representative of the eventual CMIP7 ensemble.
- 150-yr Gregory ECS is an *effective* sensitivity and underestimates the long-run equilibrium for
  models with a strong pattern effect.
- No blending/masking correction (see 1.2); the omitted effect would, if anything, reduce
  apparent model warm bias.
- The consistency test assumes model internal variability is realistic; using member spread from
  esm-hist includes carbon-cycle variability. With fewer than 5 members (UKCM2a-0-HH, CAS-ESM2-1-CSM),
  σ_iv comes from the control alone, and the test is sensitive to that choice. With 5–8 members
  (UKESM1-3-LL, the 5 UKCM2-0-LL members that reach 2024) the member spread is itself uncertain, which
  is why the larger of the two estimates is used (§2.6).
- CMIP7 historical forcing (CMIP7 forcing datasets, ending 2021) differs from CMIP6; differences
  between a CMIP7 model and its CMIP6 predecessor combine model and forcing changes.
- esm-hist runs simulate their own CO₂; part of any esm-hist vs historical difference is CO₂, not
  climate response.

### 2.12 Unstructured-grid models (`scripts/acquire_global_means.py`)

AWI-ESM3-4-2-veg-HR (radiation, `g122`) and IPSL-CM7A (`g243`) publish on unstructured grids (one `cell`
dimension; `latitude`, `longitude`, `vertices_latitude`, `vertices_longitude`). The weights are `areacella` where
available (§1.1). The fallback is cell areas computed from the vertex polygons: each cell is fanned into triangles
from its centre and summed with the Van Oosterom-Strackee solid-angle formula (repeated padding vertices add zero).
The file is rejected unless these areas sum to the sphere (4π) within 0.1% (observed: AWI 0.99998, IPSL 1.00000).
The AWI `g122` datasets reduced before 2026-12-27 use polygon areas. For one `rlut` file (12 months), `areacella`
weights give a mean lower by 0.0012–0.0016 W m⁻². AWI `tas` is on a regular lon-lat grid (`g129`).

IPSL-CM7A also publishes a regular lon-lat copy of each field (grid `g245`, alongside the native unstructured `g243`).
Where a dataset exists on both, `cmiplib.dskey` uses the `g245` copy (weights from `lat_bnds`). For the historical `tas`,
`rsdt`, `rsut` and `rlut` the two reductions agree to better than 3e-7 in native units (every monthly value, historical and 1pctCO2), which validates the polygon-area method
on a real grid.

## 4. Citation / data availability (CMIP7 requirements)
No CMIP7 DOIs had been minted as of the guidance page (2026-09-23). Datasets are cited by DRS id and
version (`inventory/manifest_2026-12-21.csv`); a source/institution/version table will be generated
into `outputs/cmip7_dataset_table.csv`. Licence: per-dataset global attribute (CC-BY-4.0 for all files
inspected). Acknowledgement text per the CMIP7 guidance to be included in any publication.
