"""SQL reconciliation with synthetic fixtures, never invented project findings."""

from decimal import Decimal

import duckdb
import numpy as np
import pandas as pd
import pytest

from src.analytics import build_warehouse, check_sql, load_input, run
from src.ingest import sha256


@pytest.fixture
def analytics_source(tmp_path):
    records = []
    for offset, date in enumerate(pd.date_range("2011-01-29", "2011-05-31")):
        for item, store in [("a", "CA_1"), ("b", "CA_1"), ("c", "CA_1"), ("a", "CA_2")]:
            price = 9.0 if store == "CA_2" else 2.25 if item == "a" else 1.10
            if item == "c" or (store == "CA_1" and item == "a" and offset < 7):
                price = None
            units = (7 if store == "CA_2" else 0 if item == "c" else 1 if item == "b"
                     else {1: 1, 2: 2, 3: 4, 4: 0, 5: 3}[date.month])
            records.append({
                "id": f"{item}_{store}_evaluation", "item_id": item, "store_id": store,
                "dept_id": "dept1" if item == "a" else "dept2",
                "cat_id": "FOODS" if item == "a" else "HOUSEHOLD", "state_id": "CA",
                "d": f"d_{offset + 1}", "day_number": offset + 1, "date": date,
                "wm_yr_wk": 11101 + offset // 7, "weekday": date.day_name(),
                "wday": (date.day_of_week + 2) % 7 + 1, "month": date.month, "year": date.year,
                "event_name_1": None, "event_type_1": None,
                "event_name_2": None, "event_type_2": None,
                "snap_CA": 0, "snap_TX": 0, "snap_WI": 0,
                "units_sold": units, "sell_price": price, "is_price_missing": price is None,
                "price_status": "no_price_history" if item == "c" else
                    "before_first_price_record" if price is None else "available", "split": "train",
            })
    path = tmp_path / "sales_train.parquet"
    pd.DataFrame(records).to_parquet(path, index=False)
    return path


@pytest.fixture
def warehouse(analytics_source):
    with duckdb.connect() as connection:
        checks = build_warehouse(connection, analytics_source)
        assert all(c["violations"] == 0 for c in checks)
        yield connection


def test_grains_and_relationships(warehouse, analytics_source):
    source = pd.read_parquet(analytics_source)
    assert warehouse.execute("SELECT count(*) FROM fact_sales").fetchone()[0] == len(source)
    assert warehouse.execute("SELECT count(*) FROM v_sales_enriched").fetchone()[0] == len(source)
    assert warehouse.execute("SELECT count(*) FROM dim_product").fetchone()[0] == 3
    assert warehouse.execute("SELECT count(*) FROM dim_store").fetchone()[0] == 2
    weeks = source[["item_id", "store_id", "wm_yr_wk"]].drop_duplicates()
    assert warehouse.execute("SELECT count(*) FROM fact_weekly_price").fetchone()[0] == len(weeks)


def test_database_rejects_duplicate_facts(warehouse):
    with pytest.raises(duckdb.ConstraintException):
        warehouse.execute("INSERT INTO fact_sales SELECT * FROM fact_sales LIMIT 1")


def test_database_rejects_orphan_product(warehouse):
    with pytest.raises(duckdb.ConstraintException):
        warehouse.execute("INSERT INTO fact_sales VALUES ('missing', 'CA_1', 1, 1, 'available')")


def test_decimal_value_and_missing_coverage(warehouse, analytics_source):
    source = pd.read_parquet(analytics_source)
    expected = sum(Decimal(str(r.sell_price)) * int(r.units_sold)
                   for r in source.itertuples() if pd.notna(r.sell_price))
    summary = warehouse.execute("SELECT * FROM report_01_overall_summary").fetchdf().iloc[0]
    actual = warehouse.execute("SELECT sum(estimated_gross_sales_value) FROM v_sales_enriched").fetchone()[0]
    assert actual == expected
    assert summary.unpriced_rows == source.sell_price.isna().sum()
    assert summary.unpriced_units == source.loc[source.sell_price.isna(), "units_sold"].sum()
    assert summary.price_unit_coverage_pct < 100  # Missing positive-unit prices must stay visible.
    assert warehouse.execute("SELECT estimated_gross_sales_value FROM report_04_product_performance WHERE item_id='c'").fetchone()[0] is None


