import pandas as pd
from sklearn.inspection import permutation_importance

from .schema import WORLDCOVER_CLASSES

LABELS = {
    "ndvi": ("Vegetation index (NDVI)", ""),
    "ndbi": ("Built-up index (NDBI)", ""),
    "impervious_pct": ("Impervious surface", "%"),
    "canopy_pct": ("Tree canopy", "%"),
    "building_pct": ("Building cover", "%"),
    "landcover": ("Land cover", ""),
    "elevation_m": ("Elevation", " m"),
    "surface_height_m": ("Surface height", " m"),
}


def importance(model, X, y, seed=None):
    """Calculate permutation feature importance."""

    result = permutation_importance(
        model,
        X,
        y,
        n_repeats=10,
        random_state=seed,
        scoring="neg_root_mean_squared_error"
    )

    table = pd.DataFrame({
        "feature": X.columns,
        "importance_mean": result.importances_mean,
        "importance_std": result.importances_std
    })

    return table.sort_values(
        "importance_mean",
        ascending=False
    ).reset_index(drop=True)


def residuals(df, preds):
    """Calculate observed minus predicted temperature."""

    result = df[["cell_id", "x", "y", "lst_c"]].copy()

    result["lst_pred_c"] = preds.reindex(df.index)

    result["residual_c"] = (
        result["lst_c"] - result["lst_pred_c"]
    )

    return result


def driver_sentences(df, importance_table, n=3):
    """
    One plain sentence for each of the n most important features.

    Each sentence compares the mean observed temperature of the cells with the
    lowest and the highest values (about a fifth each), or of the coolest and
    hottest land cover class. They describe the data; they are not the effect
    of changing one feature, since features are correlated.
    """
    data = df.dropna(subset=["lst_c", *importance_table["feature"]])
    sentences = []

    for row in importance_table.head(n).itertuples():
        label, unit = LABELS.get(row.feature, (row.feature, ""))

        if row.feature == "landcover":
            means = data.groupby(row.feature)["lst_c"].mean().sort_values()
            text = (f"{WORLDCOVER_CLASSES[int(means.index[0])]} averaged {means.iloc[0]:.1f} °C, "
                    f"{WORLDCOVER_CLASSES[int(means.index[-1])]} {means.iloc[-1]:.1f} °C")
        else:
            bins = pd.qcut(data[row.feature].astype(float), 5, duplicates="drop")
            means = data.groupby(bins, observed=True)["lst_c"].mean()
            text = (f"cells at or below {means.index[0].right:.3g}{unit} averaged {means.iloc[0]:.1f} °C, "
                    f"cells above {means.index[-1].left:.3g}{unit} averaged {means.iloc[-1]:.1f} °C")

        sentences.append(f"{label}: {text} (RMSE rises {row.importance_mean:.2f} °C when shuffled).")

    return sentences
