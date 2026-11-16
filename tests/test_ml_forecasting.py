"""Leakage, recursion, model loading and reference metrics; synthetic test data."""

import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd
import pytest

from src.forecasting import ANCHOR, evaluate_predictions, metrics, prepare_series
from src.ml_forecasting import (FEATURES, encode, fit_model, recursive_forecast,
                               training_features, validate_ml_predictions)
from src.ml_pipeline import BASE, MODELS, OUTPUT, improvement, predict, verify_training


def history(days=110):
    return prepare_series(pd.DataFrame([
        {"item_id": item, "store_id": "CA_1", "date": ANCHOR + pd.Timedelta(days=day),
         "d": f"d_{day}", "units_sold": day + offset}
        for item, offset in [("a", 0), ("b", 100)] for day in range(1, days+1)]))


class RecordingModel:
    def __init__(self, value=3):
        self.frames, self.value = [], value

    def predict(self, frame, **kwargs):
        self.frames.append(frame.copy())
        return np.full(len(frame), self.value, dtype=float)


def test_shifted_lags_and_rolling_features_exclude_target_and_other_items():
    frame = history()
    x, y, categories, keys = training_features(frame, 80)
    index = keys.index[(keys.item_id == "a") & (keys.day_number == 40)][0]
    assert x.loc[index, "lag_7"] == 33
    assert x.loc[index, "lag_14"] == 26
    assert x.loc[index, "lag_28"] == 12
    assert x.loc[index, "rolling_mean_7"] == 36
    assert x.loc[index, "rolling_std_7"] == pytest.approx(np.std(np.arange(33, 40)))
    assert y.loc[index] == 40
    assert keys.day_number.min() == 29 and keys.day_number.max() == 80
    assert len(keys) == 2 * (80-28)
    frame.loc[frame.item_id.eq("a") & frame.day_number.eq(40), "units_sold"] = 9999
    changed, _, _, _ = training_features(frame, 80)
    pd.testing.assert_series_equal(x.loc[index], changed.loc[index])
    assert categories == {"item_id": ["a", "b"], "store_id": ["CA_1"]}


def test_future_actuals_do_not_change_training_or_recursive_features():
    data = history().astype({"units_sold": float})
    x, y, categories, keys = training_features(data, 80)
    first = recursive_forecast(RecordingModel(), data, 80, categories)
    data.loc[data.day_number.gt(80), "units_sold"] = np.nan
    changed, changed_y, changed_categories, changed_keys = training_features(data, 80)
    pd.testing.assert_frame_equal(x, changed)
    pd.testing.assert_series_equal(y, changed_y)
    assert categories == changed_categories
    pd.testing.assert_frame_equal(keys, changed_keys)
    pd.testing.assert_frame_equal(first, recursive_forecast(RecordingModel(), data, 80, categories))


def test_training_and_first_recursive_feature_values_match():
    data = history()
    x, _, categories, keys = training_features(data, 81)
    model = RecordingModel()
    forecast = recursive_forecast(model, data, 80, categories)
    first = model.frames[0].reset_index(drop=True)
    expected = x.loc[keys.day_number.eq(81)].reset_index(drop=True)
    pd.testing.assert_frame_equal(first, expected, check_dtype=False)
    validate_ml_predictions(forecast)
    assert len(forecast) == 56
    assert forecast.groupby("item_id").size().eq(28).all()
    assert not forecast.duplicated(["item_id", "store_id", "date"]).any()
    # At day 8 lag_7 must be our day 1 forecast, not its actual value 81.
    assert model.frames[7].lag_7.eq(3).all()
    assert model.frames[1].loc[0, "rolling_mean_7"] == pytest.approx((sum(range(75,81))+3)/7)


def test_clamped_predictions_are_the_values_used_recursively():
    _, _, categories, _ = training_features(history(), 80)
    model = RecordingModel(-5)
    forecast = recursive_forecast(model, history(), 80, categories)
    assert forecast.prediction.eq(0).all() and forecast.raw_prediction.eq(-5).all()
    assert model.frames[7].lag_7.eq(0).all()


