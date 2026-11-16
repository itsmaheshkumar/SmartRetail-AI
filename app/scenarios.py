"""In-memory scenario adapter, reusing the original planning and simulation engine.

No function in this module writes a file or trains a model. Demand is exported
once; alternative policies reference the same product/store/date keys.
"""

from copy import deepcopy
from hashlib import sha256
from io import StringIO
import json
from typing import Any

import pandas as pd

from src.ingest import ROOT
from src.inventory_planning import InventoryInputs, materialize_scenario, whole
from src.inventory_simulation import assert_accounting, simulate_product, summarize
from app.runtime import is_demo, forecast_labels

POLICIES = {"LightGBM": "lightgbm", "Seasonal naive": "baseline"}
ORIGINAL = "Original product defaults"
CUSTOM = "Shared custom inputs"
FIELDS = ["on_hand_units", "lead_time_days", "review_period_days", "safety_stock_units",
          "minimum_order_quantity", "order_pack_size", "holding_cost_per_unit_day",
          "shortage_penalty_per_unit", "ordering_cost_per_order"]
COSTS = FIELDS[-3:]
IDS = ["item_id", "store_id", "date_key", "calendar_date"]


def policy_options():
    first, second = forecast_labels()
    return {first: "lightgbm", second: "baseline"}


def defaults():
    """Read the existing scenario without editing it; preserve product overrides."""
    if is_demo():
        from app.demo import scenario_defaults
        return scenario_defaults()
    path = ROOT / "config/inventory_scenarios.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
        if config["schema_version"] != 1:
            raise ValueError("Unsupported scenario configuration version")
        scenario = next(s for s in config["scenarios"] if s["scenario_id"] == "illustrative_weekly_review")
        if scenario["shortage_mode"] != "lost_sales":
            raise ValueError("The interactive planner requires the default lost-sales scenario")
        return deepcopy(scenario)
    except (OSError, KeyError, StopIteration, ValueError) as error:
        raise ValueError(f"Cannot load original scenario defaults from {path}: {error}") from error


def default_po_csv(frame):
    scenario = defaults()
    _, settings, _ = materialize_scenario({"scenarios": [scenario]}, scenario["scenario_id"], frame, frame.calendar_date.min())
    rows = []
    for (item, _), (_, orders) in settings.items():
        for order in orders:
            rows.append({"item_id": item, "quantity": order["quantity"],
                         "arrival_day": (order["arrival_date"] - frame.calendar_date.min()).days + 1})
    return pd.DataFrame(rows, columns=["item_id", "quantity", "arrival_day"]).to_csv(index=False)


def parse_purchase_orders(text, frame):
    """A small editable CSV supports multiple POs per product; day 1 = start date."""
    if not isinstance(text, str) or len(text) > 100_000:
        raise ValueError("Purchase orders must be CSV text of at most 100,000 characters")
    if not text.strip():
        return {}
    try:
        table = pd.read_csv(StringIO(text), dtype=str, keep_default_na=False)
    except (ValueError, pd.errors.ParserError) as error:
        raise ValueError(f"Invalid purchase-order CSV: {error}") from error
    if list(table.columns) != ["item_id", "quantity", "arrival_day"] or len(table) > 1000:
        raise ValueError("PO CSV needs item_id,quantity,arrival_day in that order; maximum 1,000 rows")
    known = set(frame.item_id)
    result = {}
    for index, (item_text, quantity_text, day_text) in enumerate(table.itertuples(index=False, name=None)):
        item = item_text.strip()
        if item not in known:
            raise ValueError(f"Unknown PO product: {item}")
        if not quantity_text.strip().isdigit() or not day_text.strip().isdigit():
            raise ValueError("PO quantity and arrival_day must be positive whole numbers")
        quantity = whole(int(quantity_text), "PO quantity", 1)
        day = whole(int(day_text), "PO arrival day", 1)
        if quantity > 1_000_000 or day > 365:
            raise ValueError("PO quantity must be <=1,000,000 and arrival day must be 1–365")
        result.setdefault(item, []).append({"order_id": f"INTERACTIVE_PO_{index+1:04d}", "quantity": quantity,
            "arrival_date": str((frame.calendar_date.min() + pd.Timedelta(days=day-1)).date())})
    return result


def build_configuration(frame, products, mode, values, po_text):
    if not products or len(set(products)) != len(products) or not set(products).issubset(set(frame.item_id)):
        raise ValueError("Select at least one known product, without duplicates")
    if mode not in [ORIGINAL, CUSTOM]:
        raise ValueError("Choose original defaults or shared custom inputs")
    scenario = defaults()
    scenario["scenario_id"] = "interactive_session"
    scenario["description"] = "User-requested hypothetical what-if; not optimized on holdout results"
    if mode == CUSTOM:
        if set(values) != set(FIELDS):
            raise ValueError("Provide all nine shared numeric assumptions")
        validated = InventoryInputs(**values)
        for name in FIELDS:
            value = getattr(validated, name)
            if value is None or value > 1_000_000:
                raise ValueError(f"{name} must be priced/nonnegative and <=1,000,000")
        scenario["defaults"].update(values)
        scenario["products"] = []  # Explicit shared inputs replace original item overrides.
    orders = parse_purchase_orders(po_text, frame)
    overrides = {p["item_id"]: deepcopy(p) for p in scenario["products"] if p["item_id"] in products}
    scenario["defaults"]["outstanding_orders"] = []
    for item in products:
        entry = overrides.setdefault(item, {"item_id": item, "store_id": frame.loc[frame.item_id.eq(item), "store_id"].iloc[0]})
        entry["outstanding_orders"] = orders.get(item, [])
    scenario["products"] = [overrides[item] for item in sorted(products)]
    return scenario


