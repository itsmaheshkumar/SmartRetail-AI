"""Prepare Page 4 data without simulating inventory, predicting, or fitting models."""

import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.forecasting import ANCHOR
from src.ingest import ROOT, sha256
from src.inventory_pipeline import protected_files
from src.inventory_planning import materialize_scenario
from src.inventory_simulation import assert_accounting, summarize
from src.powerbi_forecasting import padded_calendar, valid_keys

SCENARIO = "illustrative_weekly_review"
SOURCE = ROOT / "data/exports/inventory" / SCENARIO
OUTPUT = ROOT / "data/exports/inventory/powerbi" / SCENARIO
KEYS = ["scenario_id", "policy", "item_id", "store_id", "date_key"]
POLICIES = ["seasonal_naive_7", "lightgbm_recursive"]
TABLE_NAMES = ["inventory_assumptions", "inventory_daily_simulation", "inventory_open_orders_end",
    "inventory_orders", "inventory_policy_comparison", "inventory_policy_differences",
    "inventory_product_comparison", "inventory_recommendations"]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compare_summary(actual: dict, expected: pd.Series) -> None:
    for name, value in actual.items():
        other = expected[name]
        if value is None and pd.isna(other):
            continue
        require(value is not None and pd.notna(other) and np.isclose(value, other, rtol=0, atol=1e-8),
                f"Inventory summary mismatch: {name}")


def prepare_tables(sources: dict, scenario: dict) -> dict:
    daily = sources["inventory_daily_simulation"].copy()
    reviews = sources["inventory_recommendations"].copy()
    orders = sources["inventory_orders"].copy()
    assumptions = sources["inventory_assumptions"].copy()
    for frame in [daily, reviews]:
        valid_keys(frame, "inventory fact", KEYS)
        require(frame.scenario_id.eq(scenario["scenario_id"]).all(), "Scenario identifiers differ")
        require(set(frame.policy) == set(POLICIES), "Expected both frozen policies")
        frame["calendar_date"] = pd.to_datetime(frame.calendar_date, format="%Y-%m-%d")
        require(frame.calendar_date.eq(ANCHOR + pd.to_timedelta(frame.date_key, unit="D")).all(), "Date mapping differs")
    valid_keys(assumptions, "assumptions", ["scenario_id", "item_id", "store_id"])
    valid_keys(orders, "orders", ["scenario_id", "policy", "item_id", "store_id", "order_id"])
    require(daily.observed_sales_proxy_units.notna().all(), "Missing demand proxy")
    # Actual observed demand is identical across counterfactual policies.
    demand_keys = ["item_id", "store_id", "date_key"]
    require(daily.groupby(demand_keys).policy.nunique().eq(2).all(), "Missing policy/date pairs")
    require(daily.groupby(demand_keys).observed_sales_proxy_units.nunique(dropna=False).eq(1).all(), "Policy demand values differ")
    demand = daily[demand_keys + ["calendar_date", "observed_sales_proxy_units"]].drop_duplicates(demand_keys).sort_values(demand_keys).reset_index(drop=True)
    valid_keys(demand, "unique demand", demand_keys)
    orders["order_date"] = pd.to_datetime(orders.order_date, format="%Y-%m-%d")
    orders["arrival_date"] = pd.to_datetime(orders.arrival_date, format="%Y-%m-%d")
    orders["order_date_key"] = (orders.order_date - ANCHOR).dt.days.astype("int64")
    orders["arrival_date_key"] = (orders.arrival_date - ANCHOR).dt.days.astype("int64")
    policy = pd.DataFrame({"policy": POLICIES, "policy_label": ["Seasonal naive", "LightGBM"], "policy_sort": [1,2]})
    scenario_dim = pd.DataFrame([{"scenario_id": scenario["scenario_id"],
        "scenario_label": "Illustrative weekly review", "description": scenario["description"],
        "input_status": scenario["input_status"], "cost_unit": scenario["cost_unit"],
        "shortage_mode": scenario["shortage_mode"], "start_date": daily.calendar_date.min(),
        "end_date": daily.calendar_date.max()}])
    # Cost components stay on the daily fact: do not create three copies of stock/demand.
    return {"inventory_daily": daily.drop(columns="observed_sales_proxy_units"),
        "inventory_demand": demand, "inventory_reviews": reviews,
        "inventory_orders": orders, "inventory_assumptions": assumptions,
        "dim_inventory_policy": policy, "dim_inventory_scenario": scenario_dim}


