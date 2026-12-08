"""Study area for ML-1: Kitchener boundary, buffered, in the modelling CRS. Owner: Member 1.

Contracts (ML-1 notebook plan):
    study_area(cfg) -> GeoDataFrame: buffered Kitchener boundary (EPSG:26917)
    to_ee(gdf)      -> ee.Geometry
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import geopandas as gpd
from shapely.geometry import mapping


def study_area(cfg: dict[str, Any], root: str | Path | None = None) -> gpd.GeoDataFrame:
    """Load the city boundary, keep the configured city, reproject and buffer it.

    Settings used (config.yaml):
        study_area.boundary_path   file to read (GeoJSON or any format GeoPandas reads)
        study_area.boundary_field  column holding the municipality name (optional)
        study_area.boundary_filter value to keep in that column, matched exactly
        study_area.buffer_m        buffer in metres
        study_area.name            label stored on the output
        grid.crs                   modelling CRS, e.g. EPSG:26917

    Args:
        cfg: Settings from ``load_config``.
        root: Folder that relative paths are resolved from; defaults to the
            current working directory.

    Returns:
        One-row GeoDataFrame in ``grid.crs`` with columns ``name``,
        ``buffer_m``, ``area_km2`` and the buffered boundary as ``geometry``.

    Raises:
        FileNotFoundError: The boundary file does not exist.
        ValueError: The filter column is missing, no row matches the filter,
            or the file has no CRS.
    """
    sa = cfg["study_area"]
    target_crs = cfg["grid"]["crs"]

    path = Path(sa["boundary_path"])
    if not path.is_absolute() and root is not None:
        path = Path(root) / path
    if not path.exists():
        raise FileNotFoundError(f"Boundary file not found: {path}")

    gdf = gpd.read_file(path)

    field = sa.get("boundary_field")
    value = sa.get("boundary_filter")
    if field:
        if field not in gdf.columns:
            raise ValueError(
                f"Column '{field}' not in {path.name}; columns are: {list(gdf.columns)}"
            )
        matched = gdf[gdf[field] == value]
        if matched.empty:
            options = sorted(gdf[field].dropna().astype(str).unique())
            raise ValueError(f"No row with {field} == '{value}'. Values found: {options}")
        gdf = matched

    if gdf.crs is None:
        raise ValueError(f"{path.name} has no CRS; cannot reproject to {target_crs}")

    gdf = gdf.to_crs(target_crs)
    city = gdf.geometry.make_valid().union_all()
    buffered = city.buffer(float(sa["buffer_m"]))

    return gpd.GeoDataFrame(
        {
            "name": [sa.get("name", value)],
            "buffer_m": [float(sa["buffer_m"])],
            "area_km2": [round(buffered.area / 1e6, 2)],
        },
        geometry=[buffered],
        crs=target_crs,
    )


def to_geojson(gdf: gpd.GeoDataFrame, simplify_m: float = 10.0) -> dict[str, Any]:
    """Return the study area as a GeoJSON geometry dict in EPSG:4326.

    The outline is simplified by ``simplify_m`` metres (in the projected CRS)
    before reprojecting, so Earth Engine requests stay small. 10 m is a third
    of a 30 m grid cell, so the grid it produces does not change.
    """
    if gdf.crs is None:
        raise ValueError("GeoDataFrame has no CRS")
    geom = gdf.geometry.union_all()
    if simplify_m and gdf.crs.is_projected:
        geom = geom.simplify(simplify_m, preserve_topology=True)
    geom_4326 = gpd.GeoSeries([geom], crs=gdf.crs).to_crs("EPSG:4326").iloc[0]
    return mapping(geom_4326)


def to_ee(gdf: gpd.GeoDataFrame, simplify_m: float = 10.0):
    """Convert the study area to an ``ee.Geometry`` for Earth Engine filters and exports.

    Earth Engine must already be initialised (``ee.Initialize(project=...)``).
    Edges are kept planar (``geodesic=False``) to match the source boundary.
    """
    import ee  # imported here so the rest of the module works without Earth Engine

    return ee.Geometry(to_geojson(gdf, simplify_m), None, False)
