"""LightGBM lifecycle: train/select -> finalize predictions -> evaluate once.

Writes only models/lightgbm/ and data/exports/forecasting/lightgbm/.
Neither training nor prediction loads or hashes any holdout file.
"""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import lightgbm as lgb
import numpy as np
import pandas as pd

from src.forecasting import (DAILY_KEY, KEYS, SERIES, evaluate_predictions, metric_table, metrics,
                             prepare_series, seasonal_naive, validate_portfolio)
from src.forecast_pipeline import write_json
from src.ingest import ROOT, sha256
from src.ml_forecasting import (FEATURES, fit_model, recursive_forecast, training_features,
                               validate_ml_predictions)

BASE = ROOT / "data/exports/forecasting"
OUTPUT = BASE / "lightgbm"
MODELS = ROOT / "models/lightgbm"
CONFIG = ROOT / "config/lightgbm_candidates.json"


def check_hashes(directory: Path, files: dict) -> None:
    for name, digest in files.items():
        if sha256(directory / name) != digest:
            raise ValueError(f"Artifact changed: {directory / name}")


def load_history(base: Path = BASE) -> pd.DataFrame:
    manifest = json.loads((base / "forecast_manifest.json").read_text())
    check_hashes(base, manifest["files"])
    history = prepare_series(pd.read_parquet(base / "model_ready_train.parquet"))
    validate_portfolio(history)
    return history


