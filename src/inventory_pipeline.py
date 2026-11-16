"""Reporting-only inventory scenarios using frozen sales/forecasts, never ML fit."""

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

from src.forecasting import ANCHOR, prepare_series
from src.ingest import ROOT, sha256
from src.inventory_planning import materialize_scenario
from src.inventory_simulation import assert_accounting, summarize, simulate_product
from src.powerbi_forecasting import MODELS, valid_keys

CONFIG = ROOT / "config/inventory_scenarios.json"
SOURCE = ROOT / "data/exports/forecasting/powerbi"
OUTPUT = ROOT / "data/exports/inventory"
IDS = ["scenario_id", "policy", "item_id", "store_id"]


def protected_files() -> dict:
    files = []
    for folder in ["data/raw", "data/processed", "data/exports", "models", "powerbi", "sql"]:
        for p in (ROOT / folder).rglob("*"):
            if p.is_file() and not p.is_relative_to(OUTPUT):
                files.append(p)
    return {str(p.relative_to(ROOT)).replace("\\", "/"): sha256(p) for p in sorted(set(files))}


def load_frozen_data() -> pd.DataFrame:
    manifest = json.loads((SOURCE / "reporting_manifest.json").read_text())
    if sha256(SOURCE / "forecast_comparison.csv") != manifest["csv_sha256"]:
        raise ValueError("Frozen reporting CSV changed")
    for name, digest in manifest["source_hashes"].items():
        # The user may have legitimately edited their dashboard since Phase 5C.
        # Snapshot its CURRENT state separately; forecast/model sources stay frozen.
        if not name.startswith("powerbi/") and sha256(ROOT / name) != digest:
            raise ValueError(f"Frozen source changed: {name}")
    frame = pd.read_csv(SOURCE / "forecast_comparison.csv", parse_dates=["calendar_date", "forecast_origin_date"])
    valid_keys(frame, "frozen comparison")
    checked = prepare_series(frame.rename(columns={"calendar_date": "date", "actual_units": "units_sold"}))
    if len(checked) != 2800 or checked.item_id.nunique() != 100 or set(checked.store_id) != {"CA_1"} or (checked.day_number.min(), checked.day_number.max()) != (1914,1941):
        raise ValueError("Expected the frozen 100-item, 28-day holdout")
    if not frame.forecast_origin_day_number.eq(1913).all() or not frame.date_key.eq(frame.d.str[2:].astype(int)).all():
        raise ValueError("Frozen forecast origin/date mapping differs")
    for prefix in MODELS.values():
        values = frame[f"{prefix}_predicted_units"].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise ValueError("Invalid frozen predictions")
    return frame.sort_values(["item_id", "store_id", "date_key"]).reset_index(drop=True)


