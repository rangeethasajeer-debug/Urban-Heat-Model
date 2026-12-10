import pandas as pd
import pytest

from sklearn.linear_model import LinearRegression
from ml1.evaluate import importance, residuals


def test_importance():
    X = pd.DataFrame({
        "ndvi": [0.1, 0.2, 0.3, 0.4, 0.5],
        "canopy_pct": [10, 10, 10, 10, 10]
    })

    y = pd.Series([36, 34, 32, 30, 28])

    model = LinearRegression().fit(X, y)

    result = importance(model, X, y, seed=42)

    assert len(result) == 2
    assert result.iloc[0]["feature"] == "ndvi"
    assert result.iloc[0]["importance_mean"] > 0


def test_residuals():
    df = pd.DataFrame({
        "cell_id": ["A", "B", "C"],
        "x": [15, 45, 75],
        "y": [15, 15, 15],
        "lst_c": [35.0, 30.0, 32.0]
    })

    preds = pd.Series([32.0, 31.0, 32.0])

    result = residuals(df, preds)

    assert result["residual_c"].tolist() == pytest.approx(
        [3.0, -1.0, 0.0]
    )