def run_scenario(frame, products, policies, mode=ORIGINAL, values=None, po_text=""):
    """Run only after explicit submit. Inputs/results are local copies, never cached.

    The engine reads a day's actuals after its order decision. Earlier observed
    demand can affect later stock positions, but future actuals cannot.
    """
    options = policy_options()
    if not policies or len(set(policies)) != len(policies) or not set(policies).issubset(options):
        raise ValueError(f"Select {', '.join(options)}, or both policies")
    configuration = build_configuration(frame, products, mode, values or {}, po_text)
    subset = frame.loc[frame.item_id.isin(products)].sort_values(["item_id", "store_id", "calendar_date"]).copy()
    if (subset.duplicated(["item_id", "store_id", "date_key"]).any()
            or set(subset.store_id) != ({"DEMO_STORE"} if is_demo() else {"CA_1"}) or subset.calendar_date.nunique() != 28
            or not subset.groupby("item_id").size().eq(28).all()
            or set(subset.date_key) != set(range(181, 209) if is_demo() else range(1914, 1942))):
        raise ValueError("Require 28 frozen holdout days d_1914–d_1941 for every selected product")
    scenario, settings, assumptions = materialize_scenario({"scenarios": [configuration]}, "interactive_session", subset, subset.calendar_date.min())
    source_columns = IDS + ["actual_units", "baseline_predicted_units", "lightgbm_predicted_units"]
    source_digest = sha256(subset[source_columns].to_csv(index=False).encode()).hexdigest()
    signature = sha256(json.dumps({"config": configuration, "policies": sorted(policies), "source": source_digest}, sort_keys=True).encode()).hexdigest()
    scenario_id = f"interactive_{signature[:12]}"
    daily_frames, reviews, orders, scores, pending_rows = [], [], [], [], []
    for policy in sorted(policies):
        for key, group in subset.groupby(["item_id", "store_id"], sort=True):
            inputs, initial_orders = settings[key]
            series = group.set_index("calendar_date")
            daily, decisions, placed, pending = simulate_product(series[f"{options[policy]}_predicted_units"], series.actual_units, inputs, initial_orders, scenario["shortage_mode"])
            assert_accounting(daily, inputs, initial_orders, scenario["shortage_mode"])
            tags = {"scenario_id": scenario_id, "policy": policy, "item_id": key[0], "store_id": key[1],
                    "input_status": "hypothetical", "cost_unit": "CU_hypothetical"}
            daily["date_key"] = daily.calendar_date.map(group.set_index("calendar_date").date_key)
            daily_frames.append(daily.assign(**tags))
            reviews.append(decisions.assign(**tags))
            if not placed.empty:
                orders.append(placed.assign(**tags))
            pending_rows.extend([{**p, **tags} for p in pending])
    full_daily = pd.concat(daily_frames, ignore_index=True)
    for policy, part in full_daily.groupby("policy", sort=True):
        scores.append({"scenario_id": scenario_id, "policy": policy, "input_status": "hypothetical",
                       "cost_unit": "CU_hypothetical", **summarize(part)})
    # Demand belongs to the unique product/store/date table, not repeated policy facts.
    demand = subset[IDS + ["actual_units"]].rename(columns={"actual_units": "observed_sales_proxy_units"})
    assumptions["scenario_id"] = scenario_id
    result: dict[str, Any] = {"scenario_id": scenario_id, "source_sha256": source_digest, "signature": signature, "data_mode": "demo" if is_demo() else "local",
            "configuration": configuration, "mode": mode,
            "daily": full_daily.drop(columns="observed_sales_proxy_units"),
            "demand": demand.reset_index(drop=True), "comparison": pd.DataFrame(scores),
            "recommendations": pd.concat(reviews, ignore_index=True),
            "orders": pd.concat(orders, ignore_index=True) if orders else pd.DataFrame(columns=["scenario_id", "policy", "item_id", "store_id", "order_id", "order_date", "arrival_date", "quantity", "source"]),
            "pending_orders": pd.DataFrame(pending_rows, columns=["scenario_id", "policy", "item_id", "store_id", "order_id", "arrival_date", "quantity", "source"]),
            "assumptions": assumptions}
    if is_demo():
        for name in ["daily", "demand", "comparison", "recommendations", "orders", "pending_orders", "assumptions"]:
            result[name]["data_provenance"] = "synthetic_formula_v1"
    return result
