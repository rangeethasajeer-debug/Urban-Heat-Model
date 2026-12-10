"""HRDEM terrain elevation and height above terrain on the ML-1 grid."""
from contextlib import ExitStack
from math import ceil, floor
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.windows import Window, bounds, transform
from rasterio.warp import reproject, transform_bounds

from ._grid import Grid


def _grid_mean(paths, grid):
    if isinstance(paths, (str, Path)):
        paths = [paths]
    with ExitStack() as stack:
        sources = [stack.enter_context(rasterio.open(path)) for path in paths]
        if not sources:
            raise ValueError("Provide at least one GeoTIFF for each HRDEM product.")
        first = sources[0]
        if first.crs is None or any(src.crs != first.crs for src in sources):
            raise ValueError("Tiles for each HRDEM product must share a defined CRS.")
        pixel_x, pixel_y = first.res
        origin_x, origin_y = first.transform.c, first.transform.f
        result = np.full(grid.shape, np.nan, dtype="float32")
        height, width = grid.shape
        tile_size = 128

        for row in range(0, height, tile_size):
            for col in range(0, width, tile_size):
                rows = min(tile_size, height - row)
                cols = min(tile_size, width - col)
                window = Window(col, row, cols, rows)
                left, bottom, right, top = transform_bounds(
                    grid.crs, first.crs, *bounds(window, grid.transform)
                )
                # Preserve the native grid and include a margin for reprojection.
                left = origin_x + (floor((left - origin_x) / pixel_x) - 1) * pixel_x
                right = origin_x + (ceil((right - origin_x) / pixel_x) + 1) * pixel_x
                bottom = origin_y + (floor((bottom - origin_y) / pixel_y) - 1) * pixel_y
                top = origin_y + (ceil((top - origin_y) / pixel_y) + 1) * pixel_y
                if not any(
                    src.bounds.left < right and src.bounds.right > left
                    and src.bounds.bottom < top and src.bounds.top > bottom
                    for src in sources
                ):
                    continue
                mosaic, mosaic_transform = merge(
                    sources, bounds=(left, bottom, right, top),
                    indexes=[1], nodata=np.nan, dtype="float32",
                )
                tile = np.full((rows, cols), np.nan, dtype="float32")
                reproject(
                    source=mosaic[0], destination=tile,
                    src_transform=mosaic_transform, src_crs=first.crs, src_nodata=np.nan,
                    dst_transform=transform(window, grid.transform), dst_crs=grid.crs,
                    dst_nodata=np.nan, resampling=Resampling.average,
                )
                result[row:row + rows, col:col + cols] = tile
    return result


def terrain_layers(hrdem_paths, template):
    """Return (elevation_m, surface_height_m); hrdem_paths has 'dtm' and 'dsm' entries.

    Use matching terrain and surface products with the same vertical units and datum.
    Surface height is DSM minus DTM where both grid-cell averages are available.
    """
    grid = Grid.from_template(template)
    elevation = _grid_mean(hrdem_paths["dtm"], grid)
    surface = _grid_mean(hrdem_paths["dsm"], grid)
    return elevation, surface - elevation
