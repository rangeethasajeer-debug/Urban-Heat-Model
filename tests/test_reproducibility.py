"""T-33 (UHM-77) reproducibility tests. Group B.

Part 1 tests the comparison harness itself with small hand-made runs: it must pass identical runs and FAIL on every
kind of difference (so a green result means something).
Part 2 runs the real modelling script twice in separate processes on fixtures/sample_cells.parquet and compares the
runs, plus a negative control (different seed) that must be caught.

Run:  python -m pytest tests/test_reproducibility.py -q
"""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import compare_runs as cr  # noqa: E402

REPORT = {
    "dataset_tag": "t1", "snapshot_sha256": "abc", "created_utc": "2026-12-14T10:00:00+00:00",
    "parameters": {"seed": 42, "n_folds": 5},
    "metrics": {"rf": {"overall": {"rmse": 1.0465, "mae": 0.8412, "r2": 0.9311, "n": 1896},
                       "folds": [{"fold": 0, "n_test": 362, "rmse": 1.03, "mae": 0.83, "r2": 0.91}]}},
}
GEOJSON = {"type": "FeatureCollection", "features": [
    {"type": "Feature", "properties": {"block_id": "b1", "lst_mean_c": 30.5, "n_cells": 10},
     "geometry": {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}},
    {"type": "Feature", "properties": {"block_id": "b2", "lst_mean_c": None, "n_cells": 4},
     "geometry": {"type": "Polygon", "coordinates": [[[2, 2], [3, 2], [3, 3], [2, 2]]]}}]}


def preds() -> pd.DataFrame:
    return pd.DataFrame({"cell_id": ["0_1", "0_2", "1_1", "1_2"], "fold": [0, 1, 0, 1],
                         "pred_rf": [30.1, np.nan, 28.7, 31.2]})


def make_run(root: Path, name: str, report=None, table=None, geojson=GEOJSON) -> Path:
    run = root / name
    (run / "reports").mkdir(parents=True)
    (run / "outputs").mkdir()
    (run / "reports" / "run_t1.json").write_text(json.dumps(REPORT if report is None else report))
    (table if table is not None else preds()).to_parquet(run / "outputs" / "predictions_oof.parquet", index=False)
    if geojson is not None:
        (run / "outputs" / "lst_blocks.geojson").write_text(json.dumps(geojson))
    return run


def status(result: dict, prefix: str) -> list[str]:
    return [c["status"] for c in result["checks"] if c["name"].startswith(prefix)]


# ------------------------------------------------------------------ part 1: the harness
def test_identical_runs_pass_and_ignore_volatile_timestamp(tmp_path):
    other = copy.deepcopy(REPORT)
    other["created_utc"] = "2026-12-14T11:30:00+00:00"          # differs on every real run
    res = cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", report=other))
    assert res["passed"], res
    assert any("created_utc" in p for p in res["settings"]["excluded_paths"])   # exclusion is recorded
    assert any("volatile" in a for a in res["approvals_needed"])                # and flagged for approval


def test_row_order_does_not_matter(tmp_path):
    shuffled = preds().iloc[[3, 1, 0, 2]].reset_index(drop=True)
    assert cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", table=shuffled))["passed"]


def test_prediction_difference_fails_and_names_the_id(tmp_path):
    changed = preds()
    changed.loc[changed["cell_id"] == "1_1", "pred_rf"] = 28.7000001
    res = cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", table=changed))
    assert not res["passed"]
    diff = next(c for c in res["checks"] if c["name"].startswith("table"))["details"]["column_diffs"]["pred_rf"]
    assert diff["mismatching_rows"] == 1 and diff["examples"][0]["id"] == "1_1"


def test_missing_and_duplicate_ids_fail(tmp_path):
    res = cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", table=preds().iloc[:3]))
    assert not res["passed"] and "only in run A" in " ".join(c["summary"] for c in res["checks"])
    dup = pd.concat([preds(), preds().iloc[[0]]], ignore_index=True)
    res = cr.compare_runs(make_run(tmp_path, "c"), make_run(tmp_path, "d", table=dup))
    assert not res["passed"] and "duplicated" in " ".join(c["summary"] for c in res["checks"])


def test_nulls_must_sit_in_the_same_places(tmp_path):
    moved = preds()
    moved["pred_rf"] = [30.1, 29.0, np.nan, 31.2]               # NaN moved from 0_2 to 1_1
    assert not cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", table=moved))["passed"]


def test_metric_difference_fails_held_out_metrics_check(tmp_path):
    other = copy.deepcopy(REPORT)
    other["metrics"]["rf"]["overall"]["rmse"] = 1.0466
    res = cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", report=other))
    assert not res["passed"]
    assert status(res, "held_out_metrics") == ["FAIL"] and status(res, "report_fields") == ["PASS"]


def test_non_volatile_field_difference_fails(tmp_path):
    other = copy.deepcopy(REPORT)
    other["parameters"]["seed"] = 43
    res = cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", report=other))
    assert not res["passed"] and status(res, "report_fields") == ["FAIL"]


