# SQL analytics and BI export guide

## Scope and file purposes

This phase reads only `data/processed/sales_train.parquet`. The build checks its SHA-256 against the Phase 2 quality report before loading it. It never reads the holdout Parquet or raw CSV files, and it does not train a model. If ingestion is rerun, rebuild the warehouse so its snapshot matches the current subset.

| File | Purpose |
| --- | --- |
| `src/analytics.py` | Runs SQL in order, validates the build, exports and reads back files, publishes the database, and supports individual query/check commands |
| `sql/00_validate_source.sql` | Rejects duplicate daily records, invalid values, future/holdout rows, inconsistent attributes, conflicting weekly prices, and incomplete daily grids |
| `sql/01_schema.sql` | Defines typed tables with primary keys, foreign keys, and checks |
| `sql/02_load.sql` | Extracts consistent dimensions and loads daily facts and unique weekly prices |
| `sql/03_semantic_views.sql` | Joins the grains safely and calculates nullable estimated value and coverage components |
| `sql/queries/01_*.sql` through `16_*.sql` | Define the 16 business query views listed below |
| `sql/04_reconcile.sql` | Compares warehouse rows, units, values, coverage, and summary totals with the input |
| `tests/test_analytics.py` | Uses clearly synthetic temporary data to check SQL logic, constraints, null handling, reconciliations, exports, and failure behavior |
| `docs/sql_analytics_report.md` | Generated observed findings for the real selected training subset |
| `data/exports/analytics_manifest.json` | Machine-readable checks, source/database/export hashes, schemas, and row counts |

DuckDB runs locally in Python, so no separate database server or SQL command-line installation is required. No new dependency was needed in this phase. SQL is kept in `.sql` files so it can be read and reviewed independently of the orchestration code.

## Keys, grain, and relationships

| Table | Grain / primary key | Relationships and measures |
| --- | --- | --- |
| `dim_product` | One row per `item_id` | Department and category must be consistent for each item |
| `dim_store` | One row per `store_id` | State must be consistent for each store |
| `dim_date` | One row per `date_key` (M5 day number) | `d` and `calendar_date` are also unique; contains week, calendar, event, and SNAP fields |
| `fact_sales` (database) | One item-store-day: `(item_id, store_id, date_key)` | Foreign keys to all three dimensions; daily units and audit price status |
| `fact_weekly_price` | One item-store-week: `(item_id, store_id, wm_yr_wk)` | Foreign keys to product and store; nullable weekly listed price, not additive |
| `bi_fact_sales` (database view; exported as `bi/fact_sales`) | Same daily key as `fact_sales` | Adds the exactly matched weekly price, nullable estimated value, coverage flags, and priced/unpriced units |

Natural item/store IDs avoid unnecessary surrogate mappings for this static M5 snapshot. The integer date key is the original day number, not a transaction identifier or `YYYYMMDD` date. These are snapshot dimensions; slowly changing historical attributes are outside this dataset's scope.

In Power BI, import `bi/dim_product`, `bi/dim_store`, `bi/dim_date`, and `bi/fact_sales` using **one** format, CSV or Parquet. Create these single-direction, one-to-many relationships:

- `dim_product.item_id` → `fact_sales.item_id`
- `dim_store.store_id` → `fact_sales.store_id`
- `dim_date.date_key` → `fact_sales.date_key`

Use date type for `calendar_date`, whole numbers for keys and counts, and fixed decimal for price/value when importing CSV. The manifest records the intended types. Sort weekday names by `iso_weekday` (Monday = 1); `source_wday` preserves M5's Saturday = 1 convention. Mark `dim_date` as the date table using `calendar_date`.

The separately exported weekly price table is for price analysis. If used, relate product/store dimensions to it independently. Do not connect it to daily facts on week alone or create a many-to-many relationship through `dim_date.wm_yr_wk`. Use the already joined daily price and value for daily sales reporting. The 16 aggregate exports are alternate report extracts, not additional fact rows to append or join to the daily fact without considering their grains.

## Handling the weekly price grain

The processed data repeats each weekly listed price across daily rows. Before extracting weekly records, SQL checks each item-store-week for multiple distinct values **and** mixtures of null and non-null prices. Both are errors. Only after these checks does `MAX(sell_price)` collapse consistent repeated daily copies; it is not used to resolve conflicting prices. A unique composite key prevents multiple weekly records.