def run(scenario_id: str = "illustrative_weekly_review", config_path: Path = CONFIG,
        output_root: Path = OUTPUT) -> dict:
    config_hash = sha256(config_path)
    before = protected_files()
    frame = load_frozen_data()
    config = json.loads(config_path.read_text())
    if config["schema_version"] != 1:
        raise ValueError("Unsupported inventory configuration version")
    scenario, settings, assumptions = materialize_scenario(config, scenario_id, frame, frame.calendar_date.min())
    daily_frames, decision_frames, order_frames, open_orders, product_scores = [], [], [], [], []
    for policy, prefix in MODELS.items():
        for key, group in frame.groupby(["item_id", "store_id"], sort=True):
            inputs, initial_orders = settings[key]
            time_series = group.set_index("calendar_date")
            daily, decisions, orders, pending = simulate_product(time_series[f"{prefix}_predicted_units"],
                time_series.actual_units, inputs, initial_orders, scenario["shortage_mode"])
            assert_accounting(daily, inputs, initial_orders, scenario["shortage_mode"])
            labels = dict(zip(IDS, [scenario_id, policy, key[0], key[1]]))
            common = {**labels, "input_status": scenario["input_status"], "cost_unit": scenario["cost_unit"],
                      "shortage_mode": scenario["shortage_mode"]}
            daily = daily.assign(**common)
            daily["date_key"] = (daily.calendar_date - ANCHOR).dt.days
            daily["forecast_origin_day_number"] = 1913
            daily_frames.append(daily)
            decision_frames.append(decisions.assign(**common))
            if not orders.empty:
                order_frames.append(orders.assign(**common))
            for p in pending:
                open_orders.append({**common, **p})
            product_scores.append({**common, **summarize(daily),
                "initial_on_hand_units": inputs.on_hand_units,
                "initial_on_order_units": sum(p["quantity"] for p in initial_orders),
                "initial_backorders": inputs.initial_backorders,
                "initial_suggested_reorder_units": int(decisions.iloc[0].suggested_reorder_units),
                "ending_inventory_units": int(daily.ending_inventory_units.iloc[-1]),
                "ending_backorders": int(daily.ending_backorders.iloc[-1]),
                "ending_on_order_units": int(daily.ending_on_order_units.iloc[-1])})
    daily = pd.concat(daily_frames, ignore_index=True)
    recommendations = pd.concat(decision_frames, ignore_index=True)
    recommendations["date_key"] = (recommendations.calendar_date - ANCHOR).dt.days
    scores = pd.DataFrame(product_scores)
    # Fairness assertion: both policies use exactly the same SKU starting state.
    starts = scores.pivot(index=["item_id", "store_id"], columns="policy",
                         values=["initial_on_hand_units", "initial_on_order_units", "initial_backorders"])
    for name in ["initial_on_hand_units", "initial_on_order_units", "initial_backorders"]:
        if not starts[name].iloc[:,0].eq(starts[name].iloc[:,1]).all():
            raise ValueError("Unequal starting conditions")
    policy_scores = []
    for policy, subset in daily.groupby("policy", sort=True):
        last = subset.loc[subset.calendar_date.eq(subset.calendar_date.max())]
        summary = {"scenario_id": scenario_id, "policy": policy, "input_status": scenario["input_status"],
            "cost_unit": scenario["cost_unit"], "shortage_mode": scenario["shortage_mode"], **summarize(subset),
            "initial_on_hand_units": int(assumptions.on_hand_units.sum()),
            "initial_on_order_units": int(assumptions.initial_on_order_units.sum()),
            "ending_inventory_units": int(last.ending_inventory_units.sum()),
            "ending_backorders": int(last.ending_backorders.sum()),
            "ending_on_order_units": int(last.ending_on_order_units.sum())}
        policy_scores.append(summary)
    comparison = pd.DataFrame(policy_scores)
    indexed = comparison.set_index("policy")
    differences = []
    for metric in ["stockout_product_days", "shortage_units", "unit_fill_rate_pct", "average_total_inventory_units",
                   "total_order_units", "orders_placed", "holding_cost", "shortage_penalty", "ordering_cost", "total_simulated_cost"]:
        baseline = indexed.loc["seasonal_naive_7", metric]
        ml = indexed.loc["lightgbm_recursive", metric]
        differences.append({"scenario_id": scenario_id, "metric": metric, "baseline": baseline, "lightgbm": ml,
                            "lightgbm_minus_baseline": None if pd.isna(baseline) or pd.isna(ml) else ml-baseline,
                            "interpretation": "simulated difference, not actual savings"})
    output = output_root / scenario_id
    output.mkdir(parents=True, exist_ok=True)
    orders = pd.concat(order_frames, ignore_index=True) if order_frames else pd.DataFrame(columns=IDS + ["order_id", "order_date", "arrival_date", "quantity", "source"])
    pending = pd.DataFrame(open_orders) if open_orders else pd.DataFrame(columns=IDS + ["order_id", "arrival_date", "quantity", "source"])
    tables = {"inventory_assumptions": assumptions, "inventory_recommendations": recommendations,
        "inventory_daily_simulation": daily, "inventory_orders": orders,
        "inventory_open_orders_end": pending, "inventory_product_comparison": scores,
        "inventory_policy_comparison": comparison, "inventory_policy_differences": pd.DataFrame(differences)}
    for name, table in tables.items():
        table.to_csv(output / f"{name}.csv", index=False, date_format="%Y-%m-%d")
        if len(pd.read_csv(output / f"{name}.csv")) != len(table):
            raise ValueError(f"Export row count differs: {name}")
    if daily.duplicated(IDS + ["date_key"]).any() or len(daily) != 5600:
        raise ValueError("Daily inventory grain/cardinality differs")
    make_charts(daily, recommendations, scores, comparison, output)
    blocked = int(recommendations.status.eq("blocked_forecast_horizon").sum())
    report = ["# Hypothetical inventory scenario: actual simulation results", "",
        f"Scenario: {scenario_id}. All inventory, supplier and cost inputs are {scenario['input_status']}.",
        "Observed M5 sales are a demand proxy, potentially censored by unknown real stockouts.", "",
        "```text", comparison.to_string(index=False), "```", "",
        f"WARNING: {blocked} item-policy reviews were blocked because the remaining forecast did not cover lead time + review period. No extrapolation occurred. End-of-horizon run-off affects these results.",
        "", "Results are deterministic counterfactuals under fixed example assumptions, not real stockouts, financial savings, or a proven optimal policy. Parameters were not selected using holdout results.", ""]
    (output / "inventory_results.md").write_text("\n".join(report), encoding="utf-8")
    if sha256(config_path) != config_hash:
        raise ValueError("Scenario configuration changed during simulation")
    changed = [name for name, digest in before.items() if sha256(ROOT / name) != digest]
    if changed:
        raise ValueError(f"Protected original files changed: {changed}")
    files = [p for p in output.rglob("*") if p.is_file() and ".matplotlib" not in p.parts and p.name != "inventory_manifest.json"]
    manifest = {"generated_utc": datetime.now(timezone.utc).isoformat(), "scenario_id": scenario_id,
        "input_status": scenario["input_status"], "config_sha256": config_hash,
        "scenario_configuration": scenario,
        "source_code_sha256": {f"src/{name}.py": sha256(ROOT / f"src/{name}.py")
                               for name in ["inventory_planning", "inventory_simulation", "inventory_pipeline"]},
        "parameters_chosen_from_holdout": False, "safety_stock_method": "fixed_quantity",
        "horizon_policy": "block review if full lead+review forecast unavailable; no extrapolation",
        "protected_source_hashes": before, "originals_unchanged": True,
        "daily_rows": len(daily), "review_rows": len(recommendations), "blocked_review_rows": blocked,
        "python": sys.version.split()[0], "versions": {n: version(n) for n in ["pandas", "numpy", "matplotlib"]},
        "files": {str(p.relative_to(output)).replace("\\", "/"): sha256(p) for p in files}}
    (output / "inventory_manifest.json").write_text(json.dumps(manifest, indent=2, allow_nan=False), encoding="utf-8")
    print(comparison.to_string(index=False))
    print(f"WARNING: {blocked} horizon-blocked reviews; no forecast extrapolation.")
    print(f"Original fingerprints unchanged: {len(before)}. Output: {output}")
    return manifest


