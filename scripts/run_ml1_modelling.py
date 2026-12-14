"""Run the ML-1 pipeline (notebook sections 7-10) without the notebook.

Writes one run folder with the report, predictions, maps, feature importance and block files; see
src/ml1/pipeline.py for the full list. compare_runs.py checks that two run folders are identical.

Usage (repo root):
    python scripts/run_ml1_modelling.py --out-dir runs/run_a                 # frozen snapshot from config.yaml
    python scripts/run_ml1_modelling.py --out-dir runs/run_a --fixture       # fixtures/sample_cells.parquet
    python scripts/run_ml1_modelling.py --out-dir runs/run_a --fast          # small models, no tuning (smoke test)
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib  # noqa: E402

matplotlib.use("Agg")                  # write maps to files, no window

from ml1.config import load_config  # noqa: E402
from ml1.pipeline import FINAL_MODEL, GRIDS, run_pipeline  # noqa: E402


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
    if FINAL_MODEL not in names:
        p.error(f"--models must include {FINAL_MODEL}")
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s", datefmt="%H:%M:%S")
    result = run_pipeline(load_config(a.config), ROOT, a.out_dir, use_fixture=a.fixture, model_names=names,
                          fast=a.fast, n_jobs=a.n_jobs)
    print(f"wrote {result['report_path']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