def train(base: Path = BASE, output: Path = OUTPUT, models: Path = MODELS,
          candidate_file: Path = CONFIG) -> dict:
    history = load_history(base)
    candidates = json.loads(candidate_file.read_text())
    if candidates["selection_metric"] != "pooled_validation_mae":
        raise ValueError("This pipeline selects on pooled training-validation MAE")
    plan = pd.read_csv(base / "validation_folds.csv")
    expected = [(1, 1829, 1830, 1857), (2, 1857, 1858, 1885), (3, 1885, 1886, 1913)]
    if list(plan[["fold", "origin_day", "validation_start_day", "validation_end_day"]].itertuples(index=False, name=None)) != expected:
        raise ValueError("Use the original three synchronized Phase 5A folds")
    output.mkdir(parents=True, exist_ok=True)
    models.mkdir(parents=True, exist_ok=True)
    scores, summaries, predictions = [], [], []
    for order, candidate in enumerate(candidates["candidates"]):
        params = {**candidates["common_parameters"], **candidate["parameters"]}
        candidate_results = []
        for fold in plan.itertuples():
            print(f"Training {candidate['name']}, fold {fold.fold}, cutoff d_{fold.origin_day}", flush=True)
            model, categories, fit_info = fit_model(history, fold.origin_day, params, candidate["num_boost_round"])
            forecast = recursive_forecast(model, history, fold.origin_day, categories)
            actuals = history.loc[history.day_number.between(fold.validation_start_day, fold.validation_end_day)]
            evaluated = evaluate_predictions(forecast, actuals, validate_ml_predictions)
            evaluated["fold"], evaluated["candidate"] = fold.fold, candidate["name"]
            candidate_results.append(evaluated)
            scores.append({"candidate": candidate["name"], "fold": int(fold.fold),
                           "origin_day": int(fold.origin_day), **fit_info,
                           **metrics(evaluated.units_sold, evaluated.prediction)})
        pooled = pd.concat(candidate_results, ignore_index=True)
        predictions.append(pooled)
        summaries.append({"candidate": candidate["name"], "order": order,
                          **metrics(pooled.units_sold, pooled.prediction)})
    ranked = pd.DataFrame(summaries).sort_values(["mae", "order"])
    winner = ranked.iloc[0].candidate
    selected = next(c for c in candidates["candidates"] if c["name"] == winner)
    params = {**candidates["common_parameters"], **selected["parameters"]}
    pd.DataFrame(scores).to_csv(output / "validation_metrics.csv", index=False)
    ranked.to_csv(output / "selection_summary.csv", index=False)
    all_validation = pd.concat(predictions, ignore_index=True)
    all_validation.to_parquet(output / "validation_predictions.parquet", index=False)
    chosen_validation = all_validation.loc[all_validation.candidate.eq(winner)]
    # Compare baseline on the identical dates/products using the existing rule.
    baseline_results = []
    for fold in plan.itertuples():
        actuals = history.loc[history.day_number.between(fold.validation_start_day, fold.validation_end_day)]
        baseline_results.append(evaluate_predictions(seasonal_naive(history, fold.origin_day), actuals))
    baseline_cv = pd.concat(baseline_results, ignore_index=True)
    original_cv = pd.read_parquet(base / "validation_predictions.parquet")
    cols = DAILY_KEY + ["prediction", "units_sold"]
    pd.testing.assert_frame_equal(baseline_cv[cols].sort_values(DAILY_KEY).reset_index(drop=True),
                                  original_cv[cols].sort_values(DAILY_KEY).reset_index(drop=True), check_dtype=False)
    if set(map(tuple, baseline_cv[DAILY_KEY].to_numpy())) != set(map(tuple, chosen_validation[DAILY_KEY].to_numpy())):
        raise ValueError("Baseline and ML validation targets differ")
    comparison = pd.DataFrame([
        {"model": "seasonal_naive_7", **metrics(baseline_cv.units_sold, baseline_cv.prediction)},
        {"model": winner, **metrics(chosen_validation.units_sold, chosen_validation.prediction)}])
    comparison.to_csv(output / "validation_comparison.csv", index=False)
    print(f"Selected {winner} using pooled training-only MAE; refitting through d_1913", flush=True)
    final_model, categories, fit_info = fit_model(history, 1913, params, selected["num_boost_round"])
    final_model.save_model(str(models / "model.txt"))
    x, y, _, _ = training_features(history, 1913)
    fitted = np.maximum(final_model.predict(x, num_threads=2), 0)
    write_json(output / "training_metrics.json", {"scope": "in_sample_one_step_not_28_day_validation",
                                                **fit_info, **metrics(y, fitted)})
    importance = pd.DataFrame({"feature": FEATURES, "gain": final_model.feature_importance("gain"),
                               "split_count": final_model.feature_importance("split")}).sort_values("gain", ascending=False)
    importance.to_csv(output / "feature_importance.csv", index=False)
    model_config = {"selected_candidate": winner, "parameters": params,
        "num_boost_round": selected["num_boost_round"], "features": FEATURES,
        "categories": categories, "origin_day": 1913, "horizon_days": 28,
        "postprocessing": "clip predictions to >=0; append clipped floats recursively; do not round",
        "fit_info": fit_info, "python_version": sys.version.split()[0],
        "versions": {n: version(n) for n in ["lightgbm", "numpy", "pandas", "pyarrow", "scikit-learn", "matplotlib"]}}
    write_json(models / "model_config.json", model_config)
    tracked = ["validation_metrics.csv", "selection_summary.csv", "validation_predictions.parquet",
               "validation_comparison.csv", "training_metrics.json", "feature_importance.csv"]
    manifest = {"generated_utc": datetime.now(timezone.utc).isoformat(), "selected_candidate": winner,
        "holdout_accessed": False, "candidate_file_sha256": sha256(candidate_file),
        "feature_code_sha256": sha256(ROOT / "src/ml_forecasting.py"),
        "baseline_manifest_sha256": sha256(base / "forecast_manifest.json"),
        "model_ready_sha256": sha256(base / "model_ready_train.parquet"),
        "model_files": {n: sha256(models / n) for n in ["model.txt", "model_config.json"]},
        "output_files": {n: sha256(output / n) for n in tracked}}
    write_json(output / "training_manifest.json", manifest)
    print(comparison.to_string(index=False), flush=True)
    return manifest


def verify_training(base: Path, output: Path, models: Path) -> tuple[dict, dict]:
    manifest = json.loads((output / "training_manifest.json").read_text())
    check_hashes(output, manifest["output_files"])
    check_hashes(models, manifest["model_files"])
    if (sha256(base / "forecast_manifest.json") != manifest["baseline_manifest_sha256"]
            or sha256(base / "model_ready_train.parquet") != manifest["model_ready_sha256"]
            or sha256(ROOT / "src/ml_forecasting.py") != manifest["feature_code_sha256"]):
        raise ValueError("Training inputs/features changed; retrain before forecasting")
    config = json.loads((models / "model_config.json").read_text())
    return manifest, config


