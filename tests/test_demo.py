"""Independent synthetic mode, isolation boundaries and cross-page behavior."""
from pathlib import Path
import subprocess
import sys

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app import data, demo, runtime, scenarios
from app.analytics import forecast_kpis, inventory_kpis
from src.ingest import ROOT, sha256


@pytest.fixture
def demo_mode(monkeypatch):
    monkeypatch.setenv("SMARTRETAIL_MODE", "demo")
    return None


def test_invalid_mode_fails_closed(monkeypatch):
    monkeypatch.setenv("SMARTRETAIL_MODE", "demoo")
    with pytest.raises(ValueError, match="SMARTRETAIL_MODE"):
        data.load_sales()
    monkeypatch.delenv("SMARTRETAIL_MODE")
    monkeypatch.setattr(runtime.st, "secrets", {"SMARTRETAIL_MODE": "demo"})
    assert runtime.mode() == "demo"  # Community Cloud root TOML setting.
    monkeypatch.setenv("SMARTRETAIL_MODE", "local")
    assert runtime.mode() == "local"  # Explicit process configuration wins.


def test_local_missing_exports_never_fall_back(tmp_path, monkeypatch):
    monkeypatch.setenv("SMARTRETAIL_MODE", "local")
    monkeypatch.setattr(data, "EXPORTS", tmp_path)
    with pytest.raises(data.AppDataError, match="Cannot read"):
        data.load_sales()


def test_demo_never_reads_private_manifests_or_scenario_json(demo_mode, monkeypatch, tmp_path):
    def forbidden(*args, **kwargs):
        raise AssertionError("Private manifest accessed")
    monkeypatch.setattr(data, "manifest", forbidden)
    monkeypatch.setattr(scenarios, "ROOT", tmp_path)
    assert len(data.load_sales()) == 2160
    assert len(data.load_forecasts()) == 336
    assert len(data.load_inventory()["inventory_demand"]) == 336
    assert scenarios.defaults()["scenario_id"] == demo.SCENARIO


def test_synthetic_grid_determinism_prices_and_forecast_origins(demo_mode):
    first = demo.all_days()
    demo.all_days.clear()
    pd.testing.assert_frame_equal(first, demo.all_days())
    sales, future = data.load_sales(), data.load_forecasts()
    assert sales.calendar_date.max() < future.calendar_date.min()
    assert sales.units_sold.eq(0).any() and sales.sell_price.isna().any()
    assert not future.duplicated(["item_id", "store_id", "date_key"]).any()
    for item, part in future.groupby("item_id"):
        history = sales.loc[sales.item_id.eq(item)].sort_values("calendar_date")
        assert part.lightgbm_predicted_units.eq(history.units_sold.tail(28).mean()).all()
        assert part.baseline_predicted_units.tolist() == history.units_sold.tail(7).tolist()*4
    metrics = forecast_kpis(future)
    assert metrics["lightgbm"]["mae"] == pytest.approx((future.lightgbm_predicted_units-future.actual_units).abs().mean())


def test_demo_inventory_policy_denominators_and_download_provenance(demo_mode):
    tables = data.load_inventory()
    totals = []
    for policy in scenarios.policy_options():
        score = inventory_kpis(tables, policy)
        assert score["selection_valid"]
        totals.append(score["observed_demand_units"])
    assert totals[0] == totals[1] == tables["inventory_demand"].observed_sales_proxy_units.sum()
    frame = data.load_forecasts()
    result = scenarios.run_scenario(frame, ["DEMO_001"], list(scenarios.policy_options()), po_text=scenarios.default_po_csv(frame))
    assert len(result["daily"]) == 56 and len(result["demand"]) == 28
    assert result["data_mode"] == "demo"
    for name in ["daily", "demand", "comparison", "recommendations", "orders", "pending_orders", "assumptions"]:
        assert result[name].data_provenance.eq("synthetic_formula_v1").all()


def test_demo_pages_labels_filters_and_planner(demo_mode):
    at = AppTest.from_file(ROOT/"app/main.py", default_timeout=30).run()
    for page, namespace in [("views/sales.py", "sales"), ("views/products.py", "products"), ("views/forecasts.py", "forecasts"), ("views/inventory.py", "inventory")]:
        at.switch_page(page).run()
        assert not at.exception and not at.error
        notices = [element for element in [*at.warning, *at.info] if runtime.NOTICE in element.value]
        assert len(notices) == 1
        at.multiselect(key=f"{namespace}_categories").set_value([]).run()
        assert not at.exception and any("No observations" in info.value for info in at.info)
        assert sum(runtime.NOTICE in e.value for e in [*at.warning, *at.info]) == 1
        at.multiselect(key=f"{namespace}_categories").set_value(["Pantry", "Home", "Leisure"]).run()
        if namespace != "sales":
            at.selectbox(key=f"{namespace}_product").select("DEMO_001").run()
            assert not at.exception and not at.error
    at.multiselect(key="planner_products").set_value(["DEMO_001"])
    at.button(key="planner_calculate").click().run()
    assert not at.exception and not at.error
    assert at.session_state["planner_result"]["data_mode"] == "demo"


def test_clean_room_app_without_any_private_artifacts():
    completed = subprocess.run([sys.executable, str(ROOT/"scripts/verify_demo.py")], capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr


def test_demo_navigation_preserves_protected_files(demo_mode):
    paths = [p for folder in ["data", "models", "powerbi", "sql", "config"] for p in (ROOT/folder).rglob("*") if p.is_file()]
    before = {p: sha256(p) for p in paths}
    at = AppTest.from_file(ROOT/"app/main.py", default_timeout=30).run()
    at.switch_page("views/inventory.py").run()
    at.multiselect(key="planner_products").set_value(["DEMO_001"])
    at.button(key="planner_calculate").click().run()
    assert not at.exception and not at.error
    assert all(sha256(p) == digest for p, digest in before.items())
