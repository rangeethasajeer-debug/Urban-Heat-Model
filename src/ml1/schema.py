"""Feature table schema shared by stack.py, the sample table and the modelling code.

One row per 30 m cell; matches "Feature table schema" in the ML-1 notebook plan.
Change it only after the team agrees (contract change).
"""

# column -> (pandas dtype, unit / meaning)
SCHEMA = {
    "cell_id": ("string", "row_col on the template grid"),
    "x": ("float64", "cell centre, EPSG:26917 metres"),
    "y": ("float64", "cell centre, EPSG:26917 metres"),
    "lst_c": ("float64", "°C, target; missing where masked"),
    "ndvi": ("float64", "-1 to 1"),
    "ndbi": ("float64", "-1 to 1"),
    "impervious_pct": ("float64", "% of cell"),
    "canopy_pct": ("float64", "% of cell"),
    "building_pct": ("float64", "% of cell"),
    "landcover": ("int64", "ESA WorldCover class code"),
    "elevation_m": ("float64", "m"),
    "surface_height_m": ("float64", "m (DSM - DTM)"),
}

COLUMNS = list(SCHEMA)
TARGET = "lst_c"
FEATURES = [c for c in COLUMNS if c not in ("cell_id", "x", "y", TARGET)]

# ESA WorldCover v200 class codes
WORLDCOVER_CLASSES = {
    10: "Tree cover",
    20: "Shrubland",
    30: "Grassland",
    40: "Cropland",
    50: "Built-up",
    60: "Bare / sparse vegetation",
    70: "Snow and ice",
    80: "Permanent water bodies",
    90: "Herbaceous wetland",
    95: "Mangroves",
    100: "Moss and lichen",
}
