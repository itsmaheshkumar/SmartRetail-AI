"""Inventory assumptions and periodic-review planning, without actual-sales input."""

import math
import json
import re
from dataclasses import asdict, dataclass

import pandas as pd


def whole(value, name: str, minimum: int = 0) -> int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or abs(value) > 1_000_000_000 or not math.isfinite(value) or value != int(value) or value < minimum:
        raise ValueError(f"{name} must be a whole number from {minimum} to 1000000000")
    return int(value)


def rate(value, name: str) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite nonnegative number or null")
    return float(value)


@dataclass(frozen=True)
class InventoryInputs:
    on_hand_units: int
    lead_time_days: int
    review_period_days: int
    safety_stock_units: int
    minimum_order_quantity: int
    order_pack_size: int
    initial_backorders: int = 0
    safety_stock_method: str = "fixed_quantity"
    holding_cost_per_unit_day: float | None = None
    shortage_penalty_per_unit: float | None = None
    ordering_cost_per_order: float | None = None

    def __post_init__(self):
        for name in ["on_hand_units", "lead_time_days", "safety_stock_units", "minimum_order_quantity", "initial_backorders"]:
            object.__setattr__(self, name, whole(getattr(self, name), name))
        for name in ["review_period_days", "order_pack_size"]:
            object.__setattr__(self, name, whole(getattr(self, name), name, 1))
        if self.lead_time_days > 365 or self.review_period_days > 365:
            raise ValueError("Lead/review periods must be <=365 days; long periods still require full forecast coverage")
        for name in ["holding_cost_per_unit_day", "shortage_penalty_per_unit", "ordering_cost_per_order"]:
            object.__setattr__(self, name, rate(getattr(self, name), name))
        if self.safety_stock_method != "fixed_quantity":
            raise ValueError("Only explicit fixed_quantity safety stock is implemented; no holdout calibration")


def materialize_scenario(config: dict, scenario_id: str, cohort: pd.DataFrame, start: pd.Timestamp) -> tuple[dict, dict, pd.DataFrame]:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", scenario_id):
        raise ValueError("Scenario ID must contain only letters, digits, underscores or hyphens")
    entries = config["scenarios"]
    if len({s["scenario_id"] for s in entries}) != len(entries):
        raise ValueError("Duplicate scenario IDs")
    matches = [s for s in entries if s["scenario_id"] == scenario_id]
    if len(matches) != 1:
        raise ValueError(f"Unknown scenario: {scenario_id}")
    scenario = matches[0]
    if (scenario["input_status"] not in ["hypothetical", "user_supplied_unverified"]
            or scenario["shortage_mode"] not in ["lost_sales", "backorder"] or not scenario["cost_unit"]):
        raise ValueError("Specify input provenance, cost unit and supported shortage mode")
    keys = set(map(tuple, cohort[["item_id", "store_id"]].drop_duplicates().to_numpy()))
    overrides = {}
    for entry in scenario.get("products", []):
        key = (entry["item_id"], entry["store_id"])
        if key in overrides or key not in keys:
            raise ValueError(f"Duplicate or unknown product override: {key}")
        overrides[key] = {k: v for k, v in entry.items() if k not in ["item_id", "store_id"]}
    settings, rows = {}, []
    for key in sorted(keys):
        values = {**scenario["defaults"], **overrides.get(key, {})}
        orders = values.pop("outstanding_orders", [])
        try:
            inputs = InventoryInputs(**values)
        except TypeError as error:
            raise ValueError(f"Invalid inventory config fields for {key}: {error}") from error
        if scenario["shortage_mode"] == "lost_sales" and inputs.initial_backorders:
            raise ValueError("Lost-sales scenarios cannot start with backorders")
        normalized, ids = [], set()
        for order in orders:
            if set(order) != {"order_id", "quantity", "arrival_date"} or not order["order_id"] or order["order_id"] in ids:
                raise ValueError("Purchase orders need unique IDs, quantity and arrival_date")
            ids.add(order["order_id"])
            date = pd.to_datetime(order["arrival_date"], format="%Y-%m-%d", errors="raise")
            if pd.isna(date) or date < start:
                raise ValueError("Outstanding order dates must be on/after simulation start; resolve overdue orders explicitly")
            normalized.append({"order_id": order["order_id"], "quantity": whole(order["quantity"], "PO quantity", 1),
                               "arrival_date": date, "source": "hypothetical_initial_po" if scenario["input_status"] == "hypothetical" else "user_supplied_po"})
        settings[key] = (inputs, normalized)
        rows.append({"scenario_id": scenario_id, "item_id": key[0], "store_id": key[1],
                     "input_status": scenario["input_status"], "shortage_mode": scenario["shortage_mode"],
                     "cost_unit": scenario["cost_unit"], **asdict(inputs),
                     "initial_on_order_units": sum(p["quantity"] for p in normalized),
                     "outstanding_orders": json.dumps([{**p, "arrival_date": str(p["arrival_date"].date())} for p in normalized])})
    return scenario, settings, pd.DataFrame(rows)


