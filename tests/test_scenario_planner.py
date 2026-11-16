"""Session-only what-if adapter and UI; no source exports are rewritten."""

from copy import deepcopy

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app import scenarios
from app.data import load_forecasts
from src.ingest import ROOT, sha256


@pytest.fixture(scope="module")
def frozen():
    if not (ROOT / "data/exports/forecasting/powerbi/forecast_comparison.csv").exists():
        pytest.skip("Verified local forecast exports required")
    return load_forecasts()


@pytest.fixture
def series():
    dates = pd.date_range("2016-04-25", periods=28)
    return pd.DataFrame({"item_id": "FOODS_3_090", "store_id": "CA_1", "calendar_date": dates,
        "date_key": range(1914, 1942), "actual_units": 4, "baseline_predicted_units": 4., "lightgbm_predicted_units": 3.})


def values(**changes):
    original = scenarios.defaults()["defaults"]
    return {**{k: original[k] for k in scenarios.FIELDS}, **changes}


def custom(frame, policies=("LightGBM", "Seasonal naive"), po="", **changes):
    return scenarios.run_scenario(frame, sorted(frame.item_id.unique()), list(policies), scenarios.CUSTOM, values(**changes), po)


@pytest.mark.parametrize("changes", [{"on_hand_units": -1}, {"on_hand_units": 1.5},
    {"on_hand_units": True}, {"review_period_days": 0}, {"lead_time_days": 366},
    {"order_pack_size": 0}, {"holding_cost_per_unit_day": float("inf")},
    {"shortage_penalty_per_unit": -1}, {"ordering_cost_per_order": 1000001}, {"ordering_cost_per_order": None}])
def test_invalid_numeric_inputs(series, changes):
    with pytest.raises(ValueError):
        custom(series, **changes)


@pytest.mark.parametrize("products,policies", [([], ["LightGBM"]), (["unknown"], ["LightGBM"]),
    (["FOODS_3_090"], []), (["FOODS_3_090"], ["future_model"])])
def test_empty_unknown_product_and_policy(series, products, policies):
    with pytest.raises(ValueError):
        scenarios.run_scenario(series, products, policies)


@pytest.mark.parametrize("text", ["x,y,z\na,2,3", "item_id,quantity,arrival_day\nunknown,2,3",
    "item_id,quantity,arrival_day\nFOODS_3_090,1.5,3", "item_id,quantity,arrival_day\nFOODS_3_090,2,0",
    "item_id,quantity,arrival_day\nFOODS_3_090,2,366"])
def test_invalid_po_csv(series, text):
    with pytest.raises(ValueError):
        custom(series, po=text)


def test_original_defaults_reproduce_frozen_reference_and_preserve_overrides(frozen):
    result = scenarios.run_scenario(frozen, sorted(frozen.item_id.unique()), list(scenarios.POLICIES), po_text=scenarios.default_po_csv(frozen))
    comparison = result["comparison"].set_index("policy")
    assert comparison.loc["LightGBM", "shortage_units"] == 6330
    assert comparison.loc["Seasonal naive", "shortage_units"] == 5645
    assert comparison.loc["LightGBM", "total_simulated_cost"] == pytest.approx(34787.18)
    assert comparison.loc["Seasonal naive", "total_simulated_cost"] == pytest.approx(31551.52)
    special = result["assumptions"].set_index("item_id").loc["FOODS_1_004"]
    assert (special.on_hand_units, special.safety_stock_units, special.minimum_order_quantity, special.initial_on_order_units) == (25, 5, 6, 24)
    assert len(result["demand"]) == 2800 and len(result["daily"]) == 5600
    assert not result["demand"].duplicated(["item_id", "store_id", "date_key"]).any()
    assert result["demand"].observed_sales_proxy_units.sum() == 32343
    assert "observed_sales_proxy_units" not in result["daily"]
    assert comparison.observed_sales_proxy_units.eq(32343).all()  # Alternatives, never additive.
    assert comparison.blocked_review_product_days.eq(100).all()


def test_changes_to_stock_safety_lead_review_and_rounding(series):
    zero = custom(series, on_hand_units=0, minimum_order_quantity=0, order_pack_size=1, safety_stock_units=0)
    safe = custom(series, on_hand_units=0, minimum_order_quantity=0, order_pack_size=1, safety_stock_units=10)
    assert (safe["recommendations"].groupby("policy").first().suggested_reorder_units - zero["recommendations"].groupby("policy").first().suggested_reorder_units).eq(10).all()
    excess = custom(series, on_hand_units=10000)
    assert excess["comparison"].shortage_units.eq(0).all() and excess["orders"].empty
    assert zero["comparison"].shortage_units.gt(0).all()
    changed = custom(series, on_hand_units=0, lead_time_days=2, review_period_days=3)
    assert changed["recommendations"].protection_days.eq(5).all()
    placed = changed["orders"]
    assert (placed.arrival_date - placed.order_date).dt.days.eq(2).all()
    assert placed.quantity.ge(12).all() and placed.quantity.mod(6).eq(0).all()
    assert (changed["daily"][["ending_inventory_units", "ordered_units", "shortage_units"]] >= 0).all().all()


