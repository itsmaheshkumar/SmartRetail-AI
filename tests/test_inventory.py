"""Hypothetical inventory edge cases; never real Walmart inventory observations."""

import json
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from src.ingest import ROOT, sha256
from src.inventory_planning import InventoryInputs, adjust_order, materialize_scenario, recommend
from src.inventory_simulation import assert_accounting, simulate_product, summarize


def settings(**changes):
    return InventoryInputs(**{**dict(on_hand_units=0, lead_time_days=1, review_period_days=2,
        safety_stock_units=0, minimum_order_quantity=0, order_pack_size=1,
        holding_cost_per_unit_day=.1, shortage_penalty_per_unit=5., ordering_cost_per_order=2.), **changes})


def values(value=2, days=28):
    return pd.Series([value]*days, index=pd.date_range("2016-04-25", periods=days), dtype=float)


def test_order_up_to_protection_formula_and_safety_stock():
    inputs = settings(safety_stock_units=5)
    result = recommend(values(2), values().index[0], 1, [], 0, inputs)
    assert result["protection_days"] == 3
    assert result["forecast_protection_units"] == 6 and result["target_inventory_position"] == 11
    assert result["inventory_position"] == 1 and result["suggested_reorder_units"] == 10
    no_safety = recommend(values(2), values().index[0], 1, [], 0, replace(inputs,safety_stock_units=0))
    assert result["suggested_reorder_units"] - no_safety["suggested_reorder_units"] == 5


@pytest.mark.parametrize("raw,minimum,pack,expected", [(0,12,6,0),(1,10,6,12),(10,10,6,12),(12.1,10,6,18),(3,0,1,3)])
def test_moq_and_pack_rounding(raw, minimum, pack, expected):
    assert adjust_order(raw, minimum, pack) == expected


@pytest.mark.parametrize("change", [{"on_hand_units":-1},{"lead_time_days":-1},{"review_period_days":0},
    {"order_pack_size":0},{"safety_stock_units":1.5},{"holding_cost_per_unit_day":-1},
    {"shortage_penalty_per_unit":float("inf")},{"on_hand_units":True},{"safety_stock_method":"holdout_optimized"},
    {"lead_time_days":366},{"on_hand_units":1_000_000_001}])
def test_invalid_input_ranges_fail(change):
    with pytest.raises(ValueError):
        settings(**change)


def test_zero_demand_zero_inventory_has_no_orders_or_stockout_days():
    inputs = settings()
    daily, _, orders, _ = simulate_product(values(0), values(0), inputs, [])
    assert orders.empty and daily.ordered_units.eq(0).all()
    assert daily.shortage_units.eq(0).all() and not daily.stockout_day.any()
    assert summarize(daily)["unit_fill_rate_pct"] is None
    assert_accounting(daily, inputs, [], "lost_sales")


def test_zero_stock_and_zero_forecast_do_not_fulfill_actual_demand():
    daily, _, _, _ = simulate_product(values(0), values(2), settings(), [])
    assert daily.fulfilled_units.sum() == 0 and daily.shortage_units.sum() == 56
    assert daily.stockout_day.sum() == 28 and summarize(daily)["unit_fill_rate_pct"] == 0


def test_excess_inventory_needs_no_order():
    inputs = settings(on_hand_units=100)
    daily, _, orders, _ = simulate_product(values(1), values(1), inputs, [])
    assert orders.empty and daily.ending_inventory_units.iloc[-1] == 72
    assert daily.shortage_units.sum() == 0
    assert daily.holding_cost.sum() == pytest.approx(.1*sum(range(72,100)))


def test_lead_time_receipts_arrive_before_that_days_fulfillment():
    inputs = settings(lead_time_days=2,review_period_days=7)
    daily, _, orders, _ = simulate_product(values(4), values(4), inputs, [])
    assert orders.iloc[0].arrival_date == daily.calendar_date.iloc[2]
    assert daily.total_arrival_units.iloc[:2].eq(0).all()
    assert daily.total_arrival_units.iloc[2] == 36
    assert daily.shortage_units.iloc[:2].sum() == 8
    assert daily.fulfilled_units.iloc[2] == 4
    assert_accounting(daily,inputs,[],"lost_sales")


