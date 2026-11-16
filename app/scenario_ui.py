"""Explicit-submit scenario form and per-session, downloadable result views."""

import plotly.express as px
import streamlit as st

from app.components import cards, chart
from app.data import load_forecasts
from app.scenarios import CUSTOM, FIELDS, ORIGINAL, default_po_csv, defaults, run_scenario, policy_options
from app.runtime import is_demo, forecast_labels

LABELS = {"on_hand_units": "Starting on-hand units per product", "lead_time_days": "Supplier lead time (days)",
          "review_period_days": "Review period (days)", "safety_stock_units": "Safety stock units per product",
          "minimum_order_quantity": "Minimum order quantity (units)", "order_pack_size": "Order pack size (units)",
          "holding_cost_per_unit_day": "Holding cost (CU / unit / day)",
          "shortage_penalty_per_unit": "Shortage penalty (CU / unit)", "ordering_cost_per_order": "Ordering cost (CU / order)"}


def initial_state(frame):
    numeric = defaults()["defaults"]
    return {"planner_products": sorted(frame.item_id.unique()), "planner_policy": "Compare both policies",
            "planner_mode": ORIGINAL, "planner_pos": default_po_csv(frame),
            **{f"planner_{field}": numeric[field] for field in FIELDS}}


def reset_defaults(frame):
    # Callbacks run before widgets render, so resetting keyed values is safe.
    st.session_state.update(initial_state(frame))
    st.session_state.pop("planner_result", None)


def render_planner():
    st.divider()
    st.header("Interactive scenario planner")
    st.caption("Separate from the frozen reference report above. Historical 28-day what-if, not a live ordering system.")
    st.warning("All entered inventory, purchase orders, supplier settings and CU costs are hypothetical. Do not choose parameters by searching for favorable holdout outcomes. Better forecast accuracy does not guarantee better inventory outcomes.")
    frame = load_forecasts()
    if "planner_initialized" not in st.session_state:
        st.session_state.update(initial_state(frame))
        st.session_state["planner_initialized"] = True
    st.button("Reset to Default", key="planner_reset", on_click=reset_defaults, args=(frame,))
    st.selectbox("Numeric assumption mode", [ORIGINAL, CUSTOM], key="planner_mode", persist_state="session")
    custom = st.session_state.planner_mode == CUSTOM
    st.caption("Synthetic defaults: 35 starting units, 6 safety units, MOQ/pack 4; DEMO_001 has a 16-unit PO on day 4. Shared custom mode replaces numeric defaults." if is_demo() else "Original mode preserves FOODS_1_004's 25 starting units, 5 safety units and MOQ 6; other products use the generic defaults. Shared custom mode replaces all numeric item overrides. Purchase-order CSV applies in either mode.")
    with st.form("planner_form", enter_to_submit=False):
        st.multiselect("Scenario products", sorted(frame.item_id.unique()), key="planner_products", persist_state="session")
        st.selectbox("Scenario forecasting policy", ["Compare both policies", *policy_options()], key="planner_policy", persist_state="session")
        st.subheader("Hypothetical shared numeric assumptions")
        st.caption("Enable Shared custom inputs above to edit these values. Quantities apply separately to each selected product; they are not a shared stock pool.")
        columns = st.columns(3)
        for index, name in enumerate(FIELDS):
            is_cost = name in FIELDS[-3:]
            minimum = 1 if name in ["review_period_days", "order_pack_size"] else 0
            maximum = 365 if name in ["lead_time_days", "review_period_days"] else 1_000_000
            with columns[index % 3]:
                st.number_input(LABELS[name], min_value=float(minimum) if is_cost else minimum,
                    max_value=float(maximum) if is_cost else maximum, step=.01 if is_cost else 1,
                    key=f"planner_{name}", disabled=not custom, persist_state="session")
        st.text_area("Outstanding purchase orders · editable CSV", key="planner_pos", height=130, persist_state="session",
                     help=f"Columns: item_id,quantity,arrival_day. Day 1 is {frame.calendar_date.min().date()}; day 28 is {frame.calendar_date.max().date()}. One row per PO. Blank means no POs. Only selected products' POs apply.")
        st.caption("Arrival day must be 1–365. Days beyond 28 remain outstanding after the simulation; they are not forecast extensions. Repeated PO rows represent separate orders and are both received.")
        submitted = st.form_submit_button("Calculate Scenario", type="primary", key="planner_calculate", width="stretch")
    if submitted:
        try:
            policies = list(policy_options()) if st.session_state.planner_policy == "Compare both policies" else [st.session_state.planner_policy]
            values = {name: st.session_state[f"planner_{name}"] for name in FIELDS}
            with st.spinner("Simulating selected products with frozen forecasts…"):
                st.session_state["planner_result"] = run_scenario(frame, st.session_state.planner_products,
                    policies, st.session_state.planner_mode, values, st.session_state.planner_pos)
        except ValueError as error:
            st.error(f"Scenario not calculated: {error}")
    result = st.session_state.get("planner_result")
    if result is None:
        st.info("Choose assumptions, then click Calculate Scenario. No new simulation has run.")
        return
    render_result(result)


