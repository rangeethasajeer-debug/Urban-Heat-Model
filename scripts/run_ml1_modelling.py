"""Headless ML-1 modelling run (notebook sections 7-9) for T-33 reproducibility checks.

PROPOSED helper (Group B). The repo had no non-notebook entry point, so two "clean runs" could not be scripted.
This reuses cv.py and models.py as they are (no T-30/T-31/T-32 redevelopment) and writes two artifacts:

    <out-dir>/reports/run_<tag>.json        run report: tag, parameters, environment, held-out metrics
    <out-dir>/outputs/predictions_oof.parquet   out-of-fold predictions keyed by cell_id

Group A may adopt this as the Docker ENTRYPOINT/CMD or replace it with the real entry point. compare_runs.py
works on any run directory that holds the same kind of artifacts.

Usage (repo root):
    python scripts/run_ml1_modelling.py --out-dir runs/run_a                 # frozen snapshot from config.yaml
    python scripts/run_ml1_modelling.py --out-dir runs/run_a --fixture       # fixtures/sample_cells.parquet
    python scripts/run_ml1_modelling.py --out-dir runs/run_a --fast          # small models, no tuning (smoke test)
"""
from __future__ import annotations

import argparse
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ml1 import cv, models  # noqa: E402
from ml1.config import load_config  # noqa: E402
from ml1.stack import load_snapshot, sha256_file, snapshot_paths  # noqa: E402

GRIDS = {"baseline": None, "rf": models.RF_GRID, "xgb": models.XGB_GRID}
FAST_PARAMS = {"baseline": None, "rf": {"n_estimators": 50, "min_samples_leaf": 5},
               "xgb": {"n_estimators": 50, "max_depth": 3}}


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, timeout=10)
        return out.stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def _versions() -> dict:
    found = {"python": platform.python_version()}
    for name in ("numpy", "pandas", "pyarrow", "scikit-learn", "xgboost"):
        try:
            from importlib.metadata import version
            found[name] = version(name)
        except Exception:  # package not installed (xgboost is optional)
            found[name] = None
    return found


def run(out_dir: Path, config: Path, use_fixture: bool, model_names: list[str], fast: bool, n_jobs: int = -1) -> Path:
    cfg = load_config(config)
    seed = cfg["model"]["random_seed"]
    block_m, n_folds = cfg["model"]["block_size_m"], cfg["model"]["n_folds"]
    np.random.seed(seed)

    if use_fixture:
        tag, snapshot_sha = "fixture", None
        df = pd.read_parquet(ROOT / cfg["paths"]["sample_table"])
    else:
        tag = cfg["snapshot"]["tag"]
        if not tag:
            raise SystemExit("config.yaml has no snapshot.tag: freeze the snapshot first, or use --fixture.")
        df = load_snapshot(cfg, ROOT)                        # hash-checked against its manifest
        snapshot_sha = sha256_file(snapshot_paths(cfg, ROOT, tag)[0])

    df = cv.assign_folds(df, block_m, n_folds, seed)
    results, oof = {}, pd.DataFrame({"cell_id": df["cell_id"].astype(str), "fold": df["fold"],
                                     "block_id": df["block_id"], "lst_c": df[models.TARGET]})
    for name in model_names:
        grid = None if fast else GRIDS[name]
        table, pred = models.cross_validate(df, name, param_grid=grid, params=FAST_PARAMS[name] if fast else None,
                                            block_m=block_m, n_folds=n_folds, seed=seed, return_oof=True, n_jobs=n_jobs)
        results[name] = table
        oof[f"pred_{name}"] = pred.reindex(df.index).to_numpy()

    report = {
        "dataset_tag": tag,
        "snapshot_sha256": snapshot_sha,
        "code_version": _git_commit(),
        "parameters": {"seed": seed, "block_size_m": block_m, "n_folds": n_folds, "models": model_names,
                       "tuned": not fast, "fast_mode": fast, "rows": int(len(df)), "n_jobs": n_jobs},
        "environment": _versions(),
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),   # volatile by design
        "metrics": models.metrics_report(results),
    }

    (out_dir / "reports").mkdir(parents=True, exist_ok=True)
    (out_dir / "outputs").mkdir(parents=True, exist_ok=True)
    report_path = out_dir / "reports" / f"run_{tag}.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True))
    oof.to_parquet(out_dir / "outputs" / "predictions_oof.parquet", index=False)
    return report_path

def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out-dir", required=True, type=Path, help="run folder; gets reports/ and outputs/")
    p.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    p.add_argument("--fixture", action="store_true", help="use fixtures/sample_cells.parquet instead of the snapshot")
    p.add_argument("--models", default="baseline,rf", help="comma list of baseline,rf,xgb (default baseline,rf)")
    p.add_argument("--fast", action="store_true", help="small models, no tuning: smoke tests only, not results")
    p.add_argument(
    "--n-jobs",
    type=int,
    default=-1,
    help="Cores used to fit the models (default all); predictions always use one, so runs stay identical.",)
    a = p.parse_args(argv)
    names = [m.strip() for m in a.models.split(",") if m.strip()]
    bad = [m for m in names if m not in GRIDS]
    if bad:
        p.error(f"unknown model(s) {bad}; choose from {list(GRIDS)}")
    path = run(a.out_dir, a.config, a.fixture, names, a.fast, n_jobs=a.n_jobs)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