def test_zero_lead_time_is_same_day_and_charged_once():
    inputs = settings(lead_time_days=0,review_period_days=1)
    daily, _, orders, pending = simulate_product(values(2),values(2),inputs,[])
    assert daily.shortage_units.sum() == 0 and daily.fulfilled_units.sum() == 56
    assert daily.same_day_order_arrival_units.sum() == 56 and not pending
    assert len(orders) == 28 and daily.ordering_cost.sum() == 56
    assert_accounting(daily,inputs,[],"lost_sales")


def test_outstanding_orders_timing_and_late_supply_position():
    day = values().index[0]
    timely = [{"order_id":"po", "quantity":4, "arrival_date":day+pd.Timedelta(days=1)}]
    result = recommend(values(2),day,0,timely,0,settings())
    assert result["inventory_position"] == 4 and result["suggested_reorder_units"] == 2
    late = [{"order_id":"late", "quantity":100, "arrival_date":day+pd.Timedelta(days=35)}]
    result = recommend(values(2),day,0,late,0,settings())
    assert result["inventory_position"] == 100 and result["effective_inventory_position"] == 0
    assert result["late_on_order_units"] == 100 and result["suggested_reorder_units"] == 6
    daily,_,_,pending = simulate_product(values(),values(),settings(),late)
    assert any(p["order_id"] == "late" for p in pending)
    assert_accounting(daily,settings(),late,"lost_sales")


def test_start_day_po_arrives_before_review():
    po=[{"order_id":"po", "quantity":6, "arrival_date":values().index[0]}]
    daily,decisions,_,_ = simulate_product(values(),values(),settings(),po)
    assert daily.scheduled_arrival_units.iloc[0] == 6
    assert decisions.suggested_reorder_units.iloc[0] == 0
    assert_accounting(daily,settings(),po,"lost_sales")


def test_horizon_boundary_blocks_rather_than_filling_or_extrapolating():
    inputs = settings(lead_time_days=3,review_period_days=3)
    forecast = values(days=5)
    result = recommend(forecast,forecast.index[0],0,[],0,inputs)
    assert result["status"] == "blocked_forecast_horizon" and result["suggested_reorder_units"] == 0
    assert result["target_inventory_position"] is None and result["forecast_days_available"] == 5


def test_current_and_future_actuals_cannot_change_that_mornings_order():
    inputs = settings(lead_time_days=1,review_period_days=1)
    actual = values(2)
    first = simulate_product(values(2),actual,inputs,[])
    changed = actual.copy()
    changed.iloc[5:] = 50
    second = simulate_product(values(2),changed,inputs,[])
    boundary = actual.index[5]
    pd.testing.assert_frame_equal(first[1].loc[first[1].calendar_date.le(boundary)].reset_index(drop=True),
                                  second[1].loc[second[1].calendar_date.le(boundary)].reset_index(drop=True))


def test_backorders_fulfill_old_shortages_without_double_penalty():
    inputs = settings(lead_time_days=1,review_period_days=1)
    actual = values(0,days=3)
    actual.iloc[0] = 3
    daily,_,_,_ = simulate_product(values(0,days=3),actual,inputs,[],"backorder")
    assert daily.ending_backorders.tolist() == [3,3,0]
    assert daily.backorders_fulfilled.sum() == 3
    assert daily.shortage_penalty.sum() == 15  # Charged for new shortage, not each backlog-day.
    assert daily.stockout_day.sum() == 1
    assert summarize(daily)["unit_fill_rate_pct"] == 0  # No immediate fill, even though recovered later.
    assert_accounting(daily,inputs,[],"backorder")


