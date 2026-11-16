"""Manifest-checked, cached, read-only data access for all application pages."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from src.ingest import ROOT, sha256
from app.runtime import is_demo

EXPORTS = ROOT / "data/exports"
SCENARIO = "illustrative_weekly_review"


class AppDataError(ValueError):
    """A source problem that should be explained to the user, never mocked."""


def manifest(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise AppDataError(f"Cannot read {path}. Prepare the corresponding verified project exports first; see docs/streamlit_setup.md. {error}") from error


def validate_frame(frame: pd.DataFrame, required, keys, dates=()) -> pd.DataFrame:
    missing = set(required) - set(frame.columns)
    if missing:
        raise AppDataError(f"Required columns missing: {sorted(missing)}")
    if frame.empty or frame[list(keys)].isna().any().any() or frame.duplicated(list(keys)).any():
        raise AppDataError(f"Empty data, null keys or duplicate keys: {list(keys)}")
    frame = frame.copy()
    for name in dates:
        try:
            frame[name] = pd.to_datetime(frame[name], format="%Y-%m-%d", errors="raise")
        except (ValueError, TypeError) as error:
            raise AppDataError(f"Invalid ISO date column: {name}") from error
        if frame[name].isna().any():
            raise AppDataError(f"Missing dates: {name}")
    return frame


@st.cache_data(show_spinner=False, max_entries=32)
def _cached_csv(path: str, digest: str, required: tuple, keys: tuple, dates: tuple) -> pd.DataFrame:
    # digest participates in the cache key; persist=False (default) keeps cache in memory.
    return validate_frame(pd.read_csv(path), required, keys, dates)


def checked_csv(path: Path, expected_hash: str, required, keys, dates=()) -> pd.DataFrame:
    path = Path(path).resolve()
    if not path.is_relative_to(EXPORTS.resolve()):
        raise AppDataError("Application sources must be inside the project's data/exports directory")
    try:
        digest = sha256(path)
        if digest != expected_hash:
            raise AppDataError(f"Source checksum changed: {path.name}. Do not edit validated CSVs; investigate the source/manifest mismatch.")
        return _cached_csv(str(path), digest, tuple(required), tuple(keys), tuple(dates))
    except AppDataError:
        raise
    except (OSError, ValueError, KeyError) as error:
        raise AppDataError(f"Cannot load {path}. No sample data was substituted. {error}") from error


def nonnegative(frame, columns):
    for column in columns:
        values = frame[column].to_numpy(dtype=float)
        if not np.isfinite(values).all() or (values < 0).any():
            raise AppDataError(f"Missing, negative or nonfinite values in {column}")


def attach_products(frame: pd.DataFrame, products: pd.DataFrame) -> pd.DataFrame:
    result = frame.merge(products, on="item_id", how="left", validate="many_to_one")
    if result.cat_id.isna().any() or len(result) != len(frame):
        raise AppDataError("Missing product dimension keys or join multiplied fact rows")
    return result


def load_products() -> pd.DataFrame:
    if is_demo():
        from app.demo import products
        return products()
    info = manifest(EXPORTS / "analytics_manifest.json")["exports"]["bi/dim_product"]
    return checked_csv(EXPORTS / "bi/dim_product.csv", info["files"]["csv"]["sha256"],
                       ["item_id", "dept_id", "cat_id"], ["item_id"])


def load_sales() -> pd.DataFrame:
    if is_demo():
        from app.demo import sales
        return validate_frame(sales(), ["item_id", "store_id", "date_key", "units_sold"], ["item_id", "store_id", "date_key"])
    metadata = manifest(EXPORTS / "analytics_manifest.json")["exports"]
    def read(name, keys, dates=()):
        info = metadata[f"bi/{name}"]
        frame = checked_csv(EXPORTS/f"bi/{name}.csv",info["files"]["csv"]["sha256"],info["schema"],keys,dates)
        if len(frame) != info["rows"]:
            raise AppDataError(f"Row count differs from SQL manifest: {name}")
        return frame
    fact = read("fact_sales",["item_id","store_id","date_key"])
    dates = read("dim_date",["date_key"],["calendar_date","month_start"])
    stores = read("dim_store",["store_id"])
    if not fact.date_key.between(1,1913).all() or set(fact.store_id)!={"CA_1"}:
        raise AppDataError("Sales page requires training data only, d_1..d_1913 / CA_1")
    if not fact.store_id.isin(stores.store_id).all():
        raise AppDataError("Orphan store keys")
    fact = fact.merge(dates[["date_key","calendar_date","month_start","iso_weekday","weekday"]],
                      on="date_key",how="left",validate="many_to_one")
    if fact.calendar_date.isna().any():
        raise AppDataError("Orphan historical date keys")
    nonnegative(fact,["units_sold","priced_units","unpriced_units"])
    priced = fact.sell_price.notna()
    if not pd.api.types.is_bool_dtype(fact.is_price_missing) or not fact.is_price_missing.eq(~priced).all():
        raise AppDataError("Invalid price coverage flags")
    if not fact.loc[~priced,"estimated_gross_sales_value"].isna().all():
        raise AppDataError("Unpriced rows must not contain invented sales value")
    return attach_products(fact,load_products())


def load_forecasts() -> pd.DataFrame:
    if is_demo():
        from app.demo import forecasts
        return validate_frame(forecasts(), ["actual_units", "baseline_predicted_units", "lightgbm_predicted_units"], ["item_id", "store_id", "date_key"])
    root = EXPORTS / "forecasting/powerbi"
    info = manifest(root / "reporting_manifest.json")
    frame = checked_csv(root / "forecast_comparison.csv",info["csv_sha256"],
        ["item_id","store_id","date_key","calendar_date","actual_units","baseline_predicted_units",
         "lightgbm_predicted_units","baseline_absolute_error","lightgbm_absolute_error"],
        ["item_id","store_id","date_key"],["calendar_date"])
    if len(frame)!=2800 or not frame.date_key.between(1914,1941).all() or not frame.groupby(["item_id","store_id"]).size().eq(28).all():
        raise AppDataError("Forecasts require the frozen 2800-row, 28-day holdout grid")
    nonnegative(frame,["actual_units","baseline_predicted_units","lightgbm_predicted_units"])
    for prefix in ["baseline","lightgbm"]:
        if not np.allclose(frame[f"{prefix}_absolute_error"],(frame[f"{prefix}_predicted_units"]-frame.actual_units).abs()):
            raise AppDataError("Forecast error columns do not reconcile")
    return attach_products(frame,load_products())


def load_inventory() -> dict:
    if is_demo():
        from app.demo import inventory
        return inventory()
    root = EXPORTS / "inventory/powerbi" / SCENARIO
    metadata = manifest(root / "inventory_bi_manifest.json")["exports"]
    contracts = {
        "inventory_daily":(["scenario_id","policy","item_id","store_id","date_key"],["calendar_date"]),
        "inventory_demand":(["item_id","store_id","date_key"],["calendar_date"]),
        "inventory_reviews":(["scenario_id","policy","item_id","store_id","date_key"],["calendar_date"]),
        "inventory_assumptions":(["scenario_id","item_id","store_id"],[]),
        "inventory_orders":(["scenario_id","policy","item_id","store_id","order_id"],["order_date","arrival_date"]),
        "dim_inventory_policy":(["policy"],[]),
        "dim_inventory_scenario":(["scenario_id"],["start_date","end_date"])}
    tables = {}
    for name,(keys,dates) in contracts.items():
        info = metadata[name]
        tables[name] = checked_csv(ROOT/info["file"],info["sha256"],info["schema"],keys,dates)
        if len(tables[name])!=info["rows"]:
            raise AppDataError(f"Inventory row count differs: {name}")
    daily,demand=tables["inventory_daily"],tables["inventory_demand"]
    if "observed_sales_proxy_units" in daily or len(daily)!=5600 or len(demand)!=2800:
        raise AppDataError("Inventory requires policy-separated facts and one unique demand table")
    if set(daily.policy)!={"seasonal_naive_7","lightgbm_recursive"} or not daily.scenario_id.eq(SCENARIO).all():
        raise AppDataError("Unexpected inventory scenario/policies")
    nonnegative(daily,["fulfilled_units","shortage_units","ending_inventory_units","ordered_units"])
    nonnegative(demand,["observed_sales_proxy_units"])
    joined = daily.merge(demand[["item_id","store_id","date_key","observed_sales_proxy_units"]],
                        on=["item_id","store_id","date_key"],how="left",validate="many_to_one")
    if joined.observed_sales_proxy_units.isna().any() or not (joined.fulfilled_units+joined.shortage_units).eq(joined.observed_sales_proxy_units).all():
        raise AppDataError("Inventory fulfillment/demand accounting differs")
    tables["products"] = load_products()
    for name in ["inventory_daily","inventory_demand","inventory_reviews"]:
        if not tables[name].item_id.isin(tables["products"].item_id).all():
            raise AppDataError(f"Orphan product keys in {name}")
    return tables
