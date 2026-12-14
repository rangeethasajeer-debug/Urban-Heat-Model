"""The ML-1 run from the frozen snapshot to the block summary (notebook sections 7-10).

run_pipeline() writes one run folder:

    reports/run_<tag>.json              metrics, parameters, versions, target check, omitted layers
    outputs/predictions_oof.parquet     out-of-fold predictions and Random Forest residuals
    outputs/residual_map.png
    outputs/feature_importance.csv      permutation importance on one held-out fold
    outputs/predictions_grid.parquet    final model predictions for every cell with complete features
    outputs/prediction_map.png
    outputs/lst_blocks.parquet|geojson  block summary in EPSG:4326

The script and the notebook both call it, so they give the same results.
"""
from __future__ import annotations

import json
import logging
import platform
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from typing import Any, Sequence

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from . import cv, models
from .aggregate import predict_grid, study_blocks, summarise_blocks
from .evaluate import importance, residuals
from .export import export_blocks
from .plots import raster_map
from .stack import _git_commit, load_snapshot, sha256_file, snapshot_paths

log = logging.getLogger(__name__)

FINAL_MODEL = "rf"                 # importance, prediction map and blocks come from this model
IMPORTANCE_FOLD = 0
GRIDS = {"baseline": None, "rf": models.RF_GRID, "xgb": models.XGB_GRID}
FAST_PARAMS = {"baseline": None, "rf": {"n_estimators": 50, "min_samples_leaf": 5},
               "xgb": {"n_estimators": 50, "max_depth": 3}}
TARGET_NOTE = "Proposed target, set after a preliminary result was known, so it is not an independent test."


def _versions() -> dict:
    found = {"python": platform.python_version()}
    for name in ("numpy", "pandas", "pyarrow", "scikit-learn", "xgboost", "geopandas", "shapely"):
        try:
            found[name] = version(name)
        except PackageNotFoundError:
            found[name] = None
    return found


def _load(cfg: dict, root: Path, use_fixture: bool):
    """Return (table, tag, snapshot hash, omitted layers)."""
    if use_fixture:
        return pd.read_parquet(root / cfg["paths"]["sample_table"]), "fixture", None, []
    tag = (cfg.get("snapshot") or {}).get("tag")
    if not tag:
        raise ValueError("config.yaml has no snapshot.tag: freeze the snapshot first, or use the sample table.")
    df = load_snapshot(cfg, root)                        # hash-checked against its manifest
    parquet, manifest = snapshot_paths(cfg, root, tag)
    omitted = json.loads(manifest.read_text()).get("omitted_features", [])
    return df, tag, sha256_file(parquet), omitted


def _most_common_params(best: Sequence[dict]) -> dict:
    """The tuned parameter set chosen in most folds (the earliest fold wins a tie)."""
    counts = Counter(tuple(sorted(p.items())) for p in best)
    return _strip(dict(counts.most_common(1)[0][0]))


def _strip(params: dict) -> dict:
    """'model__max_depth' -> 'max_depth'."""
    return {k.removeprefix("model__"): v for k, v in params.items()}


