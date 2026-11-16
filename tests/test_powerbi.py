"""Check report input contracts and arithmetic; no Power BI/DAX runtime implied."""

import json
import shutil

import duckdb
import pytest

from src.ingest import ROOT
from src.powerbi_qa import check_model, evaluate_references, validate


@pytest.fixture
def small_model():
    """Synthetic zero/missing-price cases, not project business outcomes."""
    with duckdb.connect() as c:
        c.execute("CREATE TABLE dim_product(item_id VARCHAR,cat_id VARCHAR,dept_id VARCHAR)")
        c.execute("INSERT INTO dim_product VALUES ('a','FOODS','FOODS_1'),('b','HOUSEHOLD','HOUSEHOLD_1')")
        c.execute("CREATE TABLE dim_store(store_id VARCHAR,state_id VARCHAR)")
        c.execute("INSERT INTO dim_store VALUES ('CA_1','CA')")
        c.execute("""CREATE TABLE dim_date AS SELECT i::INTEGER AS date_key,
            DATE '2011-01-28'+i::INTEGER AS calendar_date, DATE '2011-01-01' AS month_start,
            dayname(DATE '2011-01-28'+i::INTEGER) AS weekday,
            isodow(DATE '2011-01-28'+i::INTEGER) AS iso_weekday FROM range(1,4) t(i)""")
        c.execute("""CREATE TABLE fact_sales(item_id VARCHAR,store_id VARCHAR,date_key INTEGER,
            units_sold BIGINT,estimated_gross_sales_value DECIMAL(18,2),
            priced_units BIGINT,unpriced_units BIGINT,is_price_missing BOOLEAN)""")
        c.execute("""INSERT INTO fact_sales VALUES
            ('a','CA_1',1,1,2.00,1,0,false),('a','CA_1',2,2,4.00,2,0,false),
            ('a','CA_1',3,0,NULL,0,0,true),('b','CA_1',1,0,NULL,0,0,true),
            ('b','CA_1',2,0,NULL,0,0,true),('b','CA_1',3,0,NULL,0,0,true)""")
        yield c


def test_four_table_keys_and_relationships(small_model):
    model = json.loads((ROOT / "powerbi/model.json").read_text())
    assert len(check_model(small_model, model)) == 8


@pytest.mark.parametrize("problem", ["duplicate_dimension", "duplicate_fact", "orphan", "date_gap"])
def test_invalid_report_model_fails(small_model, problem):
    if problem == "duplicate_dimension":
        small_model.execute("INSERT INTO dim_product SELECT * FROM dim_product LIMIT 1")
    elif problem == "duplicate_fact":
        small_model.execute("INSERT INTO fact_sales SELECT * FROM fact_sales LIMIT 1")
    elif problem == "orphan":
        small_model.execute("UPDATE fact_sales SET item_id='unknown' WHERE item_id='a'")
    else:
        small_model.execute("UPDATE dim_date SET calendar_date='2011-02-05' WHERE date_key=3")
    with pytest.raises(ValueError):
        check_model(small_model, json.loads((ROOT / "powerbi/model.json").read_text()))


def test_averages_count_dates_not_rows_and_weight_only_priced_units(small_model):
    small_model.execute("UPDATE fact_sales SET units_sold=5,unpriced_units=5 WHERE item_id='a' AND date_key=3")
    result = evaluate_references(small_model)
    assert result["total_units"] == 8
    assert result["average_daily_units"] == pytest.approx(8/3)  # Not 8/6 fact rows.
    assert result["weighted_average_selling_price"] == pytest.approx(2.0)  # Not 6/8.
    assert result["price_row_coverage_pct"] == pytest.approx(100*2/6)
    assert result["price_unit_coverage_pct"] == pytest.approx(100*3/8)


def test_zero_unit_denominators_remain_undefined(small_model):
    small_model.execute("UPDATE fact_sales SET units_sold=0,priced_units=0,unpriced_units=0,estimated_gross_sales_value=CASE WHEN is_price_missing THEN NULL ELSE 0 END")
    result = evaluate_references(small_model)
    assert result["weighted_average_selling_price"] is None
    assert result["price_unit_coverage_pct"] is None
    assert result["average_daily_units"] == 0


def test_all_unpriced_values_stay_null(small_model):
    small_model.execute("UPDATE fact_sales SET estimated_gross_sales_value=NULL,priced_units=0,unpriced_units=units_sold,is_price_missing=true")
    result = evaluate_references(small_model)
    assert result["estimated_gross_sales_value"] is None
    assert result["weighted_average_selling_price"] is None
    assert result["price_row_coverage_pct"] == 0


@pytest.fixture(scope="module")
def actual_exports():
    if not (ROOT / "data/exports/analytics_manifest.json").is_file():
        pytest.skip("Local validated exports absent; run ingestion and SQL build for real-data acceptance")
    return validate(ROOT / "data/exports", ROOT / "data/processed/smartretail.duckdb",
                    ROOT / "data/processed/sales_train.parquet", ROOT / "powerbi/model.json")


def test_actual_csv_inventory_and_import_list(actual_exports):
    assert len(actual_exports["inventory"]) == 21
    assert {x["file"] for x in actual_exports["inventory"] if x["import"]} == {
        "bi/fact_sales.csv", "bi/dim_product.csv", "bi/dim_store.csv", "bi/dim_date.csv"}


def test_verified_portfolio_snapshot(actual_exports):
    kpi = actual_exports["summary"]
    assert kpi["rows"] == 191300 and kpi["total_units"] == 2383118
    assert str(kpi["estimated_gross_sales_value"]) == "4279610.52"
    assert kpi["average_daily_units"] == pytest.approx(2383118/1913)
    assert kpi["weighted_average_selling_price"] == pytest.approx(4279610.52/2383118)
    assert kpi["missing_price_rows"] == 8981
    assert kpi["price_row_coverage_pct"] == pytest.approx(100*(191300-8981)/191300)
    assert kpi["price_unit_coverage_pct"] == 100
    foods = next(row for row in actual_exports["categories"] if row[0] == "FOODS")
    assert foods[1] == 2137550 and foods[2] == pytest.approx(100*2137550/2383118)


def test_csv_tampering_detected_before_report_use(actual_exports, tmp_path):
    # Alter only a temporary copy; original historical exports remain unchanged.
    exports = tmp_path / "exports"
    for path in (ROOT / "data/exports").rglob("*.csv"):
        target = exports / path.relative_to(ROOT / "data/exports")
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
    shutil.copyfile(ROOT / "data/exports/analytics_manifest.json", exports / "analytics_manifest.json")
    with (exports / "bi/fact_sales.csv").open("a", encoding="utf-8") as target:
        target.write("\ncorrupt\n")
    with pytest.raises(ValueError, match="CSV hash changed: bi/fact_sales"):
        validate(exports, ROOT / "data/processed/smartretail.duckdb",
                 ROOT / "data/processed/sales_train.parquet", ROOT / "powerbi/model.json")
