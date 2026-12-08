"""Tests for src/ml1/gee_collections.py.

The first group runs anywhere. The Earth Engine group runs only when
EE_PROJECT is set and Earth Engine initialises; otherwise it is skipped.
"""

import os
from datetime import date

import pandas as pd
import pytest

from ml1.gee_collections import counts_by_year, scenes_to_frame, summer_date_ranges

# ---------- No Earth Engine needed ----------


def test_date_ranges_cover_june_to_august_each_year():
    ranges = summer_date_ranges([2022, 2023], [6, 7, 8])
    assert ranges[0] == ("2022-06-01", "2022-07-01")
    assert ranges[2] == ("2022-08-01", "2022-09-01")
    assert ranges[-1] == ("2023-08-01", "2023-09-01")
    assert len(ranges) == 6


def test_date_ranges_handle_december_and_gaps():
    assert summer_date_ranges([2024], [12]) == [("2024-12-01", "2025-01-01")]
    assert summer_date_ranges([2024], [6, 8]) == [("2024-06-01", "2024-07-01"), ("2024-08-01", "2024-09-01")]


def test_scene_frame_and_counts():
    ms = lambda d: int(pd.Timestamp(d, tz="UTC").timestamp() * 1000)  # noqa: E731
    rows = [
        ["LC09_A", ms("2023-07-10"), 4.26, "LANDSAT_9"],
        ["LC08_B", ms("2022-06-02"), 12.0, "LANDSAT_8"],
        ["LC08_C", ms("2023-08-19"), 0.5, "LANDSAT_8"],
    ]
    df = scenes_to_frame(rows, "landsat")
    assert list(df["scene_id"]) == ["LC08_B", "LC09_A", "LC08_C"]
    assert df.loc[0, "date"] == date(2022, 6, 2)
    assert df.loc[1, "cloud_cover_pct"] == 4.3
    counts = counts_by_year(df, [2022, 2023, 2024])
    assert counts.to_dict() == {2022: 1, 2023: 2, 2024: 0}


def test_empty_collection_gives_zero_counts():
    df = scenes_to_frame([], "sentinel2")
    assert df.empty
    assert counts_by_year(df, [2022]).to_dict() == {2022: 0}


# ---------- Earth Engine (small area, short run) ----------


@pytest.fixture(scope="module")
def ee_setup():
    if not os.environ.get("EE_PROJECT"):
        pytest.skip("EE_PROJECT not set")
    ee = pytest.importorskip("ee")
    try:
        ee.Initialize(project=os.environ["EE_PROJECT"])
    except Exception as exc:  # no credentials, no network
        pytest.skip(f"Earth Engine not available: {exc}")
    cfg = {
        "dates": {"years": [2023], "months": [6, 7, 8]},
        "imagery": {
            "cloud_cover_max": 20,
            "landsat_collections": ["LANDSAT/LC08/C02/T1_L2", "LANDSAT/LC09/C02/T1_L2"],
            "sentinel2_collection": "COPERNICUS/S2_SR_HARMONIZED",
        },
    }
    aoi = ee.Geometry.Point([-80.4925, 43.4516]).buffer(1000)  # downtown Kitchener
    return ee, aoi, cfg


@pytest.mark.parametrize("sensor", ["landsat", "sentinel2"])
def test_collections_respect_filters(ee_setup, sensor):
    from ml1.gee_collections import landsat_summer, scene_table, sentinel2_summer

    ee, aoi, cfg = ee_setup
    col = landsat_summer(aoi, cfg) if sensor == "landsat" else sentinel2_summer(aoi, cfg)
    scenes = scene_table(col, sensor)

    assert len(scenes) > 0
    assert set(scenes["year"]) <= {2023}
    assert all(d.month in (6, 7, 8) for d in scenes["date"])
    assert (scenes["cloud_cover_pct"] <= 20).all()

    expected = ["ST_B10", "QA_PIXEL"] if sensor == "landsat" else ["B2", "B3", "B4", "B8", "B11", "SCL"]
    assert col.first().bandNames().getInfo() == expected