def make_charts(daily, recommendations, products, comparison, output):
    cache = output / ".matplotlib"
    cache.mkdir(exist_ok=True)
    os.environ.setdefault("MPLCONFIGDIR", str(cache.resolve()))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    charts = output / "charts"
    charts.mkdir(exist_ok=True)
    agg = daily.groupby(["policy", "calendar_date"])[["forecast_units", "available_before_fulfillment", "ending_inventory_units", "shortage_units"]].sum()
    fig, axes = plt.subplots(2, 1, figsize=(12, 8), layout="constrained")
    for ax, policy in zip(axes, MODELS):
        data = agg.loc[policy]
        ax.plot(data.index, data.forecast_units, label="Frozen forecast daily units")
        ax.plot(data.index, data.available_before_fulfillment, label="Simulated available stock before fulfillment")
        ax.set(title=policy, ylabel="Units (flow versus stock level)")
        ax.legend(fontsize=8)
    fig.suptitle("Hypothetical scenario: daily forecast and available inventory")
    fig.savefig(charts / "forecast_vs_inventory.png", dpi=150)
    plt.close(fig)
    pivot = products.pivot(index="item_id", columns="policy", values="total_order_units").sort_index()
    fig, ax = plt.subplots(figsize=(12, 24), layout="constrained")
    y = np.arange(len(pivot))
    for i, policy in enumerate(MODELS):
        ax.barh(y+(i-.5)*.4, pivot[policy], height=.4, label=policy)
    ax.set_yticks(y, pivot.index, fontsize=7)
    ax.set(title="Hypothetical replenishment units — all products", xlabel="Units ordered in 28-day simulation")
    ax.legend()
    fig.savefig(charts / "replenishment_orders_by_product.png", dpi=150)
    plt.close(fig)
    for column, filename, title in [("ending_inventory_units", "daily_on_hand_inventory", "Simulated end-of-day on-hand inventory"),
        ("shortage_units", "simulated_shortage_exposure", "Simulated unmet observed-sales proxy (not actual stockouts)")]:
        fig, ax = plt.subplots(figsize=(12, 5), layout="constrained")
        for policy in MODELS:
            data = agg.loc[policy]
            ax.plot(data.index, data[column], label=policy)
        ax.set(title=title, ylabel="Units", xlabel="Date")
        ax.legend()
        fig.autofmt_xdate()
        fig.savefig(charts / f"{filename}.png", dpi=150)
        plt.close(fig)
    fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    columns = ["holding_cost", "shortage_penalty", "ordering_cost"]
    if comparison[columns].isna().any().any():
        ax.text(.5,.5,"Costs incomplete: configure all hypothetical rates before comparison", ha="center", wrap=True)
        ax.set_axis_off()
    else:
        comparison.set_index("policy")[columns].plot.bar(stacked=True, ax=ax, rot=0)
        ax.set(title="Hypothetical holding, shortage and ordering costs", ylabel="Hypothetical cost units (CU)")
    fig.savefig(charts / "holding_vs_shortage_cost.png", dpi=150)
    plt.close(fig)
    fig, axes = plt.subplots(1, 3, figsize=(14, 5), layout="constrained")
    for ax, metric in zip(axes, ["shortage_units", "average_total_inventory_units", "total_simulated_cost"]):
        if comparison[metric].isna().any():
            ax.text(.5,.5,"Unavailable: incomplete cost assumptions",ha="center",wrap=True)
        else:
            ax.bar(["Seasonal naive", "LightGBM"], comparison.set_index("policy").loc[list(MODELS),metric])
        ax.set_title(metric.replace("_", " "))
    fig.suptitle("Identical hypothetical assumptions — no real savings claim")
    fig.savefig(charts / "inventory_policy_comparison.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", default="illustrative_weekly_review")
    args = parser.parse_args()
    run(args.scenario)
