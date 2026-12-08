"""Summer Landsat 8/9 and Sentinel-2 collections for the study area (T-01, UHM-45). Owner: Member 1.

Contracts (ML-1 notebook plan):
    landsat_summer(aoi, cfg)   -> ee.ImageCollection (L8 + L9, Collection 2 Level-2)
    sentinel2_summer(aoi, cfg) -> ee.ImageCollection (S2 SR harmonized)

Images stay in Earth Engine. Masking, LST in °C and exports on the 30 m
template grid are Member 2's work (lst.py, s2_indices.py).
"""

from __future__ import annotations

import calendar
from datetime import date, datetime, timezone
from typing import Any

import pandas as pd

# Bands kept for the next steps (override in config.yaml under imagery.*_bands)
LANDSAT_BANDS = ["ST_B10", "QA_PIXEL"]                       # thermal + cloud/shadow/water flags
SENTINEL2_BANDS = ["B2", "B3", "B4", "B8", "B11", "SCL"]     # NDVI, NDBI, scene classification

LANDSAT_CLOUD_PROP = "CLOUD_COVER"
SENTINEL2_CLOUD_PROP = "CLOUDY_PIXEL_PERCENTAGE"


def summer_date_ranges(years: list[int], months: list[int]) -> list[tuple[str, str]]:
    """Return (start, end) date strings, one per configured month and year.

    ``end`` is exclusive (the first day of the next month), as Earth Engine's
    ``filterDate`` expects. Works for any set of months, contiguous or not.
    """
    ranges = []
    for y in sorted(years):
        for m in sorted(months):
            last_day = calendar.monthrange(y, m)[1]
            start = date(y, m, 1)
            end = date(y, m, last_day).toordinal() + 1
            ranges.append((start.isoformat(), date.fromordinal(end).isoformat()))
    return ranges


def _summer_filter(cfg: dict[str, Any]):
    import ee

    ranges = summer_date_ranges(cfg["dates"]["years"], cfg["dates"]["months"])
    return ee.Filter.Or(*[ee.Filter.date(start, end) for start, end in ranges])


def landsat_summer(aoi, cfg: dict[str, Any]):
    """Landsat 8 and 9 Level-2 scenes over the study area for the configured summers.

    Filters: intersects ``aoi``; dates from ``dates.years`` x ``dates.months``;
    scene ``CLOUD_COVER`` <= ``imagery.cloud_cover_max``. Keeps ``ST_B10`` and
    ``QA_PIXEL`` (Member 2 needs QA_PIXEL for cloud masking).

    Args:
        aoi: ``ee.Geometry`` from ``aoi.to_ee``.
        cfg: Settings from ``load_config``.

    Returns:
        ``ee.ImageCollection`` sorted by acquisition time.
    """
    import ee

    img = cfg["imagery"]
    bands = img.get("landsat_bands", LANDSAT_BANDS)
    date_filter = _summer_filter(cfg)

    cols = [
        ee.ImageCollection(cid)
        .filterBounds(aoi)
        .filter(date_filter)
        .filter(ee.Filter.lte(LANDSAT_CLOUD_PROP, img["cloud_cover_max"]))
        .select(bands)
        for cid in img["landsat_collections"]
    ]
    merged = cols[0]
    for c in cols[1:]:
        merged = merged.merge(c)
    return merged.sort("system:time_start")


def sentinel2_summer(aoi, cfg: dict[str, Any]):
    """Sentinel-2 SR harmonized scenes over the study area for the configured summers.

    Same date and area filters as Landsat; cloud filter on
    ``CLOUDY_PIXEL_PERCENTAGE`` (whole tile) <= ``imagery.cloud_cover_max``.
    Keeps B2, B3, B4, B8, B11 and SCL.
    """
    import ee

    img = cfg["imagery"]
    bands = img.get("sentinel2_bands", SENTINEL2_BANDS)
    return (
        ee.ImageCollection(img["sentinel2_collection"])
        .filterBounds(aoi)
        .filter(_summer_filter(cfg))
        .filter(ee.Filter.lte(SENTINEL2_CLOUD_PROP, img["cloud_cover_max"]))
        .select(bands)
        .sort("system:time_start")
    )


def scene_table(col, sensor: str) -> pd.DataFrame:
    """List the scenes in a collection with one Earth Engine request.

    Args:
        col: Collection from ``landsat_summer`` or ``sentinel2_summer``.
        sensor: ``"landsat"`` or ``"sentinel2"`` (picks the ID and cloud properties).

    Returns:
        DataFrame with ``scene_id``, ``date``, ``year``, ``cloud_cover_pct``
        and ``source``, sorted by date. Empty if the collection has no scenes.
    """
    import ee

    if sensor == "landsat":
        props = ["LANDSAT_PRODUCT_ID", "system:time_start", LANDSAT_CLOUD_PROP, "SPACECRAFT_ID"]
    elif sensor == "sentinel2":
        props = ["PRODUCT_ID", "system:time_start", SENTINEL2_CLOUD_PROP, "MGRS_TILE"]
    else:
        raise ValueError("sensor must be 'landsat' or 'sentinel2'")

    rows = col.reduceColumns(ee.Reducer.toList(len(props)), props).get("list").getInfo()
    return scenes_to_frame(rows, sensor)


def scenes_to_frame(rows: list[list[Any]], sensor: str) -> pd.DataFrame:
    """Turn ``[id, time_start_ms, cloud, source]`` rows into a tidy DataFrame."""
    cols = ["scene_id", "time_start", "cloud_cover_pct", "source"]
    df = pd.DataFrame(rows, columns=cols)
    if df.empty:
        return pd.DataFrame(columns=["scene_id", "date", "year", "cloud_cover_pct", "source", "sensor"])
    df["date"] = [
        datetime.fromtimestamp(ms / 1000, tz=timezone.utc).date() for ms in df["time_start"]
    ]
    df["year"] = [d.year for d in df["date"]]
    df["cloud_cover_pct"] = df["cloud_cover_pct"].astype(float).round(1)
    df["sensor"] = sensor
    return (
        df.drop(columns="time_start")
        .sort_values(["date", "scene_id"])
        .reset_index(drop=True)[["scene_id", "date", "year", "cloud_cover_pct", "source", "sensor"]]
    )


def counts_by_year(scenes: pd.DataFrame, years: list[int] | None = None) -> pd.Series:
    """Scene count per year; configured years with no scenes show 0."""
    counts = scenes.groupby("year").size() if not scenes.empty else pd.Series(dtype=int)
    if years is not None:
        counts = counts.reindex(sorted(years), fill_value=0)
    counts.index.name = "year"
    return counts.astype(int)
