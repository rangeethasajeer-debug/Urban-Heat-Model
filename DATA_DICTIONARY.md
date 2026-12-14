# ML-1 Data Dictionary

## 1. Project Overview

- Project: Urban Heat Model
- Team: Group 6
- Author: Zeynep Ozdemir
- Jira Task: UHM-75 (T-31)
- User Story: US-05
- Sprint: Sprint 1
- Status: Final results recorded; source metadata completed from the files, Earth Engine and official pages. One known gap (HRDEM survey dates and product) and the team agreement are listed in section 9
- Last updated: December 14, 2026

This document describes the input datasets, variables, sources, spatial resolution, coordinate systems, licences and storage locations used in the ML-1 Urban Heat Model.

## 2. Project Configuration

| Property | Value |
|---|---|
| Study area | City of Kitchener, Ontario |
| Study years | 2022–2025 |
| Study months | June, July, August |
| Boundary buffer | 500 m |
| Analysis resolution | 30 m |
| Analysis CRS | EPSG:26917 |
| Export CRS | EPSG:4326 |
| Target variable | lst_c |
| Snapshot tag | 20261210-v1 |
| Cloud threshold | 20% (recorded in the frozen snapshot configuration) |
| Snapshot creation time | 2026-12-11T00:49:22+00:00 (UTC) |
| Snapshot Git commit | `978f32132af7a1dd0f1fd4fb33ad0d90cf325957` |
| Omitted features | None |

## 3. Input Datasets

### 3.1 Kitchener Municipal Boundary

- Source: City of Kitchener GeoHub
- Dataset: Municipal Boundary
- Date: published 2018-09-17, item last modified 2026-12-09 (City of Kitchener record); project copy saved 2026-12-08
- Resolution: Vector polygons
- Source CRS: EPSG:4326 (verified in the supplied file)
- Analysis CRS: EPSG:26917
- Licence: Open Government Licence - The Corporation of the City of Kitchener, version 1.0
- Citation: City of Kitchener, Municipal_Boundary. Contains information licensed under the Open Government Licence - The Corporation of the City of Kitchener.
- Local path: `data/raw/kitchener_boundary.geojson`
- Shared-drive path: `General/data/raw/kitchener_boundary.geojson` (visible SharePoint folder); T-01 handover also references `ML-1/kitchener_boundary.geojson`
- Filter field: LTIER
- Filter value: CITY OF KITCHENER
- Buffer: 500 metres

Source: https://open-kitchenergis.opendata.arcgis.com/

Record: https://www.arcgis.com/home/item.html?id=2840815b1dff4989b8c8513541a00b49

Licence: https://www.kitchener.ca/en/council-and-city-administration/open-data-licence.aspx (records and licence accessed 2026-12-14; this applies to 3.5 and 3.7 too)

### 3.2 Landsat 8/9

- Provider: USGS
- Platform: Google Earth Engine
- Product: Collection 2, Tier 1, Level 2
- Study period: June–August, 2022–2025
- Scene count: 26 (2022: 7, 2023: 9, 2024: 6, 2025: 4), cloud cover 20% or less
- Acquisition dates: 2022-06-13 to 2025-08-09; each scene is listed in `reports/scenes_landsat.csv`
- Thermal resolution: 100 m, resampled to 30 m
- Source CRS: EPSG:32617 (all 26 scenes, Earth Engine metadata)
- Analysis CRS: EPSG:26917
- Licence: Public domain
- Bands: ST_B10, QA_PIXEL
- Output variable: lst_c
- Processed input: `template_30m.tif` (30 m; recorded in the snapshot manifest)
- Shared-drive path: `ML-1/scenes_landsat.csv`

Earth Engine collection IDs:

- LANDSAT/LC08/C02/T1_L2
- LANDSAT/LC09/C02/T1_L2

References:

- https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC08_C02_T1_L2
- https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC09_C02_T1_L2

Attribution: Landsat data courtesy of the U.S. Geological Survey.

