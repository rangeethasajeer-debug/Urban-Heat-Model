
# ML-1 Data Dictionary

## 1. Project Overview

- Project: Urban Heat Model
- Team: Group 6
- Author: Zeynep Ozdemir
- Jira Task: UHM-75 (T-31)
- User Story: US-05
- Sprint: Sprint 1
- Status: Draft

This document describes the input datasets, variables,
sources, spatial resolution, coordinate systems,
licences and storage locations used in the ML-1
Urban Heat Model.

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
| Snapshot tag | Pending confirmation |
| Cloud threshold | 20% (proposed) |

## 3. Input Datasets

### 3.1 Kitchener Municipal Boundary

- Source: City of Kitchener GeoHub
- Dataset: Municipal Boundary
- Date: Pending confirmation
- Resolution: Vector polygons
- Source CRS: EPSG:4326
- Analysis CRS: EPSG:26917
- Licence: Pending confirmation
- Local path: data/raw/kitchener_boundary.geojson
- Shared-drive path: ML-1/kitchener_boundary.geojson
- Filter field: LTIER
- Filter value: CITY OF KITCHENER
- Buffer: 500 metres

Source:
https://open-kitchenergis.opendata.arcgis.com/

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
- Shared-drive path: ML-1/scenes_landsat.csv

Earth Engine collection IDs:

- LANDSAT/LC08/C02/T1_L2
- LANDSAT/LC09/C02/T1_L2

References:

https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC08_C02_T1_L2

https://developers.google.com/earth-engine/datasets/catalog/LANDSAT_LC09_C02_T1_L2

Attribution:
Landsat data courtesy of the U.S. Geological Survey.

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
- Shared-drive path: ML-1/scenes_sentinel2.csv

Reference:
https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED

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
- Shared-drive path: Pending confirmation

Citation:
Zanaga et al. (2022).
ESA WorldCover 10 m 2021 v200.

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
- Shared-drive path: Pending confirmation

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
- Shared-drive path: Pending confirmation

### 3.7 Building Footprints

- Source: City of Kitchener open data
- Date: Pending confirmation
- Resolution: Vector polygons
- Source CRS: Pending confirmation
- Analysis CRS: EPSG:26917
- Licence: Pending confirmation
- Citation: Pending confirmation
- Output variable: building_pct
- Shared-drive path: Pending confirmation

### 3.8 Aggregation Boundaries

- Proposed unit: Dissemination areas
- Final geographical unit: Pending team approval
- Source: Pending confirmation
- Date: Pending confirmation
- Resolution: Vector polygons
- CRS: Pending confirmation
- Licence: Pending confirmation
- Citation: Pending confirmation
- Shared-drive path: Pending confirmation

## 4. Feature Table Schema

Each row represents one 30 m grid cell.

| Column | Data Type | Unit | Description |
|---|---|---|---|
| cell_id | String | N/A | Unique grid cell identifier |
| x | Float | m | Cell centre easting |
| y | Float | m | Cell centre northing |
| lst_c | Float | °C | Observed land surface temperature |
| ndvi | Float | -1 to 1 | Normalized Difference Vegetation Index |
| ndbi | Float | -1 to 1 | Normalized Difference Built-up Index |
| impervious_pct | Float | % | Impervious surface coverage |
| canopy_pct | Float | % | Tree canopy coverage |
| landcover | Integer | Class code | WorldCover land cover category |
| elevation_m | Float | m | Ground elevation |
| surface_height_m | Float | m | Surface height |
| building_pct | Float | % | Building coverage |

## 5. Aggregated Output Schema

| Column | Unit | Description |
|---|---|---|
| block_id | N/A | Unique geographical area identifier |
| lst_mean_c | °C | Mean predicted surface temperature |
| lst_max_c | °C | Maximum predicted surface temperature |
| lst_p90_c | °C | 90th percentile predicted temperature |
| n_cells | Count | Number of contributing grid cells |

## 6. Project File Locations

| File | Local Path |
|---|---|
| Template grid | data/template_30m.tif |
| Synthetic sample | fixtures/sample_cells.parquet |
| Feature snapshot | data/snapshot_<tag>.parquet |
| Parquet output | outputs/lst_blocks.parquet |
| GeoJSON output | outputs/lst_blocks.geojson |
| Run report | reports/run_<tag>.json |

Snapshot tag: Pending confirmation.

Raw data, snapshots and generated outputs are stored
on the shared drive rather than committed to Git.

## 7. Data Quality Requirements

- Cell identifiers must be unique.
- Percentage variables must range from 0 to 100.
- Missing values must be recorded.
- All model features must align to the 30 m grid.
- All omitted input layers must be documented.
- Output geographical files must use EPSG:4326.
- Synthetic sample data must not be reported as
  real model results.

## 8. Known Limitations

- Land surface temperature is not air temperature.
- Landsat thermal measurements have an original
  spatial resolution of approximately 100 m.
- Resampling to 30 m does not create additional
  thermal detail.
- Model observations cover summer months only.
- Some input datasets represent different years.

## 9. Pending Metadata

- [ ] Confirm exact satellite acquisition dates.
- [ ] Confirm original satellite CRS information.
- [ ] Confirm municipal boundary licence.
- [ ] Confirm tree canopy metadata.
- [ ] Confirm HRDEM metadata.
- [ ] Confirm building footprints metadata.
- [ ] Confirm aggregation boundary dataset.
- [ ] Confirm full shared-drive paths.
- [ ] Confirm final snapshot tag.
- [ ] Complete team review and approval.
