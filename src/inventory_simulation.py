"""Daily periodic-review ledger; actual sales are revealed AFTER each decision."""

import numpy as np
import pandas as pd

from src.inventory_planning import InventoryInputs, recommend, whole


def simulate_product(forecast: pd.Series, actuals: pd.Series, inputs: InventoryInputs,
                     initial_orders: list, shortage_mode: str = "lost_sales") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list]:
    if shortage_mode not in ["lost_sales", "backorder"] or (shortage_mode == "lost_sales" and inputs.initial_backorders):
        raise ValueError("Invalid shortage mode/backlog combination")
    if (forecast.empty or not forecast.index.equals(actuals.index) or not forecast.index.is_unique
            or not forecast.index.equals(pd.date_range(forecast.index.min(), periods=len(forecast)))):
        raise ValueError("Require matching, unique, sorted, contiguous daily forecast/actual dates")
    f, a = forecast.to_numpy(dtype=float), actuals.to_numpy(dtype=float)
    if (not np.isfinite(f).all() or (f < 0).any() or not np.isfinite(a).all() or (a < 0).any() or (a % 1 != 0).any()):
        raise ValueError("Invalid forecast or observed-sales proxy")
    pending = [dict(p) for p in initial_orders]
    if len({p["order_id"] for p in pending}) != len(pending):
        raise ValueError("Duplicate initial PO IDs")
    for p in pending:
        p["quantity"] = whole(p["quantity"], "PO quantity", 1)
        p["arrival_date"] = pd.Timestamp(p["arrival_date"])
        if pd.isna(p["arrival_date"]) or p["arrival_date"] < forecast.index.min() or p["arrival_date"] != p["arrival_date"].normalize():
            raise ValueError("Initial PO arrivals must be whole dates on/after start; resolve overdue POs")
    on_hand, backlog = inputs.on_hand_units, inputs.initial_backorders
    daily, decisions, orders = [], [], []
    complete = all(v is not None for v in [inputs.holding_cost_per_unit_day, inputs.shortage_penalty_per_unit, inputs.ordering_cost_per_order])
    for offset, day in enumerate(forecast.index):
        begin, begin_backlog = on_hand, backlog
        arriving = [p for p in pending if p["arrival_date"] == day]
        pending = [p for p in pending if p["arrival_date"] != day]
        scheduled_arrivals = sum(p["quantity"] for p in arriving)
        on_hand += scheduled_arrivals
        quantity, immediate, order_cost, status = 0, 0, 0 if inputs.ordering_cost_per_order is not None else None, "not_review_day"
        # Decision uses only start-of-day stock, pipeline, old backlog and frozen forecasts.
        if offset % inputs.review_period_days == 0:
            decision = recommend(forecast, day, on_hand, pending, backlog, inputs)
            decisions.append({"calendar_date": day, **decision})
            quantity, status = decision["suggested_reorder_units"], decision["status"]
            if quantity:
                order = {"order_id": f"SIM_{day:%Y%m%d}", "order_date": day,
                         "arrival_date": day + pd.Timedelta(days=inputs.lead_time_days),
                         "quantity": quantity, "source": "simulated_replenishment"}
                orders.append(order)
                if inputs.lead_time_days == 0:
                    immediate = quantity
                    on_hand += quantity
                else:
                    pending.append(order.copy())
                order_cost = inputs.ordering_cost_per_order
        available = on_hand
        backlog_fulfilled = min(on_hand, backlog)
        on_hand -= backlog_fulfilled
        backlog -= backlog_fulfilled
        # Today's actual value enters only HERE, after placing today's order.
        demand = int(actuals.loc[day])
        fulfilled = min(on_hand, demand)
        shortage = demand - fulfilled
        on_hand -= fulfilled
        if shortage_mode == "backorder":
            backlog += shortage
        holding = None if inputs.holding_cost_per_unit_day is None else on_hand * inputs.holding_cost_per_unit_day
        penalty = None if inputs.shortage_penalty_per_unit is None else shortage * inputs.shortage_penalty_per_unit
        components = [holding, penalty, order_cost]
        known = [c for c in components if c is not None]
        if not np.isfinite(known).all() or not np.isfinite(sum(known)):
            raise ValueError("Cost overflow; reduce unreasonable cost/quantity inputs")
        daily.append({"calendar_date": day, "forecast_units": float(forecast.loc[day]),
            "beginning_inventory_units": begin, "beginning_backorders": begin_backlog,
            "scheduled_arrival_units": scheduled_arrivals, "same_day_order_arrival_units": immediate,
            "total_arrival_units": scheduled_arrivals + immediate, "available_before_fulfillment": available,
            "backorders_fulfilled": backlog_fulfilled, "observed_sales_proxy_units": demand,
            "fulfilled_units": fulfilled, "shortage_units": shortage, "stockout_day": shortage > 0,
            "ending_inventory_units": on_hand, "ending_backorders": backlog,
            "ending_on_order_units": sum(p["quantity"] for p in pending),
            "ordered_units": quantity, "orders_placed": int(quantity > 0), "review_status": status,
            "holding_cost": holding, "shortage_penalty": penalty, "ordering_cost": order_cost,
            "costs_complete": complete, "known_cost_subtotal": sum(known) if known else None,
            "total_simulated_cost": sum(known) if complete else None})
    return pd.DataFrame(daily), pd.DataFrame(decisions), pd.DataFrame(orders), pending


