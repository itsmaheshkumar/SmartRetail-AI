# Phase 2: ingestion and cleaning

## Purpose of each changed file

- `src/ingest.py` is the repeatable processing pipeline. Small functions separate historical selection, key validation, reshaping, joins, and reporting so each behavior can be tested.
- `src/__init__.py` makes the source folder importable. `python -m src.ingest` and `python -m pytest` both use the repository root as the import location without custom path changes.
- `tests/test_ingest.py` verifies selection independence from holdout sales, deterministic ties, wrong-store isolation, invalid units/prices, duplicate/missing keys, calendar coverage, missing-price reasons, zero-sales retention, Parquet serialization, and raw preservation. Synthetic fixtures exist only for tests, not as project findings.
- `docs/data_quality_report.md` is generated from observed input and output counts. It contains readable schema, missingness, validation outcomes, and runtime versions. It is a data-quality report, not a model evaluation.
- `data/exports/data_quality_report.json` contains detailed machine-readable profiles, all daily column names, raw/output hashes, output types, versions, and per-split counts. It is ignored by Git.
- `data/processed/selected_products.csv` records selected identifiers and `selection_units`, the sum of pre-holdout sales used for ranking. It supports auditing; it is not a model feature.
- `data/processed/sales_train.parquet` and `sales_holdout.parquet` contain the tidy cleaned rows. They are ignored by Git.
- `requirements.txt` adds PyArrow for Parquet and NumPy for explicit numeric checks. `src/verify_environment.py` now checks both imports. The installed versions used for the run are in the quality report; the requirements list is still not an exact lock file.
- `AGENTS.md`, `README.md`, business requirements, and KPI dictionary now reflect Phase 2 and the limitations of aggregated M5 data. Existing raw-data ignore rules remain in effect.

## Inputs and inspection

The pipeline reads the three CSV files from `data/raw/` without opening any raw file for writing. SHA-256 digests computed before and after ingestion must match. This detects changes during a run; it does not authenticate the original download. Original provenance/license confirmation is still pending.

CSV text has no native schema. Before implementation, the actual headers and sampled inferred types were inspected. Every production run also scans all rows in chunks and records inferred types across chunks and missing counts before transformations:

| File | Observed rows | Columns | Important inferred types |
| --- | ---: | --- | --- |
| sales_train_evaluation.csv | 30,490 | `id`, `item_id`, `dept_id`, `cat_id`, `store_id`, `state_id`, and `d_1` through `d_1941` (1,947 total) | Identifiers: strings; daily sales: int64 |
| calendar.csv | 1,969 | `date`, `wm_yr_wk`, `weekday`, `wday`, `month`, `year`, `d`, `event_name_1`, `event_type_1`, `event_name_2`, `event_type_2`, `snap_CA`, `snap_TX`, `snap_WI` | Date initially string; week/calendar/SNAP fields integers; other fields strings |
| sell_prices.csv | 6,841,121 | `store_id`, `item_id`, `wm_yr_wk`, `sell_price` | Identifiers: strings; week: int64; price: float64 |

Sales are read in 1,000-row chunks because the file is wide; other inputs use 200,000-row chunks. Profiling covers all source rows, while only the requested store's sales and selected item-store price records are retained. Calendar and relevant prices are validated as join dimensions; uniqueness/validity assertions on prices apply to retained records, not every unselected store-product pair.

## Transformation sequence and reasons

