"""Reporting-only contracts; never fit a model or alter forecast artifacts."""

import json

import numpy as np
import pandas as pd
import pytest

from src.forecasting import ANCHOR
from src.ingest import ROOT, sha256
from src.powerbi_forecasting import (ML, OUTPUT, build_comparison, check_relationships,
                                    measure_references, padded_calendar, reconcile)


@pytest.fixture
def sources():
    actuals, forecasts = [], []
    for item in ["a", "b"]:
        for offset in range(1,29):
            key = 1913+offset
            row = {"item_id": item, "store_id": "CA_1", "date_key": key,
                   "date": (ANCHOR+pd.Timedelta(days=key)).strftime("%Y-%m-%d"), "d": f"d_{key}"}
            actuals.append({**row, "units_sold": 10})
            for model, prediction in [("seasonal_naive_7", 8), ("lightgbm_recursive", 9)]:
                forecasts.append({**row, "model": model, "prediction": prediction,
                                  "origin_day_number": 1913, "origin_date": "2016-04-24", "horizon": offset})
    return pd.DataFrame(actuals), pd.DataFrame(forecasts)


def test_wide_table_stores_actuals_once_and_predictions_exactly(sources):
    actual, predictions = sources
    result = build_comparison(actual, predictions, "balanced_l1")
    assert len(result) == 56  # Not the long forecast table's 112 rows.
    assert not result.duplicated(["item_id", "store_id", "date_key"]).any()
    assert result.groupby("item_id").size().eq(28).all()
    assert result.actual_units.sum() == actual.units_sold.sum()
    assert result.baseline_predicted_units.eq(8).all() and result.lightgbm_predicted_units.eq(9).all()
    assert result.baseline_absolute_error.eq(2).all() and result.lightgbm_absolute_error.eq(1).all()


@pytest.mark.parametrize("problem", ["duplicate_actual", "duplicate_forecast", "missing_forecast",
    "null_forecast", "negative_forecast", "missing_actual", "wrong_date", "wrong_model", "wrong_origin"])
def test_invalid_sources_are_rejected(sources, problem):
    actual, predictions = sources
    if problem == "duplicate_actual":
        actual = pd.concat([actual, actual.iloc[[0]]])
    elif problem == "duplicate_forecast":
        predictions = pd.concat([predictions, predictions.iloc[[0]]])
    elif problem == "missing_forecast":
        predictions = predictions.iloc[1:]
    elif problem == "null_forecast":
        predictions.loc[0, "prediction"] = np.nan
    elif problem == "negative_forecast":
        predictions.loc[0, "prediction"] = -1
    elif problem == "missing_actual":
        actual = actual.iloc[1:]
    elif problem == "wrong_date":
        actual.loc[0, "date"] = "2016-04-24"
    elif problem == "wrong_model":
        predictions.loc[0, "model"] = "unexpected_model"
    else:
        predictions.loc[0, "origin_day_number"] = 1914
    with pytest.raises(ValueError):
        build_comparison(actual, predictions, "balanced_l1")


def test_measure_references_and_combined_product_date_context(sources):
    result = build_comparison(*sources, "balanced_l1")
    selected = result.loc[result.item_id.eq("a") & result.date_key.between(1915,1920)]
    reference = measure_references(selected)
    assert reference["rows"] == 6 and reference["actual_units"] == 60
    assert reference["baseline"]["mae"] == 2 and reference["lightgbm"]["mae"] == 1
    assert reference["baseline"]["wape_pct"] == 20 and reference["lightgbm"]["wape_pct"] == 10
    assert reference["lightgbm"]["signed_bias"] == -1
    assert reference["relative_wape_improvement_pct"] == 50


def test_errors_do_not_cancel_when_reporting_category_or_store_metrics(sources):
    actual, predictions = sources
    predictions.loc[predictions.item_id.eq("b") & predictions.model.eq("seasonal_naive_7"), "prediction"] = 12
    result = build_comparison(actual, predictions, "balanced_l1")
    score = measure_references(result)
    assert result.baseline_signed_error.sum() == 0
    assert score["baseline"]["absolute_error"] == 112
    assert score["baseline"]["mae"] == 2


@pytest.mark.parametrize("zero_actuals", [True, False])
def test_undefined_wape_or_perfect_baseline_has_blank_relative_improvement(sources, zero_actuals):
    actual, predictions = sources
    if zero_actuals:
        actual["units_sold"] = 0
    else:
        predictions.loc[predictions.model.eq("seasonal_naive_7"), "prediction"] = 10
    result = build_comparison(actual, predictions, "balanced_l1")
    reference = measure_references(result)
    assert reference["relative_wape_improvement_pct"] is None
    if zero_actuals:
        assert reference["lightgbm"]["wape_pct"] is None
        assert reference["lightgbm"]["mae"] == 9


def test_padded_calendar_relationships_and_historical_flag_warning(sources):
    result = build_comparison(*sources, "balanced_l1")
    historical_dates = pd.DataFrame({"date_key": [1,1913], "calendar_date": ["2011-01-29", "2016-04-24"]})
    calendar = padded_calendar(historical_dates)
    assert len(calendar) == 2192 and calendar.date_key.is_unique
    assert result.date_key.isin(calendar.date_key).all()
    assert not result.date_key.isin(historical_dates.date_key).any()
    products = pd.DataFrame({"item_id": ["a", "b"]})
    stores = pd.DataFrame({"store_id": ["CA_1"]})
    check_relationships(result, products, stores, calendar)
    with pytest.raises(ValueError, match="Orphan date"):
        check_relationships(result, products, stores, calendar.loc[calendar.date_key.le(1913)])
    with pytest.raises(ValueError, match="duplicate"):
        check_relationships(result, pd.concat([products, products.iloc[[0]]]), stores, calendar)


def test_actual_export_reconciles_and_original_sources_are_unchanged():
    if not (OUTPUT / "reporting_manifest.json").exists():
        pytest.skip("Build local forecast comparison for real-data acceptance")
    manifest = json.loads((OUTPUT / "reporting_manifest.json").read_text())
    assert sha256(OUTPUT / "forecast_comparison.csv") == manifest["csv_sha256"]
    frame = pd.read_csv(OUTPUT / "forecast_comparison.csv", parse_dates=["calendar_date", "forecast_origin_date"])
    assert len(frame) == 2800 and frame.item_id.nunique() == 100
    assert not frame.duplicated(["item_id", "store_id", "date_key"]).any()
    assert set(frame.date_key) == set(range(1914,1942))
    assert frame.groupby("item_id").size().eq(28).all()
    assert frame.actual_units.sum() == 32343
    reference = reconcile(frame, pd.read_csv(ML / "holdout_comparison.csv"))
    assert reference["lightgbm"]["mae"] == pytest.approx(4.532191684439502)
    assert reference["lightgbm"]["wape_pct"] == pytest.approx(39.236115129798115)
    assert manifest["filtered_contexts_reconciled"] == 131
    for name, digest in manifest["source_hashes"].items():
        # PBIX files are intentionally edited manually after report preparation.
        # Their old reporting-build snapshot is not an immutable data contract.
        # Phase-specific before/after audits protect the user's CURRENT report.
        if name.lower().endswith(".pbix"):
            continue
        assert sha256(ROOT / name) == digest, name
