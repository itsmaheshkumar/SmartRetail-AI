"""Read-only counterfactual inventory comparison using the verified default scenario."""

import pandas as pd
import plotly.express as px
import streamlit as st

from app.analytics import filter_frame,inventory_kpis
from app.components import COLORS,cards,chart,filters,guarded,heading
from app.data import attach_products,load_inventory
from app.scenario_ui import render_planner
from app.runtime import is_demo


def render():
    heading("Inventory Decision Support","HYPOTHETICAL SCENARIO · illustrative_weekly_review · retrospective 28-day simulation")
    tables=load_inventory()
    st.warning("Inventory balances, supplier assumptions and costs are hypothetical—not Walmart records or real savings. Observed sales may be censored by unknown real stockouts.")
    catalog=attach_products(tables["inventory_demand"],tables["products"])
    scope=filters(catalog,"inventory")
    if scope is None:
        return
    policies=tables["dim_inventory_policy"].sort_values("policy_sort")
    labels=dict(zip(policies.policy_label,policies.policy))
    label=st.selectbox("Inventory policy",list(labels),index=1,key="inventory_policy")
    policy=labels[label]
    items=scope.item_id.unique().tolist()
    start,end=scope.calendar_date.min(),scope.calendar_date.max()
    reference=inventory_kpis(tables,policy,items,start,end)
    if not reference["selection_valid"]:
        st.info("No inventory observations match your selection.")
        return
    score=reference["metrics"]
    cards([("Observed Demand Proxy · counted once",reference["observed_demand_units"],0,""),
        ("Simulated Shortage Units",score["shortage_units"],0,""),("Stockout Product-Days",score["stockout_product_days"],0,""),
        ("Immediate Unit Fill Rate",score["unit_fill_rate_pct"],2,"%")])
    cards([("Average Total On-Hand Units",score["average_total_inventory_units"],2,""),
        ("Holding Cost · hypothetical CU",score["holding_cost"],2,""),("Ordering Cost · hypothetical CU",score["ordering_cost"],2,""),
        ("Shortage Penalty · hypothetical CU",score["shortage_penalty"],2,"")])
    cards([("Total Simulated Cost · hypothetical CU",score["total_simulated_cost"],2,""),
        ("Suggested Units · selected review dates",score["suggested_reorder_units"],0,""),
        ("Horizon-Blocked Reviews",score["blocked_reviews"],0,"")])
    st.info("Synthetic forecast horizon: reviews are blocked whenever full lead + review coverage is unavailable. No extrapolation. Date filters summarize the cached toy run, not a restarted scenario." if is_demo() else "Forecast-horizon limitation: the full run blocked 100 product reviews per policy near the horizon end. Full lead-time + review-period forecasts were unavailable; no extrapolation occurred. Date filters summarize the frozen run, not a restarted simulation.")
    daily=filter_frame(tables["inventory_daily"],products=items,start=start,end=end)
    trend=daily.groupby(["calendar_date","policy"],as_index=False).ending_inventory_units.sum()
    trend["Policy"]=trend.policy.map(dict(zip(policies.policy,policies.policy_label)))
    chart(px.line(trend,x="calendar_date",y="ending_inventory_units",color="Policy",color_discrete_map=COLORS,
                  title="Daily simulated ending stock · both policies, same scope",labels={"calendar_date":"Date","ending_inventory_units":"On-hand units"}),"inventory_trend")
    comparison=[]
    for name,identifier in labels.items():
        part=inventory_kpis(tables,identifier,items,start,end)
        if part["selection_valid"]:
            comparison.append({"Policy":name,**part["metrics"]})
    st.subheader("Policy comparison · alternatives, never additive")
    comparison=pd.DataFrame(comparison)
    cols=["Policy","shortage_units","stockout_product_days","unit_fill_rate_pct","average_total_inventory_units","holding_cost","shortage_penalty","ordering_cost","total_simulated_cost","blocked_reviews"]
    st.dataframe(comparison[cols],hide_index=True,width="stretch")
    st.caption("Synthetic alternatives only. Forecasting error and inventory cost measure different outcomes; neither toy forecast is LightGBM." if is_demo() else "Full-scenario reference: LightGBM produces 685 additional shortage units and 3,235.66 CU additional simulated cost despite lower forecasting error. The stronger negative forecast bias is a warning, not proof of one causal explanation.")
    costs=comparison.melt(id_vars="Policy",value_vars=["holding_cost","shortage_penalty","ordering_cost"],var_name="Component",value_name="Hypothetical CU")
    if costs["Hypothetical CU"].isna().any():
        st.info("Some costs are unpriced; no complete cost comparison is shown.")
    else:
        chart(px.bar(costs,x="Policy",y="Hypothetical CU",color="Component",title="Simulated cost components · hypothetical CU"),"inventory_cost")
    reviews=filter_frame(tables["inventory_reviews"],products=items,start=start,end=end)
    reviews=reviews.loc[reviews.policy.eq(policy)]
    st.subheader("Reorder recommendations · selected policy and review dates")
    st.caption("Blocked rows have no valid target; zero order on a blocked review does not mean no replenishment was needed.")
    st.dataframe(reviews[["item_id","calendar_date","status","forecast_protection_units","target_inventory_position","suggested_reorder_units","warning"]],hide_index=True,width="stretch")
    with st.expander("Read-only scenario assumptions"):
        st.write("Synthetic defaults: 35 initial units/item, 2-day lead, 5-day review, 6 safety units, MOQ/pack 4; DEMO_001 PO 16 units on day 4." if is_demo() else "Generally: 100 initial units/item, 3-day lead, 7-day review, 10 safety units, MOQ 12, pack 6. FOODS_1_004 has explicit overrides and a hypothetical 24-unit PO.")
        st.write("Synthetic rates: 0.03 CU/unit/day holding, 4 CU/new shortage unit, 1.5 CU/order." if is_demo() else "Rates: 0.02 CU/unit/day holding, 5 CU/new shortage unit, 2 CU/order. No inventory/cost figure is verified Walmart data.")
        st.dataframe(tables["inventory_assumptions"].loc[tables["inventory_assumptions"].item_id.isin(items)],hide_index=True,width="stretch")
        st.caption("These reference assumptions remain frozen. Use the separate planner below for a session-only what-if scenario.")


guarded(render)
guarded(render_planner)
