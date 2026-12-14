
import pandas as pd
import geopandas as gpd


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

