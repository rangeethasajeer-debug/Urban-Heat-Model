"""Tests for the block functions and the end-to-end pipeline (src/ml1/pipeline.py)."""
import copy
import json
from pathlib import Path

import geopandas as gpd
import matplotlib
import pandas as pd
import pytest
from shapely.geometry import box

matplotlib.use("Agg")

from ml1.aggregate import study_blocks, summarise_blocks  # noqa: E402
from ml1.config import load_config  # noqa: E402
from ml1.pipeline import run_pipeline  # noqa: E402
from ml1.stack import freeze_snapshot  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def cfg():
    return copy.deepcopy(load_config(ROOT / "config.yaml"))


def cells():
    """A 4 x 2 patch of 30 m cells."""
    return pd.DataFrame({"cell_id": [str(i) for i in range(8)],
                         "x": [500015.0, 500045.0, 500075.0, 500105.0] * 2,
                         "y": [4800015.0] * 4 + [4800045.0] * 4})


def write_areas(path):
    """Three areas saved in Statistics Canada's CRS: one full, one half covered, one with no cells."""
    path.parent.mkdir(parents=True, exist_ok=True)
    gpd.GeoDataFrame(
        {"DAUID": ["full", "half", "empty"]},
        geometry=[box(500000, 4800000, 500060, 4800060), box(500060, 4800000, 500180, 4800060),
                  box(500300, 4800000, 500360, 4800060)],
        crs="EPSG:26917",
    ).to_crs("EPSG:3347").to_file(path)


def test_areas_are_read_reprojected_and_limited_to_the_cells(cfg, tmp_path):
    write_areas(tmp_path / cfg["blocks"]["path"])
    blocks = study_blocks(cells(), cfg, tmp_path)
    assert blocks.crs.to_epsg() == 26917
    assert blocks["block_id"].tolist() == ["full", "half"]        # "empty" is outside the bounding box


def test_missing_block_file_is_an_error_not_a_fallback(cfg, tmp_path):
    with pytest.raises(FileNotFoundError, match="Block file"):
        study_blocks(cells(), cfg, tmp_path)


def test_squares_when_no_path_is_set(cfg, tmp_path):
    del cfg["blocks"]
    blocks = study_blocks(cells(), cfg, tmp_path)
    assert blocks["block_id"].tolist() == ["500_4800"]
    assert blocks.area.iloc[0] == pytest.approx(1_000_000)


def test_empty_blocks_dropped_and_partial_flagged():
    blocks = gpd.GeoDataFrame(
        {"block_id": ["full", "half", "empty"]},
        geometry=[box(500000, 4800000, 500060, 4800060), box(500060, 4800000, 500180, 4800060),
                  box(500300, 4800000, 500360, 4800060)],
        crs="EPSG:26917")
    preds = cells().assign(lst_pred_c=30.0)
    result, record = summarise_blocks(preds, blocks, cell_size_m=30, crs="EPSG:26917")
    assert result["block_id"].tolist() == ["full", "half"]
    assert result["coverage_pct"].tolist() == [100.0, 50.0]
    assert result["partial"].tolist() == [False, True]
    assert (record["blocks"], record["dropped_empty"], record["partial"], record["cells_aggregated"]) == (2, 1, 1, 8)


def test_pipeline_from_a_frozen_snapshot_to_block_files(cfg, tmp_path):
    table = pd.read_parquet(ROOT / cfg["paths"]["sample_table"])
    table.loc[table.index[:100], "canopy_pct"] = float("nan")
    cfg["snapshot"]["tag"] = "test"
    freeze_snapshot(table, cfg, "test", inputs={}, root=tmp_path, omitted=["example_layer"])
    cfg["blocks"] = {"path": "areas/areas.shp", "id_field": "DAUID"}
    (tmp_path / "areas").mkdir()
    gpd.GeoDataFrame({"DAUID": ["1"]}, geometry=[box(534000, 4804000, 545000, 4815000)],
                     crs="EPSG:26917").to_crs("EPSG:3347").to_file(tmp_path / "areas" / "areas.shp")

    result = run_pipeline(cfg, tmp_path, tmp_path / "run", fast=True)

    run = tmp_path / "run"
    for name in ("predictions_oof.parquet", "residual_map.png", "feature_importance.csv",
                 "predictions_grid.parquet", "prediction_map.png", "lst_blocks.parquet", "lst_blocks.geojson"):
        assert (run / "outputs" / name).is_file(), name
    report = json.loads((run / "reports" / "run_test.json").read_text())
    assert report["omitted_layers"] == ["example_layer"]
    assert report["target"]["rmse_c"] == 2.0 and report["target"]["beats_baseline"]
    assert report["cells_predicted"] == 1900 == report["blocks"]["cells_aggregated"]
    assert report["metrics"]["rf"]["overall"]["n"] == report["metrics"]["baseline"]["overall"]["n"]
    assert gpd.read_parquet(run / "outputs" / "lst_blocks.parquet")["run_tag"].tolist() == ["test"]
    assert set(result["importance"]["feature"]) == set(report["parameters"]["features"])


def test_fixed_parameters_in_config_turn_tuning_off(cfg, tmp_path):
    cfg["model"]["rf_params"] = {"n_estimators": 20, "max_depth": 6}
    report = run_pipeline(cfg, ROOT, tmp_path, use_fixture=True)["report"]
    assert report["parameters"]["tuned"] is False
    assert report["parameters"]["final_rf_params"] == {"n_estimators": 20, "max_depth": 6}
    assert report["blocks"]["source"] == "1000 m squares"
