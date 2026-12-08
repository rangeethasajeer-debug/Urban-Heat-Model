"""Land surface temperature target from Landsat 8/9 Level-2 (T-02, UHM-46). Owner: Member 2.

Contracts (ML-1 notebook plan):
    mask_landsat(img) -> ee.Image with unusable pixels masked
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
