"""Tests for src/ml1/lst.py.

The first test runs anywhere. The Earth Engine tests use constant images and
run only when EE_PROJECT is set and Earth Engine initialises.
"""

import os

import geopandas as gpd
import pytest
import rasterio
from rasterio.features import geometry_mask
from shapely.geometry import shape

from ml1.lst import (
    NODATA,
    QA_REJECT,
    export_template,
    mask_landsat,
    median_lst,
    template_grid,
    to_celsius,
)

CLEAR_LAND = 21824  # a typical QA_PIXEL value for a clear land pixel
THERMAL_DN = 45000

# ---------- No Earth Engine needed ----------


def test_reject_value_combines_the_flag_bits():
    assert QA_REJECT == 1 + 2 + 8 + 16 + 128
    assert CLEAR_LAND & QA_REJECT == 0


def test_grid_matches_the_approved_kitchener_template():
    bounds = (534022.2, 4799731.9, 550833.3, 4817735.0)
    transform, width, height = template_grid(bounds, 30)
    assert transform == [30, 0, 534015, 0, -30, 4817745]
    assert (width, height) == (561, 601)


def test_grid_does_not_grow_when_bounds_already_sit_on_edges():
    transform, width, height = template_grid((15, 15, 75, 105), 30)
    assert transform == [30, 0, 15, 0, -30, 105]
    assert (width, height) == (2, 3)


# ---------- Earth Engine (small area, short run) ----------


@pytest.fixture(scope="module")
def ee():
    if not os.environ.get("EE_PROJECT"):
        pytest.skip("EE_PROJECT not set")
    ee = pytest.importorskip("ee")
    try:
        ee.Initialize(project=os.environ["EE_PROJECT"])
    except Exception as exc:  # no credentials, no network
        pytest.skip(f"Earth Engine not available: {exc}")
    return ee


def _scene(ee, qa):
    """Fake one-value Landsat image with the two bands the module uses."""
    return ee.Image.constant([THERMAL_DN, qa]).rename(["ST_B10", "QA_PIXEL"]).toUint16()


def _pixel(ee, img):
    """Band values at a point in Kitchener; masked bands come back as None."""
    point = ee.Geometry.Point([-80.4925, 43.4516])
    return img.reduceRegion(ee.Reducer.first(), point, 30).getInfo()


def test_clear_pixel_is_kept(ee):
    assert _pixel(ee, mask_landsat(_scene(ee, CLEAR_LAND)))["ST_B10"] == THERMAL_DN


@pytest.mark.parametrize("bit", [0, 1, 3, 4, 7], ids=["fill", "dilated", "cloud", "shadow", "water"])
def test_each_flag_masks_the_pixel(ee, bit):
    assert _pixel(ee, mask_landsat(_scene(ee, CLEAR_LAND | (1 << bit))))["ST_B10"] is None


def test_already_masked_pixel_stays_masked(ee):
    masked = _scene(ee, CLEAR_LAND).updateMask(0)
    assert _pixel(ee, mask_landsat(masked))["ST_B10"] is None


def test_bands_and_properties_are_kept(ee):
    out = mask_landsat(_scene(ee, CLEAR_LAND).set("SPACECRAFT_ID", "LANDSAT_9"))
    assert out.bandNames().getInfo() == ["ST_B10", "QA_PIXEL"]
    assert out.get("SPACECRAFT_ID").getInfo() == "LANDSAT_9"


def test_known_value_converts_to_celsius(ee):
    out = _pixel(ee, to_celsius(_scene(ee, CLEAR_LAND)))
    assert list(out) == ["lst_c"]
    assert out["lst_c"] == pytest.approx(29.6609, abs=1e-4)


def test_conversion_keeps_masked_pixels_empty(ee):
    cloudy = mask_landsat(_scene(ee, CLEAR_LAND | (1 << 3)))
    assert _pixel(ee, to_celsius(cloudy))["lst_c"] is None


def test_conversion_keeps_the_acquisition_date(ee):
    scene = _scene(ee, CLEAR_LAND).set("system:time_start", 1_690_000_000_000)
    assert to_celsius(scene).get("system:time_start").getInfo() == 1_690_000_000_000


def _temperature(ee, value, valid=True):
    return ee.Image.constant(value).toFloat().rename("lst_c").updateMask(int(valid))


def test_median_ignores_masked_observations(ee):
    col = ee.ImageCollection(
        [_temperature(ee, 20), _temperature(ee, 30), _temperature(ee, 40), _temperature(ee, 100, valid=False)]
    )
    assert _pixel(ee, median_lst(col)) == {"lst_c": 30}


def test_median_with_no_valid_observation_is_empty(ee):
    col = ee.ImageCollection([_temperature(ee, 20, valid=False)])
    assert _pixel(ee, median_lst(col)) == {"lst_c": None}


def test_median_of_empty_collection_fails(ee):
    with pytest.raises(ee.EEException, match="lst_c"):
        _pixel(ee, median_lst(ee.ImageCollection([])))


def test_export_writes_the_aligned_template(ee, tmp_path):
    cfg = {"grid": {"crs": "EPSG:26917", "size_m": 30}}
    aoi = ee.Geometry.Point([-80.4925, 43.4516]).buffer(300)
    out = export_template(_temperature(ee, 25), aoi, cfg, tmp_path / "new" / "template.tif")

    with rasterio.open(out) as ds:
        assert ds.crs.to_epsg() == 26917
        assert ds.res == (30, 30)
        assert (ds.transform.c % 30, ds.transform.f % 30) == (15, 15)
        assert (ds.count, ds.dtypes[0], ds.nodata) == (1, "float32", NODATA)
        assert ds.descriptions == ("lst_c",)
        data = ds.read(1, masked=True)
        outline = gpd.GeoSeries([shape(aoi.getInfo())], crs="EPSG:4326").to_crs(ds.crs)
        inside = geometry_mask(outline, ds.shape, ds.transform, invert=True)

    assert data[data.shape[0] // 2, data.shape[1] // 2] == 25  # centre of the circle
    assert data.mask[0, 0]  # corner of the rectangle, outside the circle
    assert (~data.mask == inside).all()  # values exactly where the cell centre is inside
