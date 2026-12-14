import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from matplotlib.figure import Figure
from ml1.plots import raster_map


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