### 3.3 Sentinel-2

- Provider: Copernicus / ESA
- Platform: Google Earth Engine
- Product: Harmonized Surface Reflectance
- Collection: COPERNICUS/S2_SR_HARMONIZED
- Study period: June–August, 2022–2025
- Scene count: 86 (2022: 22, 2023: 20, 2024: 13, 2025: 31), cloud cover 20% or less
- Acquisition dates: 2022-06-03 to 2025-08-31; each scene is listed in `reports/scenes_sentinel2.csv`
- Resolution: 10 m and 20 m for selected bands
- Source CRS: EPSG:32617 (all 86 scenes, Earth Engine metadata)
- Analysis CRS: EPSG:26917
- Licence: Copernicus Sentinel Data Terms
- Bands: B2, B3, B4, B8, B11, SCL
- Output variables: ndvi, ndbi
- Processed input: `s2_indices_30m.tif` (30 m; recorded in the snapshot manifest)
- Shared-drive path: `ML-1/scenes_sentinel2.csv`

Reference: https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED

Required attribution:

Contains modified Copernicus Sentinel data 2022–2025

### 3.4 ESA WorldCover

- Provider: ESA WorldCover Consortium
- Collection: ESA/WorldCover/v200
- Reference year: 2021
- Resolution: 10 m
- Source CRS: EPSG:4326 (Earth Engine metadata)
- Analysis CRS: EPSG:26917
- Licence: CC BY 4.0
- Output variables: landcover, impervious_pct
- Processed layers: Included in `senay_features_30m.tif`
- Processed WorldCover file: `General/data/worldcover_30m.tif` on SharePoint
- Original source: read from the Earth Engine collection above; no separate original file is kept

Citation: Zanaga et al. (2022). ESA WorldCover 10 m 2021 v200.

https://doi.org/10.5281/zenodo.7254221

### 3.5 Tree Canopy

- Source: City of Kitchener open data, `Tree_Canopy_2019`
- Reference year: 2019, derived from 2019 lidar (attribute `SOURCE`: "Uni-Vermont from 2019 lidar")
- Date: published 2025-01-29, item last modified 2026-08-18
- Resolution: Vector polygons
- Source CRS: EPSG:26917 (verified in the supplied file)
- Analysis CRS: EPSG:26917
- Licence: Open Government Licence - The Corporation of the City of Kitchener, version 1.0
- Citation: City of Kitchener, Tree_Canopy_2019. Contains information licensed under the Open Government Licence - The Corporation of the City of Kitchener.
- Output variable: canopy_pct
- Processed layer: Included in `senay_features_30m.tif`
- Local path: `data/raw/Tree_Canopy_2019.gpkg`
- Shared-drive path: `General/data/raw/Tree_Canopy_2019.gpkg`
- Attribute fields: SOURCE, CREATE_DATE
- Coverage: City limits; missing values in the outer buffer are retained
- Known gap: the file used stops at northing 4,806,702 m (EPSG:26917). The 63,571 city cells south of it (41.4%) have `canopy_pct` = 0 instead of missing, including 20,136 that WorldCover classes as tree cover. Not yet checked whether the source layer or the download ends there

Record: https://www.arcgis.com/home/item.html?id=4ec13ed73f0445399e7aba79c8d97310

### 3.6 High Resolution Digital Elevation Model

- Dataset: HRDEM
- Provider: Natural Resources Canada (NRCan)
- Date: not recorded. The supplied files carry no survey date; lidar projects that NRCan's catalogue lists over Kitchener are dated 2014 to 2025
- Resolution: Approximately 1 m (supplied DSM and DTM pixel size: 1.0 × 1.0001552329687136 m)
- Source CRS: EPSG:3979 (verified in both supplied rasters)
- Analysis CRS: EPSG:26917
- Licence: Open Government Licence - Canada
- Citation: Natural Resources Canada, High Resolution Digital Elevation Model (HRDEM), CanElevation Series. Contains information licensed under the Open Government Licence - Canada.
- Output variables: elevation_m, surface_height_m
- Processed layers: Included in `senay_features_30m.tif`
- Local DSM path: `data/raw/hrdem_dsm.tif`
- Local DTM path: `data/raw/hrdem_dtm.tif`
- Shared-drive files: `General/data/raw/hrdem_dsm.tif` and `General/data/raw/hrdem_dtm.tif`
- Raster metadata: AREA_OR_POINT = Area

