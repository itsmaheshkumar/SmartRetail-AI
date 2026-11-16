"""Separate commands for inspection, training-only prediction, and evaluation."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import pandas as pd

from src.forecasting import (KEYS, SERIES, evaluate_predictions, metric_table, metrics,
                             prepare_series, rolling_validation, seasonal_naive,
                             validate_portfolio, validate_predictions)
from src.ingest import ROOT, sha256

OUTPUT = ROOT / "data/exports/forecasting"
TRAIN = ROOT / "data/processed/sales_train.parquet"
HOLDOUT = ROOT / "data/processed/sales_holdout.parquet"


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, allow_nan=False), encoding="utf-8")


def read_train(path: Path) -> pd.DataFrame:
    train = prepare_series(pd.read_parquet(path, columns=KEYS + ["units_sold"]))
    validate_portfolio(train)
    return train


def inspect_pair(train_path: Path, holdout_path: Path) -> dict:
    train = read_train(train_path)
    # Inspect cohort/grid WITHOUT loading holdout units.
    holdout_keys = prepare_series(pd.read_parquet(holdout_path, columns=KEYS), with_units=False)
    return validate_portfolio(train, holdout_keys)


def forecast(train_path: Path = TRAIN, output: Path = OUTPUT, folds: int = 3) -> dict:
    """No holdout path argument and no holdout file access, including hashing."""
    training_hash = sha256(train_path)
    train = read_train(train_path)
    cv, plan, scores = rolling_validation(train, folds)
    predictions = seasonal_naive(train, origin=1913)
    validate_predictions(predictions)
    output.mkdir(parents=True, exist_ok=True)
    train.to_parquet(output / "model_ready_train.parquet", index=False)
    predictions.to_parquet(output / "baseline_predictions.parquet", index=False)
    predictions.to_csv(output / "baseline_predictions.csv", index=False)
    cv.to_parquet(output / "validation_predictions.parquet", index=False)
    plan.to_csv(output / "validation_folds.csv", index=False)
    scores.to_csv(output / "validation_metrics.csv", index=False)
    metric_table(cv, ["fold", "item_id", "store_id"]).to_csv(output / "validation_product_metrics.csv", index=False)
    cv_metrics = metrics(cv.units_sold, cv.prediction)
    write_json(output / "validation_summary.json", cv_metrics)
    # Check persisted predictions before committing their fingerprint.
    pd.testing.assert_frame_equal(predictions, pd.read_parquet(output / "baseline_predictions.parquet"))
    if sha256(train_path) != training_hash:
        raise ValueError("Training input changed during forecast generation")
    files = ["model_ready_train.parquet", "baseline_predictions.parquet", "baseline_predictions.csv",
             "validation_predictions.parquet", "validation_folds.csv", "validation_metrics.csv",
             "validation_product_metrics.csv", "validation_summary.json"]
    manifest = {"generated_utc": datetime.now(timezone.utc).isoformat(), "model": "seasonal_naive_7",
                "training_sha256": training_hash, "origin_day": 1913, "horizon_days": 28,
                "prediction_rows": len(predictions), "validation_folds": folds,
                "holdout_accessed": False, "python_version": sys.version.split()[0],
                "package_versions": {p: version(p) for p in ["pandas", "numpy", "pyarrow", "matplotlib"]},
                "files": {f: sha256(output / f) for f in files}}
    # Written last. A changed/stale output file will be rejected by evaluation.
    write_json(output / "forecast_manifest.json", manifest)
    print(f"Finalized {len(predictions)} predictions, d_1914..d_1941; holdout not opened.")
    print(f"Training-only validation: {scores.to_dict(orient='records')}")
    print(f"Pooled validation: {cv_metrics}")
    return manifest


def make_charts(train: pd.DataFrame, evaluated: pd.DataFrame, output: Path) -> None:
    # Keep matplotlib's writable font cache in the authorized output directory.
    cache = output / ".matplotlib"
    cache.mkdir(exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache.resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plots = output / "charts"
    plots.mkdir(exist_ok=True)
    daily = evaluated.groupby("date")[["units_sold", "prediction"]].sum()
    history = train.loc[train.day_number.gt(1913 - 28)].groupby("date").units_sold.sum()
    fig, ax = plt.subplots(figsize=(12, 5), layout="constrained")
    ax.plot(history.index, history, label="Known training sales", color="#64748b")
    ax.plot(daily.index, daily.units_sold, label="Holdout actual sales (evaluation only)", color="#0f766e")
    ax.plot(daily.index, daily.prediction, label="Seasonal-naive prediction", color="#2563eb", linestyle="--")
    ax.axvline(train.date.max(), color="#475569", linestyle=":", label="Forecast origin")
    ax.set(title="CA_1 — selected 100 products: observed versus forecast unit sales", ylabel="Daily units", xlabel="Date")
    ax.legend(fontsize=8)
    fig.autofmt_xdate()
    fig.savefig(plots / "holdout_total_units.png", dpi=160)
    plt.close(fig)
    # Fixed examples selected by historical volume, never by holdout error.
    chosen = (train.groupby(SERIES).units_sold.sum().reset_index()
              .sort_values(["units_sold", "item_id"], ascending=[False, True]).head(3))
    fig, axes = plt.subplots(3, 1, figsize=(12, 9), layout="constrained")
    for ax, row in zip(axes, chosen.itertuples()):
        subset = evaluated.loc[evaluated.item_id.eq(row.item_id) & evaluated.store_id.eq(row.store_id)]
        ax.plot(subset.date, subset.units_sold, label="Actual", color="#0f766e")
        ax.plot(subset.date, subset.prediction, label="Seasonal naive", color="#2563eb", linestyle="--")
        ax.set(title=f"{row.item_id} / {row.store_id}", ylabel="Daily units")
        ax.legend(fontsize=8)
    fig.suptitle("Holdout examples — three largest products by training units")
    fig.savefig(plots / "holdout_product_examples.png", dpi=160)
    plt.close(fig)


def evaluate(train_path: Path = TRAIN, holdout_path: Path = HOLDOUT, output: Path = OUTPUT) -> dict:
    """Load actual targets only after checking every finalized forecast artifact."""
    manifest_path = output / "forecast_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_hash = sha256(manifest_path)
    if manifest["training_sha256"] != sha256(train_path):
        raise ValueError("Training file changed; regenerate predictions")
    for name, digest in manifest["files"].items():
        if sha256(output / name) != digest:
            raise ValueError(f"Finalized forecast artifact changed: {name}; regenerate predictions")
    predictions = pd.read_parquet(output / "baseline_predictions.parquet")
    validate_predictions(predictions)
    train = read_train(train_path)
    holdout_hash = sha256(holdout_path)
    actuals = prepare_series(pd.read_parquet(holdout_path, columns=KEYS + ["units_sold"]))
    structure = validate_portfolio(train, actuals)
    evaluated = evaluate_predictions(predictions, actuals)
    result = metrics(evaluated.units_sold, evaluated.prediction)
    evaluated.to_parquet(output / "holdout_evaluation.parquet", index=False)
    evaluated.to_csv(output / "holdout_evaluation.csv", index=False)
    metric_table(evaluated, SERIES).to_csv(output / "holdout_product_metrics.csv", index=False)
    metric_table(evaluated, ["horizon"]).to_csv(output / "holdout_horizon_metrics.csv", index=False)
    write_json(output / "holdout_metrics.json", result)
    write_json(output / "dataset_checks.json", structure)
    make_charts(train, evaluated, output)
    pooled = json.loads((output / "validation_summary.json").read_text())
    folds = pd.read_csv(output / "validation_metrics.csv")
    lines = ["# Seasonal-naive baseline: actual results", "",
             "Model: repeat the last seven known daily unit observations four times. No ML model trained.", "",
             "| Evaluation | Rows | MAE (units/item-day) | Overall WAPE (%) | Signed mean bias (units/item-day) |",
             "| --- | --- | --- | --- | --- |"]
    for label, score in [(f"CV fold {int(r['fold'])}", r) for r in folds.to_dict("records")] + [("Pooled CV", pooled), ("Holdout", result)]:
        wape = "undefined (zero actual total)" if pd.isna(score["wape_pct"]) else f"{score['wape_pct']:.6f}"
        lines.append(f"| {label} | {int(score['rows'])} | {score['mae']:.6f} | {wape} | {score['signed_bias']:.6f} |")
    lines += ["", "Positive bias means overforecasting; negative means underforecasting. WAPE is undefined when actual-unit total is zero; JSON uses null and CSV a blank. Pooled CV WAPE uses pooled absolute errors and actual totals, not an average of fold percentages.",
              "", "The same fixed cohort was originally selected using all pre-holdout training sales. Earlier-fold errors are descriptive for this cohort and do not validate historical product selection. Holdout was not read during forecasting and was joined only for this evaluation.",
              "", "Aggregate charts can hide offsetting product errors; reported MAE/WAPE are calculated at item-store-day grain. Sales are observed sales, not unconstrained demand. No inventory saving or model improvement is claimed.", ""]
    (output / "baseline_results.md").write_text("\n".join(lines), encoding="utf-8")
    if sha256(holdout_path) != holdout_hash or sha256(manifest_path) != manifest_hash:
        raise ValueError("Input changed during evaluation")
    evaluation_files = ["holdout_evaluation.parquet", "holdout_evaluation.csv", "holdout_product_metrics.csv",
                        "holdout_horizon_metrics.csv", "holdout_metrics.json", "dataset_checks.json", "baseline_results.md",
                        "charts/holdout_total_units.png", "charts/holdout_product_examples.png"]
    write_json(output / "evaluation_manifest.json", {"generated_utc": datetime.now(timezone.utc).isoformat(),
        "forecast_manifest_sha256": manifest_hash, "holdout_sha256": holdout_hash,
        "metrics": result, "files": {f: sha256(output / f) for f in evaluation_files}})
    print(f"Separate holdout evaluation: {result}")
    print(f"Results and charts: {output}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["inspect", "predict", "evaluate"])
    parser.add_argument("--folds", type=int, default=3, help="Training-only 28-day folds; predict command only")
    args = parser.parse_args()
    if args.command == "inspect":
        print(json.dumps(inspect_pair(TRAIN, HOLDOUT), indent=2))
    elif args.command == "predict":
        forecast(folds=args.folds)
    else:
        evaluate()


if __name__ == "__main__":
    main()
