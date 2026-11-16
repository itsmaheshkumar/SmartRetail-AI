"""Finalized holdout predictions, never model inference or hyperparameter tuning."""

import plotly.express as px
import streamlit as st

from app.analytics import forecast_kpis,forecast_products
from app.components import COLORS,cards,chart,filters,guarded,heading
from app.data import load_forecasts
from app.runtime import is_demo, forecast_labels


def render():
    heading("AI Demand Forecasting","FINAL HOLDOUT · origin 24 Apr 2016 · 25 Apr–22 May 2016 · frozen forecasts")
    frame=filters(load_forecasts(),"forecasts")
    if frame is None:
        return
    score=forecast_kpis(frame)
    ml,baseline=score["lightgbm"],score["baseline"]
    primary, seasonal = forecast_labels()
    cards([("Synthetic Evaluation Units" if is_demo() else "Actual Holdout Units",ml["actual_units"],0,""),(f"{primary} Predicted Units",ml["predicted_units"],2,""),
           ("Demo seasonal repeat Predicted Units" if is_demo() else "Seasonal Naive Predicted Units",baseline["predicted_units"],2,""),(f"{primary} MAE",ml["mae"],6,"")])
    cards([(f"{primary} WAPE",ml["wape_pct"],2,"%"),("Baseline WAPE",baseline["wape_pct"],2,"%"),
           ("Relative WAPE Reduction",score["relative_reduction_pct"],2,"%"),(f"{primary} Mean Signed Bias",ml["signed_bias"],6,"")])
    if is_demo():
        st.info("Synthetic evaluation only: forecasts repeat the last 7 history days or the last 28-day mean. No ML model is trained or loaded. These calculated toy errors are not M5 LightGBM results.")
    else:
        st.warning("Full-cohort reference: LightGBM reduced MAE/WAPE by 21.64%, but underpredicted total sales more strongly than the baseline. Filtered results may differ; the cards above recalculate for your selection.")
    daily=frame.groupby("calendar_date",as_index=False)[["actual_units","lightgbm_predicted_units","baseline_predicted_units"]].sum().rename(
        columns={"actual_units":"Actual","lightgbm_predicted_units":primary,"baseline_predicted_units":seasonal})
    chart(px.line(daily,x="calendar_date",y=["Actual",primary,seasonal],color_discrete_map=COLORS,
                  title="Actual versus frozen predictions · daily totals",labels={"calendar_date":"Date","value":"Units"}),"forecast_daily")
    st.caption("Aggregate lines can hide offsetting product errors. MAE and WAPE use item-day errors before aggregation. Negative bias means underforecasting; zero-demand WAPE and zero-baseline relative improvement are undefined.")
    comparison=[]
    for model,label in [("baseline",seasonal),("lightgbm",primary)]:
        comparison.append({"Model":label,**score[model]})
    st.subheader("Model comparison · selected scope")
    st.dataframe(comparison,hide_index=True,width="stretch")
    products=forecast_products(frame)
    order=products.loc[products.model.eq("lightgbm")].sort_values(["mae","item_id"],ascending=[False,True]).head(15).item_id.tolist()
    plot=products.loc[products.item_id.isin(order)].copy()
    plot["model"]=plot.model.map({"baseline":seasonal,"lightgbm":primary})
    chart(px.bar(plot,x="item_id",y="mae",color="model",barmode="group",color_discrete_map=COLORS,
                  category_orders={"item_id":order},title=f"Product errors · up to 15 highest {primary} MAEs in selection",
                  labels={"item_id":"Product","mae":"MAE (units/item-day)","model":"Model"}),"forecast_errors")
    with st.expander("All selected product errors"):
        st.dataframe(products.assign(model=products.model.map({"baseline":seasonal,"lightgbm":primary})),hide_index=True,width="stretch")
    st.caption("Observed sales are a potentially censored demand proxy. This is retrospective evaluation, not a live forecast or guaranteed demand estimate.")


guarded(render)