Records (accessed 2026-12-14): https://open.canada.ca/data/en/dataset/957782bf-847c-4644-a757-e383c0057995 (HRDEM) and https://open.canada.ca/data/en/dataset/0fe65119-e96e-4a57-8bfe-9d9245fba06b (HRDEM Mosaic). Which of the two the files were cut from is not recorded (known gap; Member 3 downloaded the files). The model uses the processed layers and the snapshot, so results do not depend on this.

### 3.7 Building Footprints

- Source: City of Kitchener open data, `Building_Outlines`
- Date: published 2019-01-22 and updated continuously; the project copy holds records created up to 2026-12-08
- Source date of first record: 2022-03-30
- Resolution: Vector polygons
- Source CRS: EPSG:26917 (verified)
- Analysis CRS: EPSG:26917
- Licence: Open Government Licence - The Corporation of the City of Kitchener, version 1.0
- Citation: City of Kitchener, Building_Outlines. Contains information licensed under the Open Government Licence - The Corporation of the City of Kitchener.
- Output variable: building_pct
- Processed layer: Included in `senay_features_30m.tif`
- Local path: `data/raw/Building_Outlines.gpkg`
- Original shared-drive path: `General/data/raw/Building_Outlines.gpkg`
- Coverage: City limits; missing values in the outer buffer are retained

Record: https://www.arcgis.com/home/item.html?id=df9500c5a9224d0bbee271e4baa4b858

### 3.8 Aggregation Boundaries

- Unit: Dissemination areas
- Source: Statistics Canada, Dissemination Area Boundary Files, 2021 Census, catalogue 92-169-X, cartographic boundary file `lda_000b21a_e`
- Date: released 2021-11-17 (2021 Census geography)
- Resolution: Vector polygons, all of Canada
- Source CRS: EPSG:3347
- Analysis CRS: EPSG:26917
- Export CRS: EPSG:4326
- ID column: `DAUID`, written to the outputs as `block_id`
- Licence: Statistics Canada Open Licence
- Required notice on derived products: Adapted from Statistics Canada, Dissemination Area Boundary Files (92-169-X), 2021 Census. This does not constitute an endorsement by Statistics Canada of this product.
- Local path: `data/raw/dissemination_areas/lda_000b21a_e.shp` (with `.shx`, `.dbf`, `.prj`)
- Shared-drive path: `General/data/raw/dissemination_areas/`

Rule: only the areas around the study area are read. Areas with no predicted cell are dropped (181). `coverage_pct` is the share of an area covered by predicted cells, and `partial` marks areas under 90% (17). The final output has 337 areas holding 153,645 predicted cells.

Records (accessed 2026-12-14): https://www150.statcan.gc.ca/n1/en/catalogue/92-169-X and https://www.statcan.gc.ca/en/terms-conditions/open-licence

## 4. Feature Table Schema

Each row represents one 30 m grid cell. The frozen snapshot contains 12 columns: three identifier and coordinate columns, one target and eight environmental features. The data types below are recorded in the snapshot manifest. `Int16` is a nullable integer type.

