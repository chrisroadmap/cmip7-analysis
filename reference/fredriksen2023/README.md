# CMIP6 anomalies from Fredriksen et al. (2023)

Global annual-mean anomalies of `tas`, `rlut`, `rsut` and `rsdt` for CAS-ESM2-0 r1i1p1f1 (abrupt-4xCO2, piControl and
1pctCO2), copied unchanged from `Processed_data/Global_annual_anomalies/CAS-ESM2-0/` in
https://github.com/Hegebf/CMIP6-forcing, commit `576f0882fa71b6c4dd1e100247c009a1cb84bd14` (MIT licence, see `LICENSE`).

Cite: Fredriksen, H.-B. et al. (2023), 21st century scenario forcing increases more for CMIP6 than CMIP5 models,
Geophysical Research Letters, https://doi.org/10.1029/2023GL102916.

Used in `scripts/sensitivity.py` as the CMIP6 predecessor of CAS-ESM2-1-CSM, because the Pangeo archive has no `rsdt` or
`rsut` for this model. The anomalies were computed by the authors, not by this repository, and some CAS-ESM2-0
experiments, including 1pctCO2, were retracted. See METHODS.md section 2.8.
