"""Prepare a reproducible M5 subset; never modify source CSV files.

Run from the repository root: python -m src.ingest --store CA_1 --products 100
"""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CUTOFF = 1914
IDS = ["id", "item_id", "dept_id", "cat_id", "store_id", "state_id"]
PRICE_KEYS = ["store_id", "item_id", "wm_yr_wk"]
EVENTS = ["event_name_1", "event_type_1", "event_name_2", "event_type_2"]
FILES = ["sales_train_evaluation.csv", "calendar.csv", "sell_prices.csv"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_unique(frame: pd.DataFrame, keys: list[str], label: str) -> None:
    if frame[keys].isna().any().any():
        raise ValueError(f"{label}: missing key values in {keys}")
    if frame.duplicated(keys).any():
        raise ValueError(f"{label}: duplicate keys {keys}")


def day_columns(frame: pd.DataFrame) -> list[str]:
    return sorted((c for c in frame if re.fullmatch(r"d_\d+", c)),
                  key=lambda c: int(c[2:]))


def validate_units(frame: pd.DataFrame) -> None:
    values = frame.to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values < 0).any() or (values % 1 != 0).any():
        raise ValueError("Sales must be present, finite, nonnegative whole units")


def select_products(sales: pd.DataFrame, store: str, count: int) -> pd.DataFrame:
    """Rank only historical columns, even if holdout columns are present."""
    if count < 1:
        raise ValueError("Product count must be positive")
    subset = sales.loc[sales.store_id.eq(store)].copy()
    require_unique(subset, ["item_id", "store_id"], "wide sales")
    history = [c for c in day_columns(subset) if int(c[2:]) < CUTOFF]
    if not history:
        raise ValueError("No pre-holdout sales columns")
    if len(subset) < count:
        raise ValueError(f"Store {store} has {len(subset)} products; requested {count}")
    validate_units(subset[history])
    subset["selection_units"] = subset[history].sum(axis=1)
    return (subset.sort_values(["selection_units", "item_id"], ascending=[False, True])
            .head(count)[IDS + ["selection_units"]].reset_index(drop=True))


def read_filtered(path: Path, predicate) -> tuple[pd.DataFrame, dict]:
    """Scan all CSV rows in bounded chunks; retain only the requested subset.

    Profile inferred dtypes and nulls before transformations. Daily columns share
    one dtype group in the report to avoid listing 1,941 identical entries.
    """
    kept, types, nulls, rows = [], {}, {}, 0
    columns = []
    for chunk in pd.read_csv(path, chunksize=1000 if path.name == FILES[0] else 200_000):
        columns = list(chunk.columns)
        rows += len(chunk)
        for col, dtype in chunk.dtypes.items():
            name = "d_1..d_1941" if re.fullmatch(r"d_\d+", col) else col
            types.setdefault(name, set()).add(str(dtype))
        for col, n in chunk.isna().sum().items():
            if n:
                nulls[col] = nulls.get(col, 0) + int(n)
        kept.append(chunk.loc[predicate(chunk)].copy())
    if not kept:
        raise ValueError(f"Empty CSV: {path.name}")
    return pd.concat(kept, ignore_index=True), {
        "rows": rows, "column_count": len(columns),
        "columns": [c for c in columns if not re.fullmatch(r"d_\d+", c)],
        "daily_columns": [c for c in columns if re.fullmatch(r"d_\d+", c)],
        "inferred_dtypes": {c: sorted(v) for c, v in types.items()},
        "missing_by_column_nonzero": nulls,
    }


def clean_calendar(calendar: pd.DataFrame) -> pd.DataFrame:
    calendar = calendar.copy()
    calendar["date"] = pd.to_datetime(calendar.date, format="%Y-%m-%d", errors="raise")
    require_unique(calendar, ["d"], "calendar")
    require_unique(calendar, ["date"], "calendar dates")
    if calendar.drop(columns=EVENTS).isna().any().any():
        raise ValueError("Missing required calendar values")
    return calendar