def adjust_order(raw_quantity: float, minimum: int, pack: int) -> int:
    if not math.isfinite(raw_quantity) or raw_quantity < 0:
        raise ValueError("Raw order quantity must be finite/nonnegative")
    minimum, pack = whole(minimum, "minimum"), whole(pack, "pack", 1)
    return 0 if raw_quantity == 0 else int(math.ceil(max(raw_quantity, minimum) / pack) * pack)


def recommend(forecast: pd.Series, day: pd.Timestamp, on_hand: int, pending: list,
              backorders: int, inputs: InventoryInputs) -> dict:
    """Uses forecasts and current state only. No current/future actual argument."""
    on_hand, backorders = whole(on_hand, "current on-hand"), whole(backorders, "backorders")
    protection = inputs.lead_time_days + inputs.review_period_days
    dates = pd.date_range(day, periods=protection)
    for p in pending:
        whole(p["quantity"], "pending PO quantity", 1)
        if pd.isna(p["arrival_date"]) or p["arrival_date"] < day:
            raise ValueError("Receive overdue/due POs before planning")
    total_on_order = sum(p["quantity"] for p in pending)
    timely = sum(p["quantity"] for p in pending if day <= p["arrival_date"] <= dates[-1])
    book_position = on_hand + total_on_order - backorders
    effective_position = on_hand + timely - backorders
    result = {"protection_days": protection, "forecast_days_available": int(forecast.index.isin(dates).sum()),
        "on_hand_at_review": on_hand, "on_order_units": total_on_order, "backorders_at_review": backorders,
        "inventory_position": book_position, "effective_inventory_position": effective_position,
        "late_on_order_units": total_on_order - timely, "safety_stock_units": inputs.safety_stock_units}
    if not dates.isin(forecast.index).all():
        return {**result, "status": "blocked_forecast_horizon", "forecast_protection_units": None,
                "target_inventory_position": None, "raw_reorder_units": None, "suggested_reorder_units": 0,
                "warning": "Full lead-time plus review-period forecast unavailable; no extrapolation/order"}
    values = forecast.loc[dates]
    if values.isna().any() or not values.map(lambda v: math.isfinite(v) and v >= 0).all():
        raise ValueError("Protection forecast contains invalid values")
    demand = float(values.sum())
    target = demand + inputs.safety_stock_units
    raw = max(0.0, target - effective_position)
    quantity = adjust_order(raw, inputs.minimum_order_quantity, inputs.order_pack_size)
    return {**result, "status": "order" if quantity else "no_order_needed", "forecast_protection_units": demand,
            "target_inventory_position": target, "raw_reorder_units": raw, "suggested_reorder_units": quantity,
            "warning": "Late POs excluded from effective position" if total_on_order > timely else ""}
