"""Tests for src/ml1/config.py."""

from pathlib import Path

import pytest
import yaml

from ml1.config import load_config

ROOT = Path(__file__).resolve().parents[1]


def test_repo_config_loads():
    cfg = load_config(ROOT / "config.yaml")
    assert cfg["grid"]["crs"] == "EPSG:26917"
    assert cfg["grid"]["size_m"] == 30
    assert cfg["dates"]["months"] == [6, 7, 8]
    assert cfg["dates"]["years"] == [2022, 2023, 2024, 2025]
    assert cfg["study_area"]["buffer_m"] == 500
    assert cfg["model"]["block_size_m"] == 1000
    assert cfg["model"]["n_folds"] == 5


def test_ee_project_read_from_environment(monkeypatch):
    monkeypatch.setenv("EE_PROJECT", "test-project")
    cfg = load_config(ROOT / "config.yaml")
    assert cfg["earth_engine"]["project"] == "test-project"


def test_missing_setting_raises(tmp_path):
    cfg = yaml.safe_load((ROOT / "config.yaml").read_text(encoding="utf-8"))
    del cfg["model"]["random_seed"]
    bad = tmp_path / "config.yaml"
    bad.write_text(yaml.safe_dump(cfg), encoding="utf-8")
    with pytest.raises(ValueError, match="model.random_seed"):
        load_config(bad)


def test_missing_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "nope.yaml")