| Column | Data Type | Unit | Description |
|---|---|---|---|
| cell_id | `string` | N/A | Unique grid cell identifier |
| x | `float64` | m | Cell centre easting (EPSG:26917) |
| y | `float64` | m | Cell centre northing (EPSG:26917) |
| lst_c | `float64` | °C | Observed land surface temperature |
| ndvi | `float32` | -1 to 1 | Normalized Difference Vegetation Index |
| ndbi | `float32` | -1 to 1 | Normalized Difference Built-up Index |
| impervious_pct | `float32` | % | Impervious surface coverage |
| canopy_pct | `float32` | % | Tree canopy coverage |
| landcover | `Int16` | Class code | WorldCover land cover category |
| elevation_m | `float32` | m | Ground elevation |
| surface_height_m | `float32` | m | Surface height (DSM minus DTM) |
| building_pct | `float32` | % | Building coverage |

## 5. Output Schemas

Block summary (`lst_blocks.parquet` and `.geojson`):

| Column | Unit | Description |
|---|---|---|
| block_id | N/A | Dissemination area identifier (`DAUID`) |
| lst_mean_c | °C | Mean predicted surface temperature |
| lst_max_c | °C | Maximum predicted surface temperature |
| lst_p90_c | °C | 90th percentile predicted temperature |
| n_cells | Count | Grid cells with predictions in the area |
| coverage_pct | % | Share of the area covered by those cells |
| partial | True/False | Coverage under 90% |
| run_tag | N/A | Snapshot tag the values come from |
| geometry | Polygon geometry | Area shape in EPSG:4326 |

Other files of a run:

| File | Columns |
|---|---|
| `predictions_grid.parquet` | cell_id, x, y, lst_pred_c (final model; empty where a feature is missing) |
| `predictions_oof.parquet` | cell_id, fold, block_id (the 1 km cross-validation block, not a dissemination area), lst_c, pred_baseline, pred_rf, residual_c |
| `feature_importance.csv` | feature, importance_mean, importance_std (rise in RMSE, °C) |
| `run_<tag>.json` | metrics, parameters, versions, target check, omitted layers, block counts |

## 6. Project File Locations

| File | Local Path | Shared-drive location |
|---|---|---|
| Template grid / LST input | `data/template_30m.tif` | `General/data/template_30m.tif` |
| Sentinel-2 indices | `data/s2_indices_30m.tif` | `General/data/s2_indices_30m.tif` |
| Municipal boundary | `data/raw/kitchener_boundary.geojson` | `General/data/raw/kitchener_boundary.geojson` |
| Tree canopy | `data/raw/Tree_Canopy_2019.gpkg` | `General/data/raw/Tree_Canopy_2019.gpkg` |
| Building footprints | `data/raw/Building_Outlines.gpkg` | `General/data/raw/Building_Outlines.gpkg` |
| HRDEM DSM | `data/raw/hrdem_dsm.tif` | `General/data/raw/hrdem_dsm.tif` |
| HRDEM DTM | `data/raw/hrdem_dtm.tif` | `General/data/raw/hrdem_dtm.tif` |
| Dissemination areas | `data/raw/dissemination_areas/lda_000b21a_e.*` | `General/data/raw/dissemination_areas/` |
| Processed WorldCover | `data/worldcover_30m.tif` | `General/data/worldcover_30m.tif` |
| Synthetic sample | `fixtures/sample_cells.parquet` | Git repository fixture (synthetic only) |
| Feature snapshot | `data/snapshot_20261210-v1.parquet` | `General/data/snapshot_20261210-v1.parquet` |
| Snapshot manifest | `data/snapshot_20261210-v1.json` | `General/data/snapshot_20261210-v1.json` |
| Senay's six processed feature layers | `data/senay_features_30m.tif` | `General/data/senay_features_30m.tif` |
| Final outputs (maps, predictions, importance, blocks) | `outputs/` from the notebook, or `<out-dir>/outputs/` from the script | `runs/final_a/outputs/`, uploaded 2026-12-14 |
| Final run report | `reports/run_20261210-v1.json` | `runs/final_a/reports/`, uploaded 2026-12-14 |
| Two-run evidence and results summary | `evidence/` | `evidence/`, uploaded 2026-12-14 |

Snapshot tag: `20261210-v1`.

