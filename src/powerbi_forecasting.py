"""Build a wide, frozen forecast report without fitting or predicting anything."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.forecasting import ANCHOR, metrics
from src.ingest import ROOT, sha256

BASE = ROOT / "data/exports/forecasting"
ML = BASE / "lightgbm"
OUTPUT = BASE / "powerbi"
KEYS = ["item_id", "store_id", "date_key"]
MODELS = {"seasonal_naive_7": "baseline", "lightgbm_recursive": "lightgbm"}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def valid_keys(frame: pd.DataFrame, label: str, keys=KEYS) -> None:
    require(not frame.empty and not frame[keys].isna().any().any(), f"{label}: empty/null keys")
    require(not frame.duplicated(keys).any(), f"{label}: duplicate keys")


def build_comparison(actuals: pd.DataFrame, forecasts: pd.DataFrame, candidate: str) -> pd.DataFrame:
    """Reject ambiguity before reshaping; no aggregation, filling, or rounding."""
    actuals = actuals.copy()
    forecasts = forecasts.copy()
    valid_keys(actuals, "actuals")
    valid_keys(forecasts, "forecasts", ["model"] + KEYS)
    require(set(forecasts.model) == set(MODELS), "Expected exactly the two frozen model identifiers")
    require(set(actuals.store_id) == {"CA_1"}, "Expected CA_1 only")
    for frame, label in [(actuals, "actuals"), (forecasts, "forecasts")]:
        frame["date"] = pd.to_datetime(frame.date, format="%Y-%m-%d", errors="raise")
        require(frame.date_key.between(1914, 1941).all(), f"{label}: non-holdout date keys")
        require(frame.date.eq(ANCHOR + pd.to_timedelta(frame.date_key, unit="D")).all(), f"{label}: date key mapping differs")
        require(frame.d.eq("d_" + frame.date_key.astype(str)).all(), f"{label}: M5 labels differ")
    sizes = actuals.groupby(["item_id", "store_id"]).size()
    require(sizes.eq(28).all(), "Every item-store requires all 28 holdout dates")
    units = actuals.units_sold.to_numpy(dtype=float)
    require(np.isfinite(units).all() and (units >= 0).all() and (units % 1 == 0).all(), "Invalid actual units")
    actuals = actuals.sort_values(KEYS).reset_index(drop=True)
    result = actuals[KEYS + ["date", "d", "units_sold"]].rename(columns={"date": "calendar_date", "units_sold": "actual_units"})
    expected_keys = set(map(tuple, result[KEYS].to_numpy()))
    for model, prefix in MODELS.items():
        selected = forecasts.loc[forecasts.model.eq(model)].sort_values(KEYS).reset_index(drop=True)
        require(set(map(tuple, selected[KEYS].to_numpy())) == expected_keys,
                f"{model}: missing/extra prediction keys")
        require(selected.date.eq(result.calendar_date).all() and selected.d.eq(result.d).all(), f"{model}: dates differ")
        selected["origin_date"] = pd.to_datetime(selected.origin_date, format="%Y-%m-%d", errors="raise")
        require(selected.origin_day_number.eq(1913).all()
                and selected.origin_date.eq(pd.Timestamp("2016-04-24")).all()
                and selected.horizon.eq(selected.date_key - 1913).all(), f"{model}: origin/horizon mismatch")
        values = selected.prediction.to_numpy(dtype=float)
        require(np.isfinite(values).all() and (values >= 0).all(), f"{model}: missing/invalid predictions")
        result[f"{prefix}_predicted_units"] = values
        result[f"{prefix}_signed_error"] = values - result.actual_units
        result[f"{prefix}_absolute_error"] = result[f"{prefix}_signed_error"].abs()
    result["forecast_origin_day_number"] = 1913
    result["forecast_origin_date"] = pd.Timestamp("2016-04-24")
    result["horizon"] = result.date_key - 1913
    result["baseline_model"] = "seasonal_naive_7"
    result["lightgbm_model"] = "lightgbm_recursive"
    result["lightgbm_candidate"] = candidate
    result["evaluation_scope"] = "holdout_d1914_d1941"
    return result


def padded_calendar(source: pd.DataFrame) -> pd.DataFrame:
    """Python reference for EXISTING dim_date.pq padding, not M execution."""
    source = source.copy()
    source["calendar_date"] = pd.to_datetime(source.calendar_date, format="%Y-%m-%d")
    valid_keys(source, "source dates", ["date_key"])
    valid_keys(source, "source calendar", ["calendar_date"])
    require(source.date_key.eq((source.calendar_date - ANCHOR).dt.days).all(), "Source calendar keys differ")
    dates = pd.date_range(f"{source.calendar_date.min().year}-01-01", f"{source.calendar_date.max().year}-12-31")
    return pd.DataFrame({"calendar_date": dates, "date_key": (dates - ANCHOR).days})


def check_relationships(frame, products, stores, dates) -> None:
    valid_keys(frame, "comparison")
    for name, dimension, key in [("product", products, "item_id"), ("store", stores, "store_id"), ("date", dates, "date_key")]:
        valid_keys(dimension, name, [key])
        require(frame[key].isin(dimension[key]).all(), f"Orphan {name} foreign keys")
    joined = frame.merge(dates[["date_key", "calendar_date"]], on="date_key", how="left", validate="many_to_one", suffixes=("", "_dimension"))
    require(joined.calendar_date.eq(joined.calendar_date_dimension).all(), "Padded date/forecast mapping differs")


def measure_references(frame: pd.DataFrame) -> dict:
    require(not frame.empty, "No forecast rows selected")
    result = {"actual_units": int(frame.actual_units.sum()), "rows": len(frame)}
    for prefix in MODELS.values():
        score = metrics(frame.actual_units, frame[f"{prefix}_predicted_units"])
        result[prefix] = {**score, "absolute_error": float(frame[f"{prefix}_absolute_error"].sum())}
        require(np.isclose(score["mae"] * len(frame), result[prefix]["absolute_error"], rtol=0, atol=1e-8), "Stored absolute errors differ")
    baseline, ml = result["baseline"]["wape_pct"], result["lightgbm"]["wape_pct"]
    result["relative_wape_improvement_pct"] = 100 * (baseline - ml)/baseline if baseline is not None and ml is not None and baseline != 0 else None
    return result


def reconcile(frame: pd.DataFrame, reference: pd.DataFrame) -> dict:
    result = measure_references(frame)
    require(set(reference.model) == set(MODELS), "Comparison model rows differ")
    for model, prefix in MODELS.items():
        row = reference.loc[reference.model.eq(model)]
        require(len(row) == 1, "Duplicate model metric references")
        for field in ["actual_units", "predicted_units", "mae", "wape_pct", "signed_bias", "rows"]:
            actual, expected = result[prefix][field], row.iloc[0][field]
            if actual is None and pd.isna(expected):
                continue
            require(np.isclose(actual, expected, rtol=0, atol=1e-8), f"KPI reconciliation failed: {prefix}/{field}")
    return result


def run(output: Path = OUTPUT) -> dict:
    # Native models are read only as bytes for checksum verification, never loaded.
    model_dir = ROOT / "models/lightgbm"
    baseline_manifest = json.loads((BASE / "forecast_manifest.json").read_text())
    training_manifest = json.loads((ML / "training_manifest.json").read_text())
    prediction_manifest = json.loads((ML / "prediction_manifest.json").read_text())
    evaluation_manifest = json.loads((ML / "evaluation_manifest.json").read_text())
    expected_files = {BASE / n: h for n, h in baseline_manifest["files"].items()}
    expected_files.update({ML / n: h for n, h in training_manifest["output_files"].items()})
    expected_files.update({model_dir / n: h for n, h in training_manifest["model_files"].items()})
    expected_files.update({ML / n: h for n, h in prediction_manifest["files"].items()})
    expected_files.update({ML / n: h for n, h in evaluation_manifest["files"].items()})
    expected_files[ROOT / "data/processed/sales_holdout.parquet"] = evaluation_manifest["holdout_sha256"]
    expected_files[ROOT / "data/exports/bi/dim_product.csv"] = evaluation_manifest["product_dimension_sha256"]
    expected_files[BASE / "forecast_manifest.json"] = training_manifest["baseline_manifest_sha256"]
    expected_files[ML / "training_manifest.json"] = prediction_manifest["training_manifest_sha256"]
    expected_files[ML / "prediction_manifest.json"] = evaluation_manifest["prediction_manifest_sha256"]
    sql_manifest = json.loads((ROOT / "data/exports/analytics_manifest.json").read_text())
    for name in ["dim_product", "dim_store", "dim_date"]:
        expected_files[ROOT / f"data/exports/bi/{name}.csv"] = sql_manifest["exports"][f"bi/{name}"]["files"]["csv"]["sha256"]
    for path, digest in expected_files.items():
        require(sha256(path) == digest, f"Frozen source checksum changed: {path}")
    # Track manifests/dimensions/PBIX for before/after integrity as well.
    tracked = list(expected_files) + [ML / "evaluation_manifest.json", ROOT / "data/exports/bi/dim_store.csv",
        ROOT / "data/exports/bi/dim_date.csv"] + list((ROOT / "powerbi").glob("*.pbix"))
    before = {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in tracked}
    actuals = pd.read_csv(ML / "bi_actuals.csv")
    forecasts = pd.read_csv(ML / "bi_forecasts.csv")
    config = json.loads((model_dir / "model_config.json").read_text())
    frame = build_comparison(actuals, forecasts, config["selected_candidate"])
    require(len(frame) == 2800 and frame.item_id.nunique() == 100, "Expected 2800 rows and 100 products")
    products = pd.read_csv(ROOT / "data/exports/bi/dim_product.csv")
    stores = pd.read_csv(ROOT / "data/exports/bi/dim_store.csv")
    date_source = pd.read_csv(ROOT / "data/exports/bi/dim_date.csv")
    calendar = padded_calendar(date_source)
    check_relationships(frame, products, stores, calendar)
    result = reconcile(frame, pd.read_csv(ML / "holdout_comparison.csv"))
    # Reconcile each frozen prediction, not just totals, to the separate original files.
    for path, prefix in [(BASE / "baseline_predictions.csv", "baseline"), (ML / "final_predictions.csv", "lightgbm")]:
        original = pd.read_csv(path).rename(columns={"day_number": "date_key"}).sort_values(KEYS)
        require(np.array_equal(original[KEYS].to_numpy(), frame[KEYS].to_numpy()), f"{prefix}: original keys differ")
        require(np.array_equal(original.prediction.to_numpy(), frame[f"{prefix}_predicted_units"].to_numpy()), f"{prefix}: predictions changed")
    original_actuals = pd.read_parquet(ROOT / "data/processed/sales_holdout.parquet",
        columns=["item_id", "store_id", "day_number", "units_sold"]).rename(columns={"day_number": "date_key"}).sort_values(KEYS)
    require(np.array_equal(original_actuals[KEYS].to_numpy(), frame[KEYS].to_numpy())
            and np.array_equal(original_actuals.units_sold.to_numpy(), frame.actual_units.to_numpy()),
            "Actual rows differ from frozen holdout dataset")
    # Check category/item filter contexts against the frozen Phase 5B reports.
    enriched = frame.merge(products, on="item_id", how="left", validate="many_to_one")
    contexts = 0
    for names, path in [(["item_id", "store_id", "cat_id"], ML / "product_errors.csv"), (["cat_id"], ML / "category_errors.csv"), (["horizon"], ML / "horizon_errors.csv")]:
        report = pd.read_csv(path)
        for key, subset in enriched.groupby(names):
            values = key if isinstance(key, tuple) else (key,)
            selected = report
            for name, value in zip(names, values):
                selected = selected.loc[selected[name].eq(value)]
            reconcile(subset, selected)
            contexts += 1
    output.mkdir(parents=True, exist_ok=True)
    destination = output / "forecast_comparison.csv"
    frame.to_csv(destination, index=False, date_format="%Y-%m-%d")
    back = pd.read_csv(destination, parse_dates=["calendar_date", "forecast_origin_date"])
    pd.testing.assert_frame_equal(frame, back, check_dtype=False)
    for path, digest in before.items():
        require(sha256(ROOT / path) == digest, f"Source modified during export: {path}")
    manifest = {"generated_utc": datetime.now(timezone.utc).isoformat(), "rows": len(frame),
        "products": 100, "days": 28, "key": KEYS, "source_hashes": before,
        "csv_sha256": sha256(destination), "columns": frame.dtypes.astype(str).to_dict(),
        "reference_metrics": result, "filtered_contexts_reconciled": contexts,
        "padded_calendar_rows_reference": len(calendar),
        "padded_calendar_runtime": "Python reference for existing M query; Desktop/M not executed",
        "original_prediction_values_exact_match": True, "sources_unchanged": True,
        "pbix_modified": False, "model_retrained": False}
    (output / "reporting_manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    lines = ["# Phase 5C forecast reporting validation", "",
        f"Generated UTC: {manifest['generated_utc']}", "",
        "Single wide CSV: `data/exports/forecasting/powerbi/forecast_comparison.csv`.", "",
        "Validated 2,800 unique item-store-date rows, 100 products, 28 dates, non-null predictions, and actuals stored once.",
        "Both prediction columns exactly match the original frozen forecast CSV values. CSV read-back preserves all values.",
        f"Reconciled all overall metrics plus {contexts} product/category/horizon contexts to Phase 5B results.",
        f"Validated non-null unique dimension keys, zero orphans and the Python reference of the existing padded calendar ({len(calendar)} dates). Actual Power BI/M relationships still require Desktop verification.", "",
        "| Metric | Baseline | LightGBM |", "| --- | --- | --- |"]
    for name in ["mae", "wape_pct", "signed_bias", "predicted_units", "actual_units", "absolute_error"]:
        lines.append(f"| {name} | {result['baseline'][name]} | {result['lightgbm'][name]} |")
    lines += ["", f"Relative WAPE improvement: {result['relative_wape_improvement_pct']:.6f}%.",
        "LightGBM improves absolute errors but has stronger negative net bias. No model tuning/retraining or prediction adjustment occurred.",
        "", "The manifest records original source/model/PBIX hashes unchanged before/after export. DAX and visual interaction behavior are NOT executed by this validation; complete manual acceptance in powerbi_forecasting_setup.md.", ""]
    (ROOT / "docs/powerbi_forecasting_validation.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"Exported {len(frame)} unique forecast comparison rows: {destination}")
    print(f"Reconciled {contexts} filtered contexts plus overall Phase 5B metrics; sources unchanged.")
    print(json.dumps(result, indent=2))
    return manifest


if __name__ == "__main__":
    run()
