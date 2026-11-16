"""Page 4 reference checks, not execution of Desktop DAX or M."""

import json

import pandas as pd
import pytest

from src.ingest import ROOT, sha256
from src.powerbi_forecasting import padded_calendar
from src.powerbi_inventory import (OUTPUT, POLICIES, SCENARIO, SOURCE, TABLE_NAMES,
    prepare_tables, selection_metrics, validate_relationships)


@pytest.fixture(scope="module")
def kit():
    if not (SOURCE/"inventory_manifest.json").exists():
        pytest.skip("Run Phase 6A default scenario for real-data acceptance")
    manifest=json.loads((SOURCE/"inventory_manifest.json").read_text())
    sources={name:pd.read_csv(SOURCE/f"{name}.csv") for name in TABLE_NAMES}
    tables=prepare_tables(sources,manifest["scenario_configuration"])
    return sources,tables,manifest


def test_daily_projection_has_no_duplicated_actual_demand_column(kit):
    _,tables,_=kit
    daily,demand=tables["inventory_daily"],tables["inventory_demand"]
    assert len(daily)==5600 and len(demand)==2800
    assert "observed_sales_proxy_units" not in daily
    assert demand.observed_sales_proxy_units.sum()==32343
    assert not demand.duplicated(["item_id","store_id","date_key"]).any()
    assert not daily.duplicated(["scenario_id","policy","item_id","store_id","date_key"]).any()


@pytest.mark.parametrize("policy",POLICIES)
def test_policy_kpis_reconcile_to_frozen_simulation(kit,policy):
    sources,tables,_=kit
    reference=selection_metrics(tables,policy)
    expected=sources["inventory_policy_comparison"].set_index("policy").loc[policy]
    assert reference["observed_demand_units"]==32343
    for key in ["shortage_units","stockout_product_days","unit_fill_rate_pct","average_total_inventory_units",
                "holding_cost","shortage_penalty","ordering_cost","total_simulated_cost"]:
        assert reference["metrics"][key]==pytest.approx(expected[key])
    assert reference["metrics"]["suggested_reorder_units"]==expected.total_order_units
    assert reference["metrics"]["blocked_reviews"]==100


def test_no_policy_selection_cannot_double_demand_or_show_combined_kpis(kit):
    reference=selection_metrics(kit[1],None)
    assert reference["observed_demand_units"]==32343  # Not 64686.
    assert reference["selection_valid"] is False and reference["metrics"] is None
    assert selection_metrics(kit[1],POLICIES[0],scenario_id=None)["metrics"] is None


def test_product_and_date_filter_context_and_non_review_days(kit):
    tables=kit[1]
    policy="lightgbm_recursive"
    item=tables["inventory_demand"].item_id.iloc[0]
    key=1915  # Not one of the periodic review dates.
    reference=selection_metrics(tables,policy,items=[item],dates=[key])
    assert reference["metrics"]["product_days"]==1
    daily=tables["inventory_daily"]
    row=daily.loc[daily.policy.eq(policy)&daily.item_id.eq(item)&daily.date_key.eq(key)].iloc[0]
    assert reference["metrics"]["average_total_inventory_units"]==row.ending_inventory_units
    assert reference["metrics"]["suggested_reorder_units"]==0
    assert reference["metrics"]["blocked_reviews"]==0
    assert selection_metrics(tables,policy,dates=[1942])["metrics"] is None


def test_stock_and_cost_differences_preserve_scope(kit):
    _,tables,_=kit
    b=selection_metrics(tables,"seasonal_naive_7")["metrics"]
    m=selection_metrics(tables,"lightgbm_recursive")["metrics"]
    assert m["shortage_units"]-b["shortage_units"]==685
    assert m["total_simulated_cost"]-b["total_simulated_cost"]==pytest.approx(3235.66)
    assert m["unit_fill_rate_pct"]-b["unit_fill_rate_pct"]==pytest.approx(-2.1179235074)
    assert m["average_total_inventory_units"]-b["average_total_inventory_units"]==pytest.approx(-330.9642857143)


def test_zero_demand_and_missing_costs_do_not_become_false_zero_rates(kit):
    tables={name:f.copy() for name,f in kit[1].items()}
    tables["inventory_demand"]["observed_sales_proxy_units"]=0
    daily=tables["inventory_daily"]
    daily["fulfilled_units"]=0
    daily["shortage_units"]=0
    daily["stockout_day"]=False
    daily["holding_cost"]=None
    daily["total_simulated_cost"]=None
    daily["costs_complete"]=False
    score=selection_metrics(tables,"seasonal_naive_7")["metrics"]
    assert score["unit_fill_rate_pct"] is None
    assert score["holding_cost"] is None and score["total_simulated_cost"] is None


def test_policy_demand_disagreement_and_duplicate_keys_are_rejected(kit):
    sources,_,manifest=kit
    changed={n:f.copy() for n,f in sources.items()}
    changed["inventory_daily_simulation"].loc[0,"observed_sales_proxy_units"]+=1
    with pytest.raises(ValueError,match="demand values differ"):
        prepare_tables(changed,manifest["scenario_configuration"])
    changed={n:f.copy() for n,f in sources.items()}
    changed["inventory_recommendations"]=pd.concat([changed["inventory_recommendations"],changed["inventory_recommendations"].iloc[[0]]])
    with pytest.raises(ValueError,match="duplicate"):
        prepare_tables(changed,manifest["scenario_configuration"])


def test_dimensions_date_relationships_order_date_and_assumptions_grains(kit):
    tables=kit[1]
    dims={"dim_product":pd.read_csv(ROOT/"data/exports/bi/dim_product.csv"),
          "dim_store":pd.read_csv(ROOT/"data/exports/bi/dim_store.csv"),
          "dim_date":padded_calendar(pd.read_csv(ROOT/"data/exports/bi/dim_date.csv"))}
    validate_relationships(tables,dims)
    assert tables["inventory_orders"].order_date_key.between(1914,1941).all()
    assert not tables["inventory_assumptions"].duplicated(["scenario_id","item_id","store_id"]).any()
    assert "policy" not in tables["inventory_assumptions"]
    bad={**dims,"dim_date":dims["dim_date"].loc[dims["dim_date"].date_key.le(1913)]}
    with pytest.raises(ValueError,match="Orphans"):
        validate_relationships(tables,bad)


def test_reporting_export_preservation_and_native_ledger_math(kit):
    if not (OUTPUT/"inventory_bi_manifest.json").exists():
        pytest.skip("Build Page 4 reporting exports")
    report=json.loads((OUTPUT/"inventory_bi_manifest.json").read_text())
    assert len(report["exports"])==7 and len(report["relationships"])==21
    assert report["desktop_runtime_verified"] is False
    for name,info in report["exports"].items():
        assert sha256(ROOT/info["file"])==info["sha256"],name
    for name,digest in report["protected_source_hashes"].items():
        assert sha256(ROOT/name)==digest,name
    daily=kit[0]["inventory_daily_simulation"]
    assert (daily.beginning_inventory_units+daily.total_arrival_units-daily.fulfilled_units-daily.backorders_fulfilled).eq(daily.ending_inventory_units).all()
    assumptions=kit[0]["inventory_assumptions"]
    assert assumptions.input_status.eq("hypothetical").all()
    assert assumptions.lead_time_days.eq(3).all() and assumptions.review_period_days.eq(7).all()
