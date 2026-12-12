"""Tests for the fake feature table (src/ml1/sample_data.py) and the shared schema."""

from pathlib import Path

import numpy as np
import pytest

from ml1.config import load_config
from ml1.sample_data import make_sample_cells
from ml1.schema import COLUMNS, FEATURES, SCHEMA, WORLDCOVER_CLASSES

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def df():
    return make_sample_cells(load_config(ROOT / "config.yaml"))


def test_columns_and_dtypes_match_schema(df):
    assert list(df.columns) == COLUMNS
    for col, (dtype, _) in SCHEMA.items():
        assert str(df[col].dtype) == dtype, col


def test_size_and_unique_cells(df):
    assert len(df) == 2000
    assert df["cell_id"].is_unique


def test_value_ranges(df):
    for col in ["impervious_pct", "canopy_pct", "building_pct"]:
        assert df[col].between(0, 100).all(), col
    assert df[["ndvi", "ndbi"]].stack().between(-1, 1).all()
    assert set(df["landcover"]) <= set(WORLDCOVER_CLASSES)
    lst = df["lst_c"].dropna()
    assert lst.between(10, 60).all()  # plausible summer LST, same range as the lst.py test


def test_some_targets_masked_features_complete(df):
    assert 0 < df["lst_c"].isna().mean() < 0.15
    assert df[FEATURES].notna().all().all()


def test_cells_sit_on_the_30m_grid_and_span_many_1km_blocks(df):
    assert np.allclose((df["x"] - df["x"].min()) % 30, 0)
    assert np.allclose((df["y"] - df["y"].min()) % 30, 0)
    blocks = set(zip((df["x"] // 1000).astype(int), (df["y"] // 1000).astype(int)))
    assert len(blocks) >= 50


def test_same_seed_same_table():
    cfg = load_config(ROOT / "config.yaml")
    a, b = make_sample_cells(cfg), make_sample_cells(cfg)
    assert a.equals(b)


def test_hotter_where_more_impervious(df):
    d = df.dropna(subset=["lst_c"])
    assert d["lst_c"].corr(d["impervious_pct"]) > 0.5
    assert d["lst_c"].corr(d["ndvi"]) < -0.5