def render_result(result):
    primary, seasonal = forecast_labels()
    if is_demo():
        st.info("All scenario tables and downloads below use synthetic demand and hypothetical inventory/costs. No Walmart data or actual M5 model predictions are included.")
    st.subheader("Last completed scenario · hypothetical results")
    st.caption(f"{result['scenario_id']} · {result['mode']} · {result['demand'].item_id.nunique()} products · all 28 holdout days. Draft inputs and reference-report filters do not change these results; submit again to calculate a replacement.")
    st.metric("Scenario observed-demand proxy · counted once", f"{result['demand'].observed_sales_proxy_units.sum():,}")
    comparison = result["comparison"]
    for row in comparison.to_dict("records"):
        st.subheader(row["policy"])
        cards([("Scenario shortage units", row["shortage_units"], 0, ""),
               ("Scenario unit fill rate", row["unit_fill_rate_pct"], 2, "%"),
               ("Scenario average total on-hand", row["average_total_inventory_units"], 2, ""),
               ("Scenario total cost · hypothetical CU", row["total_simulated_cost"], 2, "")])
    if len(comparison) == 2:
        indexed = comparison.set_index("policy")
        difference = indexed.loc[primary, "total_simulated_cost"] - indexed.loc[seasonal, "total_simulated_cost"]
        st.metric(f"{primary} minus {seasonal.lower()} simulated cost · hypothetical CU", f"{difference:,.2f}")
        st.caption(f"Positive means higher {primary} simulated cost; negative means lower. Neither represents actual savings or a proven optimal policy.")
    blocked = int(comparison.blocked_review_product_days.sum())
    st.warning(f"Forecast-horizon limitation: {blocked} product-policy reviews blocked because the full lead + review interval was unavailable. No extrapolation or order was made for those reviews; blank targets do not mean no stock was needed. Observed sales may be censored by unknown real stockouts.")
    if not result["pending_orders"].empty:
        st.info("Some orders remain outstanding at day 28. Inspect pending orders in the downloads; this finite-horizon comparison has no terminal inventory valuation.")
    score_cols = ["policy", "shortage_units", "stockout_product_days", "unit_fill_rate_pct", "average_total_inventory_units",
                  "holding_cost", "ordering_cost", "shortage_penalty", "total_simulated_cost", "total_order_units", "blocked_review_product_days"]
    st.dataframe(comparison[score_cols], hide_index=True, width="stretch", alt="Hypothetical scenario comparison, each policy is a separate alternative")
    daily = result["daily"]
    trend = daily.groupby(["calendar_date", "policy"], as_index=False).agg(
        ending_inventory_units=("ending_inventory_units", "sum"), shortage_units=("shortage_units", "sum"),
        stockout_product_days=("stockout_day", "sum"))
    chart(px.line(trend, x="calendar_date", y="ending_inventory_units", color="policy", title="Scenario daily on-hand inventory · hypothetical"), "planner_inventory")
    chart(px.bar(trend, x="calendar_date", y="shortage_units", color="policy", barmode="group", title="Scenario daily shortage exposure · observed-demand proxy"), "planner_shortage")
    chart(px.line(trend, x="calendar_date", y="stockout_product_days", color="policy", title="Scenario stockout product-days"), "planner_stockouts")
    chart(px.bar(comparison, x="policy", y="total_simulated_cost", color="policy", title="Policy cost comparison · hypothetical CU"), "planner_policy_cost")
    st.subheader("Scenario replenishment recommendations")
    st.dataframe(result["recommendations"], hide_index=True, width="stretch", alt="Scenario review dates, order recommendations and horizon blocking")
    st.subheader("Calculated assumptions · read-only snapshot")
    st.dataframe(result["assumptions"], hide_index=True, width="stretch", alt="The exact per-product hypothetical assumptions used in the completed scenario")
    st.caption("Protection period = lead time + review period. Target = protection-period frozen forecast + fixed safety stock. Positive order = pack-rounded max(raw shortfall, MOQ). Demand is fulfilled only after each day's order decision.")
    st.subheader("Download this completed scenario")
    st.caption("Files download to your browser; no project exports or JSON files are replaced. Daily facts omit observed demand: join the separate unique demand CSV by item_id, store_id, date_key when needed. Policy summaries are alternatives and must not be added together.")
    for name in ["comparison", "daily", "demand", "recommendations", "orders", "pending_orders", "assumptions"]:
        st.download_button(f"Download {name.replace('_', ' ')} CSV", result[name].to_csv(index=False).encode("utf-8-sig"),
            file_name=f"{result['scenario_id']}_{name}.csv", mime="text/csv", key=f"planner_download_{name}", on_click="ignore")