def test_missing_costs_do_not_become_claimed_zero_total_cost():
    inputs = settings(holding_cost_per_unit_day=None)
    daily,_,_,_ = simulate_product(values(),values(),inputs,[])
    score = summarize(daily)
    assert score["total_simulated_cost"] is None and score["holding_cost"] is None
    assert score["known_cost_subtotal"] > 0 and not score["costs_complete"]


def test_repeat_run_is_deterministic_and_kpis_match_ledger():
    inputs = settings(on_hand_units=5,safety_stock_units=2,minimum_order_quantity=6,order_pack_size=3)
    first,second = simulate_product(values(),values(),inputs,[]),simulate_product(values(),values(),inputs,[])
    for i in range(3):
        pd.testing.assert_frame_equal(first[i],second[i])
    daily = first[0]
    score = summarize(daily)
    assert score["unit_fill_rate_pct"] == pytest.approx(100*daily.fulfilled_units.sum()/56)
    assert score["average_total_inventory_units"] == pytest.approx(daily.ending_inventory_units.mean())
    assert score["total_simulated_cost"] == pytest.approx(daily.holding_cost.sum()+daily.shortage_penalty.sum()+daily.ordering_cost.sum())
    assert (daily.ordered_units >= 0).all()
    positive = daily.loc[daily.ordered_units.gt(0),"ordered_units"]
    assert positive.ge(6).all() and positive.mod(3).eq(0).all()
    assert_accounting(daily,inputs,[],"lost_sales")


def test_example_configs_materialize_and_reject_unknown_product():
    config=json.loads((ROOT/"config/inventory_scenarios.json").read_text())
    cohort=pd.DataFrame({"item_id":["FOODS_1_004","x"],"store_id":["CA_1","CA_1"]})
    scenario,settings_map,assumptions=materialize_scenario(config,"illustrative_weekly_review",cohort,pd.Timestamp("2016-04-25"))
    assert scenario["input_status"] == "hypothetical" and len(assumptions)==2
    assert settings_map[("FOODS_1_004","CA_1")][0].on_hand_units==25
    assert settings_map[("FOODS_1_004","CA_1")][1][0]["quantity"]==24
    with pytest.raises(ValueError,match="unknown"):
        materialize_scenario(config,"illustrative_weekly_review",cohort.iloc[1:],pd.Timestamp("2016-04-25"))


def test_production_inventory_exports_fairness_and_preservation():
    output=ROOT/"data/exports/inventory/illustrative_weekly_review"
    if not (output/"inventory_manifest.json").exists():
        pytest.skip("Run inventory scenario for local artifact acceptance")
    manifest=json.loads((output/"inventory_manifest.json").read_text())
    daily=pd.read_csv(output/"inventory_daily_simulation.csv")
    scores=pd.read_csv(output/"inventory_product_comparison.csv")
    assert len(daily)==5600 and daily.groupby("policy").size().eq(2800).all()
    assert not daily.duplicated(["scenario_id","policy","item_id","store_id","date_key"]).any()
    assert scores.groupby(["item_id","store_id"]).initial_on_hand_units.nunique().eq(1).all()
    assert scores.groupby(["item_id","store_id"]).initial_on_order_units.nunique().eq(1).all()
    assert manifest["parameters_chosen_from_holdout"] is False
    for policy,group in daily.groupby("policy"):
        assert group.observed_sales_proxy_units.sum()==32343
        assert np.array_equal(group.beginning_inventory_units+group.total_arrival_units-group.fulfilled_units-group.backorders_fulfilled,
                              group.ending_inventory_units)
        persisted = pd.read_csv(output/"inventory_policy_comparison.csv").set_index("policy").loc[policy]
        for name,value in summarize(group).items():
            if isinstance(value,(int,float)) and not isinstance(value,bool):
                assert persisted[name] == pytest.approx(value)
    for path,digest in manifest["protected_source_hashes"].items():
        assert sha256(ROOT/path)==digest,path
    for path,digest in manifest["files"].items():
        assert sha256(output/path)==digest,path
