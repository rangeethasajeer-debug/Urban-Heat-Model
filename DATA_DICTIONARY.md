# ML-1 Data Dictionary

## 1. Project Overview

- Project: Urban Heat Model
- Team: Group 6
- Author: Zeynep Ozdemir
- Jira Task: UHM-75 (T-31)
- User Story: US-05
- Sprint: Sprint 1
- Status: Snapshot verified; initial documentation merged (PR #18); remaining source metadata and follow-up review pending
- Last updated: December 12, 2026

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
- Date: Pending confirmation
- Resolution: Vector polygons
- Source CRS: EPSG:4326
- Analysis CRS: EPSG:26917
- Licence: Pending confirmation
- Local path: `data/raw/kitchener_boundary.geojson`
- Shared-drive path: `ML-1/kitchener_boundary.geojson` (T-01 handover)
- Filter field: LTIER
- Filter value: CITY OF KITCHENER
- Buffer: 500 metres

Source: https://open-kitchenergis.opendata.arcgis.com/

### 3.2 Landsat 8/9

- Provider: USGS
- Platform: Google Earth Engine
- Product: Collection 2, Tier 1, Level 2
- Study period: June–August, 2022–2025
- Scene count: 26 (T-01 handover)
- Thermal resolution: 100 m, resampled to 30 m
- Source CRS: Confirm from scene metadata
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
- Scene count: 86 (T-01 handover)
- Resolution: 10 m and 20 m for selected bands
- Source CRS: Confirm from scene metadata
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
- Source CRS: Pending confirmation
- Analysis CRS: EPSG:26917
- Licence: CC BY 4.0
- Output variables: landcover, impervious_pct
- Processed layers: Included in `senay_features_30m.tif`
- Original shared-drive path: Pending confirmation

Citation: Zanaga et al. (2022). ESA WorldCover 10 m 2021 v200.

https://doi.org/10.5281/zenodo.7254221

### 3.5 Tree Canopy

- Source: City of Kitchener open data
- Reference year: 2019
- Resolution: Vector polygons
- Source CRS: Pending confirmation
- Analysis CRS: EPSG:26917
- Licence: Pending confirmation
- Citation: Pending confirmation
- Output variable: canopy_pct
- Processed layer: Included in `senay_features_30m.tif`
- Original shared-drive path: Pending confirmation
- Coverage: City limits; missing values in the outer buffer are retained

### 3.6 High Resolution Digital Elevation Model

- Dataset: HRDEM
- Provider: Natural Resources Canada (NRCan)
- Date: Pending confirmation
- Resolution: Pending confirmation
- Source CRS: Pending confirmation
- Analysis CRS: EPSG:26917
- Licence: Pending confirmation
- Citation: Pending confirmation
- Output variables: elevation_m, surface_height_m
- Processed layers: Included in `senay_features_30m.tif`
- Original shared-drive path: Pending confirmation

### 3.7 Building Footprints

- Source: City of Kitchener open data
- Date: Pending confirmation
- Resolution: Vector polygons
- Source CRS: Pending confirmation
- Analysis CRS: EPSG:26917
- Licence: Pending confirmation
- Citation: Pending confirmation
- Output variable: building_pct
- Processed layer: Included in `senay_features_30m.tif`
- Original shared-drive path: Pending confirmation
- Coverage: City limits; missing values in the outer buffer are retained

### 3.8 Aggregation Boundaries

- Planned unit: Dissemination areas (per UHM-209 handover)
- Boundary file: Pending delivery and verification
- Source: Pending confirmation
- Date: Pending confirmation
- Resolution: Vector polygons
- Source CRS: Pending confirmation
- Export CRS: EPSG:4326
- Licence: Pending confirmation
- Citation: Pending confirmation
- Shared-drive path: Pending confirmation

Temporary 1 km square blocks were used only for synthetic-data testing. They are not the final dissemination area boundaries.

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

## 5. Aggregated Output Schema

| Column | Unit | Description |
|---|---|---|
| block_id | N/A | Unique geographical area identifier |
| lst_mean_c | °C | Mean predicted surface temperature |
| lst_max_c | °C | Maximum predicted surface temperature |
| lst_p90_c | °C | 90th percentile predicted temperature |
| n_cells | Count | Number of grid cells with valid predictions contributing to the block |
| geometry | Polygon geometry | Block shape in EPSG:4326 |

The project hand-off plan also lists `run_tag` as the identifier for the run that produced the values. Its inclusion in the final export needs team coordination.

## 6. Project File Locations

| File | Local Path | Shared-drive location |
|---|---|---|
| Template grid / LST input | `data/template_30m.tif` (configured path) | Exact path pending |
| Sentinel-2 indices | Local path pending; manifest filename: `s2_indices_30m.tif` | Exact path pending |
| Municipal boundary | `data/raw/kitchener_boundary.geojson` (configured path) | `ML-1/kitchener_boundary.geojson` (T-01 handover) |
| Synthetic sample | `fixtures/sample_cells.parquet` | Git repository fixture (synthetic only) |
| Feature snapshot | `data/snapshot_20261210-v1.parquet` | Team SharePoint, `snapshot_20261210-v1.parquet` |
| Snapshot manifest | `data/snapshot_20261210-v1.json` | Team SharePoint, `snapshot_20261210-v1.json` |
| Senay's six processed feature layers | `data/senay_features_30m.tif` | Team SharePoint, `senay_features_30m.tif` |
| Parquet output | `outputs/lst_blocks.parquet` | Final hand-off location pending |
| GeoJSON output | `outputs/lst_blocks.geojson` | Final hand-off location pending |
| Run report | `<out-dir>/reports/run_<tag>.json` (reporting script) | Final hand-off location pending |
| Sample evaluation report | `outputs/uhm76_report_test/reports/run_fixture.json` | Local test only |

Snapshot tag: `20261210-v1`.

The snapshot, manifest and processed feature file were downloaded from the team's SharePoint folder. The exact SharePoint folder URL still needs to be recorded. The T-01 handover identifies the shared `ML-1` folder for the boundary and scene lists.

Raw data, snapshots and generated outputs are not committed to Git. Sample exports are saved separately in `outputs/sample_demo/`.

### 6.1 Frozen Snapshot Input Files

The snapshot manifest records these four input files, their sizes and SHA-256 hashes. These values identify the inputs used to create the snapshot. I have not independently verified all four input files against their recorded hashes.

| Manifest input | Filename | Size (bytes) | SHA-256 (recorded) |
|---|---|---:|---|
| template_lst | `template_30m.tif` | 516,836 | `7a136aac30ef76747012688a61f4e1fe27dee86093f47656d876f3773845e19f` |
| s2_indices | `s2_indices_30m.tif` | 2,477,050 | `f6c15e96c52f756505c2bf994e16e889b54ce9e5681b40a47e6cd5b32776fbe7` |
| senay_features | `senay_features_30m.tif` | 3,164,463 | `ca1e44d71db1520651479386061775b182d56e56a500f16e7c52f5c894865da1` |
| study_area_boundary | `kitchener_boundary.geojson` | 988,869 | `ac260c0520ef738f613a7c8dbf451beb315bce0a7823d0c5138e949ff44f48fb` |

Source: `data/snapshot_20261210-v1.json` (snapshot manifest). Original dataset acquisition dates, licences and exact shared-drive paths are not supplied by this manifest.

## 7. Data Quality Requirements and Snapshot Verification

- Cell identifiers must be unique.
- Percentage variables must range from 0 to 100.
- Missing values must be recorded.
- All model features must align to the 30 m grid.
- All omitted input layers must be documented.
- Output geographical files must use EPSG:4326.
- Synthetic sample data must not be reported as real model results.

### 7.1 Verified Snapshot Results

I loaded the real snapshot and checked its size, unique cell IDs, missing values and SHA-256 hash in my notebook.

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

The missing-value counts can overlap because one cell can have more than one missing value. I keep the original snapshot unchanged and exclude incomplete rows only when preparing complete-case training data. A missing canopy or building value must not be replaced with zero.

According to the UHM-209 handover, the canopy and building gaps are in the 500 m buffer outside the city limits, where the city data does not provide coverage. The snapshot contains 124 more cells than the 186,551-cell template because of the exact versus simplified boundary used in the handover.

These checks verify the downloaded snapshot. Final real-data model evaluation and block exports are still pending.

## 8. Known Limitations

- Land surface temperature is not air temperature.
- Landsat thermal measurements have an original spatial resolution of approximately 100 m.
- Resampling to 30 m does not create additional thermal detail.
- Model observations cover summer months only, and Landsat measurements represent approximately late-morning conditions.
- Some input datasets represent different years.
- The 2019 tree canopy layer may not capture changes during 2022–2025.
- The 500 m buffer has missing canopy and building data. Zero is not a replacement for missing coverage.
- Cells with missing observed temperatures cannot be used to calculate validation errors. They may still receive predictions if all required model features are available.
- The final model results and dissemination area exports must be tested with the real dataset; the sample results are only a demonstration.

## 9. Pending Metadata and Team Review

- [ ] Confirm exact satellite acquisition dates from the scene lists.
- [ ] Confirm original satellite CRS information.
- [ ] Confirm municipal boundary date, licence and exact dataset citation.
- [ ] Confirm WorldCover source CRS and original storage path.
- [ ] Confirm tree canopy source CRS, licence, citation and original storage path.
- [ ] Confirm HRDEM tile dates, resolution, CRS, licence, citation and original storage path.
- [ ] Confirm building footprints date, CRS, licence, citation and original storage path.
- [ ] Confirm dissemination area boundary file, source, date, CRS, licence and citation.
- [ ] Confirm full SharePoint folder paths and final output hand-off locations.
- [x] Record the 20% cloud threshold from the frozen snapshot configuration.
- [x] Record snapshot creation timestamp, Git commit, exact column data types and omitted features.
- [x] Record input filenames, sizes and SHA-256 hashes from the snapshot manifest.
- [x] Confirm final snapshot tag (20261210-v1).
- [x] Verify the snapshot hash against the manifest.
- [x] Record missing values and complete-case training counts.
- [x] Initial data dictionary reviewed and merged (PR #18).
- [ ] Submit this metadata update for team review and resolve remaining source metadata.

Team references: UHM-45 (T-01 input handover), UHM-209 (frozen snapshot handover), UHM-74 (configuration), UHM-75 (data dictionary) and UHM-50 (block export).
