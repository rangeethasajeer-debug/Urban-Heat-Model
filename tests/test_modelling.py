import numpy as np
import pandas as pd
import pytest

from ml1 import cv, models
from ml1.sample import SCHEMA, make_sample_cells


@pytest.fixture(scope="module")
def sample():
    return make_sample_cells()


def test_sample_matches_schema(sample):
    assert list(sample.columns) == SCHEMA and len(sample) == 2000
    assert sample["lst_c"].isna().any() and sample["cell_id"].is_unique


def test_folds_are_spatially_disjoint(sample):
    d = cv.assign_folds(sample, 1000, 5, 42)
    assert set(d["fold"]) == {0, 1, 2, 3, 4}
    assert (d.groupby("block_id")["fold"].nunique() == 1).all()      # a block never spans two folds


def test_folds_deterministic_and_balanced(sample):
    a, b = cv.assign_folds(sample, 1000, 5, 42), cv.assign_folds(sample, 1000, 5, 42)
    assert a["fold"].equals(b["fold"])
    assert not a["fold"].equals(cv.assign_folds(sample, 1000, 5, 7)["fold"])
    blocks = cv.fold_summary(a)["blocks"]
    assert blocks.max() - blocks.min() <= 1


def test_too_few_blocks_is_clear_error(sample):
    with pytest.raises(ValueError, match="blocks"):
        cv.assign_folds(sample, 100_000, 5, 42)


def test_settings_reads_config_or_defaults():
    assert cv.settings() == {"block_m": 1000, "n_folds": 5, "seed": 42}
    assert cv.settings({"block_size_m": 500, "folds": 4, "seed": 1}) == {"block_m": 500, "n_folds": 4, "seed": 1}


def test_fit_functions_predict(sample):
    for fit in (models.fit_baseline, models.fit_rf, models.fit_xgb):
        m = fit(sample)
        feats = models.BASELINE_FEATURES if fit is models.fit_baseline else models.FEATURES
        assert len(m.predict(sample.dropna()[feats])) == sample.dropna().shape[0]


def test_cross_validate_table_shape(sample):
    t = models.cross_validate(sample, "baseline")
    assert list(t["fold"]) == [0, 1, 2, 3, 4, "overall"]
    assert {"rmse", "mae", "r2", "n_test"} <= set(t.columns)
    assert t.loc[t["fold"] == "overall", "n_test"].iloc[0] == sample["lst_c"].notna().sum()


def test_random_forest_beats_ndvi_baseline(sample):
    base = models.cross_validate(sample, "baseline").query("fold == 'overall'").iloc[0]
    rf = models.cross_validate(sample, "rf", params={"n_estimators": 100}).query("fold == 'overall'").iloc[0]
    assert rf["rmse"] < base["rmse"] and rf["r2"] > base["r2"]


def test_oof_predictions_cover_labelled_cells(sample):
    _, oof = models.cross_validate(sample, "baseline", return_oof=True)
    assert oof.index.equals(sample.index)
    assert oof[sample["lst_c"].notna()].notna().all() and oof[sample["lst_c"].isna()].isna().all()


def test_tuning_happens_inside_folds(sample):
    t = models.cross_validate(sample, "rf", param_grid={"model__max_depth": [4, None]}, params={"n_estimators": 50})
    folds = t[t["fold"] != "overall"]
    assert folds["best_params"].map(lambda p: "model__max_depth" in p).all()


def test_missing_column_is_reported(sample):
    with pytest.raises(KeyError):
        models.cross_validate(sample.drop(columns=["ndbi"]), "rf")


def test_unseen_landcover_in_test_fold_is_handled(sample):
    d = sample.copy()
    d.loc[d.index[:5], "landcover"] = 99                  # category absent elsewhere
    assert models.cross_validate(d, "baseline").shape[0] == 6
    assert np.isfinite(models.cross_validate(d, "xgb", params={"n_estimators": 20}).iloc[-1]["rmse"])


def test_metrics_report_is_json_ready(sample):
    import json
    rep = models.metrics_report({"baseline": models.cross_validate(sample, "baseline")})
    assert json.loads(json.dumps(rep))["baseline"]["overall"]["n"] == sample["lst_c"].notna().sum()
    assert len(rep["baseline"]["folds"]) == 5


@pytest.mark.parametrize("tuning", [None, {"model__max_depth": [4, None]}])
def test_default_settings_give_equal_predictions(sample, tuning):
    runs = [models.cross_validate(sample, "rf", param_grid=tuning, params={"n_estimators": 50}, return_oof=True)
            for _ in range(2)]
    pd.testing.assert_series_equal(runs[0][1], runs[1][1], check_exact=True)
    pd.testing.assert_frame_equal(runs[0][0], runs[1][0], check_exact=True)


def test_fitted_models_predict_with_one_core(sample):
    for fit in (models.fit_baseline, models.fit_rf, models.fit_xgb):
        assert fit(sample).get_params()["model__n_jobs"] == 1


def test_baseline_and_forest_are_scored_on_the_same_cells(sample):
    d = sample.copy()
    d.loc[d.index[:300], "canopy_pct"] = np.nan            # a feature the NDVI baseline does not use
    base, base_oof = models.cross_validate(d, "baseline", return_oof=True)
    rf, rf_oof = models.cross_validate(d, "rf", params={"n_estimators": 20}, return_oof=True)
    assert base["n_test"].tolist() == rf["n_test"].tolist()
    assert base_oof.notna().equals(rf_oof.notna())
    assert base_oof.iloc[:300].isna().all()
