"""Tests for src/ml1/aoi.py, run on a small synthetic boundary file."""

import json

import geopandas as gpd
import pytest
from shapely.geometry import box, mapping, shape

from ml1.aoi import study_area, to_geojson

# Two fake municipalities near Kitchener, in EPSG:4326
KITCHENER = box(-80.55, 43.38, -80.40, 43.48)
NEIGHBOUR = box(-80.40, 43.38, -80.25, 43.48)


@pytest.fixture
def cfg(tmp_path):
    fc = {
        "type": "FeatureCollection",
        "features": [
            {"type": "Feature", "properties": {"LTIER": "CITY OF KITCHENER"},
             "geometry": mapping(KITCHENER)},
            {"type": "Feature", "properties": {"LTIER": "CITY OF WATERLOO"},
             "geometry": mapping(NEIGHBOUR)},
        ],
    }
    path = tmp_path / "boundary.geojson"
    path.write_text(json.dumps(fc), encoding="utf-8")
    return {
        "study_area": {
            "name": "City of Kitchener, Ontario",
            "boundary_path": str(path),
            "boundary_field": "LTIER",
            "boundary_filter": "CITY OF KITCHENER",
            "buffer_m": 500,
        },
        "grid": {"crs": "EPSG:26917"},
    }


def test_boundary_is_valid_single_row_in_target_crs(cfg):
    aoi = study_area(cfg)
    assert len(aoi) == 1
    assert aoi.crs.to_epsg() == 26917
    assert aoi.geometry.iloc[0].is_valid


def test_buffered_area_contains_original_city(cfg):
    aoi = study_area(cfg)
    city = gpd.GeoSeries([KITCHENER], crs="EPSG:4326").to_crs(26917).iloc[0]
    assert aoi.geometry.iloc[0].contains(city)
    assert aoi.geometry.iloc[0].area > city.area


def test_only_the_filtered_city_is_kept(cfg):
    aoi = study_area(cfg)
    neighbour = gpd.GeoSeries([NEIGHBOUR], crs="EPSG:4326").to_crs(26917).iloc[0]
    # Only the 500 m buffer may overlap the neighbour, never most of it
    assert aoi.geometry.iloc[0].intersection(neighbour).area < 0.1 * neighbour.area


def test_unknown_city_lists_values(cfg):
    cfg["study_area"]["boundary_filter"] = "CITY OF NOWHERE"
    with pytest.raises(ValueError, match="CITY OF KITCHENER"):
        study_area(cfg)


def test_missing_column_raises(cfg):
    cfg["study_area"]["boundary_field"] = "Municipality"
    with pytest.raises(ValueError, match="Municipality"):
        study_area(cfg)


def test_missing_file_raises(cfg, tmp_path):
    cfg["study_area"]["boundary_path"] = str(tmp_path / "nope.geojson")
    with pytest.raises(FileNotFoundError):
        study_area(cfg)


def test_geojson_for_earth_engine_is_lon_lat_and_covers_city(cfg):
    geo = to_geojson(study_area(cfg))
    assert geo["type"] in {"Polygon", "MultiPolygon"}
    g = shape(geo)
    minx, miny, maxx, maxy = g.bounds
    assert -81 < minx < maxx < -80 and 43 < miny < maxy < 44
    assert g.contains(KITCHENER.buffer(-0.001))