def _save_map(df: pd.DataFrame, col: str, title: str, path: Path) -> None:
    fig = raster_map(df, col, title)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run_pipeline(cfg: dict[str, Any], root: str | Path, out_dir: str | Path, *, use_fixture: bool = False,
                 model_names: Sequence[str] = ("baseline", "rf"), fast: bool = False, n_jobs: int = -1) -> dict:
    """Run evaluation, importance, full-grid prediction and block export, and write the run folder.

    Args:
        cfg: Settings from load_config. model.rf_params, when present, fixes the Random Forest
            parameters (no tuning).
        root: Repository root that the paths in cfg are relative to.
        out_dir: Run folder; gets reports/ and outputs/.
        use_fixture: Use the synthetic sample table and 1 km square blocks (never a source of results).
        model_names: Models to evaluate; must include "rf".
        fast: Small models and no tuning, for smoke tests only.
        n_jobs: Cores used to fit; predictions always use one.

    Returns:
        Dict with the report and the tables (oof, importance, predictions, blocks) for display.
    """
    if FINAL_MODEL not in model_names:
        raise ValueError(f"model_names must include '{FINAL_MODEL}'")
    root, out_dir = Path(root), Path(out_dir)
    reports, outputs = out_dir / "reports", out_dir / "outputs"
    reports.mkdir(parents=True, exist_ok=True)
    outputs.mkdir(parents=True, exist_ok=True)

    seed = cfg["model"]["random_seed"]
    block_m, n_folds = cfg["model"]["block_size_m"], cfg["model"]["n_folds"]
    crs, cell_m = cfg["grid"]["crs"], cfg["grid"]["size_m"]
    fixed_rf = None if fast else cfg["model"].get("rf_params")

    df, tag, snapshot_sha, omitted = _load(cfg, root, use_fixture)
    features = [f for f in models.FEATURES if f in df.columns]
    df = cv.assign_folds(df, block_m, n_folds, seed)

    # held-out metrics
    results, best_params = {}, {}
    oof = df[["cell_id", "fold", "block_id", "lst_c"]].copy()
    oof["cell_id"] = oof["cell_id"].astype(str)
    for name in model_names:
        log.info("cross-validating %s", name)
        params = FAST_PARAMS[name] if fast else (fixed_rf if name == "rf" else None)
        grid = None if fast or params is not None else GRIDS[name]
        columns = None if name == "baseline" else features
        table, pred = models.cross_validate(df, name, columns, param_grid=grid, params=params, block_m=block_m,
                                            n_folds=n_folds, seed=seed, return_oof=True, n_jobs=n_jobs)
        results[name] = table
        if grid:
            best_params[name] = table["best_params"].iloc[:-1].tolist()
        oof[f"pred_{name}"] = pred.reindex(df.index).to_numpy()

    resid = residuals(df, oof[f"pred_{FINAL_MODEL}"])
    oof["residual_c"] = resid["residual_c"]
    oof.to_parquet(outputs / "predictions_oof.parquet", index=False)
    _save_map(resid, "residual_c", "Held-out residuals: observed minus predicted", outputs / "residual_map.png")

    tuned = FINAL_MODEL in best_params
    if fast:
        final_params = FAST_PARAMS[FINAL_MODEL]
    elif tuned:
        final_params = _most_common_params(best_params[FINAL_MODEL])
    else:
        final_params = dict(fixed_rf)

    complete = models.clean(df, features)

    # importance on a fold the model has not seen
    log.info("feature importance on fold %d", IMPORTANCE_FOLD)
    train = complete[complete["fold"] != IMPORTANCE_FOLD]
    test = complete[complete["fold"] == IMPORTANCE_FOLD]
    fold_params = _strip(best_params[FINAL_MODEL][IMPORTANCE_FOLD]) if tuned else final_params
    held_out_model = models.fit_rf(train, features, params=fold_params, seed=seed, n_jobs=n_jobs)
    importance_table = importance(held_out_model, test[features], test[models.TARGET], seed=seed)
    importance_table.to_csv(outputs / "feature_importance.csv", index=False)
    del held_out_model                                   # free it before fitting the final forest

    # final model: every complete cell for training, every cell with features for prediction
    log.info("fitting the final model and predicting the grid")
    final_model = models.fit_rf(complete, features, params=final_params, seed=seed, n_jobs=n_jobs)
    preds = predict_grid(final_model, df, features)
    preds["cell_id"] = preds["cell_id"].astype(str)
    preds.to_parquet(outputs / "predictions_grid.parquet", index=False)
    _save_map(preds, "lst_pred_c", "Predicted summer land surface temperature", outputs / "prediction_map.png")

    log.info("summarising blocks")
    blocks = study_blocks(df, cfg, root, use_areas=not use_fixture)
    summary, block_report = summarise_blocks(preds, blocks, cell_size_m=cell_m, crs=crs)
    use_areas = not use_fixture and bool((cfg.get("blocks") or {}).get("path"))
    block_report["source"] = cfg["blocks"]["path"] if use_areas else f"{block_m} m squares"
    export_blocks(summary, outputs, run_tag=tag)

    metrics = models.metrics_report(results)
    report = {
        "dataset_tag": tag,
        "snapshot_sha256": snapshot_sha,
        "code_version": _git_commit(root),
        "parameters": {"seed": seed, "block_size_m": block_m, "n_folds": n_folds, "models": list(model_names),
                       "features": features, "tuned": tuned, "fast_mode": fast, "rows": int(len(df)),
                       "n_jobs": n_jobs, "final_rf_params": final_params,
                       "tuned_params_by_fold": best_params, "importance_fold": IMPORTANCE_FOLD},
        "omitted_layers": list(omitted),
        "environment": _versions(),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),   # volatile by design
        "metrics": metrics,
        "blocks": block_report,
        "cells_predicted": int(preds["lst_pred_c"].notna().sum()),
    }

    target = cfg["model"].get("target_rmse_c")
    if target is not None:
        rmse = metrics[FINAL_MODEL]["overall"]["rmse"]
        report["target"] = {"rmse_c": float(target), "rf_rmse_c": rmse, "met": bool(rmse <= target),
                            "note": TARGET_NOTE}
        if "baseline" in metrics:
            report["target"]["beats_baseline"] = bool(rmse < metrics["baseline"]["overall"]["rmse"])

    report_path = reports / f"run_{tag}.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True, default=_to_builtin))

    return {"report": report, "report_path": report_path, "oof": oof, "importance": importance_table,
            "predictions": preds, "blocks": summary}


def _to_builtin(value):
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(f"cannot write {type(value).__name__} to the run report")