def assert_accounting(daily: pd.DataFrame, inputs: InventoryInputs, initial_orders: list, mode: str) -> None:
    expected = daily.beginning_inventory_units + daily.total_arrival_units - daily.fulfilled_units - daily.backorders_fulfilled
    if not expected.eq(daily.ending_inventory_units).all():
        raise ValueError("Daily stock conservation failed")
    if not (daily.fulfilled_units + daily.shortage_units).eq(daily.observed_sales_proxy_units).all():
        raise ValueError("Daily demand accounting failed")
    if (daily[["ending_inventory_units", "shortage_units", "ordered_units", "ending_backorders"]] < 0).any().any():
        raise ValueError("Negative inventory/order/shortage/backlog")
    if not daily.beginning_inventory_units.iloc[1:].reset_index(drop=True).eq(daily.ending_inventory_units.iloc[:-1].reset_index(drop=True)).all():
        raise ValueError("Inventory carry-forward failed")
    ending_stock = inputs.on_hand_units + daily.total_arrival_units.sum() - daily.fulfilled_units.sum() - daily.backorders_fulfilled.sum()
    if ending_stock != daily.ending_inventory_units.iloc[-1]:
        raise ValueError("Period stock conservation failed")
    pipeline = sum(p["quantity"] for p in initial_orders) + daily.ordered_units.sum() - daily.total_arrival_units.sum()
    if pipeline != daily.ending_on_order_units.iloc[-1]:
        raise ValueError("Purchase order pipeline accounting failed")
    if mode == "backorder":
        expected_backlog = daily.beginning_backorders + daily.shortage_units - daily.backorders_fulfilled
        if not expected_backlog.eq(daily.ending_backorders).all():
            raise ValueError("Backlog accounting failed")
        if inputs.initial_backorders + daily.shortage_units.sum() - daily.backorders_fulfilled.sum() != daily.ending_backorders.iloc[-1]:
            raise ValueError("Period backlog conservation failed")
    elif not daily.ending_backorders.eq(0).all():
        raise ValueError("Lost-sales mode must not carry backorders")
    if daily.costs_complete.all():
        expected_cost = daily.holding_cost + daily.shortage_penalty + daily.ordering_cost
        if not np.allclose(expected_cost, daily.total_simulated_cost):
            raise ValueError("Cost accounting failed")


def complete_sum(values):
    return None if values.isna().any() else float(values.sum())


def summarize(daily: pd.DataFrame) -> dict:
    demand, shortage, fulfilled = (int(daily[c].sum()) for c in ["observed_sales_proxy_units", "shortage_units", "fulfilled_units"])
    days = daily.calendar_date.nunique()
    return {"product_days": len(daily), "calendar_days": days,
        "observed_sales_proxy_units": demand, "fulfilled_units": fulfilled,
        "shortage_units": shortage, "stockout_product_days": int(daily.stockout_day.sum()),
        "calendar_days_with_shortage": int(daily.groupby("calendar_date").stockout_day.any().sum()),
        "unit_fill_rate_pct": 100 * fulfilled / demand if demand else None,
        "average_inventory_units_per_product_day": float(daily.ending_inventory_units.mean()),
        "average_total_inventory_units": float(daily.ending_inventory_units.sum()/days),
        "total_order_units": int(daily.ordered_units.sum()), "orders_placed": int(daily.orders_placed.sum()),
        "blocked_review_product_days": int(daily.review_status.eq("blocked_forecast_horizon").sum()),
        "holding_cost": complete_sum(daily.holding_cost), "shortage_penalty": complete_sum(daily.shortage_penalty),
        "ordering_cost": complete_sum(daily.ordering_cost), "total_simulated_cost": complete_sum(daily.total_simulated_cost),
        "known_cost_subtotal": complete_sum(daily.known_cost_subtotal), "costs_complete": bool(daily.costs_complete.all())}
