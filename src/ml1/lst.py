"""Land surface temperature target from Landsat 8/9 Level-2 (T-02, UHM-46). Owner: Member 2.

Contracts (ML-1 notebook plan):
    mask_landsat(img) -> ee.Image with unusable pixels masked
    to_celsius(img)   -> ee.Image band lst_c (°C)
    median_lst(col)   -> ee.Image band lst_c, per-pixel median
    export_template(img, aoi, cfg, path) -> template_30m.tif on disk

Also provided:
    study_outline(aoi, cfg)          -> study-area outline in the grid CRS
    masked_share(template, outline)  -> share of study-area cells without LST
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import numpy as np

# QA_PIXEL bits that make a pixel unusable (Landsat Collection 2)
QA_MASK_BITS = {
    "fill": 0,
    "dilated_cloud": 1,
    "cloud": 3,
    "cloud_shadow": 4,
    "water": 7,
}

# One number with all of those bits set, to test them in a single operation
QA_REJECT = sum(1 << bit for bit in QA_MASK_BITS.values())

# ST_B10 stored value -> kelvin, from the Landsat Collection 2 Level-2 product metadata
ST_SCALE = 0.00341802
ST_OFFSET = 149.0
KELVIN_AT_0C = 273.15

# Landsat UTM pixel edges sit 15 m off multiples of 30 m; the template follows them
LANDSAT_EDGE_OFFSET_M = 15.0
NODATA = -9999.0


def mask_landsat(img):
    """Mask fill, cloud, dilated cloud, cloud shadow and water pixels.

    A pixel is kept only if none of the ``QA_MASK_BITS`` flags are set in
    ``QA_PIXEL``. Pixels that were already masked stay masked.

    Args:
        img: ``ee.Image`` with the ``ST_B10`` and ``QA_PIXEL`` bands.

    Returns:
        The same image, bands and properties, with the flagged pixels masked.
    """
    clear = img.select("QA_PIXEL").bitwiseAnd(QA_REJECT).eq(0)
    return img.updateMask(clear)


def to_celsius(img):
    """Convert the ``ST_B10`` surface temperature band to degrees Celsius.

    ``lst_c = ST_B10 * 0.00341802 + 149.0 - 273.15``. Masked pixels stay masked.

    Args:
        img: ``ee.Image`` with the unscaled ``ST_B10`` band, normally already
            passed through ``mask_landsat``.

    Returns:
        ``ee.Image`` with the single floating-point band ``lst_c`` and the
        input image's properties.
    """
    import ee

    lst = (
        img.select("ST_B10")
        .multiply(ST_SCALE)
        .add(ST_OFFSET - KELVIN_AT_0C)
        .rename("lst_c")
    )
    # Band maths drops properties such as the acquisition date; copy them back
    return ee.Image(lst.copyProperties(img, img.propertyNames()))


def median_lst(col):
    """Per-pixel median land surface temperature over a collection.

    Each pixel uses only its unmasked observations; a pixel with none stays
    masked. The result has no native projection, so any export or statistic
    must state the CRS and grid explicitly.

    Args:
        col: ``ee.ImageCollection`` already masked and converted, e.g.
            ``landsat.map(mask_landsat).map(to_celsius)``.

    Returns:
        ``ee.Image`` with the single band ``lst_c``. Evaluating it fails if the
        collection is empty or has no ``lst_c`` band.
    """
    return col.median().select("lst_c")


def template_grid(
    bounds: tuple[float, float, float, float], size_m: float
) -> tuple[list[float], int, int]:
    """Smallest Landsat-aligned grid that covers ``bounds``.

    Args:
        bounds: ``(min_x, min_y, max_x, max_y)`` in the grid CRS, metres.
        size_m: Cell size in metres.

    Returns:
        ``(transform, width, height)``, where ``transform`` is
        ``[size, 0, left, 0, -size, top]`` and row 0 is the northern edge.
    """

    def snap(value, rounding):
        cells = rounding((value - LANDSAT_EDGE_OFFSET_M) / size_m)
        return cells * size_m + LANDSAT_EDGE_OFFSET_M

    min_x, min_y, max_x, max_y = bounds
    left, bottom = snap(min_x, math.floor), snap(min_y, math.floor)
    right, top = snap(max_x, math.ceil), snap(max_y, math.ceil)
    width = round((right - left) / size_m)
    height = round((top - bottom) / size_m)
    return [size_m, 0.0, left, 0.0, -size_m, top], width, height


def study_outline(aoi, cfg: dict[str, Any]):
    """Study-area outline in the grid CRS, as ``export_template`` uses it.

    ``aoi`` comes from ``aoi.to_ee``, which simplifies the boundary by up to
    10 m. Counting cells against this outline, not the original boundary, gives
    the same study-area cells as the template.

    Args:
        aoi: ``ee.Geometry`` from ``aoi.to_ee``.
        cfg: Settings from ``load_config``.

    Returns:
        ``geopandas.GeoSeries`` with one geometry in ``grid.crs``.
    """
    import geopandas as gpd
    from shapely.geometry import shape

    return gpd.GeoSeries([shape(aoi.getInfo())], crs="EPSG:4326").to_crs(cfg["grid"]["crs"])


def lst_gaps(df, aoi_gdf, cfg: dict[str, Any]) -> dict[str, int]:
    """Why cells of the feature table have no land surface temperature.

    The template was built with the simplified outline that ``aoi.to_ee`` sends
    to Earth Engine, while the table uses the exact boundary. Cells between the
    two never had a value. Needs no Earth Engine.

    Args:
        df: Feature table with x, y and lst_c.
        aoi_gdf: Study area from ``aoi.study_area``.
        cfg: Settings from ``load_config``.

    Returns:
        Dict with ``missing`` (cells without LST), ``outside_template_outline``
        (of those, cells outside the simplified outline) and
        ``no_clear_observation`` (the rest: cloud, shadow or water).
    """
    import geopandas as gpd
    from shapely.geometry import shape

    from .aoi import to_geojson

    crs = cfg["grid"]["crs"]
    outline = gpd.GeoSeries([shape(to_geojson(aoi_gdf))], crs="EPSG:4326").to_crs(crs).iloc[0]
    missing = df[df["lst_c"].isna()]
    inside = gpd.GeoSeries(gpd.points_from_xy(missing["x"], missing["y"]), crs=crs).within(outline)
    return {
        "missing": int(len(missing)),
        "outside_template_outline": int((~inside).sum()),
        "no_clear_observation": int(inside.sum()),
    }


def export_template(img, aoi, cfg: dict[str, Any], path: str | Path) -> Path:
    """Download the LST image as the team's template GeoTIFF.

    The grid uses ``grid.crs`` and ``grid.size_m``, aligned to the Landsat pixel
    edges and covering ``aoi``. The file holds one float32 band, ``lst_c``.
    Cells that are masked or whose centre is outside ``aoi`` hold ``NODATA``.

    The download is a single direct request, which suits a city-sized area.

    Args:
        img: ``ee.Image`` with an ``lst_c`` band, from ``median_lst``.
        aoi: ``ee.Geometry`` from ``aoi.to_ee``.
        cfg: Settings from ``load_config``.
        path: Output file; parent folders are created and an existing file is
            replaced.

    Returns:
        Path of the written GeoTIFF.
    """
    import ee
    import rasterio
    from rasterio.features import geometry_mask
    from rasterio.io import MemoryFile

    crs = cfg["grid"]["crs"]
    outline = study_outline(aoi, cfg)
    transform, width, height = template_grid(outline.total_bounds, float(cfg["grid"]["size_m"]))

    filled = img.select("lst_c").toFloat().unmask(NODATA, False)
    raw = ee.data.computePixels(
        {
            "expression": filled,
            "fileFormat": "GEO_TIFF",
            "grid": {
                "dimensions": {"width": width, "height": height},
                "affineTransform": {
                    "scaleX": transform[0],
                    "shearX": 0,
                    "translateX": transform[2],
                    "shearY": 0,
                    "scaleY": transform[4],
                    "translateY": transform[5],
                },
                "crsCode": crs,
            },
        }
    )

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with MemoryFile(raw) as memory, memory.open() as src:
        profile = src.profile
        data = src.read()
    # Applied here because Earth Engine's clip also keeps some cells centred just outside
    outside = geometry_mask(outline, (height, width), rasterio.Affine(*transform))
    data[:, outside] = NODATA
    profile.update(driver="GTiff", nodata=NODATA, compress="deflate")

    with rasterio.open(path, "w", **profile) as dst:
        dst.write(data)
        dst.set_band_description(1, "lst_c")
    return path


def masked_share(template: str | Path, outline) -> dict[str, float | int]:
    """Share of study-area cells that have no land surface temperature.

    The template holds ``NODATA`` both outside the study area and where no
    clear observation exists, so the outline is needed to tell them apart. A
    cell is in the study area when its centre is inside ``outline``, the same
    rule ``export_template`` uses.

    Args:
        template: Path of ``template_30m.tif``.
        outline: ``GeoSeries`` or ``GeoDataFrame`` of the study area, for
            example from ``study_outline``. It is reprojected to the template's
            CRS if it uses another one.

    Returns:
        Dict with ``study_cells`` (cells inside the outline), ``masked_cells``
        (of those, cells holding ``NODATA``) and ``masked_pct`` (percent).

    Raises:
        FileNotFoundError: The template does not exist.
        ValueError: No cell centre falls inside the outline.
    """
    import rasterio
    from rasterio.features import geometry_mask

    template = Path(template)
    if not template.exists():
        raise FileNotFoundError(f"Template not found: {template}")
    with rasterio.open(template) as src:
        data = src.read(1, masked=True)
        inside = geometry_mask(
            outline.to_crs(src.crs).geometry, src.shape, src.transform, invert=True
        )

    study_cells = int(inside.sum())
    if study_cells == 0:
        raise ValueError("The outline contains no cell centre of the template")
    masked_cells = int(np.ma.getmaskarray(data)[inside].sum())
    return {
        "study_cells": study_cells,
        "masked_cells": masked_cells,
        "masked_pct": 100 * masked_cells / study_cells,
    }
