"""Server configuration only: never a browser-selectable private-data mode."""
import os

import streamlit as st

NOTICE = "Demo Mode — Synthetic Retail Data. The original project was evaluated separately using the Walmart M5 dataset."


def mode():
    configured = os.environ.get("SMARTRETAIL_MODE")
    if configured is None:
        try:
            configured = st.secrets.get("SMARTRETAIL_MODE", "local")
        except FileNotFoundError:
            configured = "local"
    if configured not in ["local", "demo"]:
        raise ValueError("SMARTRETAIL_MODE must be exactly 'local' or 'demo'; no data fallback is permitted")
    return configured


def is_demo():
    return mode() == "demo"


def forecast_labels():
    return ("Demo level forecast", "Demo seasonal repeat") if is_demo() else ("LightGBM", "Seasonal naive")
