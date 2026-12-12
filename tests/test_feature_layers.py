"""Small known-value rasters and polygons for the UHM-47 layer contracts."""
import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from ml1._grid import write_feature_layers
from ml1.buildings import building_pct
from ml1.canopy import canopy_pct
from ml1.landcover import read_worldcover
from ml1.terrain import terrain_layers

LEFT, TOP = 540_000, 4_810_000


def _raster(path, values, *, left=LEFT, resolution=30):
    data = np.asarray(values, dtype="float32")
    with rasterio.open(
        path, "w", driver="GTiff", height=data.shape[0], width=data.shape[1],
        count=1, dtype="float32", crs="EPSG:26917",
        transform=from_origin(left, TOP, resolution, resolution), nodata=np.nan,
    ) as target:
        target.write(data, 1)
    return path


@pytest.fixture
def template(tmp_path):
    return _raster(tmp_path / "template.tif", [[np.nan, 26]])


@pytest.mark.parametrize("cover", [canopy_pct, building_pct])
def test_polygon_cover_counts_overlap_once_and_distinguishes_unknown(cover, tmp_path, template):
    half_cell = box(LEFT, TOP - 30, LEFT + 15, TOP)
    polygons = tmp_path / "polygons.gpkg"
    gpd.GeoDataFrame(geometry=[half_cell, half_cell], crs=26917).to_file(polygons)
    coverage = tmp_path / "coverage.gpkg"
    gpd.GeoDataFrame(
        geometry=[box(LEFT, TOP - 30, LEFT + 30, TOP)], crs=26917
    ).to_file(coverage)
    np.testing.assert_allclose(cover(polygons, template), [[50, 0]])
    np.testing.assert_allclose(
        cover(polygons, template, coverage_path=coverage), [[50, np.nan]]
    )


def test_terrain_averages_across_tile_seam_and_keeps_missing_height(tmp_path, template):
    west = _raster(tmp_path / "dtm_west.tif", [[100], [100]], resolution=15)
    east = _raster(
        tmp_path / "dtm_east.tif", [[104, 120, 120], [104, 120, 120]],
        left=LEFT + 15, resolution=15,
    )
    surface = _raster(tmp_path / "dsm.tif", [[110, np.nan]])
    elevation, height = terrain_layers({"dtm": [west, east], "dsm": surface}, template)
    np.testing.assert_allclose(elevation, [[102, 120]])
    np.testing.assert_allclose(height, [[8, np.nan]])


def test_worldcover_export_roundtrip_and_shift_check(tmp_path, template):
    exported = tmp_path / "worldcover.tif"
    write_feature_layers(
        exported, template,
        {"impervious_pct": [[34, np.nan]], "landcover": [[50, np.nan]]},
    )
    impervious, cover = read_worldcover(exported, template)
    np.testing.assert_allclose(impervious, [[34, np.nan]])
    np.testing.assert_allclose(cover, [[50, np.nan]])
    with rasterio.open(exported) as source:
        assert source.descriptions == ("impervious_pct", "landcover")

    shifted = _raster(tmp_path / "shifted.tif", [[0, 0]], left=LEFT + 30)
    with pytest.raises(ValueError, match="does not match the shared template"):
        read_worldcover(exported, shifted)
