"""Synthetic unit tests plus read-only validation of the real portfolio inputs."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.forecasting import (ANCHOR, KEYS, evaluate_predictions, metrics, prepare_series,
                             rolling_validation, seasonal_naive, validate_portfolio, validate_predictions)
from src.forecast_pipeline import HOLDOUT, TRAIN, evaluate, forecast, inspect_pair
from src.ingest import sha256


def series(days=120):
    records = [{"item_id": item, "store_id": "CA_1", "d": f"d_{day}",
                "date": ANCHOR + pd.Timedelta(days=day), "units_sold": (day - 1) % 7 if item == "a" else 0}
               for item in ["a", "b"] for day in range(1, days + 1)]
    return prepare_series(pd.DataFrame(records))


def test_preparation_keeps_zeros_and_sorts():
    frame = series().sample(frac=1, random_state=1)
    prepared = prepare_series(frame)
    assert len(prepared) == 240
    assert prepared.units_sold.eq(0).sum() == frame.units_sold.eq(0).sum()
    assert prepared.groupby("item_id").size().tolist() == [120, 120]


@pytest.mark.parametrize("problem", ["duplicate", "gap", "wrong_date", "negative", "null_units", "fraction"])
def test_invalid_history_fails(problem):
    frame = series()
    if problem == "duplicate":
        frame = pd.concat([frame, frame.iloc[[0]]], ignore_index=True)
    elif problem == "gap":
        frame = frame.drop(index=2)
    elif problem == "wrong_date":
        frame.loc[0, "date"] += pd.Timedelta(days=1)
    else:
        frame = frame.astype({"units_sold": float})
        frame.loc[0, "units_sold"] = {"negative": -1, "null_units": np.nan, "fraction": 0.5}[problem]
    with pytest.raises(ValueError):
        prepare_series(frame)


def test_week_repeats_four_times_not_future_actuals():
    train = series()
    result = seasonal_naive(train, 120)
    validate_predictions(result)
    assert len(result) == 56
    assert result.day_number.min() == 121 and result.day_number.max() == 148
    week = train.loc[train.item_id.eq("a")].tail(7).units_sold.to_numpy()
    np.testing.assert_array_equal(result.loc[result.item_id.eq("a"), "prediction"], np.tile(week, 4))
    assert result.loc[result.item_id.eq("b"), "prediction"].eq(0).all()
    assert not result.duplicated(["item_id", "store_id", "date"]).any()


def test_future_sales_cannot_change_prediction():
    full = series(148).astype({"units_sold": float})
    expected = seasonal_naive(full, 120)
    full.loc[full.day_number.gt(120), "units_sold"] = np.nan
    pd.testing.assert_frame_equal(expected, seasonal_naive(full, 120))


@pytest.mark.parametrize("problem", ["negative", "duplicate", "short_horizon", "future_source", "wrong_horizon"])
def test_invalid_predictions_fail(problem):
    result = seasonal_naive(series(), 120)
    if problem == "negative":
        result.loc[0, "prediction"] = -1
    elif problem == "duplicate":
        result = pd.concat([result, result.iloc[[0]]], ignore_index=True)
    elif problem == "short_horizon":
        result = result.loc[result.horizon.lt(28)]
    elif problem == "future_source":
        result.loc[0, "source_day_number"] = 121
    else:
        result.loc[0, "horizon"] = 2
    with pytest.raises(ValueError):
        validate_predictions(result)


def test_invalid_horizon_and_too_short_history_fail():
    with pytest.raises(ValueError):
        seasonal_naive(series(), 120, 7)
    with pytest.raises(ValueError):
        seasonal_naive(series(6), 6)
    with pytest.raises(ValueError):
        rolling_validation(series(60), folds=3)


def test_synchronized_nonoverlapping_folds_and_origins():
    results, plan, scores = rolling_validation(series(), 3)
    assert len(results) == 2 * 28 * 3 and len(scores) == 3
    assert plan.origin_day.tolist() == [36, 64, 92]
    assert plan.validation_end_day.max() == 120
    for _, fold in results.groupby("fold"):
        bounds = fold.groupby("item_id").day_number.agg(["min", "max"])
        assert bounds["min"].nunique() == 1 and bounds["max"].nunique() == 1
        assert fold.source_day_number.le(fold.origin_day_number).all()
        assert fold.day_number.gt(fold.origin_day_number).all()
        assert fold.groupby("item_id").size().eq(28).all()
    assert not results.duplicated(["item_id", "store_id", "day_number"]).any()


def test_separate_actual_join_and_exact_key_coverage():
    data = series(148)
    prediction = seasonal_naive(data, 120)
    actual = data.loc[data.day_number.gt(120)]
    evaluated = evaluate_predictions(prediction, actual)
    assert evaluated.error.eq(0).all()
    with pytest.raises(ValueError, match="match exactly"):
        evaluate_predictions(prediction, actual.loc[actual.item_id.eq("a")])


def test_metric_formulas_and_signed_bias():
    score = metrics([0, 10, 20], [2, 8, 25])
    assert score["mae"] == 3
    assert score["wape_pct"] == 30
    assert score["signed_bias"] == pytest.approx(5/3)
    assert metrics([10, 10], [1, 1])["signed_bias"] == -9


@pytest.mark.parametrize("pred", [[0, 0], [1, 2]])
def test_zero_denominator_wape_is_null(pred):
    score = metrics([0, 0], pred)
    assert score["wape_pct"] is None
    assert score["mae"] == pytest.approx(np.mean(pred))


def test_pooled_wape_is_not_mean_of_fold_percentages():
    score = metrics([1, 100], [0, 100])
    assert score["wape_pct"] == pytest.approx(100/101)
    assert score["wape_pct"] != (100 + 0)/2


@pytest.mark.parametrize("actual,pred", [([], []), ([1], [1, 2]), ([np.nan], [0]), ([-1], [0]), ([1], [-1])])
def test_invalid_metrics_fail(actual, pred):
    with pytest.raises(ValueError):
        metrics(actual, pred)


def test_real_data_contract_and_same_products():
    if not TRAIN.exists() or not HOLDOUT.exists():
        pytest.skip("Local processed datasets absent")
    report = inspect_pair(TRAIN, HOLDOUT)
    assert report["same_item_store_cohort"]
    assert report["train_days_per_item"] == 1913 and report["holdout_days_per_item"] == 28
    train = prepare_series(pd.read_parquet(TRAIN))
    wrong = prepare_series(pd.read_parquet(HOLDOUT))
    wrong.loc[wrong.item_id.eq(wrong.item_id.iloc[0]), "item_id"] = "different"
    with pytest.raises(ValueError, match="same item-store"):
        validate_portfolio(train, wrong)


def test_real_predict_never_opens_holdout_and_evaluation_rejects_tampering(tmp_path, monkeypatch):
    if not TRAIN.exists():
        pytest.skip("Local training data absent")
    original_reader = pd.read_parquet
    opened = []
    def read_guard(path, *args, **kwargs):
        opened.append(str(path))
        if Path(path).name == "sales_holdout.parquet":
            raise AssertionError("Holdout opened by prediction")
        return original_reader(path, *args, **kwargs)
    monkeypatch.setattr(pd, "read_parquet", read_guard)
    before = sha256(TRAIN)
    manifest = forecast(TRAIN, tmp_path)
    assert sha256(TRAIN) == before and manifest["holdout_accessed"] is False
    assert manifest["prediction_rows"] == 2800
    assert all(Path(p).name != "sales_holdout.parquet" for p in opened)
    predictions = original_reader(tmp_path / "baseline_predictions.parquet")
    assert predictions.groupby("item_id").size().eq(28).all()
    assert "units_sold" not in predictions.columns
    assert json.loads((tmp_path / "forecast_manifest.json").read_text())["origin_day"] == 1913
    with (tmp_path / "baseline_predictions.csv").open("a") as target:
        target.write("tampered\n")
    # Fingerprint check must reject BEFORE holdout is opened.
    with pytest.raises(ValueError, match="artifact changed"):
        evaluate(TRAIN, HOLDOUT, tmp_path)
