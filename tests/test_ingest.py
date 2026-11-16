"""Synthetic fixtures test behavior; they are not portfolio business results."""

import numpy as np
import pandas as pd
import pytest

from src.ingest import (EVENTS, build_tidy, clean_calendar, require_unique,
                        run, select_products, sha256)


@pytest.fixture
def inputs():
    sales = pd.DataFrame({
        "id": ["a_CA_1_evaluation", "b_CA_1_evaluation", "a_CA_2_evaluation"],
        "item_id": ["a", "b", "a"], "dept_id": ["dept"] * 3,
        "cat_id": ["cat"] * 3, "store_id": ["CA_1", "CA_1", "CA_2"],
        "state_id": ["CA"] * 3, "d_1": [2, 1, 999],
        "d_1913": [3, 1, 999], "d_1914": [0, 10000, 999], "d_1941": [0, 10000, 999],
    })
    calendar = pd.DataFrame({"d": ["d_1", "d_1913", "d_1914", "d_1941"],
                             "date": ["2011-01-29", "2016-04-24", "2016-04-25", "2016-05-22"],
                             "wm_yr_wk": [1, 2, 3, 4],
                             **{c: [None] * 4 for c in EVENTS}})
    prices = pd.DataFrame({"store_id": ["CA_1", "CA_2"], "item_id": ["a", "a"],
                           "wm_yr_wk": [2, 2], "sell_price": [2.5, 99.0]})
    return sales, calendar, prices


def test_selection_excludes_holdout_and_other_stores(inputs):
    sales, _, _ = inputs
    selected = select_products(sales, "CA_1", 1)
    assert selected.item_id.tolist() == ["a"]
    assert selected.selection_units.tolist() == [5]
    sales.loc[sales.item_id.eq("b"), ["d_1914", "d_1941"]] = 10**12
    pd.testing.assert_frame_equal(selected, select_products(sales, "CA_1", 1))


def test_selection_ties_are_stable(inputs):
    sales, _, _ = inputs
    sales.loc[1, "d_1913"] = 4
    assert select_products(sales.iloc[::-1], "CA_1", 1).item_id.tolist() == ["a"]


@pytest.mark.parametrize("store,count", [("unknown", 1), ("CA_1", 3), ("CA_1", 0)])
def test_invalid_selection_fails(inputs, store, count):
    with pytest.raises(ValueError):
        select_products(inputs[0], store, count)


@pytest.mark.parametrize("bad", [np.nan, -1, 1.5, np.inf])
def test_invalid_historical_units_fail(inputs, bad):
    sales = inputs[0].astype({"d_1": float})
    sales.loc[0, "d_1"] = bad
    with pytest.raises(ValueError, match="whole units"):
        select_products(sales, "CA_1", 1)


def test_tidy_joins_retains_nulls_and_zero_sales(inputs):
    sales, calendar, prices = inputs
    tidy = build_tidy(sales, select_products(sales, "CA_1", 1), calendar, prices)
    assert len(tidy) == 4
    assert tidy.units_sold.tolist() == [2, 3, 0, 0]
    assert tidy.split.tolist() == ["train", "train", "holdout", "holdout"]
    assert tidy.loc[1, "sell_price"] == 2.5  # CA_2 price must not leak across stores.
    assert tidy.price_status.tolist() == ["before_first_price_record", "available",
                                        "after_last_price_record", "after_last_price_record"]
    assert tidy[EVENTS].isna().all().all()
    assert tidy.sell_price.isna().sum() == 3
    assert pd.api.types.is_datetime64_any_dtype(tidy.date)
    require_unique(tidy, ["item_id", "store_id", "d"], "test")


def test_all_price_missing_reasons(inputs):
    sales, calendar, _ = inputs
    prices = pd.DataFrame({"store_id": ["CA_1"] * 3, "item_id": ["a"] * 3,
                           "wm_yr_wk": [1, 3, 4], "sell_price": [1.0, np.nan, 2.0]})
    tidy = build_tidy(sales, select_products(sales, "CA_1", 2), calendar, prices)
    assert tidy.loc[tidy.item_id.eq("a"), "price_status"].tolist() == [
        "available", "gap_in_price_records", "source_price_missing", "available"]
    assert tidy.loc[tidy.item_id.eq("b"), "price_status"].eq("no_price_history").all()


