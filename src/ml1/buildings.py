"""Kitchener building footprint coverage as a percentage of each template cell."""
from ._coverage import polygon_cover


def building_pct(footprints_path, template, *, coverage_path=None):
    return polygon_cover(footprints_path, template, coverage_path)
