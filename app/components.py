"""Consistent widgets, charts, number formatting and user-facing error handling."""

import pandas as pd
import streamlit as st

from app.analytics import filter_frame
from app.data import AppDataError
from app.runtime import is_demo

COLORS = {"LightGBM":"#2563EB","Seasonal naive":"#D97706","Actual":"#0F766E"}


def heading(title, subtitle):
    st.title(title)
    if is_demo():
        # The entrypoint owns the single persistent notice, including empty/error pages.
        st.caption("Synthetic demonstration · invented products and store · all values below are synthetic/hypothetical")
    else:
        st.caption(subtitle)


def number(value, decimals=0, suffix=""):
    return "—" if value is None or pd.isna(value) else f"{value:,.{decimals}f}{suffix}"


def cards(values):
    for offset in range(0,len(values),4):
        for column,(label,value,decimals,suffix) in zip(st.columns(min(4,len(values)-offset)),values[offset:offset+4]):
            with column.container(border=True):
                st.metric(label,number(value,decimals,suffix))


def chart(figure,key):
    figure.update_layout(template="plotly_white",font=dict(size=12,color="#0F172A"),
        colorway=["#2563EB","#0F766E","#D97706"],margin=dict(l=10,r=10,t=50,b=20),
        legend=dict(orientation="h",title_text=""),height=370)
    st.plotly_chart(figure,width="stretch",key=f"chart_{key}",config={"displaylogo":False,"responsive":True},alt=str(figure.layout.title.text or "Analytics chart"))


def filters(frame,namespace,products=True):
    """Page-scoped keys keep training and holdout filters independent."""
    with st.container(border=True):
        columns=st.columns([1,1,2] if products else [1,2])
        with columns[0]:
            options=sorted(frame.cat_id.unique().tolist())
            categories=st.multiselect("Categories",options,default=options,key=f"{namespace}_categories")
        chosen=filter_frame(frame,categories=categories)
        selected_products=None
        if products:
            with columns[1]:
                options=["All products"]+sorted(chosen.item_id.unique().tolist())
                key=f"{namespace}_product"
                if st.session_state.get(key) not in options:
                    st.session_state[key]="All products"
                selected=st.selectbox("Product",options,key=key)
                selected_products=None if selected=="All products" else [selected]
        with columns[-1]:
            minimum,maximum=frame.calendar_date.min().date(),frame.calendar_date.max().date()
            period=st.date_input("Date range",value=(minimum,maximum),min_value=minimum,max_value=maximum,key=f"{namespace}_dates")
    if len(period)!=2:
        st.info("Choose both a start date and an end date.")
        return None
    selected=filter_frame(frame,categories=categories,products=selected_products,start=period[0],end=period[1])
    if selected.empty:
        st.info("No observations match these filters. Select a category/product or widen the date range.")
        return None
    store = "DEMO_STORE · synthetic" if is_demo() else "CA_1"
    st.caption(f"Selected scope: {selected.item_id.nunique():,} products · {selected.calendar_date.nunique():,} observed dates · {store}")
    return selected


def guarded(render):
    try:
        render()
    except (AppDataError,KeyError,ValueError) as error:
        st.error(f"Verified data could not be displayed: {error}")
        st.info("The app does not replace missing data or run upstream pipelines. Check docs/streamlit_setup.md.")