@pytest.mark.parametrize("problem", ["duplicate", "negative", "date", "source_cutoff", "horizon"])
def test_invalid_forecast_contract_is_rejected(problem):
    _, _, categories, _ = training_features(history(), 80)
    result = recursive_forecast(RecordingModel(), history(), 80, categories)
    if problem == "duplicate":
        result = pd.concat([result, result.iloc[[0]]])
    elif problem == "negative":
        result.loc[0, "prediction"] = -1
    elif problem == "date":
        result.loc[0, "date"] += pd.Timedelta(days=1)
    elif problem == "source_cutoff":
        result.loc[0, "max_actual_day_used"] = 81
    else:
        result.loc[0, "horizon"] = 2
    with pytest.raises(ValueError):
        validate_ml_predictions(result)


def test_model_loading_and_same_environment_reproducibility(tmp_path):
    parameters = {"objective": "regression_l1", "num_leaves": 7, "min_data_in_leaf": 5,
        "num_threads": 2, "seed": 42, "deterministic": True, "force_col_wise": True, "verbosity": -1}
    model, categories, info = fit_model(history(), 80, parameters, 15)
    again, categories2, _ = fit_model(history(), 80, parameters, 15)
    assert info["last_target_day"] == 80 and info["first_target_day"] == 29
    path = tmp_path / "model.txt"
    model.save_model(str(path))
    loaded = lgb.Booster(model_file=str(path))
    assert loaded.feature_name() == FEATURES
    expected = recursive_forecast(model, history(), 80, categories)
    for m, cats in [(again, categories2), (loaded, categories)]:
        actual = recursive_forecast(m, history(), 80, cats)
        np.testing.assert_allclose(expected.prediction, actual.prediction, rtol=0, atol=1e-12)


def test_unknown_category_fails_instead_of_silently_changing_codes():
    x, _, categories, _ = training_features(history(), 80)
    x["item_id"] = "new_item"
    with pytest.raises(ValueError, match="Unknown identifier"):
        encode(x, categories)


def test_existing_metric_and_actual_join_infrastructure_is_reused():
    frame = history()
    _, _, categories, _ = training_features(frame, 80)
    forecast = recursive_forecast(RecordingModel(), frame, 80, categories)
    actual = frame.loc[frame.day_number.between(81,108)]
    evaluated = evaluate_predictions(forecast, actual, validate_ml_predictions)
    score = metrics(evaluated.units_sold, evaluated.prediction)
    assert score["mae"] == pytest.approx(np.abs(evaluated.error).mean())
    assert score["wape_pct"] == pytest.approx(100 * evaluated.absolute_error.sum()/evaluated.units_sold.sum())
    assert improvement(10, 8) == 20
    assert improvement(10, 12) == -20
    assert improvement(0, 0) is None


def test_actual_training_fold_boundaries_and_saved_model_are_frozen():
    if not (OUTPUT / "training_manifest.json").exists():
        pytest.skip("Train local model for artifact acceptance")
    manifest, config = verify_training(BASE, OUTPUT, MODELS)
    assert manifest["holdout_accessed"] is False
    assert config["origin_day"] == 1913 and config["fit_info"]["eligible_rows"] == 188500
    scores = pd.read_csv(OUTPUT / "validation_metrics.csv")
    assert set(scores.origin_day) == {1829,1857,1885}
    assert scores.rows.eq(2800).all()
    assert (scores.last_target_day == scores.origin_day).all()
    assert scores.eligible_rows.eq(100 * (scores.origin_day - 28)).all()
    ranking = pd.read_csv(OUTPUT / "selection_summary.csv").sort_values(["mae", "order"])
    assert config["selected_candidate"] == ranking.iloc[0].candidate
    predictions = pd.read_parquet(OUTPUT / "final_predictions.parquet")
    validate_ml_predictions(predictions)
    assert len(predictions) == 2800 and predictions.item_id.nunique() == 100
    assert predictions.day_number.min() == 1914 and predictions.day_number.max() == 1941
    assert "units_sold" not in predictions
    assert json.loads((OUTPUT / "prediction_manifest.json").read_text())["holdout_accessed"] is False