def test_purchase_orders_multiple_receipts_late_pipeline_and_fairness(series):
    po = "item_id,quantity,arrival_day\nFOODS_3_090,12,1\nFOODS_3_090,24,3\nFOODS_3_090,6,29\n"
    result = custom(series, po=po, on_hand_units=0)
    for _, part in result["daily"].groupby("policy"):
        assert part.scheduled_arrival_units.iloc[0] == 12
        assert part.scheduled_arrival_units.iloc[2] == 24
        assert part.beginning_inventory_units.iloc[0] == 0
        assert part.ending_on_order_units.iloc[-1] >= 6
    assert result["assumptions"].initial_on_order_units.iloc[0] == 42
    assert result["pending_orders"].arrival_date.gt(series.calendar_date.max()).any()


def test_zero_demand_fill_rate_costs_and_accounting(series):
    frame = series.assign(actual_units=0, baseline_predicted_units=0., lightgbm_predicted_units=0.)
    result = custom(frame, on_hand_units=0, safety_stock_units=0)
    assert result["comparison"].shortage_units.eq(0).all()
    assert result["comparison"].unit_fill_rate_pct.isna().all()
    assert result["comparison"].total_simulated_cost.eq(0).all()
    assert result["orders"].empty
    scored = custom(series, on_hand_units=0)
    daily = scored["daily"].merge(scored["demand"], on=scenarios.IDS, validate="many_to_one")
    assert (daily.fulfilled_units + daily.shortage_units).eq(daily.observed_sales_proxy_units).all()
    assert (daily.beginning_inventory_units + daily.total_arrival_units - daily.fulfilled_units).eq(daily.ending_inventory_units).all()
    for policy, part in daily.groupby("policy"):
        score = scored["comparison"].set_index("policy").loc[policy]
        assert score.unit_fill_rate_pct == pytest.approx(100*part.fulfilled_units.sum()/112)
        assert score.total_simulated_cost == pytest.approx(part.holding_cost.sum()+part.shortage_penalty.sum()+part.ordering_cost.sum())
        assert score.average_total_inventory_units == pytest.approx(part.ending_inventory_units.sum()/28)


def test_future_actuals_do_not_change_earlier_orders(series):
    first = custom(series, on_hand_units=0)
    future = series.copy()
    future.loc[future.calendar_date.ge("2016-05-02"), "actual_units"] = 100
    second = custom(future, on_hand_units=0)
    # May 2's decision is made before May 2 demand. Later decisions can react to depleted stock.
    for key in ["recommendations", "orders"]:
        date = "calendar_date" if key == "recommendations" else "order_date"
        a = first[key].loc[first[key][date].le("2016-05-02")].drop(columns="scenario_id").reset_index(drop=True)
        b = second[key].loc[second[key][date].le("2016-05-02")].drop(columns="scenario_id").reset_index(drop=True)
        pd.testing.assert_frame_equal(a, b)


def test_horizon_checks_determinism_and_source_immutability(series):
    original = series.copy(deep=True)
    first, second = custom(series), custom(series)
    assert first["signature"] == second["signature"]
    for key in ["daily", "demand", "comparison", "orders", "recommendations", "assumptions"]:
        pd.testing.assert_frame_equal(first[key], second[key])
    pd.testing.assert_frame_equal(series, original)
    blocked = custom(series, lead_time_days=28, review_period_days=1)
    assert blocked["recommendations"].status.eq("blocked_forecast_horizon").all()
    assert blocked["orders"].empty
    with pytest.raises(ValueError, match="28 frozen"):
        custom(series.iloc[:-1])


def test_app_explicit_submit_persistence_reset_invalid_and_preservation(frozen, monkeypatch):
    from src import ml_pipeline
    calls = []
    original = scenarios.simulate_product
    def counted(*args, **kwargs):
        calls.append(1)
        return original(*args, **kwargs)
    def forbidden(*args, **kwargs):
        raise AssertionError("No model training/prediction regeneration permitted")
    monkeypatch.setattr(scenarios, "simulate_product", counted)
    monkeypatch.setattr(ml_pipeline, "train", forbidden)
    monkeypatch.setattr(ml_pipeline, "predict", forbidden)
    paths = [p for name in ["data", "models", "sql", "powerbi", "config"] for p in (ROOT/name).rglob("*") if p.is_file()]
    before = {p: sha256(p) for p in paths}
    at = AppTest.from_file(ROOT/"app/main.py", default_timeout=30).run()
    at.switch_page("views/inventory.py").run()
    assert not at.exception and not at.error and not calls
    at.selectbox(key="planner_mode").select(scenarios.CUSTOM).run()
    at.multiselect(key="planner_products").set_value(["FOODS_3_090"])
    at.number_input(key="planner_on_hand_units").set_value(50)
    at.button(key="planner_calculate").click().run()
    assert not at.exception and not at.error and len(calls) == 2
    result = deepcopy(at.session_state["planner_result"])
    assert result["assumptions"].on_hand_units.eq(50).all()
    at.run()
    at.switch_page("views/sales.py").run()
    at.switch_page("views/inventory.py").run()
    assert not at.exception and not at.error and len(calls) == 2
    assert at.number_input(key="planner_on_hand_units").value == 50
    assert at.session_state["planner_result"]["signature"] == result["signature"]
    at.multiselect(key="planner_products").set_value([])
    at.button(key="planner_calculate").click().run()
    assert not at.exception and any("Select at least one" in e.value for e in at.error)
    assert len(calls) == 2  # Invalid submit never simulates.
    at.button(key="planner_reset").click().run()
    assert not at.exception and not at.error and len(calls) == 2
    assert at.selectbox(key="planner_mode").value == scenarios.ORIGINAL
    assert len(at.multiselect(key="planner_products").value) == 100
    assert "planner_result" not in at.session_state
    assert all(sha256(p) == digest for p, digest in before.items())