The relative SharePoint locations under `General/data` were confirmed from the visible folder listings. The shared drive is the team's private SharePoint; its link is not kept in this repository. Ask a team member for access or for a file. The T-01 handover also identifies the shared `ML-1` folder for the boundary and scene lists; the scene lists were not visible in the checked folders.

Raw data, snapshots and generated outputs are not committed to Git.

### 6.1 Frozen Snapshot Input Files

The snapshot manifest records these four input files, their sizes and SHA-256 hashes. These values identify the inputs used to create the snapshot. All four files and the snapshot were checked against these hashes on 2026-12-14 and match.

| Manifest input | Filename | Size (bytes) | SHA-256 (recorded) |
|---|---|---:|---|
| template_lst | `template_30m.tif` | 516,836 | `7a136aac30ef76747012688a61f4e1fe27dee86093f47656d876f3773845e19f` |
| s2_indices | `s2_indices_30m.tif` | 2,477,050 | `f6c15e96c52f756505c2bf994e16e889b54ce9e5681b40a47e6cd5b32776fbe7` |
| senay_features | `senay_features_30m.tif` | 3,164,463 | `ca1e44d71db1520651479386061775b182d56e56a500f16e7c52f5c894865da1` |
| study_area_boundary | `kitchener_boundary.geojson` | 988,869 | `ac260c0520ef738f613a7c8dbf451beb315bce0a7823d0c5138e949ff44f48fb` |

Source: `data/snapshot_20261210-v1.json` (snapshot manifest). Dataset dates and licences are in section 3.

## 7. Data Quality Requirements and Snapshot Verification

- Cell identifiers must be unique.
- Percentage variables must range from 0 to 100.
- Missing values must be recorded.
- All model features must align to the 30 m grid.
- All omitted input layers must be documented.
- Output geographical files must use EPSG:4326.
- Synthetic sample data must not be reported as real model results.

### 7.1 Verified Snapshot Results

The real snapshot was loaded and its size, unique cell IDs, missing values and SHA-256 hash were checked.

| Check | Result |
|---|---|
| Snapshot tag | 20261210-v1 |
| Total cells | 186,675 |
| Total columns | 12 |
| Environmental features | 8 (none omitted) |
| Unique cell IDs | Yes |
| Cells with observed LST | 186,485 |
| Missing lst_c values | 190 (0.10%) |
| Missing canopy_pct values | 33,030 (17.69%) |
| Missing building_pct values | 33,030 (17.69%) |
| Missing values in other environmental features, IDs and coordinates | 0 (0%) |
| Complete cells for training | 153,621 (82.29%) |
| Excluded from complete-case training | 33,054 (17.71%) |
| Snapshot SHA-256 comparison | Matched the manifest |

SHA-256 of `snapshot_20261210-v1.parquet`:

`db6fff67f51beaf9d1315899af98999963ff08c00ff7700b1a971459d04d02f9`

The missing-value counts can overlap because one cell can have more than one missing value. The original snapshot is kept unchanged and incomplete rows are excluded only when preparing complete-case training data. A missing canopy or building value must not be replaced with zero.

The canopy and building gaps are in the 500 m buffer outside the city limits, where the city data does not provide coverage. The canopy file also has no data for the south of the city, where the value is 0 rather than missing (section 3.5). The snapshot contains 124 more cells than the 186,551-cell template because the snapshot uses the exact boundary and the template a boundary simplified by up to 10 m.

Of the 190 cells without LST, 153 lie between those two outlines and never had a value, and 37 had no clear observation. Decision (2026-12-14): keep tag `20261210-v1` and document the 153 cells.

### 7.2 Rebuild from the sources

On 2026-12-14 the notebook was run with the snapshot tag cleared, from the raw files and Earth Engine. `template_30m.tif`, `s2_indices_30m.tif` and `senay_features_30m.tif` came out byte-identical to the manifest, and the rebuilt feature table equals the frozen snapshot. The WorldCover export was not repeated; the existing file was used.

### 7.3 Final results