@pytest.mark.parametrize("view", ["02_category_contribution", "03_department_performance",
    "04_product_performance", "07_monthly_sales", "09_weekday_patterns", "10_daily_sales"])
def test_summary_reconciliation(warehouse, view):
    expected = warehouse.execute("SELECT sum(units_sold), sum(estimated_gross_sales_value) FROM v_sales_enriched").fetchone()
    actual = warehouse.execute(f"SELECT sum(total_units), sum(estimated_gross_sales_value) FROM report_{view}").fetchone()
    assert actual == expected


def test_contribution_and_ranks(warehouse):
    shares = warehouse.execute("SELECT sum(unit_share_pct), sum(priced_value_share_pct) FROM report_02_category_contribution").fetchone()
    assert shares == pytest.approx((100, 100))
    assert warehouse.execute("SELECT item_id FROM report_05_top_products WHERE store_id='CA_1' AND unit_rank=1").fetchone()[0] == "a"
    assert warehouse.execute("SELECT item_id FROM report_06_bottom_products WHERE store_id='CA_1' AND ascending_unit_rank=1").fetchone()[0] == "c"
    assert warehouse.execute("SELECT cumulative_unit_share_pct FROM report_16_cumulative_contribution WHERE store_id='CA_1' ORDER BY unit_rank DESC LIMIT 1").fetchone()[0] == pytest.approx(100)


def test_mom_excludes_partial_month_and_compares_full_months(warehouse):
    january = warehouse.execute("SELECT is_complete_month, units_mom_pct FROM report_08_month_over_month WHERE store_id='CA_1' AND month_start='2011-01-01'").fetchone()
    assert january == (False, None)
    february = warehouse.execute("SELECT units_mom_pct FROM report_08_month_over_month WHERE store_id='CA_1' AND month_start='2011-02-01'").fetchone()[0]
    assert february is None  # Previous January was partial.
    march = warehouse.execute("SELECT units_mom_pct FROM report_08_month_over_month WHERE store_id='CA_1' AND month_start='2011-03-01'").fetchone()[0]
    assert march == pytest.approx(100 * (155 - 84) / 84)


def test_zero_prior_month_has_null_growth(analytics_source):
    source = pd.read_parquet(analytics_source)
    source = source.loc[source.item_id.eq("a") & source.store_id.eq("CA_1")]
    source.to_parquet(analytics_source, index=False)
    with duckdb.connect() as connection:
        build_warehouse(connection, analytics_source)
        assert connection.execute("SELECT units_mom_pct FROM report_08_month_over_month WHERE month_start='2011-05-01'").fetchone()[0] is None


def test_value_growth_requires_price_coverage(warehouse):
    # All-null prices for c keep value growth undefined, even though c has zero units.
    assert warehouse.execute("SELECT estimated_value_mom_pct FROM report_08_month_over_month WHERE store_id='CA_1' AND month_start='2011-03-01'").fetchone()[0] is None


@pytest.mark.parametrize("table,column,expected", [
    ("fact_sales", "units_sold", "units_reconcile"),
    ("fact_weekly_price", "sell_price", "decimal_value_reconcile"),
])
def test_reconciliation_detects_changed_warehouse_measures(warehouse, table, column, expected):
    warehouse.execute(f"UPDATE {table} SET {column} = {column} + 1 WHERE item_id='b'")
    with pytest.raises(ValueError, match=expected):
        check_sql(warehouse, "04_reconcile.sql")