def build_tidy(sales: pd.DataFrame, selected: pd.DataFrame,
               calendar: pd.DataFrame, prices: pd.DataFrame) -> pd.DataFrame:
    require_unique(sales, ["item_id", "store_id"], "wide sales")
    subset = sales.merge(selected[["item_id", "store_id"]], on=["item_id", "store_id"],
                         how="inner", validate="one_to_one")
    days = day_columns(subset)
    validate_units(subset[days])
    if subset[IDS].isna().any().any():
        raise ValueError("Missing sales identifiers")
    tidy = subset.melt(id_vars=IDS, value_vars=days, var_name="d", value_name="units_sold")
    tidy["day_number"] = tidy.d.str[2:].astype("int32")
    tidy["units_sold"] = tidy.units_sold.astype("int64")
    calendar = clean_calendar(calendar)
    tidy = tidy.merge(calendar, on="d", how="left", validate="many_to_one", indicator=True)
    if not tidy.pop("_merge").eq("both").all():
        raise ValueError("Sales days missing from calendar")
    require_unique(prices, PRICE_KEYS, "prices")
    valid_prices = prices.sell_price.dropna().to_numpy(dtype=float)
    if not np.isfinite(valid_prices).all() or (valid_prices <= 0).any():
        raise ValueError("Observed prices must be finite and positive")
    # Bounds describe source coverage only; they are not features or imputations.
    bounds = prices.groupby(["store_id", "item_id"]).wm_yr_wk.agg(
        first_price_week="min", last_price_week="max").reset_index()
    tidy = tidy.merge(prices, on=PRICE_KEYS, how="left", validate="many_to_one", indicator=True)
    matched = tidy.pop("_merge").eq("both")
    tidy = tidy.merge(bounds, on=["store_id", "item_id"], how="left", validate="many_to_one")
    tidy["price_status"] = np.select(
        [matched & tidy.sell_price.notna(), matched,
         tidy.first_price_week.isna(), tidy.wm_yr_wk.lt(tidy.first_price_week),
         tidy.wm_yr_wk.gt(tidy.last_price_week)],
        ["available", "source_price_missing", "no_price_history",
         "before_first_price_record", "after_last_price_record"],
        default="gap_in_price_records")
    tidy = tidy.drop(columns=["first_price_week", "last_price_week"])
    tidy["is_price_missing"] = tidy.sell_price.isna()
    tidy["split"] = np.where(tidy.day_number < CUTOFF, "train", "holdout")
    require_unique(tidy, ["item_id", "store_id", "d"], "tidy days")
    require_unique(tidy, ["item_id", "store_id", "date"], "tidy dates")
    if len(tidy) != len(selected) * len(days):
        raise ValueError("Unexpected number of tidy rows")
    if int(tidy.units_sold.sum()) != int(subset[days].to_numpy().sum()):
        raise ValueError("Unit totals changed during transformation")
    return tidy.sort_values(["store_id", "item_id", "day_number"]).reset_index(drop=True)


def render_report(report: dict) -> str:
    lines = ["# Phase 2 data quality report", "", f"Generated (UTC): {report['generated_utc']}",
             "", f"Store: **{report['store']}**. Selected products: **{report['products']}**.",
             "Selection: descending total units on d_1–d_1913; ties by ascending item_id.",
             "", "## Raw source inspection", "",
             "CSV has no native types. These are pandas-inferred types observed across all chunks, before cleaning.",
             "Full column names (including every daily column) and hashes are in data/exports/data_quality_report.json.", ""]
    for name, profile in report["sources"].items():
        lines += [f"### {name}", "", f"Rows: {profile['rows']:,}; columns: {profile['column_count']}.", "",
                  "| Column or group | Inferred types |", "| --- | --- |"]
        lines += [f"| {col} | {', '.join(types)} |" for col, types in profile["inferred_dtypes"].items()]
        lines += ["", f"Raw missing values (nonzero columns): `{json.dumps(profile['missing_by_column_nonzero'], sort_keys=True)}`", ""]
    lines += ["## Output checks", "", "| Check | Result |", "| --- | --- |",
              "| Unique item-store-day and item-store-date | PASS |",
              "| Calendar/price joins are many-to-one | PASS |",
              "| Calendar coverage for all sales days | PASS |",
              "| Sales present, finite, whole and nonnegative | PASS |",
              "| Observed prices finite and positive | PASS |",
              "| Sales units conserved during joins | PASS |",
              "| Raw SHA-256 before and after ingestion | Unchanged |", ""]
    for split, stats in report["outputs"].items():
        lines += [f"### {split}", "", f"Rows: **{stats['rows']:,}**; dates: {stats['date_min']} to {stats['date_max']}; days: {stats['day_min']}–{stats['day_max']}.",
                  f"Missing-price rows with positive sales: **{stats['missing_price_positive_sales']:,}**.",
                  "", "Price status counts:", ""]
        lines += [f"- {k}: {v:,}" for k, v in stats["price_status_counts"].items()]
        lines += ["", "Missing values by column (nonzero only):", "",
                  f"`{json.dumps(stats['missing_by_column_nonzero'], sort_keys=True)}`", ""]
    lines += ["## Interpretation and limits", "",
              "- Missing prices remain null; no forward fill, backfill, zero fill, or dropped sales rows. `price_status` separates absent weekly records from null prices in matching source records.",
              "- Before/after coverage and internal gaps describe the available price records. They do not prove product launch, discontinuation, stockout, or missing demand. Coverage status uses full source price history for auditing only; exclude it from future model inputs.",
              "- Blank event fields remain null and are consistent with no event recorded in that calendar slot. They are not failed joins. No other nulls are silently replaced; counts above show any retained missing values.",
              "- Zero unit sales are retained. They cannot distinguish no demand from unavailable stock. No transaction-level revenue, stockout rate, or inventory savings is inferred.",
              "- Holdout sales d_1914–d_1941 are saved separately and never used for product selection or training. No model was trained. Holdout quality counts are descriptive checks only.",
              "- Historical weekly prices are not automatically known at forecast time. A later model must use only prices and calendar information available at its forecast origin.",
              "- Top-volume products in one store are a deliberately biased learning subset, not a representative retail sample.",
              "- Source filenames match M5 files; original download provenance and license have not been independently verified. Confirm source and redistribution terms before sharing data.", "",
              "## Runtime", "", f"Python: {report['python_version']}", "",
              f"Packages: `{json.dumps(report['package_versions'], sort_keys=True)}`", ""]
    return "\n".join(lines)


