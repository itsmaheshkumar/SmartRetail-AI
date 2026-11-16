"""Original, formula-generated toy data. No file, network or M5 input is read.

Twelve invented products, one invented store, 180 historical days and 28
evaluation days. Forecasts use synthetic history only; neither is an ML model.
The old lightgbm/baseline column names are internal compatibility aliases.
"""
import numpy as np
import pandas as pd
import streamlit as st

STORE = "DEMO_STORE"
HISTORY_DAYS = 180
SCENARIO = "synthetic_weekly_demo"


def scenario_defaults():
    return {"scenario_id": SCENARIO, "input_status": "hypothetical", "cost_unit": "CU_hypothetical",
        "shortage_mode": "lost_sales", "description": "Independent synthetic demonstration, not Walmart assumptions",
        "defaults": {"on_hand_units": 35, "initial_backorders": 0, "lead_time_days": 2,
            "review_period_days": 5, "safety_stock_method": "fixed_quantity", "safety_stock_units": 6,
            "minimum_order_quantity": 4, "order_pack_size": 4, "holding_cost_per_unit_day": .03,
            "shortage_penalty_per_unit": 4., "ordering_cost_per_order": 1.5, "outstanding_orders": []},
        "products": [{"item_id": "DEMO_001", "store_id": STORE, "outstanding_orders": [
            {"order_id": "DEMO_PO_001", "quantity": 16, "arrival_date": "2024-07-02"}]}]}


@st.cache_data(show_spinner=False, max_entries=1)
def products():
    return pd.DataFrame([{"item_id": f"DEMO_{i+1:03d}", "dept_id": f"DEMO_DEPT_{i//4+1}",
                          "cat_id": ["Pantry", "Home", "Leisure"][i//4]} for i in range(12)])


@st.cache_data(show_spinner=False, max_entries=1)
def all_days():
    """Integer toy demand, including genuine synthetic zeros, with explicit formula."""
    records = []
    for i, product in products().iterrows():
        for day, date in enumerate(pd.date_range("2024-01-01", periods=208)):
            units = 0 if (day + 3*i) % 19 == 0 else int(2 + i % 5 + (date.day_of_week >= 4)*3 + (day + i) % 4)
            price = np.nan if day < 4 and i % 3 == 0 else round(1.25 + .45*i + .1*(day//7 % 3), 2)
            records.append({**product.to_dict(), "store_id": STORE, "date_key": day+1, "calendar_date": date,
                "month_start": date.replace(day=1), "iso_weekday": date.day_of_week+1, "weekday": date.day_name(),
                "units_sold": units, "sell_price": price, "estimated_gross_sales_value": units*price,
                "priced_units": units if pd.notna(price) else 0, "unpriced_units": units if pd.isna(price) else 0,
                "is_price_missing": pd.isna(price), "input_status": "synthetic"})
    return pd.DataFrame(records)


def sales():
    return all_days().loc[lambda f: f.date_key.le(HISTORY_DAYS)].copy()


@st.cache_data(show_spinner=False, max_entries=1)
def forecasts():
    history = sales()
    future = all_days().loc[lambda f: f.date_key.gt(HISTORY_DAYS),
        ["item_id", "store_id", "date_key", "calendar_date", "cat_id", "dept_id", "units_sold"]].rename(columns={"units_sold": "actual_units"})
    parts = []
    for item, group in history.groupby("item_id", sort=True):
        group = group.sort_values("calendar_date")
        part = future.loc[future.item_id.eq(item)].copy()
        part["baseline_predicted_units"] = np.tile(group.units_sold.tail(7).to_numpy(), 4)
        part["lightgbm_predicted_units"] = float(group.units_sold.tail(28).mean())
        for prefix in ["baseline", "lightgbm"]:
            part[f"{prefix}_absolute_error"] = (part[f"{prefix}_predicted_units"] - part.actual_units).abs()
        part["input_status"] = "synthetic"
        parts.append(part)
    return pd.concat(parts, ignore_index=True)


@st.cache_data(show_spinner=False, max_entries=1)
def inventory():
    # Deferred import avoids a demo/scenario module cycle; no source JSON is used.
    from app.scenarios import default_po_csv, run_scenario
    frame = forecasts()
    result = run_scenario(frame, sorted(frame.item_id.unique()), ["Demo level forecast", "Demo seasonal repeat"], po_text=default_po_csv(frame))
    daily = result["daily"].assign(scenario_id=SCENARIO)
    reviews = result["recommendations"].assign(scenario_id=SCENARIO)
    date_map = frame.drop_duplicates("calendar_date").set_index("calendar_date").date_key
    reviews["date_key"] = reviews.calendar_date.map(date_map)
    return {"inventory_daily": daily, "inventory_reviews": reviews,
        "inventory_demand": result["demand"], "inventory_assumptions": result["assumptions"].assign(scenario_id=SCENARIO),
        "inventory_orders": result["orders"], "products": products(),
        "dim_inventory_policy": pd.DataFrame({"policy": ["Demo seasonal repeat", "Demo level forecast"],
            "policy_label": ["Demo seasonal repeat", "Demo level forecast"], "policy_sort": [1, 2]})}
