# Phase 2 data quality report

Generated (UTC): 2026-11-14T17:48:46.356355+00:00

Store: **CA_1**. Selected products: **100**.
Selection: descending total units on d_1–d_1913; ties by ascending item_id.

## Raw source inspection

CSV has no native types. These are pandas-inferred types observed across all chunks, before cleaning.
Full column names (including every daily column) and hashes are in data/exports/data_quality_report.json.

### sales_train_evaluation.csv

Rows: 30,490; columns: 1947.

| Column or group | Inferred types |
| --- | --- |
| id | str |
| item_id | str |
| dept_id | str |
| cat_id | str |
| store_id | str |
| state_id | str |
| d_1..d_1941 | int64 |

Raw missing values (nonzero columns): `{}`

### calendar.csv

Rows: 1,969; columns: 14.

| Column or group | Inferred types |
| --- | --- |
| date | str |
| wm_yr_wk | int64 |
| weekday | str |
| wday | int64 |
| month | int64 |
| year | int64 |
| d | str |
| event_name_1 | str |
| event_type_1 | str |
| event_name_2 | str |
| event_type_2 | str |
| snap_CA | int64 |
| snap_TX | int64 |
| snap_WI | int64 |

Raw missing values (nonzero columns): `{"event_name_1": 1807, "event_name_2": 1964, "event_type_1": 1807, "event_type_2": 1964}`

### sell_prices.csv

Rows: 6,841,121; columns: 4.

| Column or group | Inferred types |
| --- | --- |
| store_id | str |
| item_id | str |
| wm_yr_wk | int64 |
| sell_price | float64 |

Raw missing values (nonzero columns): `{}`

## Output checks

| Check | Result |
| --- | --- |
| Unique item-store-day and item-store-date | PASS |
| Calendar/price joins are many-to-one | PASS |
| Calendar coverage for all sales days | PASS |
| Sales present, finite, whole and nonnegative | PASS |
| Observed prices finite and positive | PASS |
| Sales units conserved during joins | PASS |
| Raw SHA-256 before and after ingestion | Unchanged |

### train

Rows: **191,300**; dates: 2011-01-29 to 2016-04-24; days: 1–1913.
Missing-price rows with positive sales: **0**.

Price status counts:

- available: 182,319
- before_first_price_record: 8,981

Missing values by column (nonzero only):

`{"event_name_1": 175900, "event_name_2": 190900, "event_type_1": 175900, "event_type_2": 190900, "sell_price": 8981}`

### holdout

Rows: **2,800**; dates: 2016-04-25 to 2016-05-22; days: 1914–1941.
Missing-price rows with positive sales: **0**.

Price status counts:

- available: 2,800

Missing values by column (nonzero only):

`{"event_name_1": 2400, "event_name_2": 2800, "event_type_1": 2400, "event_type_2": 2800}`

## Interpretation and limits

- Missing prices remain null; no forward fill, backfill, zero fill, or dropped sales rows. `price_status` separates absent weekly records from null prices in matching source records.
- Before/after coverage and internal gaps describe the available price records. They do not prove product launch, discontinuation, stockout, or missing demand. Coverage status uses full source price history for auditing only; exclude it from future model inputs.
- Blank event fields remain null and are consistent with no event recorded in that calendar slot. They are not failed joins. No other nulls are silently replaced; counts above show any retained missing values.
- Zero unit sales are retained. They cannot distinguish no demand from unavailable stock. No transaction-level revenue, stockout rate, or inventory savings is inferred.
- Holdout sales d_1914–d_1941 are saved separately and never used for product selection or training. No model was trained. Holdout quality counts are descriptive checks only.
- Historical weekly prices are not automatically known at forecast time. A later model must use only prices and calendar information available at its forecast origin.
- Top-volume products in one store are a deliberately biased learning subset, not a representative retail sample.
- Source filenames match M5 files; original download provenance and license have not been independently verified. Confirm source and redistribution terms before sharing data.

## Runtime

Python: 3.12.10

Packages: `{"duckdb": "2.0.0", "numpy": "2.5.4", "pandas": "3.1.1", "pyarrow": "26.0.1", "pytest": "9.2.0", "scikit-learn": "1.9.1", "streamlit": "1.67.0"}`
