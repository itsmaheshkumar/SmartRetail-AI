"""Read-only loaders, metric reconciliation and Streamlit widget/page tests."""

from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from app import data
from app.analytics import (category_performance,filter_frame,forecast_kpis,inventory_kpis,
                           product_performance,sales_kpis,weekday_performance)
from src.ingest import ROOT,sha256


@pytest.fixture(scope="module")
def datasets():
    if not (ROOT/"data/exports/analytics_manifest.json").exists():
        pytest.skip("Verified local exports required for app acceptance")
    return data.load_sales(),data.load_forecasts(),data.load_inventory()


def test_sales_loader_keys_training_scope_and_sql_reconciliation(datasets):
    sales=datasets[0]
    assert len(sales)==191300 and sales.item_id.nunique()==100
    assert sales.date_key.min()==1 and sales.date_key.max()==1913
    assert not sales.duplicated(["item_id","store_id","date_key"]).any()
    score=sales_kpis(sales)
    assert score["units"]==2383118
    assert score["estimated_value"]==pytest.approx(4279610.52)
    assert score["average_daily_units"]==pytest.approx(2383118/1913)
    assert score["price_row_coverage_pct"]==pytest.approx(95.30527966544695)
    category=category_performance(sales).set_index("cat_id")
    assert category.loc["FOODS","share_pct"]==pytest.approx(89.695517385)
    sql=pd.read_csv(ROOT/"data/exports/analytics/07_monthly_sales.csv")
    monthly=sales.groupby("month_start").units_sold.sum()
    assert monthly.sum()==sql.total_units.sum()
    assert monthly.to_dict()==dict(zip(pd.to_datetime(sql.month_start),sql.total_units))


def test_product_rank_weekday_and_population_cv(datasets):
    sales=datasets[0]
    ranked=product_performance(sales)
    assert ranked.iloc[0].item_id=="FOODS_3_090"
    assert ranked.sort_values(["total_units","item_id"]).iloc[0].item_id=="HOBBIES_1_189"
    sql=pd.read_csv(ROOT/"data/exports/analytics/12_product_volatility.csv").set_index("item_id")
    for row in ranked.itertuples():
        assert row.coefficient_of_variation==pytest.approx(sql.loc[row.item_id,"coefficient_of_variation"])
    weekday=weekday_performance(sales).set_index("weekday")
    assert weekday.loc["Sunday","average_daily_units"]==pytest.approx(442116/274)


def test_filtering_empty_selection_and_missing_price_values(datasets):
    sales=datasets[0]
    assert filter_frame(sales,categories=[]).empty
    assert filter_frame(sales,products=[]).empty
    assert sales_kpis(sales.iloc[:0]) is None
    assert forecast_kpis(datasets[1].iloc[:0]) is None
    one=filter_frame(sales,products=["FOODS_1_004"],start="2011-01-29",end="2011-01-29")
    assert len(one)==1
    assert sales_kpis(one)["price_row_coverage_pct"]==0
    assert pd.isna(sales_kpis(one)["estimated_value"])
    assert len(sales)==191300  # Filtering never mutates its source.


def test_forecast_metrics_match_finalized_reference(datasets):
    frame=datasets[1]
    assert len(frame)==2800 and not frame.duplicated(["item_id","store_id","date_key"]).any()
    score=forecast_kpis(frame)
    assert score["lightgbm"]["actual_units"]==32343
    assert score["lightgbm"]["predicted_units"]==pytest.approx(27933.536696554074)
    assert score["baseline"]["predicted_units"]==30156
    assert score["lightgbm"]["mae"]==pytest.approx(4.532191684439502)
    assert score["lightgbm"]["wape_pct"]==pytest.approx(39.236115129798115)
    assert score["baseline"]["wape_pct"]==pytest.approx(50.0726586896701)
    assert score["relative_reduction_pct"]==pytest.approx(21.641638058471106)
    assert score["lightgbm"]["signed_bias"]==pytest.approx(-1.5748083226592582)


def test_forecast_zero_denominators_remain_undefined(datasets):
    frame=datasets[1].head(2).copy()
    frame["actual_units"]=0
    assert forecast_kpis(frame)["lightgbm"]["wape_pct"] is None
    assert forecast_kpis(frame)["relative_reduction_pct"] is None
    frame["actual_units"]=1
    frame["baseline_predicted_units"]=1
    assert forecast_kpis(frame)["relative_reduction_pct"] is None


def test_inventory_policy_separation_and_unique_demand(datasets):
    tables=datasets[2]
    assert "observed_sales_proxy_units" not in tables["inventory_daily"]
    b=inventory_kpis(tables,"seasonal_naive_7")
    m=inventory_kpis(tables,"lightgbm_recursive")
    assert b["observed_demand_units"]==m["observed_demand_units"]==32343
    assert b["metrics"]["shortage_units"]==5645 and m["metrics"]["shortage_units"]==6330
    assert b["metrics"]["total_simulated_cost"]==pytest.approx(31551.52)
    assert m["metrics"]["total_simulated_cost"]==pytest.approx(34787.18)
    assert m["metrics"]["blocked_reviews"]==100
    assert inventory_kpis(tables,"lightgbm_recursive",products=[])["metrics"] is None
    selected=inventory_kpis(tables,"lightgbm_recursive",products=["FOODS_1_004"],start="2016-04-26",end="2016-04-26")
    assert selected["metrics"]["product_days"]==1 and selected["metrics"]["suggested_reorder_units"]==0