def run(raw_dir: Path, output_dir: Path, report_path: Path, store: str, products: int) -> dict:
    before = {f: sha256(raw_dir / f) for f in FILES}
    print("Inspecting sales and selecting historical products...", flush=True)
    sales, sales_profile = read_filtered(raw_dir / FILES[0], lambda c: c.store_id.eq(store))
    if day_columns(sales) != [f"d_{i}" for i in range(1, 1942)]:
        raise ValueError("Expected exactly d_1 through d_1941 in evaluation sales")
    selected = select_products(sales, store, products)
    calendar, calendar_profile = read_filtered(raw_dir / FILES[1], lambda c: pd.Series(True, index=c.index))
    print("Inspecting and filtering prices...", flush=True)
    prices, prices_profile = read_filtered(raw_dir / FILES[2],
        lambda c: c.store_id.eq(store) & c.item_id.isin(selected.item_id))
    tidy = build_tidy(sales, selected, calendar, prices)
    after = {f: sha256(raw_dir / f) for f in FILES}
    if before != after:
        raise ValueError("Raw source hashes changed during ingestion")
    report = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "store": store, "products": products, "selection_cutoff_exclusive": "d_1914",
        "raw_sha256_before": before, "raw_sha256_after": after,
        "sources": dict(zip(FILES, [sales_profile, calendar_profile, prices_profile])),
        "python_version": sys.version.split()[0],
        "package_versions": {name: version(name) for name in
                             ["pandas", "numpy", "pyarrow", "duckdb", "scikit-learn", "streamlit", "pytest"]},
        "outputs": {},
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for split in ["train", "holdout"]:
        frame = tidy.loc[tidy.split.eq(split)].copy()
        destination = output_dir / f"sales_{split}.parquet"
        frame.to_parquet(destination, engine="pyarrow", index=False)
        # Check actual serialized contents, not just the in-memory dataframe.
        pd.testing.assert_frame_equal(frame.reset_index(drop=True), pd.read_parquet(destination))
        report["outputs"][split] = {
            "rows": len(frame), "date_min": str(frame.date.min().date()),
            "date_max": str(frame.date.max().date()), "day_min": int(frame.day_number.min()),
            "day_max": int(frame.day_number.max()),
            "missing_price_positive_sales": int((frame.is_price_missing & frame.units_sold.gt(0)).sum()),
            "price_status_counts": {k: int(v) for k, v in frame.price_status.value_counts().items()},
            "missing_by_column_nonzero": {k: int(v) for k, v in frame.isna().sum().items() if v},
            "dtypes": frame.dtypes.astype(str).to_dict(), "file_sha256": sha256(destination),
        }
        print(f"Saved {destination}: {len(frame):,} rows", flush=True)
    selected.to_csv(output_dir / "selected_products.csv", index=False)
    export_dir = output_dir.parent / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    (export_dir / "data_quality_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(render_report(report), encoding="utf-8")
    print(f"Quality report: {report_path}")
    print("Raw source hashes unchanged. No model was trained.")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--store", default="CA_1")
    parser.add_argument("--products", type=int, default=100)
    args = parser.parse_args()
    run(ROOT / "data/raw", ROOT / "data/processed", ROOT / "docs/data_quality_report.md",
        args.store, args.products)


if __name__ == "__main__":
    main()
