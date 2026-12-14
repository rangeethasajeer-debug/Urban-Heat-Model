"""Models and spatial cross-validation (Member 4).

Contract (agreed names): fit_baseline, fit_rf, fit_xgb, cross_validate(df, model, features).
Target is `lst_c` (°C). Rows where the target or a feature is missing (for example Landsat-masked cells) are dropped.

  fit_baseline(df)                  NDVI-only linear regression
  fit_rf(df, features, params)      Random Forest
  fit_xgb(df, features, params)     XGBoost
  cross_validate(df, model, ...)    spatial-block CV -> metrics per fold + overall (pooled out-of-fold)

`landcover` (WorldCover class code) is a category, so it is one-hot encoded inside each pipeline; every other
feature is numeric. Tuning (param_grid) runs INSIDE each outer training split, with spatial inner folds, so the
test fold never influences hyperparameters.

Models are fitted with n_jobs cores but always predict with one: several threads add up the trees' outputs in a
varying order, which changes the last digits from run to run.

cross_validate scores every model on the same cells (target and all FEATURES present), so their metrics compare.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GridSearchCV, GroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .cv import DEFAULTS, assign_folds

TARGET = "lst_c"
CATEGORICAL = ["landcover"]
BASELINE_FEATURES = ["ndvi"]
FEATURES = ["ndvi", "ndbi", "impervious_pct", "canopy_pct", "landcover",
            "elevation_m", "surface_height_m", "building_pct"]
RF_GRID = {"model__n_estimators": [200, 400], "model__max_depth": [None, 12], "model__min_samples_leaf": [1, 5],
           "model__max_features": [0.5, 1.0]}
XGB_GRID = {"model__n_estimators": [200, 400], "model__max_depth": [3, 6], "model__learning_rate": [0.05, 0.1]}


# ------------------------------------------------------------------ helpers
def clean(df: pd.DataFrame, features: list[str], target: str = TARGET) -> pd.DataFrame:
    """Drop rows with a missing target or feature value."""
    missing = [c for c in features + [target] if c not in df.columns]
    if missing:
        raise KeyError(f"missing columns: {missing}")
    return df.dropna(subset=features + [target])


def _pipeline(estimator, features: list[str]) -> Pipeline:
    cats = [f for f in features if f in CATEGORICAL]
    pre = ColumnTransformer([("cat", OneHotEncoder(handle_unknown="ignore"), cats)] if cats else [],
                            remainder="passthrough")
    return Pipeline([("prep", pre), ("model", estimator)])


def make_model(name: str, features: list[str], seed: int = DEFAULTS["seed"], params: dict | None = None,
               n_jobs: int = -1) -> Pipeline:
    """Unfitted pipeline for 'baseline', 'rf' or 'xgb'. params are estimator keyword arguments."""
    params = params or {}
    if name == "baseline":
        est = LinearRegression(**params)
    elif name == "rf":
        est = RandomForestRegressor(random_state=seed, n_jobs=n_jobs, **{"n_estimators": 300, **params})
    elif name == "xgb":
        from xgboost import XGBRegressor
        est = XGBRegressor(random_state=seed, n_jobs=n_jobs, **{"n_estimators": 300, "max_depth": 4, "learning_rate": 0.08, **params})
    else:
        raise ValueError(f"unknown model '{name}' (use baseline, rf or xgb)")
    return _pipeline(est, features)


def _single_core(est: Pipeline) -> Pipeline:
    """Make a model predict with one core, so predictions are identical from run to run."""
    return est.set_params(model__n_jobs=1)


def _neg_rmse(est: Pipeline, x: pd.DataFrame, y: pd.Series) -> float:
    """Tuning score (higher is better), computed with single-core predictions."""
    return -metrics(y, _single_core(est).predict(x))["rmse"]


def _fit(name, df, features, target, seed, params, n_jobs=-1):
    d = clean(df, features, target)
    return _single_core(make_model(name, features, seed, params, n_jobs=n_jobs).fit(d[features], d[target]))


# ------------------------------------------------------------------ contract functions
def fit_baseline(df: pd.DataFrame, features: list[str] = BASELINE_FEATURES, target: str = TARGET):
    """NDVI-only linear regression: the benchmark every other model must beat."""
    return _fit("baseline", df, list(features), target, DEFAULTS["seed"], None)


def fit_rf(df: pd.DataFrame, features: list[str] = FEATURES, target: str = TARGET,
           params: dict | None = None, seed: int = DEFAULTS["seed"], n_jobs: int = -1):
    return _fit("rf", df, list(features), target, seed, params, n_jobs=n_jobs)


def fit_xgb(df: pd.DataFrame, features: list[str] = FEATURES, target: str = TARGET,
            params: dict | None = None, seed: int = DEFAULTS["seed"]):
    return _fit("xgb", df, list(features), target, seed, params)


def metrics(y_true, y_pred) -> dict:
    return {"rmse": float(np.sqrt(mean_squared_error(y_true, y_pred))),
            "mae": float(mean_absolute_error(y_true, y_pred)),
            "r2": float(r2_score(y_true, y_pred))}


def cross_validate(df: pd.DataFrame, model: str, features: list[str] | None = None, target: str = TARGET,
                   param_grid: dict | None = None, params: dict | None = None, inner_folds: int = 3,
                   block_m: float = DEFAULTS["block_m"], n_folds: int = DEFAULTS["n_folds"],
                   seed: int = DEFAULTS["seed"], return_oof: bool = False, n_jobs: int = -1):
    """Spatial-block cross-validation.

    df         feature table; if it has no `fold` column, folds are assigned with assign_folds()
    model      'baseline', 'rf' or 'xgb'
               Only cells with the target, `features` and every FEATURES column of df present are used, whatever
               the model, so the baseline is scored on the same cells as the other models.
    param_grid optional grid (keys like 'model__max_depth'); tuned inside each outer training split
    Returns a metrics table: one row per fold (fold, n_train, n_test, rmse, mae, r2, best_params)
    plus an 'overall' row computed on all out-of-fold predictions pooled together.
    With return_oof=True also returns a Series of out-of-fold predictions indexed like df (for residual maps).
    """
    features = list(features or (BASELINE_FEATURES if model == "baseline" else FEATURES))
    data = df if "fold" in df.columns else assign_folds(df, block_m, n_folds, seed)
    same_cells = [f for f in FEATURES if f in data.columns]
    data = clean(data, list(dict.fromkeys(features + same_cells)), target)
    if "block_id" not in data.columns:
        from .cv import block_ids
        data = data.assign(block_id=block_ids(data, block_m))

    oof = pd.Series(np.nan, index=data.index, name=f"{model}_pred")
    rows = []
    for k in sorted(data["fold"].unique()):
        test = data[data["fold"] == k]
        train = data[data["fold"] != k]
        best = None
        est = make_model(model, features, seed, params, n_jobs=n_jobs)
        if param_grid:                                           # tuning uses ONLY the training split
            n_groups = train["block_id"].nunique()
            search = GridSearchCV(est, param_grid, cv=GroupKFold(n_splits=min(inner_folds, n_groups)),
                                  scoring=_neg_rmse, n_jobs=1, refit=True)
            search.fit(train[features], train[target], groups=train["block_id"])
            est, best = search.best_estimator_, search.best_params_
            del search
        else:
            est.fit(train[features], train[target])
        pred = _single_core(est).predict(test[features])
        oof.loc[test.index] = pred
        rows.append({"fold": int(k), "n_train": len(train), "n_test": len(test),
                     **metrics(test[target], pred), "best_params": best})
        del est                  # a large forest takes gigabytes: free it before fitting the next one
    table = pd.DataFrame(rows)
    scored = oof.dropna().index
    overall = {"fold": "overall", "n_train": np.nan, "n_test": len(scored),
               **metrics(data.loc[scored, target], oof.loc[scored]), "best_params": None}
    table = pd.concat([table, pd.DataFrame([overall])], ignore_index=True)
    table.insert(0, "model", model)
    oof = oof.reindex(df.index)
    return (table, oof) if return_oof else table


def compare(results: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per model from several cross_validate() tables: overall RMSE, MAE, R² plus mean and SD of fold RMSE."""
    rows = []
    for name, t in results.items():
        folds, overall = t[t["fold"] != "overall"], t[t["fold"] == "overall"].iloc[0]
        rows.append({"model": name, "rmse": overall["rmse"], "mae": overall["mae"], "r2": overall["r2"],
                     "fold_rmse_mean": folds["rmse"].mean(), "fold_rmse_sd": folds["rmse"].std()})
    return pd.DataFrame(rows).set_index("model").round(3)


def metrics_report(results: dict[str, pd.DataFrame]) -> dict:
    """JSON-ready metrics for reports/run_<tag>.json (format proposed to Member 5):
    {model: {"overall": {rmse, mae, r2, n}, "folds": [{fold, n_test, rmse, mae, r2}, ...]}}"""
    out = {}
    for name, t in results.items():
        o = t[t["fold"] == "overall"].iloc[0]
        f = t[t["fold"] != "overall"]
        out[name] = {"overall": {"rmse": round(float(o["rmse"]), 4), "mae": round(float(o["mae"]), 4),
                                 "r2": round(float(o["r2"]), 4), "n": int(o["n_test"])},
                     "folds": [{"fold": int(r.fold), "n_test": int(r.n_test), "rmse": round(float(r.rmse), 4),
                                "mae": round(float(r.mae), 4), "r2": round(float(r.r2), 4)} for r in f.itertuples()]}
    return out