The semantic view joins daily facts to dates, then to weekly prices on **item, store, and week**. A left join preserves daily observations with missing prices. Both a row-count check and row-level reconciliation ensure this join does not multiply facts. The weekly table includes all observed training weeks, including null-price weeks; it is not a full copy of all raw future price records.

Observed M5 prices have two decimal places. `DECIMAL(12,2)` preserves cents and avoids floating-point accumulation in units × price and sums. Nonpositive, nonfinite, out-of-range, or sub-cent source prices fail validation rather than being rounded silently. Decimal estimated values retain cents in the database and exports; analytical ratios/averages use floating point. Product and store attributes must be consistent before `DISTINCT` extracts dimensions.

## Measures and interpretation

- **Total units:** sum of all unit observations, including days without prices. Zero-sales days stay in the data.
- **Estimated historical gross sales value:** sum of `units_sold * sell_price` for rows with recorded prices. Unpriced rows have NULL value, including zero-unit unpriced rows. SQL `SUM` skips nulls and returns NULL if every row in the group is unpriced. This measure is not profit, observed net sales, or actual receipts; costs, discounts, returns, taxes, and order IDs are unavailable.
- **Price row coverage:** priced item-store-days / all item-store-days × 100. Unit coverage is priced units / all units × 100; zero-unit groups have undefined (NULL) unit coverage. Missing prices are never filled. Priced plus unpriced units must reconcile to total units.
- **Category contribution:** category units / all selected units. Priced-value contribution uses the priced portion of value as denominator and is accompanied by coverage. It is not an estimate of full-catalog share.
- **Top/bottom products:** ranked by historical units, per store, with item ID as a deterministic tie breaker. Bottom products are only the bottom of the preselected high-volume subset.
- **Month-over-month units:** current/prior monthly totals, restricted to adjacent **complete** calendar months and nonzero prior units. January 2011 and April 2016 are partial and growth involving them is suppressed. These are total-month changes, not changes normalized for month length.
- **Month-over-month estimated value:** additionally requires zero unpriced rows in both months. This conservative rule avoids comparing differently covered values.
- **Weekday averages:** store-assortment units divided by distinct observed dates of that weekday, not by fact row count. This normalizes weekday exposure, not product lifecycle or assortment effects.
- **Product volatility:** population daily-unit standard deviation and coefficient of variation (standard deviation / mean), including zeros. Zero means yield NULL CV. The CV ≥ 1 label is a descriptive threshold, not a validated risk rating or model metric.
- **Rolling trends:** trailing 28 rows of a contiguous daily store series, current and prior days only. `window_days` exposes shorter initial windows.
- **Weekly price profile:** unweighted average of observed weekly prices, plus observed/priced/unpriced week counts. Never sum prices or average their daily repeated copies to claim a weekly average.
- **Cumulative units:** descending product units, including the item that crosses 80% in the leading segment. This is descriptive assortment concentration.

Amounts remain in source price units; currency provenance has not been independently verified. Findings are historical associations for one store and a biased high-volume subset, not causal effects or chain-wide results. Coverage flags inherited from ingestion are for auditing, not automatically safe model features. No holdout sales influence these queries.

## Run order in Windows PowerShell