def test_importance_table_is_matched_by_feature_name(tmp_path):
    table = pd.DataFrame({"feature": ["ndvi", "ndbi"], "importance_mean": [0.5, 0.1]})
    flipped = table.iloc[::-1].reset_index(drop=True)
    assert cr.compare_runs(make_run(tmp_path, "a", table=table), make_run(tmp_path, "b", table=flipped))["passed"]


def test_tolerance_is_off_by_default_and_flagged_when_used(tmp_path):
    nudged = preds()
    nudged.loc[0, "pred_rf"] += 1e-9
    a, b = make_run(tmp_path, "a"), make_run(tmp_path, "b", table=nudged)
    assert not cr.compare_runs(a, b)["passed"]
    res = cr.compare_runs(a, b, atol=1e-6)
    assert res["passed"] and any("TOLERANCE" in n for n in res["approvals_needed"])


def test_artifact_in_only_one_run_fails(tmp_path):
    res = cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", geojson=None))
    assert not res["passed"] and status(res, "artifacts_present") == ["FAIL"]


def test_empty_runs_do_not_pass(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    res = cr.compare_runs(tmp_path / "a", tmp_path / "b")
    assert not res["passed"]                                    # nothing to compare is not evidence


def test_geojson_property_and_geometry_changes_fail(tmp_path):
    prop = copy.deepcopy(GEOJSON)
    prop["features"][0]["properties"]["lst_mean_c"] = 30.6
    assert not cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", geojson=prop))["passed"]
    geom = copy.deepcopy(GEOJSON)
    geom["features"][1]["geometry"]["coordinates"][0][1] = [3.5, 2]
    res = cr.compare_runs(make_run(tmp_path, "c"), make_run(tmp_path, "d", geojson=geom))
    assert not res["passed"]
    assert next(c for c in res["checks"] if c["name"].startswith("geojson"))["details"]["examples"][0]["block_id"] == "b2"


def test_geojson_feature_order_does_not_matter(tmp_path):
    flipped = copy.deepcopy(GEOJSON)
    flipped["features"].reverse()
    assert cr.compare_runs(make_run(tmp_path, "a"), make_run(tmp_path, "b", geojson=flipped))["passed"]


def test_cli_exit_codes_and_evidence_files(tmp_path):
    a, b = make_run(tmp_path, "a"), make_run(tmp_path, "b")
    out = tmp_path / "evidence" / "T-33_comparison"
    assert cr.main([str(a), str(b), "--out", str(out), "--config", str(ROOT / "config.yaml")]) == 0
    saved = json.loads(out.with_suffix(".json").read_text())
    assert saved["passed"] and saved["provenance"]["config_sha256"]
    assert "PASS" in out.with_suffix(".md").read_text()

    changed = preds()
    changed.loc[0, "pred_rf"] = 99.0
    c = make_run(tmp_path, "c", table=changed)
    assert cr.main([str(a), str(c), "--out", str(tmp_path / "evidence" / "fail")]) == 1
    assert "FAIL" in (tmp_path / "evidence" / "fail.md").read_text()
    assert cr.main([str(a), str(tmp_path / "does_not_exist"), "--out", str(tmp_path / "x")]) == 2


# ------------------------------------------------------------------ part 2: two real clean runs
def _run_pipeline(out_dir: Path, config: Path = ROOT / "config.yaml") -> None:
    """One clean run = one fresh Python process (nothing shared between runs)."""
    subprocess.run([sys.executable, str(ROOT / "scripts" / "run_ml1_modelling.py"), "--out-dir", str(out_dir),
                    "--config", str(config), "--fixture", "--fast", "--models", "baseline,rf"],
                   cwd=ROOT, check=True, capture_output=True, text=True, timeout=600)


@pytest.fixture(scope="module")
def two_runs(tmp_path_factory):
    base = tmp_path_factory.mktemp("repro")
    _run_pipeline(base / "run_a")
    _run_pipeline(base / "run_b")
    return base


def test_two_clean_runs_on_fixture_are_identical(two_runs):
    res = cr.compare_runs(two_runs / "run_a", two_runs / "run_b")
    assert res["passed"], json.dumps(res["checks"], indent=2, default=str)
    table = next(c for c in res["checks"] if c["name"] == "table [outputs/predictions_oof.parquet]")
    assert table["details"]["rows_a"] == 2000 and table["details"]["id_column"] == "cell_id"
    assert any(c["name"].startswith("held_out_metrics") and c["status"] == "PASS" for c in res["checks"])
    compared = " ".join(c["name"] for c in res["checks"])
    for name in ("predictions_grid.parquet", "feature_importance.csv", "lst_blocks.parquet", "lst_blocks.geojson"):
        assert name in compared


def test_negative_control_different_seed_is_detected(two_runs, tmp_path):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    cfg["model"]["random_seed"] = 43
    alt = tmp_path / "config_seed43.yaml"
    alt.write_text(yaml.safe_dump(cfg))
    _run_pipeline(tmp_path / "run_c", config=alt)
    res = cr.compare_runs(two_runs / "run_a", tmp_path / "run_c")
    assert not res["passed"]                                    # the harness must notice a changed run
