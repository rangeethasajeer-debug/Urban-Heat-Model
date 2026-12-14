
from pathlib import Path

import pandas as pd
import geopandas as gpd
from shapely.geometry import box

from .cv import block_ids

PARTIAL_BELOW_PCT = 90


def study_blocks(cells, cfg, root, use_areas=True):
    """
    Blocks that cover the cells, in the grid CRS, as block_id and geometry.

    Reads the polygons set in cfg["blocks"] (path and id_field), limited to the
    bounding box of the cells. When no path is set, or use_areas is False,
    builds squares of model.block_size_m instead.
    """
    crs = cfg["grid"]["crs"]
    settings = cfg.get("blocks") or {}

    if use_areas and settings.get("path"):
        path = Path(root) / settings["path"]
        if not path.exists():
            raise FileNotFoundError(f"Block file not found: {path}")

        half = cfg["grid"]["size_m"] / 2
        extent = gpd.GeoSeries(
            [box(cells["x"].min() - half, cells["y"].min() - half,
                 cells["x"].max() + half, cells["y"].max() + half)],
            crs=crs
        )
        areas = gpd.read_file(path, bbox=extent)

        id_field = settings["id_field"]
        if id_field not in areas.columns:
            raise ValueError(f"Column '{id_field}' not in {path.name}; columns are: {list(areas.columns)}")

        blocks = areas[[id_field, "geometry"]].rename(columns={id_field: "block_id"}).to_crs(crs)
        blocks["block_id"] = blocks["block_id"].astype(str)
    else:
        size = cfg["model"]["block_size_m"]
        ids = sorted(block_ids(cells, size).unique())
        corners = [[int(part) * size for part in i.split("_")] for i in ids]
        blocks = gpd.GeoDataFrame(
            {"block_id": ids},
            geometry=[box(x, y, x + size, y + size) for x, y in corners],
            crs=crs
        )

    return blocks.sort_values("block_id").reset_index(drop=True)


def summarise_blocks(preds, blocks, *, cell_size_m, crs):
    """
    Block temperatures for the blocks that hold predicted cells.

    Blocks with no predicted cell are dropped. coverage_pct is the share of the
    block area covered by predicted cells; partial marks blocks under
    PARTIAL_BELOW_PCT, such as those crossing the edge of the study area.

    Returns the block table and a short record of what was dropped and flagged.
    """
    result = to_blocks(preds, blocks, crs=crs)
    empty = result["n_cells"] == 0
    result = result[~empty].reset_index(drop=True)

    area = result.to_crs(crs).area
    result["coverage_pct"] = (100 * result["n_cells"] * cell_size_m ** 2 / area).clip(upper=100).round(1)
    result["partial"] = result["coverage_pct"] < PARTIAL_BELOW_PCT

    record = {
        "rule": (f"Blocks with no predicted cell are dropped; partial marks blocks with "
                 f"predicted cells on less than {PARTIAL_BELOW_PCT}% of their area."),
        "blocks": int(len(result)),
        "dropped_empty": int(empty.sum()),
        "partial": int(result["partial"].sum()),
        "cells_aggregated": int(result["n_cells"].sum()),
    }
    return result, record


def to_blocks(preds, blocks_gdf, pred_col="lst_pred_c", *, crs):
    """
    Aggregate predicted temperatures from 30 m grid
    cells into geographical blocks.

    Returns mean, maximum, 90th percentile temperature
    and valid prediction count for each block.

    crs is the coordinate system of preds x and y
    (cfg["grid"]["crs"] for the template grid).
    """

    # 1. Check geographical boundaries
    if blocks_gdf.crs is None:
        raise ValueError("Block CRS is missing.")

    blocks = blocks_gdf[["block_id", "geometry"]].copy()

    if blocks["block_id"].duplicated().any():
        raise ValueError("Block IDs must be unique.")

    # 2. Convert cell coordinates into geographical points
    points = gpd.GeoDataFrame(
        preds[["cell_id", pred_col]].copy(),
        geometry=gpd.points_from_xy(preds["x"], preds["y"]),
        crs=crs
    )

    if points["cell_id"].duplicated().any():
        raise ValueError("Cell IDs must be unique.")

    # 3. Match coordinate systems
    points = points.to_crs(blocks.crs)

    # 4. Match each cell to a geographical block
    joined = gpd.sjoin(
        points,
        blocks,
        how="inner",
        predicate="intersects"
    )

    # Avoid counting boundary cells twice
    joined = joined.sort_values("block_id")
    joined = joined.drop_duplicates("cell_id")

    # 5. Calculate temperature statistics
    summary = joined.groupby("block_id").agg(
        lst_mean_c=(pred_col, "mean"),
        lst_max_c=(pred_col, "max"),
        lst_p90_c=(pred_col, lambda x: x.quantile(0.90)),
        n_cells=(pred_col, "count")
    ).reset_index()

    # 6. Keep all geographical blocks
    result = blocks.merge(summary, on="block_id", how="left")
    result["n_cells"] = result["n_cells"].fillna(0).astype(int)

    return result

def predict_grid(model, df, features):
    """
    Predict land surface temperature for grid cells
    with available input features.
    """

    # Keep cell identifiers and coordinates
    preds = df[["cell_id", "x", "y"]].copy()

    # Identify cells with complete input features
    valid = df[features].notna().all(axis=1)

    # Initialize the prediction column
    preds["lst_pred_c"] = float("nan")

    # Generate temperature predictions
    if valid.any():
        preds.loc[valid, "lst_pred_c"] = model.predict(
            df.loc[valid, features]
        )

    return preds

