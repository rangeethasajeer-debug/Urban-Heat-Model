# Urban Heat Model

A reproducible machine-learning pipeline that predicts **summer land surface temperature (LST) on a 30 m grid for Kitchener, Ontario**, and summarises it to city blocks so planners can find the hottest areas.

This repo holds **ML-1, the core heat model** (Jira [UHM-6](https://rangeethasajeer.atlassian.net/browse/UHM-6)), built during UHM Sprint 1 (Dec 7 – Dec 18, 2026) as part of an Agile Software Prototype class project.

> **Sprint goal:** Enable municipal users to select a city or ward and inspect a validated land surface temperature map to identify the hottest blocks for further assessment.

## What it does

1. Pulls Landsat 8/9 thermal and Sentinel-2 imagery for June–August summers from Google Earth Engine
2. Masks clouds, converts Landsat `ST_B10` to °C and builds a median LST target on a 30 m template grid (EPSG:26917)
3. Adds features on the same grid: NDVI, NDBI, impervious %, land cover, canopy %, building cover %, elevation and surface height
4. Freezes all layers into one version-tagged feature table (`data/snapshot_<tag>.parquet`)
5. Trains an NDVI-only baseline and a Random Forest with spatial block cross-validation (1 km blocks, 5 folds)
6. Reports RMSE, MAE and R² on held-out blocks, feature importance and a residual map
7. Aggregates predictions to blocks and exports GeoParquet and GeoJSON (EPSG:4326)

## Repository layout

```
urban-heat-model/
  config.yaml                     # all settings: study area, years, cloud %, grid, CRS, seed, folds
  requirements.txt                # direct dependencies
  requirements.lock.txt           # exact versions used for runs
  ml1_core_heat_model.ipynb       # calls the modules and shows results
  src/ml1/
    config.py  aoi.py  gee_collections.py        # setup, study area, acquisition
    lst.py  s2_indices.py                        # LST target, template grid, Sentinel-2 indices
    landcover.py  terrain.py  canopy.py
    buildings.py  stack.py                       # other features, snapshot table
    cv.py  models.py  sample.py                  # spatial CV, baseline, RF/XGBoost, synthetic sample
    evaluate.py  plots.py  aggregate.py
    export.py                                    # importance, residuals, block export
    pipeline.py                                  # one run from the snapshot to the block files
  notebooks/ml1_sections_7_9_modelling.ipynb   # modelling sections 7-9 (Member 4)
  pytest.ini                      # pythonpath = src, testpaths = tests
  tests/                          # pytest checks for every module
  scripts/                        # sample fixture, modelling run and run comparison scripts
  fixtures/sample_cells.parquet   # fake 2,000-cell table in the final schema
  reports/                        # run_<tag>.json per run
  DATA_DICTIONARY.md              # source, date, resolution, CRS, licence for every input
```

Raw downloads, GeoTIFFs, snapshots and outputs are **not** stored in git. They live in the team's shared drive; paths and snapshot tags are recorded in `DATA_DICTIONARY.md`.

## Getting started

Requires Python 3.11 and a noncommercial Google Earth Engine Cloud project.

```bash
git clone https://github.com/rangeethasajeer-debug/Urban-Heat-Model.git
cd urban-heat-model

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.lock.txt   # exact versions, for reproducible runs

nbstripout --install               # strips notebook outputs on commit
earthengine authenticate
```

Set your own Earth Engine project ID (never hard-code it):

```bash
export EE_PROJECT=<your-cloud-project-id>     # Windows: set EE_PROJECT=...
```

Check the setup:

```bash
python -c "import ee; ee.Initialize(project='$EE_PROJECT'); print('Earth Engine OK')"
pytest
```

Then open `ml1_core_heat_model.ipynb` and run it top to bottom.

## Configuration

Every setting comes from `config.yaml`; no paths, dates or project IDs are hard-coded.

| Setting | Value |
|---|---|
| Study area | City of Kitchener, boundary buffered 500 m |
| Date window | June–August, 2022–2025 |
| Cloud threshold | set in `config.yaml` |
| Grid | 30 m, EPSG:26917, aligned to the Landsat pixel grid |
| Cross-validation | 1 km spatial blocks, 5 folds |
| Random seed | fixed in `config.yaml` |

## Team and ownership

| Member | Role | Modules | Jira |
|---|---|---|---|
| Rangeetha | Setup, acquisition, notebook integrator | `config.py`, `aoi.py`, `gee_collections.py`, notebook | T-01 (UHM-45), T-30 (UHM-74) |
| Carlos | LST target and Sentinel-2 indices | `lst.py`, `s2_indices.py` | T-02 (UHM-46) |
| Senay | Other features and snapshot table | `landcover.py`, `terrain.py`, `canopy.py`, `buildings.py`, `stack.py` | T-03 (UHM-47) |
| Alamir | Modelling and metrics | `cv.py`, `models.py` | T-04 (UHM-48), T-05 (UHM-49) |
| Zeynep | Evaluation report, aggregation, export, docs | `evaluate.py`, `plots.py`, `aggregate.py`, `export.py`, `DATA_DICTIONARY.md` | T-06 (UHM-50), T-31 (UHM-75), T-32 (UHM-76) |

## Contributing

- **Branches:** `feature/UHM-<id>-<short-name>`, e.g. `feature/UHM-46-lst-mask`
- **Commits:** start with the Jira key, e.g. `UHM-46 add mask_landsat`
- **Pull requests:** one module or function per PR, linked to its Jira subtask; one teammate approves before merge
- **Review pairs:** 2 → 4, 3 → 5, 4 → 2, 5 → 3; Member 1 reviews changes to config, contracts or the template grid
- **Notebook:** any member can edit the `.ipynb`; outputs are stripped before commit. Keep each PR to the cells of one part and say which cells changed
- **Done:** function matches its contract, docstring written, tests pass, reviewed, merged, then the Jira subtask moves to Done

## Run the pipeline

```bash
python scripts/run_ml1_modelling.py --out-dir runs/a            # frozen snapshot
python scripts/run_ml1_modelling.py --out-dir runs/s --fixture --fast   # sample table, smoke test only
```

`ml1_core_heat_model.ipynb` is the official notebook: with a frozen snapshot it needs no Earth Engine, and *Restart and run all* repeats the run and shows the results. The notebooks in `notebooks/` are members' working notebooks.

The run folder gets the run report (`reports/run_<tag>.json`), out-of-fold and full-grid predictions, residual and prediction maps, feature importance and the block files (`outputs/`). The notebook uses the same code (`ml1.pipeline.run_pipeline`).

A snapshot run needs `data/snapshot_<tag>.parquet` and `.json` and the dissemination area Shapefile named under `blocks` in `config.yaml` (Statistics Canada boundary file `lda_000b21a_e`, with its `.shx`, `.dbf` and `.prj`). Blocks with no predicted cell are dropped; `coverage_pct` and `partial` mark blocks only partly covered. Sample runs use 1 km squares.

## Modelling (Member 4)

Files: `src/ml1/cv.py`, `src/ml1/models.py`, `src/ml1/sample.py` (synthetic placeholder), `tests/test_modelling.py`,
`notebooks/ml1_sections_7_9_modelling.ipynb` (drop-in sections 7-9). Jira: T-04 (UHM-48), T-05 (UHM-49).

### Use
```python
from ml1 import cv, models
df = cv.assign_folds(df, block_m=1000, n_folds=5, seed=42)         # adds block_id, fold
base = models.cross_validate(df, "baseline")                        # NDVI-only linear
rf   = models.cross_validate(df, "rf",  param_grid=models.RF_GRID)  # tuned inside each training split
xgb  = models.cross_validate(df, "xgb", param_grid=models.XGB_GRID)
models.compare({"baseline": base, "rf": rf, "xgb": xgb})
```
All models are scored on the same cells (target and every feature present). `cross_validate(..., return_oof=True)` also returns out-of-fold predictions (for Zeynep's residuals).
`models.metrics_report(results)` gives the JSON structure proposed for `reports/run_<tag>.json`.

### Needs from others
- Rangeetha: real `data/snapshot_<tag>.parquet` (Wed Dec 9, noon) and the `load_config` key names for block size, folds and seed
  (`cv.settings` accepts `block_size_m`/`block_m`, `folds`/`n_folds`, `seed`, else defaults 1000 m, 5, 42).
- Zeynep: confirm the metrics format and that she can use the out-of-fold predictions.
- Until the snapshot arrives, all numbers come from synthetic data and are not results.

Run tests: `python -m pytest -q` (needs pandas, scikit-learn, xgboost, pyarrow).

## Outputs

- `reports/run_<tag>.json`: dataset tag, model version, parameters, time and metrics for each run
- `outputs/lst_blocks.parquet` and `outputs/lst_blocks.geojson` (EPSG:4326): `block_id`, `lst_mean_c`, `lst_max_c`, `lst_p90_c`, `n_cells`

## Known limits

- Predicts **surface** temperature, not air temperature
- Landsat passes over at about 11 a.m. local time, so values reflect late-morning conditions
- Landsat thermal data is collected at about 100 m and resampled to 30 m; the 30 m grid does not add true thermal detail
- Results cover June–August only

## Data sources

Landsat 8/9 Collection 2 Level-2 (USGS), Sentinel-2 SR Harmonized (Copernicus/ESA), ESA WorldCover, NRCan HRDEM, City of Kitchener open data (boundaries, canopy, building footprints). Full citations and licences are in `DATA_DICTIONARY.md`.