def relationships() -> list[dict]:
    links = []
    for fact in ["inventory_daily", "inventory_reviews", "inventory_orders", "inventory_assumptions", "inventory_demand"]:
        for dimension, key in [("dim_product", "item_id"), ("dim_store", "store_id")]:
            links.append(dict(one_table=dimension, one_column=key, many_table=fact, many_column=key))
        if fact != "inventory_assumptions":
            links.append(dict(one_table="dim_date", one_column="date_key", many_table=fact,
                              many_column="order_date_key" if fact == "inventory_orders" else "date_key"))
        if fact != "inventory_demand":
            links.append(dict(one_table="dim_inventory_scenario", one_column="scenario_id", many_table=fact, many_column="scenario_id"))
        if fact not in ["inventory_assumptions", "inventory_demand"]:
            links.append(dict(one_table="dim_inventory_policy", one_column="policy", many_table=fact, many_column="policy"))
    return [{**link, "cardinality": "1:*", "cross_filter": "single_dimension_to_fact", "active": True} for link in links]


def validate_relationships(tables: dict, dimensions: dict) -> None:
    all_tables = {**tables, **dimensions}
    for link in relationships():
        parent, child = all_tables[link["one_table"]], all_tables[link["many_table"]]
        pk, fk = link["one_column"], link["many_column"]
        valid_keys(parent, link["one_table"], [pk])
        require(child[fk].notna().all() and child[fk].isin(parent[pk]).all(), f"Orphans: {link}")


def selection_metrics(tables: dict, policy: str | None, items=None, dates=None, scenario_id=SCENARIO) -> dict:
    """Reference for policy-guarded DAX, including a demand denominator stored once."""
    daily = tables["inventory_daily"]
    demand = tables["inventory_demand"]
    reviews = tables["inventory_reviews"]
    if items is not None:
        daily, demand, reviews = [f.loc[f.item_id.isin(items)] for f in [daily,demand,reviews]]
    if dates is not None:
        daily, demand, reviews = [f.loc[f.date_key.isin(dates)] for f in [daily,demand,reviews]]
    observed = int(demand.observed_sales_proxy_units.sum()) if len(demand) else None
    if policy not in POLICIES or scenario_id is None:
        return {"selection_valid": False, "observed_demand_units": observed, "metrics": None}
    daily = daily.loc[daily.policy.eq(policy) & daily.scenario_id.eq(scenario_id)]
    reviews = reviews.loc[reviews.policy.eq(policy) & reviews.scenario_id.eq(scenario_id)]
    if daily.empty:
        return {"selection_valid": False, "observed_demand_units": observed, "metrics": None}
    joined = daily.merge(demand[["item_id","store_id","date_key","observed_sales_proxy_units"]],
                         on=["item_id","store_id","date_key"], how="left", validate="one_to_one")
    require(joined.observed_sales_proxy_units.notna().all(), "Demand keys missing")
    score = summarize(joined)
    require(score["observed_sales_proxy_units"] == observed, "Selected policy denominator does not match unique demand")
    score["suggested_reorder_units"] = int(reviews.suggested_reorder_units.sum())
    score["blocked_reviews"] = int(reviews.status.eq("blocked_forecast_horizon").sum())
    return {"selection_valid": True, "observed_demand_units": observed, "metrics": score}


