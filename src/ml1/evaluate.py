import pandas as pd
from sklearn.inspection import permutation_importance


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