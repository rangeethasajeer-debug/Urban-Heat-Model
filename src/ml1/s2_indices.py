"""Summer NDVI and NDBI from Sentinel-2 on the template grid (T-03, UHM-47). Owner: Member 2.

Contract (ML-1 notebook plan):
    s2_indices(col, template) -> GeoTIFF bands ndvi, ndbi on the template grid

Processing order: mask each scene, take the per-pixel median reflectance,
average it into the template cells, then compute the two indices.

Contains modified Copernicus Sentinel data.
"""

from __future__ import annotations

from pathlib import Path

# Scene Classification Layer (SCL) classes that do not show the ground
SCL_REJECT = {
    "no_data": 0,
    "saturated_or_defective": 1,
    "cloud_shadow": 3,
    "cloud_medium_probability": 8,
    "cloud_high_probability": 9,
    "thin_cirrus": 10,
    "snow_or_ice": 11,
}

BANDS = ["B4", "B8", "B11"]  # red, near infrared, short-wave infrared
NATIVE_SCALE_M = 10          # finest resolution of those bands (B11 is 20 m)
NODATA = -9999.0
OUTPUT_NAME = "s2_indices_30m.tif"


def mask_s2(img):
    """Mask the pixels whose SCL class is in ``SCL_REJECT``.

    Args:
        img: ``ee.Image`` with an ``SCL`` band.

    Returns:
        The same image with those pixels masked; existing masks are kept.
    """
    rejected = list(SCL_REJECT.values())
    keep = img.select("SCL").remap(rejected, [0] * len(rejected), 1)
    return img.updateMask(keep)


def _index(a, b, name: str):
    """``(a - b) / (a + b)``, masked where the sum is zero."""
    total = a.add(b)
    # Earth Engine returns 0 for division by zero, so mask those pixels instead
    return a.subtract(b).divide(total).updateMask(total.neq(0)).rename(name)


def add_indices(reflectance):
    """NDVI and NDBI from an image with bands ``B4``, ``B8`` and ``B11``.

    ``ndvi = (B8 - B4) / (B8 + B4)`` and ``ndbi = (B11 - B8) / (B11 + B8)``.
    """
    red, nir, swir = (reflectance.select(band) for band in BANDS)
    return _index(nir, red, "ndvi").addBands(_index(swir, nir, "ndbi"))


def s2_indices(col, template: str | Path) -> Path:
    """Write summer NDVI and NDBI as a GeoTIFF on the template grid.

    The output has the template's CRS, transform and size, with float32 bands
    ``ndvi`` and ``ndbi``. Every cell of the rectangle is filled, including
    cells outside the study area; a cell holds ``NODATA`` only if it has no
    usable observation. Choose study-area cells from the template or boundary.

    Args:
        col: ``ee.ImageCollection`` from ``sentinel2_summer``.
        template: Path of ``template_30m.tif``.

    Returns:
        Path of the written file, ``s2_indices_30m.tif`` beside the template.

    Raises:
        FileNotFoundError: The template does not exist.
    """
    import ee
    import rasterio
    from rasterio.io import MemoryFile

    template = Path(template)
    if not template.exists():
        raise FileNotFoundError(f"Template not found: {template}")
    with rasterio.open(template) as src:
        crs, transform, width, height = src.crs.to_string(), src.transform, src.width, src.height

    reflectance = (
        col.map(mask_s2)
        .select(BANDS)
        .median()
        # A median has no resolution of its own; state it so cells can be averaged
        .setDefaultProjection(ee.Projection(crs).atScale(NATIVE_SCALE_M))
        .reduceResolution(ee.Reducer.mean(), False, 64)
    )
    filled = add_indices(reflectance).toFloat().unmask(NODATA, False)
    raw = ee.data.computePixels(
        {
            "expression": filled,
            "fileFormat": "GEO_TIFF",
            "grid": {
                "dimensions": {"width": width, "height": height},
                "affineTransform": {
                    "scaleX": transform.a,
                    "shearX": transform.b,
                    "translateX": transform.c,
                    "shearY": transform.d,
                    "scaleY": transform.e,
                    "translateY": transform.f,
                },
                "crsCode": crs,
            },
        }
    )

    with MemoryFile(raw) as memory, memory.open() as downloaded:
        profile = downloaded.profile
        data = downloaded.read()
    profile.update(driver="GTiff", nodata=NODATA, compress="deflate")

    out = template.with_name(OUTPUT_NAME)
    with rasterio.open(out, "w", **profile) as dst:
        dst.write(data)
        dst.descriptions = ("ndvi", "ndbi")
    return out
