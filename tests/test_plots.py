import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from matplotlib.figure import Figure
from ml1.plots import feature_maps, importance_chart, raster_map


def test_temperature_map():
    df = pd.DataFrame({
        "x": [15, 45, 75],
        "y": [15, 45, 75],
        "lst_pred_c": [30.0, 32.0, 35.0]
    })

    fig = raster_map(
        df, "lst_pred_c", "Temperature Map"
    )

    assert isinstance(fig, Figure)
    assert fig.axes[0].get_title() == "Temperature Map"

    plt.close(fig)


def test_residual_map():
    df = pd.DataFrame({
        "x": [15, 45, 75],
        "y": [15, 45, 75],
        "residual_c": [-2.0, 0.0, 3.0]
    })

    fig = raster_map(
        df, "residual_c", "Residual Map"
    )

    assert isinstance(fig, Figure)
    assert fig.axes[0].get_title() == "Residual Map"
    assert fig.axes[0].collections[0].get_clim() == (-3.0, 3.0)

    plt.close(fig)


@pytest.mark.parametrize("col", ["lst_pred_c", "residual_c"])
def test_map_with_no_data(col):
    df = pd.DataFrame({
        "x": [15.0, 45.0],
        "y": [15.0, 45.0],
        col: pd.array([None, None], dtype="Float64")
    })

    fig = raster_map(df, col, "Empty Map")

    assert isinstance(fig, Figure)

    plt.close(fig)


def test_feature_maps():
    df = pd.DataFrame({
        "x": [15.0, 45.0, 15.0, 45.0],
        "y": [45.0, 45.0, 15.0, 15.0],
        "ndvi": [0.1, 0.2, 0.3, None],
        "landcover": pd.array([10, 50, 50, None], dtype="Int16"),
    })

    fig = feature_maps(df, ["ndvi", "landcover"])

    ndvi, landcover = fig.axes[0], fig.axes[1]
    values = ndvi.images[0].get_array()
    assert values.shape == (2, 2)
    assert values[0, 0] == pytest.approx(0.1)          # north-west cell stays top left
    assert values.mask[1, 1]                           # missing value stays empty
    assert list(ndvi.images[0].get_extent()) == [0, 60, 0, 60]
    names = [text.get_text() for text in landcover.get_legend().get_texts()]
    assert names == ["Tree cover", "Built-up"]

    plt.close(fig)


def test_importance_chart():
    table = pd.DataFrame({
        "feature": ["ndvi", "impervious_pct"],
        "importance_mean": [0.1, 0.5],
        "importance_std": [0.01, 0.02],
    })

    fig = importance_chart(table)

    ax = fig.axes[0]
    assert [bar.get_width() for bar in ax.patches] == [0.1, 0.5]     # largest drawn last, at the top
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Vegetation index (NDVI)", "Impervious surface"]

    plt.close(fig)