@pytest.mark.parametrize("problem",["missing_column","duplicate","null_key","bad_date"])
def test_schema_contract_rejects_invalid_frames(problem):
    frame=pd.DataFrame({"id":["x"],"date":["2016-04-25"],"value":[1]})
    if problem=="missing_column":
        frame=frame.drop(columns="value")
    elif problem=="duplicate":
        frame=pd.concat([frame,frame])
    elif problem=="null_key":
        frame.loc[0,"id"]=None
    else:
        frame.loc[0,"date"]="not-a-date"
    with pytest.raises(data.AppDataError):
        data.validate_frame(frame,["id","date","value"],["id"],["date"])


def test_checked_cache_rejects_changed_or_missing_file(tmp_path,monkeypatch):
    monkeypatch.setattr(data,"EXPORTS",tmp_path)
    path=tmp_path/"data.csv"
    path.write_text("id,value\nx,1\n")
    digest=sha256(path)
    assert data.checked_csv(path,digest,["id","value"],["id"]).value.iloc[0]==1
    path.write_text("id,value\nx,999\n")
    with pytest.raises(data.AppDataError,match="checksum changed"):
        data.checked_csv(path,digest,["id","value"],["id"])
    path.unlink()  # Only our temporary synthetic fixture, never project data.
    with pytest.raises(data.AppDataError,match="Cannot load"):
        data.checked_csv(path,digest,["id","value"],["id"])


def test_cached_frames_are_not_shared_mutable_results(datasets):
    loaded=data.load_sales()
    loaded.loc[0,"units_sold"]=999999
    assert data.load_sales().units_sold.sum()==2383118


@pytest.fixture
def app_session(datasets):
    at=AppTest.from_file(ROOT/"app/main.py",default_timeout=30).run()
    assert not at.exception and not at.error
    return at


def test_navigation_all_pages_and_default_metrics(app_session):
    at=app_session
    assert {m.label:m.value for m in at.metric}["Total Units Sold"]=="2,383,118"
    for path,expected in [("views/products.py","Product Performance"),("views/forecasts.py","AI Demand Forecasting"),("views/inventory.py","Inventory Decision Support")]:
        at.switch_page(path).run()
        assert not at.exception and not at.error
        assert at.title[0].value==expected
    assert {m.label:m.value for m in at.metric}["Simulated Shortage Units"]=="6,330"
    at.selectbox(key="inventory_policy").select("Seasonal naive").run()
    assert {m.label:m.value for m in at.metric}["Simulated Shortage Units"]=="5,645"
    assert not at.exception and not at.error


def test_empty_category_and_single_product_widgets(app_session):
    at=app_session
    at.multiselect(key="sales_categories").set_value([]).run()
    assert not at.exception and not at.error and len(at.metric)==0
    assert any("No observations" in e.value for e in at.info)
    at.switch_page("views/forecasts.py").run()
    at.selectbox(key="forecasts_product").select("FOODS_3_090").run()
    assert not at.exception and not at.error
    assert any("1 products" in c.value for c in at.caption)


def test_date_widget_recalculates_holdout_totals(app_session,datasets):
    at=app_session.switch_page("views/forecasts.py").run()
    first=datasets[1].calendar_date.min().date()
    at.date_input(key="forecasts_dates").set_value((first,first)).run()
    assert not at.exception and not at.error
    expected=datasets[1].loc[datasets[1].calendar_date.eq(pd.Timestamp(first)),"actual_units"].sum()
    assert {m.label:m.value for m in at.metric}["Actual Holdout Units"]==f"{expected:,}"


def test_page_shows_helpful_error_without_mock_data(monkeypatch):
    def missing():
        raise data.AppDataError("Missing verified sales CSV; no fallback data")
    monkeypatch.setattr(data,"load_sales",missing)
    at=AppTest.from_file(ROOT/"app/main.py",default_timeout=30).run()
    assert not at.exception and len(at.metric)==0
    assert "Missing verified sales CSV" in at.error[0].value


def test_navigation_and_refresh_do_not_fit_simulate_or_modify_sources(datasets,monkeypatch):
    from src import ml_pipeline,inventory_simulation
    def forbidden(*args,**kwargs):
        raise AssertionError("App attempted training/simulation")
    monkeypatch.setattr(ml_pipeline,"train",forbidden)
    monkeypatch.setattr(ml_pipeline,"predict",forbidden)
    monkeypatch.setattr(inventory_simulation,"simulate_product",forbidden)
    paths=[]
    for folder in ["data","models","powerbi","sql","config"]:
        paths.extend(p for p in (ROOT/folder).rglob("*") if p.is_file())
    before={p:sha256(p) for p in paths}
    at=AppTest.from_file(ROOT/"app/main.py",default_timeout=30).run()
    for path in ["views/products.py","views/forecasts.py","views/inventory.py"]:
        at.switch_page(path).run()
        at.run()
        assert not at.exception and not at.error
    assert all(sha256(p)==digest for p,digest in before.items())
