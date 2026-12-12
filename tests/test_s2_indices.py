"""Tests for src/ml1/s2_indices.py.

The first test runs anywhere. The Earth Engine tests use made-up images and
run only when EE_PROJECT is set and Earth Engine initialises.
"""

import os

import numpy as np
import pytest
import rasterio

from ml1.s2_indices import NODATA, add_indices, mask_s2, s2_indices

# ---------- No Earth Engine needed ----------


def test_missing_template_raises(tmp_path):
    pytest.importorskip("ee")
    with pytest.raises(FileNotFoundError):
        s2_indices(None, tmp_path / "nope.tif")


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


@pytest.fixture
def template(tmp_path):
    """A 4 x 3 cell template near downtown Kitchener."""
    path = tmp_path / "template_30m.tif"
    with rasterio.open(
        path, "w", driver="GTiff", width=4, height=3, count=1, dtype="float32",
        crs="EPSG:26917", transform=rasterio.Affine(30, 0, 540015, 0, -30, 4811025), nodata=NODATA,
    ) as dst:
        dst.write(np.zeros((1, 3, 4), dtype="float32"))
    return path


def _scene(ee, red, nir, swir, scl=4):
    return ee.Image.constant([red, nir, swir, scl]).rename(["B4", "B8", "B11", "SCL"]).toUint16()


def _pixel(ee, img):
    point = ee.Geometry.Point([-80.4925, 43.4516])
    return img.reduceRegion(ee.Reducer.first(), point, 10).getInfo()


@pytest.mark.parametrize("scl", [0, 1, 3, 8, 9, 10, 11])
def test_rejected_classes_are_masked(ee, scl):
    assert _pixel(ee, mask_s2(_scene(ee, 1, 2, 3, scl)))["B4"] is None


@pytest.mark.parametrize("scl", [2, 4, 5, 6, 7])
def test_ground_classes_are_kept(ee, scl):
    assert _pixel(ee, mask_s2(_scene(ee, 1, 2, 3, scl)))["B4"] == 1


def test_index_values(ee):
    out = _pixel(ee, add_indices(_scene(ee, 2000, 6000, 3000)))
    assert out["ndvi"] == pytest.approx(0.5)
    assert out["ndbi"] == pytest.approx(-1 / 3)


def test_zero_denominator_is_masked(ee):
    assert _pixel(ee, add_indices(_scene(ee, 0, 0, 3000)))["ndvi"] is None


def test_output_matches_template_grid(ee, template):
    # The cloudy scene has very different values and must not affect the result
    col = ee.ImageCollection([_scene(ee, 2000, 6000, 3000), _scene(ee, 9000, 9000, 9000, scl=9)])
    out = s2_indices(col, template)

    assert out == template.with_name("s2_indices_30m.tif")
    with rasterio.open(template) as t, rasterio.open(out) as s:
        assert (s.crs, s.transform, s.shape, s.bounds) == (t.crs, t.transform, t.shape, t.bounds)
        assert (s.count, s.dtypes, s.nodata) == (2, ("float32", "float32"), NODATA)
        assert s.descriptions == ("ndvi", "ndbi")
        ndvi, ndbi = s.read(masked=True)
    assert np.allclose(ndvi, 0.5)
    assert np.allclose(ndbi, -1 / 3)


def test_finer_pixels_are_averaged_into_cells(ee, template):
    # Red alternates over 10 m columns: one in three is high. A 30 m average sees
    # one third of it everywhere; picking a single pixel would see all or nothing.
    x = ee.Image.pixelCoordinates(ee.Projection("EPSG:26917")).select("x")
    red = x.divide(10).floor().mod(3).eq(0).multiply(3000).rename("B4")
    scene = red.addBands(_scene(ee, 0, 6000, 3000).select(["B8", "B11", "SCL"]))
    with rasterio.open(s2_indices(ee.ImageCollection([scene]), template)) as s:
        ndvi = s.read(1)
    assert np.allclose(ndvi, (6000 - 1000) / (6000 + 1000), atol=0.01)
