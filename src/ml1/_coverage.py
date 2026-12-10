"""Polygon cover on the template, estimated with 3 m subcell centres."""
import geopandas as gpd
import numpy as np
from affine import Affine
from rasterio.features import geometry_mask, rasterize
from rasterio.windows import Window, bounds, transform
from shapely.geometry import box

from ._grid import Grid


def _polygons(path, crs):
    frame = gpd.read_file(path, columns=[])
    if frame.crs is None:
        raise ValueError(f"{path} has no coordinate reference system.")
    geometry = frame.to_crs(crs).geometry.dropna()
    geometry = geometry[~geometry.is_empty]
    if not geometry.geom_type.isin(["Polygon", "MultiPolygon"]).all():
        raise ValueError(f"{path} must contain polygon geometry.")
    if not geometry.is_valid.all():
        raise ValueError(f"{path} contains invalid polygons. Repair them before rasterizing.")
    return geometry


def polygon_cover(path, template, coverage_path=None):
    """Return percent cover. Optional coverage polygons mark unknown cells as NaN."""
    grid = Grid.from_template(template)
    polygons = _polygons(path, grid.crs)
    index = polygons.sindex
    fractions = np.zeros(grid.shape, dtype="float32")
    factor = 10
    tile_size = 128
    height, width = grid.shape

    for row in range(0, height, tile_size):
        for col in range(0, width, tile_size):
            rows = min(tile_size, height - row)
            cols = min(tile_size, width - col)
            window = Window(col, row, cols, rows)
            matches = index.query(box(*bounds(window, grid.transform)), predicate="intersects")
            if not len(matches):
                continue
            fine_transform = transform(window, grid.transform) * Affine.scale(1 / factor)
            covered = rasterize(
                polygons.iloc[matches], (rows * factor, cols * factor),
                transform=fine_transform, fill=0, default_value=1, dtype="uint8",
            )
            fractions[row:row + rows, col:col + cols] = (
                covered.reshape(rows, factor, cols, factor).mean(axis=(1, 3)) * 100
            )

    if coverage_path is not None:
        coverage = _polygons(coverage_path, grid.crs)
        if coverage.empty:
            raise ValueError("The coverage boundary has no polygons.")
        outside = geometry_mask(coverage, grid.shape, grid.transform)
        fractions[outside] = np.nan
    return fractions
