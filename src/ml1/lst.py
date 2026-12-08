"""Land surface temperature target from Landsat 8/9 Level-2 (T-02, UHM-46). Owner: Member 2.

Contracts (ML-1 notebook plan):
    mask_landsat(img) -> ee.Image with unusable pixels masked
    to_celsius(img)   -> ee.Image band lst_c (°C)
    median_lst(col)   -> ee.Image band lst_c, per-pixel median
"""

from __future__ import annotations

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
