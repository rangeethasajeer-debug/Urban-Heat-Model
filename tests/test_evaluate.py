import pandas as pd
import pytest

from sklearn.linear_model import LinearRegression
from ml1.evaluate import driver_sentences, importance, residuals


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


def test_driver_sentences():
    df = pd.DataFrame({
        "lst_c": [30.0, 30.0, 34.0, 34.0, 38.0, 38.0],
        "impervious_pct": [0, 10, 40, 50, 90, 100],
        "landcover": [10, 10, 30, 30, 50, 50]
    })
    table = pd.DataFrame({"feature": ["impervious_pct", "landcover"], "importance_mean": [0.6, 0.2]})

    first, second = driver_sentences(df, table)

    assert first.startswith("Impervious surface: cells at or below 10% averaged 30.0 °C")
    assert "above 90% averaged 38.0 °C" in first
    assert "Tree cover averaged 30.0 °C, Built-up 38.0 °C" in second
