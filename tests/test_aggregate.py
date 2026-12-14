
import pandas as pd
import geopandas as gpd
import pytest

from shapely.geometry import box
from ml1.aggregate import to_blocks


def test_to_blocks():

    # Sample temperature predictions
    preds = pd.DataFrame({
        "cell_id": ["A", "B", "C", "D"],
        "x": [15, 45, 15, 45],
        "y": [15, 15, 45, 45],
        "lst_pred_c": [30, 34, 32, 36]
    })

    # Sample geographical block
    blocks = gpd.GeoDataFrame(
        {"block_id": ["Block_1"]},
        geometry=[box(0, 0, 60, 60)],
        crs="EPSG:26917"
    )

    # Run the aggregation function
    result = to_blocks(preds, blocks, crs="EPSG:26917")

    # Check the results
    assert result.iloc[0]["lst_mean_c"] == 33
    assert result.iloc[0]["lst_max_c"] == 36
    assert result.iloc[0]["lst_p90_c"] == pytest.approx(35.4)
    assert result.iloc[0]["n_cells"] == 4

def test_predict_grid():
    from ml1.aggregate import predict_grid
    from ml1.models import fit_baseline

    df = pd.DataFrame({
        "cell_id": ["A", "B", "C", "D"],
        "x": [15, 45, 75, 105],
        "y": [15, 15, 15, 15],
        "ndvi": [0.2, 0.4, 0.3, float("nan")],
        "lst_c": [36.0, 32.0, float("nan"), 30.0]
    })

    model = fit_baseline(df)
    result = predict_grid(model, df, ["ndvi"])

    assert len(result) == 4
    assert result.loc[2, "lst_pred_c"] == pytest.approx(34)
    assert pd.isna(result.loc[3, "lst_pred_c"])


def test_empty_blocks():
    preds = pd.DataFrame({
        "cell_id": ["A"],
        "x": [15],
        "y": [15],
        "lst_pred_c": [30.0]
    })

    blocks = gpd.GeoDataFrame(
        {"block_id": ["Block_1", "Block_2"]},
        geometry=[
            box(0, 0, 30, 30),
            box(60, 60, 90, 90)
        ],
        crs="EPSG:26917"
    )

    result = to_blocks(preds, blocks, crs="EPSG:26917")
    empty = result[result["block_id"] == "Block_2"].iloc[0]

    assert len(result) == 2
    assert empty["n_cells"] == 0
    assert pd.isna(empty["lst_mean_c"])
    assert pd.isna(empty["lst_max_c"])
    assert pd.isna(empty["lst_p90_c"])


def test_cells_in_another_crs():
    preds = pd.DataFrame({
        "cell_id": ["A"],
        "x": [-80.49],
        "y": [43.45],
        "lst_pred_c": [30.0]
    })

    blocks = gpd.GeoDataFrame(
        {"block_id": ["Block_1"]},
        geometry=[box(-80.5, 43.4, -80.4, 43.5)],
        crs="EPSG:4326"
    ).to_crs("EPSG:26917")

    result = to_blocks(preds, blocks, crs="EPSG:4326")

    assert result.iloc[0]["n_cells"] == 1
