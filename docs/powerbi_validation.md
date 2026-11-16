# Phase 4 export and measure-reference validation

Generated UTC: 2026-11-15T13:11:14.361792+00:00

Passed 39 checks; inspected all 21 CSV exports.

This validates CSV data, schemas, relationships, and SQL/Python reference arithmetic. It does NOT execute DAX or Power Query and does NOT verify visuals, interactions, theme loading, or a PBIX. Desktop acceptance steps remain manual in powerbi_setup.md.

## Observed KPI references (no report filters)

| Reference | Actual |
| --- | --- |
| total_units | 2383118 |
| estimated_gross_sales_value | 4279610.52 |
| average_daily_units | 1245.749085206482 |
| weighted_average_selling_price | 1.795803027798036 |
| price_row_coverage_pct | 95.30527966544695 |
| price_unit_coverage_pct | 100.0 |
| rows | 191300 |
| missing_price_rows | 8981 |

## Category unit contribution

| cat_id | total_units | share (%) |
| --- | --- | --- |
| FOODS | 2137550 | 89.695517 |
| HOBBIES | 205431 | 8.620261 |
| HOUSEHOLD | 40137 | 1.684222 |

## Passed checks

- analytics/01_overall_summary: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/02_category_contribution: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/03_department_performance: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/04_product_performance: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/05_top_products: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/06_bottom_products: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/07_monthly_sales: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/08_month_over_month: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/09_weekday_patterns: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/10_daily_sales: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/11_rolling_trends: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/12_product_volatility: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/13_zero_sales_days: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/14_missing_price_coverage: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/15_weekly_price_profile: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- analytics/16_cumulative_contribution: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- bi/dim_date: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- bi/dim_product: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- bi/dim_store: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- bi/fact_sales: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- bi/fact_weekly_price: hash, exact headers/types, row count, duplicate-aware SQL reconciliation
- fact_sales: unique non-null key (item_id, store_id, date_key)
- dim_product: unique non-null key (item_id)
- dim_store: unique non-null key (store_id)
- dim_date: unique non-null key (date_key)
- Relationship dim_product.item_id -> fact_sales.item_id: no orphan keys
- Relationship dim_store.store_id -> fact_sales.store_id: no orphan keys
- Relationship dim_date.date_key -> fact_sales.date_key: no orphan keys
- Historical date range: contiguous, unique, training-only
- total_units: CSV measure reference agrees with SQL
- estimated_gross_sales_value: CSV measure reference agrees with SQL
- price_row_coverage_pct: CSV measure reference agrees with SQL
- price_unit_coverage_pct: CSV measure reference agrees with SQL
- category_contribution: CSV calculation agrees with existing SQL result
- product_ranks: CSV calculation agrees with existing SQL result
- bottom_ranks: CSV calculation agrees with existing SQL result
- weekday_trend: CSV calculation agrees with existing SQL result
- product_volatility: CSV calculation agrees with existing SQL result
- month_over_month: CSV calculation agrees with existing SQL result

All historical CSVs, the training Parquet, and DuckDB are read-only inputs. Raw files and holdout data are not loaded. No predictions or inventory outcomes were generated.
