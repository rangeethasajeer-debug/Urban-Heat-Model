"""Kitchener tree canopy coverage as a percentage of each template cell."""
from ._coverage import polygon_cover


def canopy_pct(canopy_path, template, *, coverage_path=None):
    return polygon_cover(canopy_path, template, coverage_path)