From the project root, with the existing environment and Phase 2 outputs:

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m src.analytics build
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe -m pytest -q
```

Actual validation for this implementation: `49 passed in 14.24s`, with no warnings. The production build and separate `check` each passed 28 SQL checks. The build exported 21 tables in two formats, giving 42 validated CSV/Parquet files.

`build` runs source checks, schema, load, semantic views, the 16 query definitions in numeric order, and reconciliation. The business queries precede `04_reconcile.sql` because reconciliation references their summaries. Setup SQL files require the `input_sales` temporary table registered by the runner; running the entire sequence through the runner avoids path-dependent manual setup. There are no SQL template substitutions or shell command interpolation.

`check` reloads the current training input into a temporary table and reruns source validation and reconciliation against the persisted warehouse. `query` and `check` both reject a warehouse whose recorded source hash differs from the current training file. `check` verifies the database; export read-back validation runs during `build`, and exported file hashes allow later integrity checks against the manifest.

To regenerate the source first, run the existing pipeline before the build:

```powershell
.\.venv\Scripts\python.exe -m src.ingest --store CA_1 --products 100
.\.venv\Scripts\python.exe -m src.analytics build
```

The build writes a new database and exports in a temporary build directory. It publishes them only after SQL checks and export read-backs pass, leaving the old published outputs intact on a validation failure. Publishing several files is not a single filesystem transaction: interruption, permissions, or a locked database during publication can leave mixed files. Close database viewers, wait for successful completion and a new manifest, and rerun after a publication failure. It only replaces its named generated files and does not delete unrelated files.

## Run each business query

After `build`, use `python -m src.analytics query --name NAME` with the virtual-environment interpreter. Each command selects the matching live SQL view; the view executes the query logic against the stored warehouse. CSV and Parquet results from the latest build are also in `data/exports/analytics/NAME.*`. Row order is deterministic by all columns for exports and command display; use explicit rank/date fields for report sorting.

| SQL filename / NAME | Business question | SQL techniques |
| --- | --- | --- |
| `01_overall_summary` | Total units, priced value, and coverage | Aggregates, conditional counts |
| `02_category_contribution` | Category unit/value contribution | JOIN, GROUP BY, CTE, window sums |
| `03_department_performance` | Department contribution within categories | GROUP BY |
| `04_product_performance` | Product-store units, average daily units, value, coverage | GROUP BY |
| `05_top_products` | Ten highest-unit products per store | CTE, ROW_NUMBER |
| `06_bottom_products` | Ten lowest-unit products within the subset | CTE, ROW_NUMBER |
| `07_monthly_sales` | Monthly totals with month-completeness flags | GROUP BY, date functions |
| `08_month_over_month` | Comparable full-month changes | CTE, LAG, CASE WHEN |
| `09_weekday_patterns` | Weekday volume normalized by observed days | GROUP BY, distinct counts |
| `10_daily_sales` | Daily store-assortment series | GROUP BY |
| `11_rolling_trends` | Trailing four-week activity | Explicit ROWS window frame |
| `12_product_volatility` | Relative daily-unit variability | JOIN, CTE, CASE WHEN, STDDEV_POP |
| `13_zero_sales_days` | Products with zero-sales days | GROUP BY, HAVING |
| `14_missing_price_coverage` | Products with incomplete pricing | GROUP BY, HAVING |
| `15_weekly_price_profile` | Price range and variation at weekly grain | JOIN, GROUP BY |
| `16_cumulative_contribution` | Product unit concentration | CTE, window sums, CASE WHEN |

For example:

```powershell
.\.venv\Scripts\python.exe -m src.analytics query --name 01_overall_summary
.\.venv\Scripts\python.exe -m src.analytics query --name 08_month_over_month
.\.venv\Scripts\python.exe -m src.analytics query --name 12_product_volatility
.\.venv\Scripts\python.exe -m src.analytics --help
```

For direct SQL exploration from a DuckDB connection, run `SELECT * FROM report_08_month_over_month ORDER BY store_id, month_start;`, substituting any report name above. The persistent database is `data/processed/smartretail.duckdb`; `input_sales` is deliberately temporary and not available in a fresh connection until the runner loads it.

## Exports and validation

The generated outputs are ignored by the existing Git rules:

- `data/processed/smartretail.duckdb`: warehouse snapshot with constrained tables, 16 query views, and source metadata.
- `data/exports/bi/`: five tables in both CSV and Parquet: three dimensions, enriched daily `fact_sales`, and separate `fact_weekly_price`.
- `data/exports/analytics/`: 16 query result tables in both formats.
- `data/exports/analytics_manifest.json`: source/database fingerprints, all check outcomes, and per-export column types, counts, and hashes.
- `docs/sql_analytics_report.md`: readable actual findings and interpretation limits. It contains aggregate findings only, not raw data.

Every export is read back with its intended schema and compared to its source relation using `EXCEPT ALL` in both directions. This checks values, nulls, row counts, and duplicate multiplicities, not just successful file creation. CSV has no embedded types; read-back uses the manifest's intended SQL schema, while Parquet retains types in the file.

Tests exercise multi-store price separation, uniqueness and foreign keys, exact decimal totals, positive-unit missing prices, all-unpriced NULL groups, category/month/weekday/product reconciliation, rank order, incomplete months, zero denominators, daily normalization, CV, trailing windows, corrupt-source rejection, persisted exports, and preservation of an earlier successful build on validation failure. All fixture data stays inside pytest temporary directories. The real-data `build` and `check` commands supply the separate validation of the actual local dataset.