def run(output: Path = OUTPUT) -> dict:
    manifest_path = SOURCE / "inventory_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    require(manifest["scenario_id"] == SCENARIO and manifest["parameters_chosen_from_holdout"] is False, "Unexpected scenario provenance")
    for name, digest in manifest["files"].items():
        require(sha256(SOURCE/name) == digest, f"Frozen inventory output changed: {name}")
    require(sha256(ROOT/"config/inventory_scenarios.json") == manifest["config_sha256"], "Scenario config changed since simulation")
    before = protected_files()
    before.update({str(p.relative_to(ROOT)).replace("\\", "/"):sha256(p)
                   for p in (ROOT/"data/exports/inventory").rglob("*")
                   if p.is_file() and not p.is_relative_to(OUTPUT)})
    before["config/inventory_scenarios.json"] = manifest["config_sha256"]
    sources = {name:pd.read_csv(SOURCE/f"{name}.csv") for name in TABLE_NAMES}
    scenario = manifest["scenario_configuration"]
    tables = prepare_tables(sources, scenario)
    require(len(tables["inventory_daily"]) == 5600 and len(tables["inventory_demand"]) == 2800, "Expected 100 items/28 days/2 policies")
    dates = padded_calendar(pd.read_csv(ROOT/"data/exports/bi/dim_date.csv"))
    dimensions = {"dim_product":pd.read_csv(ROOT/"data/exports/bi/dim_product.csv"),
        "dim_store":pd.read_csv(ROOT/"data/exports/bi/dim_store.csv"), "dim_date":dates}
    validate_relationships(tables, dimensions)
    cohort = sources["inventory_assumptions"][["item_id","store_id"]]
    _, inputs, configured = materialize_scenario(json.loads((ROOT/"config/inventory_scenarios.json").read_text()),
        SCENARIO, cohort, tables["inventory_demand"].calendar_date.min())
    pd.testing.assert_frame_equal(sources["inventory_assumptions"], configured, check_dtype=False)
    timed_orders = tables["inventory_orders"].merge(configured[["scenario_id","item_id","store_id","lead_time_days"]],
        on=["scenario_id","item_id","store_id"],validate="many_to_one")
    require((timed_orders.arrival_date-timed_orders.order_date).dt.days.eq(timed_orders.lead_time_days).all(),
            "Order arrival timing differs from fixed supplier lead times")
    daily = sources["inventory_daily_simulation"].copy()
    daily["calendar_date"] = pd.to_datetime(daily.calendar_date)
    references = {}
    for policy, group in daily.groupby("policy"):
        score = selection_metrics(tables, policy)["metrics"]
        expected = sources["inventory_policy_comparison"].set_index("policy").loc[policy]
        compare_summary({k:v for k,v in score.items() if k in expected.index}, expected)
        require(score["suggested_reorder_units"] == score["total_order_units"], "Review/order units differ")
        require(score["blocked_reviews"] == score["blocked_review_product_days"], "Blocked counts differ")
        references[policy] = score
    product_refs = sources["inventory_product_comparison"]
    for (policy,item,store), group in daily.groupby(["policy","item_id","store_id"]):
        setting, initial = inputs[(item,store)]
        assert_accounting(group.sort_values("calendar_date"),setting,initial,scenario["shortage_mode"])
        expected = product_refs.loc[product_refs.policy.eq(policy)&product_refs.item_id.eq(item)&product_refs.store_id.eq(store)].iloc[0]
        compare_summary(summarize(group),expected)
        for column, rate in [("holding_cost",setting.holding_cost_per_unit_day),
                             ("shortage_penalty",setting.shortage_penalty_per_unit),
                             ("ordering_cost",setting.ordering_cost_per_order)]:
            quantity = group[{"holding_cost":"ending_inventory_units","shortage_penalty":"shortage_units","ordering_cost":"orders_placed"}[column]]
            if rate is None:
                require(group[column].isna().all(), "Missing cost rate silently priced")
            else:
                require(np.allclose(group[column],quantity*rate),f"{column}: rate accounting differs")
    # Source review/order alignment: no fan-out, no new replenishment decisions.
    linked = tables["inventory_reviews"].merge(tables["inventory_daily"][KEYS+["ordered_units"]],on=KEYS,validate="one_to_one")
    require(len(linked)==800 and linked.suggested_reorder_units.eq(linked.ordered_units).all(),"Review/daily order mapping differs")
    blocked = linked.loc[linked.status.eq("blocked_forecast_horizon")]
    require(blocked.suggested_reorder_units.eq(0).all() and blocked.target_inventory_position.isna().all(),"Blocked reviews must not imply a valid target")
    placed = tables["inventory_orders"].rename(columns={"order_date_key":"date_key"})
    merged_orders = daily.loc[daily.orders_placed.eq(1),KEYS+["ordered_units"]].merge(placed[KEYS+["quantity"]],on=KEYS,how="outer",indicator=True,validate="one_to_one")
    require(merged_orders._merge.eq("both").all() and merged_orders.ordered_units.eq(merged_orders.quantity).all(),"Order event units differ")
    output.mkdir(parents=True,exist_ok=True)
    # Reuse source review and assumptions CSVs; write only safe projections/dimensions.
    generated = ["inventory_daily","inventory_demand","inventory_orders","dim_inventory_policy","dim_inventory_scenario"]
    export_info = {}
    for name in generated:
        destination = output/f"{name}.csv"
        frame = tables[name]
        frame.to_csv(destination,index=False,date_format="%Y-%m-%d")
        date_columns = [c for c in frame if pd.api.types.is_datetime64_any_dtype(frame[c])]
        back = pd.read_csv(destination,parse_dates=date_columns)
        pd.testing.assert_frame_equal(frame,back,check_dtype=False)
        export_info[name] = {"file":str(destination.relative_to(ROOT)).replace("\\", "/"),
            "rows":len(frame),"sha256":sha256(destination),"schema":frame.dtypes.astype(str).to_dict()}
    for name,source in [("inventory_reviews","inventory_recommendations"),("inventory_assumptions","inventory_assumptions")]:
        path = SOURCE/f"{source}.csv"
        export_info[name] = {"file":str(path.relative_to(ROOT)).replace("\\", "/"),"rows":len(tables[name]),
            "sha256":sha256(path),"schema":tables[name].dtypes.astype(str).to_dict(),"reused_unchanged":True}
    # Metadata inventory includes every original CSV, including references not imported.
    inventory = {name:{"rows":len(frame),"columns":frame.dtypes.astype(str).to_dict()} for name,frame in sources.items()}
    changed = [n for n,h in before.items() if sha256(ROOT/n)!=h]
    require(not changed,f"Protected sources changed: {changed}")
    report = {"generated_utc":datetime.now(timezone.utc).isoformat(),"scenario_id":SCENARIO,
        "source_manifest_sha256":sha256(manifest_path),"protected_source_hashes":before,"sources_unchanged":True,
        "exports":export_info,"source_csv_inventory":inventory,"reference_kpis":references,
        "relationships":relationships(),"demand_rows":2800,"daily_rows":5600,
        "python_calendar_reference_rows":len(dates),"desktop_runtime_verified":False}
    (output/"inventory_bi_manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
    (ROOT/"powerbi/inventory_model.json").write_text(json.dumps({"tables":export_info,"relationships":relationships(),
        "policy_filter":"one scenario/policy for primary KPIs; comparisons override policy explicitly",
        "demand_fact":"unique observed proxy; no policy/scenario relationship",
        "note":"Specification only, not a PBIX/PBIP"},indent=2),encoding="utf-8")
    lines=["# Phase 6B inventory reporting validation","",f"Generated UTC: {report['generated_utc']}","",
        "Five new CSVs plus two unchanged source CSVs form the Page 4 kit. No simulation/model was run.",
        "Unique observed demand: 2,800 rows / 32,343 units. Policy daily fact: 5,600 rows, with actual-demand column removed.",
        "Validated keys, 21 single-direction dimension relationships, padded-date reference, 200 product ledgers, configuration/assumptions, source KPIs, review/order reconciliation and CSV read-backs.","",
        "| KPI | Seasonal naive | LightGBM |","| --- | --- | --- |"]
    for name in ["shortage_units","stockout_product_days","unit_fill_rate_pct","average_total_inventory_units",
                 "holding_cost","shortage_penalty","ordering_cost","total_simulated_cost","suggested_reorder_units","blocked_reviews"]:
        lines.append(f"| {name} | {references[POLICIES[0]][name]} | {references[POLICIES[1]][name]} |")
    lines += ["",f"Protected source fingerprints unchanged: {len(before)}.",
        "All inventory/cost examples are hypothetical. LightGBM has 685 more shortage units and 3,235.66 CU higher simulated cost; 100 reviews per policy are horizon-blocked.",
        "DAX, M, relationships and visual interactions inside Desktop have NOT been executed/verified. No PBIX was changed. Follow powerbi_inventory_setup.md.","", "## Inspected source CSV inventory", ""]
    for name,info in inventory.items():
        lines += [f"### {name}.csv — {info['rows']} rows","", "| Exact field | Inferred CSV type |","| --- | --- |"]
        lines += [f"| {c} | {t} |" for c,t in info["columns"].items()]
        lines.append("")
    (ROOT/"docs/powerbi_inventory_validation.md").write_text("\n".join(lines),encoding="utf-8")
    print(f"Prepared 7 imports (5 new CSVs, 2 reused); validated {len(before)} protected fingerprints.")
    print("Unique demand=32343 units / 2800 rows; policy daily=5600 rows; no simulation/retraining/PBIX edit.")
    print(pd.DataFrame(references).to_string())
    return report


if __name__ == "__main__":
    run()