def predict(base: Path = BASE, output: Path = OUTPUT, models: Path = MODELS) -> pd.DataFrame:
    _, config = verify_training(base, output, models)
    history = load_history(base)
    model = lgb.Booster(model_file=str(models / "model.txt"))
    if model.feature_name() != config["features"] or config["features"] != FEATURES:
        raise ValueError("Saved model feature order differs")
    forecast = recursive_forecast(model, history, config["origin_day"], config["categories"])
    validate_ml_predictions(forecast)
    if len(forecast) != 2800:
        raise ValueError("Expected 2800 final forecasts")
    forecast.to_parquet(output / "final_predictions.parquet", index=False)
    forecast.to_csv(output / "final_predictions.csv", index=False)
    baseline = pd.read_parquet(base / "baseline_predictions.parquet")
    columns = SERIES + ["day_number", "date", "d", "origin_day_number", "origin_date", "horizon", "model", "prediction"]
    bi = pd.concat([baseline[columns], forecast[columns]], ignore_index=True).rename(columns={"day_number": "date_key"})
    bi.to_csv(output / "bi_forecasts.csv", index=False)
    pd.testing.assert_frame_equal(forecast, pd.read_parquet(output / "final_predictions.parquet"))
    write_json(output / "prediction_manifest.json", {"generated_utc": datetime.now(timezone.utc).isoformat(),
        "training_manifest_sha256": sha256(output / "training_manifest.json"), "holdout_accessed": False,
        "rows": len(forecast), "files": {n: sha256(output / n) for n in
            ["final_predictions.parquet", "final_predictions.csv", "bi_forecasts.csv"]}})
    print("Finalized 2800 LightGBM predictions. Holdout not opened.")
    return forecast


def improvement(baseline: float | None, model: float | None) -> float | None:
    return 100 * (baseline-model)/baseline if baseline is not None and model is not None and baseline != 0 else None


def evaluate(base: Path = BASE, output: Path = OUTPUT, models: Path = MODELS,
             holdout: Path = ROOT / "data/processed/sales_holdout.parquet",
             products: Path = ROOT / "data/exports/bi/dim_product.csv") -> pd.DataFrame:
    # No holdout read until the frozen training and prediction fingerprints pass.
    verify_training(base, output, models)
    manifest = json.loads((output / "prediction_manifest.json").read_text())
    if sha256(output / "training_manifest.json") != manifest["training_manifest_sha256"]:
        raise ValueError("Model training changed; regenerate predictions")
    check_hashes(output, manifest["files"])
    history = load_history(base)
    forecast = pd.read_parquet(output / "final_predictions.parquet")
    baseline = pd.read_parquet(base / "baseline_predictions.parquet")
    actuals = prepare_series(pd.read_parquet(holdout, columns=KEYS + ["units_sold"]))
    validate_portfolio(history, actuals)
    ml = evaluate_predictions(forecast, actuals, validate_ml_predictions)
    naive = evaluate_predictions(baseline, actuals)
    evaluated = pd.concat([naive, ml], ignore_index=True)
    product_dim = pd.read_csv(products, dtype=str)
    if product_dim.item_id.duplicated().any() or product_dim[["item_id", "cat_id"]].isna().any().any():
        raise ValueError("Product dimension keys/categories are invalid")
    evaluated = evaluated.merge(product_dim, on="item_id", how="left", validate="many_to_one")
    if evaluated.cat_id.isna().any():
        raise ValueError("Missing category labels")
    evaluated.to_parquet(output / "holdout_evaluation.parquet", index=False)
    evaluated.to_csv(output / "holdout_evaluation.csv", index=False)
    comparison = metric_table(evaluated, ["model"])
    reference = comparison.loc[comparison.model.eq("seasonal_naive_7")].iloc[0]
    comparison["mae_improvement_pct"] = comparison.mae.map(lambda v: improvement(reference.mae, v))
    comparison["wape_improvement_pct"] = comparison.wape_pct.map(lambda v: improvement(reference.wape_pct, v))
    comparison.to_csv(output / "holdout_comparison.csv", index=False)
    product_scores = metric_table(evaluated, ["model", "item_id", "store_id", "cat_id"])
    category_scores = metric_table(evaluated, ["model", "cat_id"])
    product_scores.to_csv(output / "product_errors.csv", index=False)
    category_scores.to_csv(output / "category_errors.csv", index=False)
    metric_table(evaluated, ["model", "horizon"]).to_csv(output / "horizon_errors.csv", index=False)
    actuals.rename(columns={"day_number": "date_key"}).to_csv(output / "bi_actuals.csv", index=False)
    make_charts(evaluated, product_scores, category_scores, output)
    results = comparison.to_dict(orient="records")
    write_json(output / "holdout_metrics.json", {"models": results})
    lines = ["# LightGBM versus seasonal naive — final holdout", "",
        "Model selection used only the three training-period folds. No configuration was changed after viewing this holdout.",
        "", "```text", comparison.to_string(index=False), "```", "",
        "MAE and signed bias are units/item-store-day. WAPE and relative improvements are percentages. Positive improvement means lower error; negative means worse. Positive bias means overforecasting.",
        "", "These results concern observed sales for a retrospectively selected cohort, not unconstrained demand or inventory savings. Aggregate category/total charts may hide offsetting product errors. Feature importance is training split gain, not causality.", ""]
    (output / "results.md").write_text("\n".join(lines), encoding="utf-8")
    names = ["holdout_evaluation.parquet", "holdout_evaluation.csv", "holdout_comparison.csv", "product_errors.csv",
             "category_errors.csv", "horizon_errors.csv", "bi_actuals.csv", "holdout_metrics.json", "results.md"]
    names += [str(p.relative_to(output)).replace("\\", "/") for p in (output / "charts").glob("*.png")]
    write_json(output / "evaluation_manifest.json", {"generated_utc": datetime.now(timezone.utc).isoformat(),
        "prediction_manifest_sha256": sha256(output / "prediction_manifest.json"),
        "holdout_sha256": sha256(holdout), "product_dimension_sha256": sha256(products),
        "files": {n: sha256(output / n) for n in names}})
    print(comparison.to_string(index=False))
    return comparison


