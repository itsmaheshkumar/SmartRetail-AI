"""Historical ranks, weekday-normalized activity and descriptive daily variability."""

import plotly.express as px
import streamlit as st

from app.analytics import category_performance,product_performance,sales_kpis,weekday_performance
from app.components import cards,chart,filters,guarded,heading
from app.data import load_sales


def render():
    heading("Product Performance","HISTORICAL TRAINING · zero-sales days retained · rankings describe the selected 100-product catalog")
    frame=filters(load_sales(),"products")
    if frame is None:
        return
    score=sales_kpis(frame)
    cards([("Selected Products",frame.item_id.nunique(),0,""),("Selected Units",score["units"],0,""),
           ("Average Daily Assortment Units",score["average_daily_units"],2,"")])
    ranked=product_performance(frame)
    left,right=st.columns(2)
    with left:
        chart(px.bar(ranked.head(10),x="total_units",y="item_id",orientation="h",title="Top products · up to 10",
                     labels={"total_units":"Units","item_id":"Product"}),"product_top")
    with right:
        bottom=ranked.sort_values(["total_units","item_id"]).head(10)
        chart(px.bar(bottom,x="total_units",y="item_id",orientation="h",title="Bottom products · selected catalog only",
                     labels={"total_units":"Units","item_id":"Product"}),"product_bottom")
    left,right=st.columns(2)
    with left:
        chart(px.bar(category_performance(frame),x="cat_id",y="share_pct",title="Category contribution · share of selected units",
                     labels={"cat_id":"Category","share_pct":"Share (%)"}),"product_contribution")
    with right:
        weekdays=weekday_performance(frame)
        chart(px.bar(weekdays,x="weekday",y="average_daily_units",title="Weekday pattern · normalized by observed dates",
                     labels={"weekday":"Weekday","average_daily_units":"Average assortment units/day"}),"product_weekdays")
    options=sorted(frame.item_id.unique().tolist())
    key="product_inspect"
    if st.session_state.get(key) not in options:
        st.session_state[key]=options[0]
    selected=st.selectbox("Inspect one product's historical trend",options,key=key)
    trend=frame.loc[frame.item_id.eq(selected)].sort_values("calendar_date")
    chart(px.line(trend,x="calendar_date",y="units_sold",title=f"Observed daily units · {selected}",
                  labels={"calendar_date":"Date","units_sold":"Units"}),"product_daily")
    chart(px.scatter(ranked,x="average_daily_units",y="coefficient_of_variation",color="cat_id",hover_name="item_id",
                     title="Product variability · population standard deviation / mean",
                     labels={"average_daily_units":"Average daily units","coefficient_of_variation":"CV","cat_id":"Category"}),"product_volatility")
    st.caption("Volatility includes zero-sales days; zero-mean CV is undefined. CV is not forecast accuracy or proof of stockout risk. Category shares use the current selection as denominator.")
    st.dataframe(ranked,hide_index=True,width="stretch")


guarded(render)