1. Validate that daily columns are exactly `d_1` through `d_1941`. Select store `CA_1` explicitly, without comparing holdout outcomes between stores.
2. Check item-store uniqueness and validate pre-holdout sales as present, finite, nonnegative whole units. Rank the store's products by total sales in `d_1` through `d_1913` only. Select 100, resolving ties by ascending item ID. A missing store, nonpositive requested count, or insufficient products fails explicitly.
3. Melt the chosen series' daily columns into one row per item-store-`d`. Retain the six identifiers. Rename the melted value to `units_sold` and derive integer `day_number` from `d`. Validate selected sales, including holdout, but never use holdout sales in the ranking.
4. Parse calendar `date` strictly as `%Y-%m-%d`. Require unique, non-null `d` and dates, and no missing non-event calendar values. Left join calendar on `d` with `many_to_one` validation. A sales day with no calendar match fails; extra future calendar dates are not added as sales rows.
5. Require non-null, unique price keys `(store_id, item_id, wm_yr_wk)`. Observed non-null prices must be finite and positive. Left join prices using all three keys with `many_to_one` validation. A left join retains zero-sales days and rows with no price record.
6. Retain null `sell_price` values and create `is_price_missing` and `price_status`. No prices are imputed. Null event names/types are preserved rather than converted to the string `"nan"` or to an invented event. No missing sales units are filled with zero.
7. Validate unique item-store-`d` and item-store-date keys, expected row count (products times daily columns), and total unit conservation through all joins. Sales values are int64, day numbers int32, dates timestamps, and prices float64; source calendar fields remain available.
8. Set `split` to `train` for day numbers below 1914 and `holdout` otherwise. Write separate PyArrow Parquet files with no dataframe index; read them back and compare all values and types. Write the selection manifest and quality reports only after input/hash validation. Reruns replace pipeline-generated outputs, so inspect the report's store/product settings when comparing runs.

The pipeline fails rather than silently deduplicating, coercing invalid units, dropping unmatched calendar rows, or inventing values. It does not trim out early zero-sales periods because price coverage does not prove product availability.

## Output columns

| Group | Columns | Purpose |
| --- | --- | --- |
| Series identifiers | `id`, `item_id`, `dept_id`, `cat_id`, `store_id`, `state_id` | Preserve original item/store hierarchy; `id` is a series ID, not a transaction ID |
| Daily sales | `d`, `day_number`, `date`, `units_sold` | Daily target, with zero sales preserved |
| Calendar attributes | `wm_yr_wk`, `weekday`, `wday`, `month`, `year`, `snap_CA`, `snap_TX`, `snap_WI` | Weekly price mapping and source calendar context; original `wday` convention retained |
| Event attributes | `event_name_1`, `event_type_1`, `event_name_2`, `event_type_2` | Optional source event slots, retaining blanks as null |
| Price | `sell_price` | Listed weekly price joined to daily observations; not a transaction receipt |
| Audit fields | `is_price_missing`, `price_status`, `split` | Explain missing values and maintain the historical/holdout boundary |

`price_status` is one of:

- `available`: a matching weekly price record with a value.
- `source_price_missing`: the weekly key matched but the source value was null.
- `before_first_price_record`: no match, and the week predates this item's first price key.
- `after_last_price_record`: no match, and the week follows its last price key.
- `gap_in_price_records`: no match between the first and last price keys.
- `no_price_history`: no price keys exist for the selected item-store.

Coverage classification uses the full supplied price history for data auditing only. Exclude this field from model features; it can reveal future coverage. No backfilled price or first-sale feature is created. Missing-price reasons indicate source-record coverage, not proven launch dates, discontinuation, or stockouts.

## Observed missing values and output sizes

The full raw sales and price files have no missing cells. Calendar blanks occur only in optional event fields. Output event nulls reflect those blanks, not join failures.

- Training: 191,300 rows, 2011-01-29 through 2016-04-24 (`d_1`–`d_1913`). There are 8,981 missing prices, all before the first recorded price week and all on zero-unit days.
- Holdout: 2,800 rows, 2016-04-25 through 2016-05-22 (`d_1914`–`d_1941`), with no missing prices.
- Other than prices and optional event fields, no output values are missing. Exact per-column counts and validation checks are in the generated quality report.

No training occurs in this phase. A later training script must read only `sales_train.parquet`, make its own chronological validation splits, and fit transforms inside those splits. Product selection uses the full pre-holdout period; any later backtest that needs selection unbiased to an earlier forecast origin must reselect using only data before that origin. Holdout prices must not be assumed known unless justified by the forecast scenario.

## Rerun in Windows PowerShell

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.ingest --store CA_1 --products 100
.\.venv\Scripts\python.exe -m pytest -q
```

The pipeline prints saved row counts and ends with `Raw source hashes unchanged. No model was trained.` Assertions or parsing failures return a nonzero process exit code and should be resolved before using outputs. Outputs are written sequentially, so a filesystem failure during writing can leave a partial run; successful completion and a current quality report are required before consumption.