def make_charts(evaluated: pd.DataFrame, product_scores: pd.DataFrame,
                category_scores: pd.DataFrame, output: Path) -> None:
    cache = output / ".matplotlib"
    cache.mkdir(exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache.resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    charts = output / "charts"
    charts.mkdir(exist_ok=True)
    daily = evaluated.groupby(["model", "date"])[["units_sold", "prediction"]].sum()
    actual = daily.loc["lightgbm_recursive", "units_sold"]
    for name, include_baseline in [("actual_vs_lightgbm", False), ("baseline_vs_lightgbm", True)]:
        fig, ax = plt.subplots(figsize=(12, 5), layout="constrained")
        ax.plot(actual.index, actual, label="Actual sales", color="#0f766e")
        ax.plot(actual.index, daily.loc["lightgbm_recursive", "prediction"], label="LightGBM recursive", color="#2563eb")
        if include_baseline:
            ax.plot(actual.index, daily.loc["seasonal_naive_7", "prediction"], label="Seasonal naive", linestyle="--", color="#d97706")
        ax.set(title="CA_1 selected 100 products — final 28-day holdout", xlabel="Date", ylabel="Daily units")
        ax.legend()
        fig.autofmt_xdate()
        fig.savefig(charts / f"{name}.png", dpi=150)
        plt.close(fig)
    # Show all 100 products (no cherry-picking); easier to inspect in a tall plot.
    ml_order = product_scores.loc[product_scores.model.eq("lightgbm_recursive")].sort_values(["mae", "item_id"], ascending=False).item_id.tolist()
    pivot = product_scores.pivot(index="item_id", columns="model", values="mae").reindex(ml_order)
    fig, ax = plt.subplots(figsize=(12, 24), layout="constrained")
    positions = np.arange(len(pivot))
    ax.barh(positions-0.2, pivot.lightgbm_recursive, 0.4, label="LightGBM")
    ax.barh(positions+0.2, pivot.seasonal_naive_7, 0.4, label="Seasonal naive")
    ax.set_yticks(positions, pivot.index, fontsize=7)
    ax.invert_yaxis()
    ax.set(title="Holdout MAE by product — all 100 products", xlabel="MAE (units/item-day)")
    ax.legend()
    fig.savefig(charts / "product_errors.png", dpi=150)
    plt.close(fig)
    pivot = category_scores.pivot(index="cat_id", columns="model", values="wape_pct")
    fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    pivot.plot.bar(ax=ax, rot=0)
    ax.set(title="Holdout category WAPE — errors at item-day grain", xlabel="Category", ylabel="WAPE (%)")
    fig.savefig(charts / "category_errors.png", dpi=150)
    plt.close(fig)
    importance = pd.read_csv(output / "feature_importance.csv").sort_values("gain")
    fig, ax = plt.subplots(figsize=(10, 7), layout="constrained")
    ax.barh(importance.feature, importance.gain, color="#2563eb")
    ax.set(title="LightGBM training feature importance (gain)", xlabel="Total training split gain")
    fig.savefig(charts / "feature_importance.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["train", "predict", "evaluate"])
    args = parser.parse_args()
    {"train": train, "predict": predict, "evaluate": evaluate}[args.command]()


if __name__ == "__main__":
    main()
