"""Start with: python -m streamlit run app/main.py (from the project root)."""

import sys
from pathlib import Path

# Streamlit executes this file as a script; make sibling app/src packages resolvable.
project_root=Path(__file__).resolve().parents[1]
if str(project_root) not in sys.path:
    sys.path.insert(0,str(project_root))

import streamlit as st
from app.runtime import is_demo, mode, NOTICE

st.set_page_config(page_title="SmartRetail AI",page_icon=":material/storefront:",layout="wide")
try:
    current_mode = mode()
except ValueError as error:
    st.error(str(error))
    st.stop()
if st.session_state.get("application_mode") != current_mode:
    st.session_state.clear()
    st.session_state["application_mode"] = current_mode
if is_demo():
    st.warning(NOTICE)
with st.sidebar:
    st.title("SmartRetail AI")
    st.caption("Synthetic retail · DEMO_STORE · 12 invented products" if is_demo() else "Retail analytics · CA_1 · 100 products")
    st.info("Verified results stay read-only. New hypothetical inventory scenarios run only on Calculate Scenario. No model retraining.")

selected=st.navigation([
    st.Page("views/sales.py",title="Sales Overview",icon=":material/monitoring:",default=True),
    st.Page("views/products.py",title="Product Performance",icon=":material/category:"),
    st.Page("views/forecasts.py",title="AI Demand Forecasting",icon=":material/query_stats:"),
    st.Page("views/inventory.py",title="Inventory Decision Support",icon=":material/inventory_2:")
])
selected.run()
st.divider()
st.caption("Portfolio research · Observed sales may be censored by stock availability · Inventory quantities and costs are hypothetical")