def test_weekday_normalization_and_volatility(warehouse, analytics_source):
    source = pd.read_parquet(analytics_source)
    row = warehouse.execute("SELECT total_units, observed_calendar_days, average_store_units_per_weekday FROM report_09_weekday_patterns WHERE store_id='CA_1' AND weekday='Monday'").fetchone()
    assert row[2] == pytest.approx(row[0] / row[1])
    values = source.loc[source.item_id.eq("a") & source.store_id.eq("CA_1"), "units_sold"]
    result = warehouse.execute("SELECT coefficient_of_variation FROM report_12_product_volatility WHERE item_id='a' AND store_id='CA_1'").fetchone()[0]
    assert result == pytest.approx(np.std(values, ddof=0) / values.mean())
    assert warehouse.execute("SELECT coefficient_of_variation FROM report_12_product_volatility WHERE item_id='c'").fetchone()[0] is None


def test_rolling_window_does_not_look_forward(warehouse):
    first = warehouse.execute("SELECT total_units, window_days, trailing_28_day_average_units FROM report_11_rolling_trends WHERE store_id='CA_1' ORDER BY calendar_date LIMIT 1").fetchone()
    assert first[1] == 1 and first[2] == first[0]
    assert warehouse.execute("SELECT max(window_days) FROM report_11_rolling_trends").fetchone()[0] == 28


@pytest.mark.parametrize("problem,expected", [
    ("duplicate", "unique_item_store_day"), ("weekly_value_conflict", "weekly_prices_consistent"),
    ("weekly_null_conflict", "weekly_prices_consistent"), ("product", "product_attributes_consistent"),
    ("calendar", "date_attributes_consistent"), ("holdout", "training_boundary"),
    ("subcent", "valid_cent_prices"), ("missing_row", "complete_item_store_date_grid"),
])
def test_corrupt_source_is_rejected(analytics_source, problem, expected):
    source = pd.read_parquet(analytics_source)
    index = source.index[(source.item_id == "b") & (source.store_id == "CA_1")][0]
    if problem == "duplicate":
        source = pd.concat([source, source.iloc[[0]]], ignore_index=True)
    elif problem == "weekly_value_conflict":
        source.loc[index, "sell_price"] = 3.0
    elif problem == "weekly_null_conflict":
        source.loc[index, ["sell_price", "is_price_missing", "price_status"]] = [np.nan, True, "gap_in_price_records"]
    elif problem == "product":
        source.loc[index, "cat_id"] = "different"
    elif problem == "calendar":
        source.loc[index, "wm_yr_wk"] += 1
    elif problem == "holdout":
        source.loc[index, "split"] = "holdout"
    elif problem == "subcent":
        source.loc[index, "sell_price"] = 1.123
    elif problem == "missing_row":
        source = source.drop(index)
    source.to_parquet(analytics_source, index=False)
    with duckdb.connect() as connection, pytest.raises(ValueError, match=expected):
        build_warehouse(connection, analytics_source)


def test_exports_persisted_database_and_failed_build_preserve_previous_outputs(analytics_source, tmp_path):
    database = tmp_path / "warehouse.duckdb"
    exports = tmp_path / "exports"
    report = tmp_path / "report.md"
    before = sha256(analytics_source)
    manifest = run(analytics_source, database, exports, report)
    assert len(manifest["exports"]) == 21
    assert sha256(analytics_source) == before
    assert manifest["database_sha256"] == sha256(database)
    with duckdb.connect(str(database), read_only=True) as connection:
        load_input(connection, analytics_source)
        assert all(c["violations"] == 0 for c in check_sql(connection, "04_reconcile.sql"))
        assert connection.execute("SELECT count(*) FROM fact_sales").fetchone()[0] == len(pd.read_parquet(exports / "bi/fact_sales.parquet"))
    saved_database, saved_manifest = sha256(database), sha256(exports / "analytics_manifest.json")
    source = pd.read_parquet(analytics_source)
    pd.concat([source, source.iloc[[0]]]).to_parquet(analytics_source, index=False)
    with pytest.raises(ValueError):
        run(analytics_source, database, exports, report)
    assert sha256(database) == saved_database
    assert sha256(exports / "analytics_manifest.json") == saved_manifest