@pytest.mark.parametrize("source", ["sales", "calendar", "prices"])
def test_duplicate_source_keys_fail(inputs, source):
    sales, calendar, prices = inputs
    selected = select_products(sales, "CA_1", 1)
    if source == "sales":
        sales = pd.concat([sales, sales.iloc[[0]]], ignore_index=True)
    elif source == "calendar":
        calendar = pd.concat([calendar, calendar.iloc[[0]]], ignore_index=True)
    else:
        prices = pd.concat([prices, prices.iloc[[0]]], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        build_tidy(sales, selected, calendar, prices)


@pytest.mark.parametrize("bad", [0, -1, np.inf])
def test_invalid_observed_price_fails(inputs, bad):
    sales, calendar, prices = inputs
    prices.loc[0, "sell_price"] = bad
    with pytest.raises(ValueError, match="prices must"):
        build_tidy(sales, select_products(sales, "CA_1", 1), calendar, prices)


def test_missing_calendar_day_fails(inputs):
    sales, calendar, prices = inputs
    with pytest.raises(ValueError, match="missing from calendar"):
        build_tidy(sales, select_products(sales, "CA_1", 1), calendar.iloc[1:], prices)


def test_duplicate_calendar_date_fails(inputs):
    calendar = inputs[1].copy()
    calendar.loc[1, "date"] = calendar.loc[0, "date"]
    with pytest.raises(ValueError, match="duplicate"):
        clean_calendar(calendar)


def test_missing_key_fails(inputs):
    prices = inputs[2].copy()
    prices.loc[0, "wm_yr_wk"] = np.nan
    with pytest.raises(ValueError, match="missing key"):
        require_unique(prices, ["store_id", "item_id", "wm_yr_wk"], "prices")


def test_invalid_holdout_is_not_used_in_selection_but_fails_cleaning(inputs):
    sales, calendar, prices = inputs
    sales.loc[0, "d_1914"] = -1
    selected = select_products(sales, "CA_1", 1)
    assert selected.item_id.tolist() == ["a"]
    with pytest.raises(ValueError, match="whole units"):
        build_tidy(sales, selected, calendar, prices)


def test_pipeline_parquet_roundtrip_and_raw_preservation(tmp_path):
    raw = tmp_path / "data/raw"
    raw.mkdir(parents=True)
    # Full M5-shaped but synthetic inputs, confined to pytest's temporary folder.
    sales = pd.DataFrame({"id": ["a_CA_1_evaluation"], "item_id": ["a"],
                          "dept_id": ["dept"], "cat_id": ["cat"],
                          "store_id": ["CA_1"], "state_id": ["CA"],
                          **{f"d_{i}": [1 if i < 1914 else 9] for i in range(1, 1942)}})
    calendar = pd.DataFrame({"d": [f"d_{i}" for i in range(1, 1942)],
                             "date": pd.date_range("2011-01-29", periods=1941),
                             "wm_yr_wk": [1] * 1941,
                             **{c: [None] * 1941 for c in EVENTS}})
    prices = pd.DataFrame({"store_id": ["CA_1"], "item_id": ["a"],
                           "wm_yr_wk": [1], "sell_price": [1.5]})
    for name, frame in [("sales_train_evaluation", sales), ("calendar", calendar),
                        ("sell_prices", prices)]:
        frame.to_csv(raw / f"{name}.csv", index=False)
    hashes = {p.name: sha256(p) for p in raw.iterdir()}
    output = tmp_path / "data/processed"
    report_path = tmp_path / "docs/data_quality_report.md"
    report = run(raw, output, report_path, "CA_1", 1)
    train = pd.read_parquet(output / "sales_train.parquet")
    holdout = pd.read_parquet(output / "sales_holdout.parquet")
    assert len(train) == 1913 and train.day_number.max() == 1913
    assert len(holdout) == 28 and holdout.day_number.min() == 1914
    assert pd.read_csv(output / "selected_products.csv").selection_units.iloc[0] == 1913
    assert report["raw_sha256_before"] == report["raw_sha256_after"] == hashes
    assert {p.name: sha256(p) for p in raw.iterdir()} == hashes
    assert report_path.is_file()
    assert (tmp_path / "data/exports/data_quality_report.json").is_file()