def test_prediction_file_io_never_loads_holdout(tmp_path, monkeypatch):
    if not (OUTPUT / "training_manifest.json").exists():
        pytest.skip("Train local model for artifact acceptance")
    original = pd.read_parquet
    opened = []
    def guard(path, *args, **kwargs):
        opened.append(str(path))
        if "holdout" in Path(path).name:
            raise AssertionError("Prediction opened holdout data")
        return original(path, *args, **kwargs)
    monkeypatch.setattr(pd, "read_parquet", guard)
    # Reuse frozen model/validation files, but write predictions only to temporary output.
    import shutil
    manifest = json.loads((OUTPUT / "training_manifest.json").read_text())
    for name in list(manifest["output_files"]) + ["training_manifest.json"]:
        shutil.copyfile(OUTPUT / name, tmp_path / name)
    first = original(OUTPUT / "final_predictions.parquet")
    reproduced = predict(BASE, tmp_path, MODELS)
    np.testing.assert_allclose(first.prediction, reproduced.prediction, rtol=0, atol=1e-12)
    assert all("holdout" not in Path(p).name for p in opened)


def test_training_file_io_never_loads_holdout(tmp_path, monkeypatch):
    if not (BASE / "forecast_manifest.json").exists():
        pytest.skip("Local baseline artifacts required")
    from src.ml_pipeline import CONFIG, train
    settings = json.loads(CONFIG.read_text())
    # A one-round local acceptance model, never evaluated on final holdout.
    settings["candidates"] = settings["candidates"][:1]
    settings["candidates"][0]["num_boost_round"] = 1
    config = tmp_path / "candidates.json"
    config.write_text(json.dumps(settings))
    reader = pd.read_parquet
    def guard(path, *args, **kwargs):
        if "holdout" in Path(path).name:
            raise AssertionError("Training opened final holdout")
        return reader(path, *args, **kwargs)
    monkeypatch.setattr(pd, "read_parquet", guard)
    manifest = train(BASE, tmp_path / "output", tmp_path / "models", config)
    assert manifest["holdout_accessed"] is False


def test_final_comparison_and_bi_grains_are_consistent():
    if not (OUTPUT / "evaluation_manifest.json").exists():
        pytest.skip("Evaluate frozen local forecasts for paired acceptance")
    forecasts = pd.read_csv(OUTPUT / "bi_forecasts.csv")
    actuals = pd.read_csv(OUTPUT / "bi_actuals.csv")
    keys = ["item_id", "store_id", "date_key"]
    assert len(forecasts) == 5600 and not forecasts.duplicated(["model"] + keys).any()
    assert forecasts.groupby("model").size().eq(2800).all()
    assert len(actuals) == 2800 and not actuals.duplicated(keys).any()
    assert actuals.units_sold.sum() == 32343
    paired = pd.read_parquet(OUTPUT / "holdout_evaluation.parquet")
    comparison = pd.read_csv(OUTPUT / "holdout_comparison.csv").set_index("model")
    for model, data in paired.groupby("model"):
        reference = metrics(data.units_sold, data.prediction)
        for name in ["mae", "wape_pct", "signed_bias", "actual_units", "predicted_units"]:
            assert comparison.loc[model, name] == pytest.approx(reference[name])
    baseline = comparison.loc["seasonal_naive_7", "mae"]
    ml = comparison.loc["lightgbm_recursive", "mae"]
    assert comparison.loc["lightgbm_recursive", "mae_improvement_pct"] == pytest.approx(improvement(baseline, ml))