Code `c093883`. 1 km spatial blocks, 5 folds, random seed 42; both models scored on the same 153,621 cells.

| Model | RMSE (°C) | MAE (°C) | R² |
|---|---|---|---|
| NDVI-only linear baseline | 2.87 | 2.32 | 0.45 |
| Random Forest | 1.82 | 1.42 | 0.78 |

Random Forest parameters (`model.rf_params` in `config.yaml`): 400 trees, maximum depth 12, minimum 1 sample per leaf, half the features per split. They were chosen by tuning inside each fold (leaf size 1 in three folds, 5 in two; the rest the same in all five). Tuned inside the folds the RMSE was also 1.82 °C, which is the unbiased figure.

Target: RMSE of 2.0 °C or less on held-out blocks, and lower than the baseline. Met. The target is proposed, not agreed by the team, and was set after a preliminary result was known.

Top drivers (permutation importance on one held-out fold): impervious surface (0.62 °C), NDBI (0.50 °C), building cover (0.41 °C). Elevation (0.40 °C) is practically tied with building cover. These features are correlated, so importance is shared among them.

Two runs from the same commit are identical across the report, predictions, importance and block files (`evidence/T-33_comparison`).

## 8. Known Limitations

- Land surface temperature is not air temperature.
- Landsat thermal measurements have an original spatial resolution of approximately 100 m.
- Resampling to 30 m does not create additional thermal detail.
- Model observations cover summer months only, and Landsat measurements represent approximately late-morning conditions.
- Input datasets represent different years: canopy 2019, WorldCover 2021, imagery 2022–2025, buildings as of December 2026 (so they can include buildings newer than the imagery).
- Impervious surface is the WorldCover built-up share, used as a proxy.
- The 500 m buffer has missing canopy and building data. Zero is not a replacement for missing coverage, and those cells get no prediction.
- Tree canopy data is missing for the south of the city and recorded as 0% (section 3.5). Random Forest RMSE is 1.82 °C with canopy and 1.85 °C without it, but canopy importance and southern canopy values should not be relied on. To be fixed in the next sprint.
- Cells with missing observed temperatures cannot be used to calculate validation errors. They still receive predictions if all required model features are available.
- Every tuned parameter is at an end of its tested range; a wider search was not tried.
- Block values marked `partial` describe only part of their area, some less than 2% of it.

## 9. Pending Metadata and Team Review

- [x] Confirm satellite acquisition dates from the scene lists.
- [x] Confirm original satellite CRS information.
- [x] Confirm municipal boundary date, licence and citation.
- [x] Confirm WorldCover source CRS and original source.
- [x] Confirm tree canopy licence and citation.
- [x] HRDEM survey dates and product: recorded as a known gap, because the files carry no date and the download page was not recorded.
- [x] Confirm HRDEM licence and citation.
- [x] Confirm building footprints date, licence and citation.
- [x] Confirm dissemination area boundary file, source, date, CRS, licence and citation.
- [x] Record the location of the dissemination area files. The SharePoint link is kept by the team, outside the repository.
- [x] Confirm final model settings and `run_tag` in the final export.
- [ ] Team agreement on the 2.0 °C target and the new `config.yaml` settings. Owner: whole team.
- [x] Verify municipal boundary, canopy and building file CRS.
- [x] Verify HRDEM DSM and DTM file CRS and pixel resolution.
- [x] Record visible raw and processed SharePoint relative folder paths.
- [x] Record the 20% cloud threshold from the frozen snapshot configuration.
- [x] Record snapshot creation timestamp, Git commit, exact column data types and omitted features.
- [x] Record input filenames, sizes and SHA-256 hashes, and verify them.
- [x] Record missing values and complete-case training counts.
- [x] Record final results, block rule and rebuild check.
- [x] Review of the source metadata update (pull request #31).

Team references: UHM-45 (T-01 input handover), UHM-209 (frozen snapshot handover), UHM-74 (configuration), UHM-75 (data dictionary) and UHM-50 (block export).
