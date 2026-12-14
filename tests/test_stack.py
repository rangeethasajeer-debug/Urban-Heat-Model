"""Tests for ml1.stack (T-162 / UHM-209). The array tests need only numpy and pandas."""
import json

import numpy as np
import pandas as pd
import pytest

from ml1 import stack
from ml1.schema import SCHEMA
from ml1.stack import (
    DEFAULT_COLUMNS, LST_NODATA, build_manifest, cell_centres, check_aligned,
    check_tag, missing_report, stack_arrays,
)

# Same origin and 30 m cells as data/template_30m.tif, but only 6 x 5 cells.
TRANSFORM = (30.0, 0.0, 534015.0, 0.0, -30.0, 4817745.0)
SHAPE = (6, 5)


def make_inputs(drop=()):
    rng = np.random.default_rng(0)
    lst = rng.uniform(20, 45, SHAPE)
    lst[0, 0] = LST_NODATA                     # no clear observation
    feats = {
        "ndvi": rng.uniform(-0.2, 0.9, SHAPE),
        "ndbi": rng.uniform(-0.5, 0.5, SHAPE),
        "impervious_pct": rng.uniform(0, 100, SHAPE),
        "landcover": rng.choice([10, 50, 60, 80], SHAPE).astype(float),
        "canopy_pct": rng.uniform(0, 100, SHAPE),
        "building_pct": rng.uniform(0, 100, SHAPE),
        "elevation_m": rng.uniform(270, 410, SHAPE),
        "surface_height_m": rng.uniform(0, 60, SHAPE),
    }
    feats["canopy_pct"][:, 0] = np.nan         # buffer ring outside city coverage
    feats["landcover"][5, 4] = np.nan
    for name in drop:
        feats.pop(name)
    mask = np.ones(SHAPE, bool)
    mask[:, 4] = False                         # cells outside the study area
    mask[5, 4] = True
    return lst, feats, mask


def test_cell_centres_use_cell_middle():
    x, y = cell_centres(TRANSFORM, np.array([0, 2]), np.array([0, 3]))
    assert x.tolist() == [534030.0, 534120.0]
    assert y.tolist() == [4817730.0, 4817670.0]


def test_stack_rows_columns_and_ids():
    lst, feats, mask = make_inputs()
    df = stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS)
    assert len(df) == mask.sum()
    assert list(df.columns) == list(DEFAULT_COLUMNS)
    assert df["cell_id"].is_unique
    assert "0_4" not in set(df["cell_id"]) and "5_4" in set(df["cell_id"])
    row = df.set_index("cell_id").loc["2_3"]
    assert row["ndvi"] == pytest.approx(feats["ndvi"][2, 3], rel=1e-6)
    assert row["x"] == 534120.0 and row["y"] == 4817670.0


def test_nodata_and_nan_stay_missing():
    lst, feats, mask = make_inputs()
    df = stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS).set_index("cell_id")
    assert np.isnan(df.loc["0_0", "lst_c"])
    assert df["canopy_pct"].isna().sum() == 6
    assert {c: str(t) for c, t in df.dtypes.items()} == {c: SCHEMA[c][0] for c in df.columns}
    assert pd.isna(df.loc["5_4", "landcover"])
    assert (df["lst_c"] != LST_NODATA).all()


def test_optional_features_may_be_omitted():
    lst, feats, mask = make_inputs(drop=("elevation_m", "surface_height_m", "building_pct"))
    df = stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS)
    assert "elevation_m" not in df.columns and "canopy_pct" in df.columns


def test_required_feature_missing_raises():
    lst, feats, mask = make_inputs(drop=("canopy_pct",))
    with pytest.raises(ValueError, match="Required features missing"):
        stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS)


def test_unknown_feature_or_bad_shape_raises():
    lst, feats, mask = make_inputs()
    with pytest.raises(ValueError, match="Unknown feature"):
        stack_arrays(lst, {**feats, "ndwi": feats["ndvi"]}, TRANSFORM, mask, columns=DEFAULT_COLUMNS)
    feats["ndbi"] = feats["ndbi"][:, :4]
    with pytest.raises(ValueError, match="ndbi: shape"):
        stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS)


def test_check_aligned():
    ref = {"shape": SHAPE, "crs": "EPSG:26917", "transform": TRANSFORM}
    check_aligned(dict(ref), ref, "same")
    with pytest.raises(ValueError, match="CRS"):
        check_aligned({**ref, "crs": "EPSG:4326"}, ref, "s2")
    shifted = (30.0, 0.0, 534045.0, 0.0, -30.0, 4817745.0)   # one cell east
    with pytest.raises(ValueError, match="transform"):
        check_aligned({**ref, "transform": shifted}, ref, "s2")
    with pytest.raises(ValueError, match="shape"):
        check_aligned({**ref, "shape": (6, 4)}, ref, "s2")


def test_missing_report():
    lst, feats, mask = make_inputs()
    rep = missing_report(stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS))
    assert rep.loc["canopy_pct", "missing_cells"] == 6
    assert rep.loc["cell_id", "missing_cells"] == 0
    assert rep.index[0] == "canopy_pct"


@pytest.mark.parametrize("tag", ["20261210-v1", "v1", "2026.12.10_a"])
def test_good_tags(tag):
    assert check_tag(tag) == tag


@pytest.mark.parametrize("tag", ["", None, "../evil", "has space", "-lead"])
def test_bad_tags(tag):
    with pytest.raises(ValueError):
        check_tag(tag)


def test_manifest_hashes_inputs(tmp_path):
    lst, feats, mask = make_inputs()
    df = stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS)
    inp = tmp_path / "template.tif"
    inp.write_bytes(b"fake raster")
    snap = tmp_path / "snapshot_v1.parquet"
    snap.write_bytes(b"fake parquet")
    m = build_manifest(df, {"grid": {"size_m": 30}}, "v1", {"template": inp}, snap, omitted=["elevation_m"])
    assert m["rows"] == len(df)
    assert m["rows_with_lst"] == len(df) - 1
    assert m["inputs"]["template"]["bytes"] == 11
    assert len(m["snapshot"]["sha256"]) == 64
    assert m["omitted_features"] == ["elevation_m"]
    json.dumps(m)  # must be serialisable


def _cfg(tmp_path, tag=None):
    return {"paths": {"snapshot_dir": "data"}, "snapshot": {"tag": tag}}


def test_freeze_refuses_overwrite_and_load_verifies(tmp_path):
    pytest.importorskip("pyarrow")
    lst, feats, mask = make_inputs()
    df = stack_arrays(lst, feats, TRANSFORM, mask, columns=DEFAULT_COLUMNS)
    inp = tmp_path / "template.tif"
    inp.write_bytes(b"fake raster")
    cfg = _cfg(tmp_path)
    paths = stack.freeze_snapshot(df, cfg, "v1", {"template": inp}, tmp_path)
    assert paths["snapshot"].exists() and paths["manifest"].exists()
    with pytest.raises(FileExistsError):
        stack.freeze_snapshot(df, cfg, "v1", {"template": inp}, tmp_path)
    back = stack.load_snapshot(cfg, tmp_path, tag="v1")
    pd.testing.assert_frame_equal(back, df)
    paths["snapshot"].write_bytes(b"tampered")
    with pytest.raises(ValueError, match="does not match its manifest"):
        stack.load_snapshot(cfg, tmp_path, tag="v1")
