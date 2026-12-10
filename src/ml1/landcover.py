"""ESA WorldCover land class and built-up fraction on the ML-1 grid."""
import numpy as np
import rasterio

from ._grid import Grid


def worldcover_layers(aoi, template):
    """Build an Earth Engine image with impervious_pct and landcover bands.

    impervious_pct is a proxy based on the area mapped as WorldCover class 50.
    Pass an ee.Geometry for aoi after initializing Earth Engine.
    """
    import ee

    grid = Grid.from_template(template)
    classes = ee.Image(ee.ImageCollection("ESA/WorldCover/v200").first()).select("Map")
    alignment = {"crs": grid.crs.to_string(), "crsTransform": list(grid.transform)[:6]}
    built_up = (
        classes.eq(50)
        .reduceResolution(reducer=ee.Reducer.mean(), maxPixels=256)
        .reproject(**alignment)
        .multiply(100)
        .rename("impervious_pct")
    )
    dominant = (
        classes.reduceResolution(reducer=ee.Reducer.mode(), maxPixels=256)
        .reproject(**alignment)
        .rename("landcover")
    )
    return built_up.addBands(dominant).toFloat().clip(aoi)


def export_worldcover(aoi, template, *, folder=None):
    """Start and return an Earth Engine Drive task for a template-aligned GeoTIFF."""
    import ee

    grid = Grid.from_template(template)
    image = worldcover_layers(aoi, template).unmask(-9999, sameFootprint=False)
    region = ee.Geometry.Rectangle(list(grid.bounds), proj=grid.crs.to_string(), geodesic=False)
    destination = {"folder": folder} if folder else {}
    task = ee.batch.Export.image.toDrive(
        image=image, description="worldcover_30m", region=region,
        crs=grid.crs.to_string(), crsTransform=list(grid.transform)[:6],
        fileFormat="GeoTIFF", formatOptions={"noData": -9999}, **destination,
    )
    task.start()
    return task


def read_worldcover(path, template):
    """Return the exported bands as (impervious_pct, landcover) arrays."""
    grid = Grid.from_template(template)
    with rasterio.open(path) as src:
        grid.verify(src)
        if src.count != 2:
            raise ValueError("Expected two bands ordered as impervious_pct and landcover.")
        values = src.read(masked=True).astype(np.float32).filled(np.nan)
    return values[0], values[1]
