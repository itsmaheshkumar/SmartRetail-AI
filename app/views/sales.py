"""Historical training-period overview; no holdout sales included."""

import plotly.express as px
import streamlit as st

from app.analytics import category_performance,sales_kpis
from app.components import cards,chart,filters,guarded,heading
from app.data import load_sales


def render():
    heading("Sales Overview","HISTORICAL TRAINING · d_1–d_1913 · 29 Jan 2011–24 Apr 2016")
    frame=filters(load_sales(),"sales",products=False)
    if frame is None:
        return
    score=sales_kpis(frame)
    cards([("Total Units Sold",score["units"],0,""),("Estimated Gross Sales Value",score["estimated_value"],2,""),
           ("Average Daily Units Sold",score["average_daily_units"],2,""),("Price Row Coverage",score["price_row_coverage_pct"],2,"%")])
    st.caption("Estimated value = units × recorded weekly listed price, where price exists. Source price units; not profit, verified receipts or net sales. Missing prices remain missing.")
    monthly=frame.groupby("month_start",as_index=False).agg(Units=("units_sold","sum"),
        Estimated_value=("estimated_gross_sales_value",lambda s:s.sum(min_count=1)))
    with st.container(border=True):
        chart(px.line(monthly,x="month_start",y="Units",markers=True,title="Monthly historical units",
                      labels={"month_start":"Month","Units":"Units"}),"sales_monthly")
        st.caption("Boundary months may be partial; total-month comparisons are not adjusted for month length.")
    left,right=st.columns(2)
    with left:
        chart(px.bar(category_performance(frame),x="cat_id",y="total_units",title="Category sales volume",
                     labels={"cat_id":"Category","total_units":"Units"}),"sales_categories")
    with right:
        chart(px.line(monthly,x="month_start",y="Estimated_value",title="Estimated historical gross sales value",
                     labels={"month_start":"Month","Estimated_value":"Estimated value (source price units)"}),"sales_value")
    with st.expander("Selected monthly data and coverage"):
        st.dataframe(monthly,hide_index=True,width="stretch")
        st.write(f"Price coverage applies to the selected rows. Unit coverage: {score['price_unit_coverage_pct']:.2f}%" if score["price_unit_coverage_pct"] is not None else "Unit coverage undefined because selected units total zero.")


guarded(render)
