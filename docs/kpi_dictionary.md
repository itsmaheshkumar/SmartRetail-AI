# KPI dictionary (proposed definitions)

The SQL phase implements unit-sales and price-coverage measures described below. The earlier transaction and inventory definitions remain proposals unsupported by the M5 source. Never substitute unavailable fields with invented values.

**Source constraint:** the local M5 files contain aggregated daily unit sales and weekly listed prices, with no order IDs, transaction receipts, discounts, taxes, return details, costs, or inventory snapshots. Transaction count, average order value, and net sales cannot be calculated as defined below. Daily units are analyzed in the SQL phase. Multiplying units by a weekly price is an explicitly labeled estimate, not observed net sales. Ingestion quality counts in the data quality report are validation statistics, not calculated business KPIs.

## Implemented SQL measures

All measures refer to the selected training subset only. See [SQL definitions and run guide](sql_analytics.md) and [actual findings](sql_analytics_report.md).

| Measure | Implemented definition | Limits |
| --- | --- | --- |
| Total units | Sum of daily `units_sold`, including zero-sales and unpriced rows | Observed sales, not unconstrained demand or signed transaction net units |
| Estimated historical gross sales value | Sum of units × recorded weekly listed price, for priced rows only | Exact cents using decimal arithmetic; not profit, net sales, or observed receipts; all-unpriced groups return NULL |
| Price row coverage (%) | Priced item-store-days / all item-store-days × 100 | Unpriced zero-unit days reduce row coverage |
| Price unit coverage (%) | Units on priced rows / all units × 100 | NULL if total units is zero; unpriced units are separately exposed |
| Category unit share (%) | Category units / all selected units × 100 | Selected subset, not full catalog |
| Priced-value contribution (%) | Category estimated value / total estimated value × 100 | Only the priced portion; review coverage alongside shares |
| Units month-over-month (%) | (Current complete month units - previous complete month units) / previous units × 100 | Adjacent complete months only; zero denominators return NULL; not normalized for month length |
| Estimated value month-over-month (%) | Same formula for estimated value | Also requires complete price-row coverage in both months |
| Average weekday store units | Weekday units / distinct dates of that weekday, per store | Selected assortment; not a per-item average or causal effect |
| Daily-unit coefficient of variation | Population daily-unit standard deviation / mean daily units, per item-store | Includes zero days; zero means return NULL; not a forecasting score |

Unit counts, priced/unpriced units, and estimated values are additive across disjoint daily fact rows. Prices, ratios, growth rates, standard deviations, CV, rankings, and rolling averages are not additive. Recompute ratios from components under filters. Do not sum overlapping rolling windows or combine aggregate exports with daily facts as if they were independent observations.

## Sales measures

| Metric | Proposed definition | Required fields and decisions |
| --- | --- | --- |
| Net sales | Sum of valid line sales after discounts and returns, excluding tax where separable | Confirm source amount semantics, currency, return signs, and statuses; do not subtract discounts or returns twice |
| Net units sold | Sum of signed quantities across valid sales and returns | Confirm sign conventions and unit consistency |
| Sales transaction count | Distinct valid completed sales transaction IDs, excluding return-only transactions | Confirm globally unique transaction key; use store plus ID if necessary |
| Average order value | Net sales associated with the counted sales transactions / sales transaction count | Match numerator and denominator scope; separate unmatched historical returns; undefined when count is zero |
| Sales growth (%) | (Current-period net sales - comparable prior-period net sales) / prior-period net sales * 100 | Use complete, comparable periods; report undefined for a zero or negative prior-period baseline |
| Product sales share (%) | Product net sales / net sales for the same selected population * 100 | Keep dates, stores, currency, and filters consistent; report undefined for a zero total and flag negative totals |

Show each metric's date range, filters, currency or units, and aggregation level. Do not combine currencies without an explicit conversion policy. Ratios must be calculated from their summed components rather than by averaging row-level ratios.

## Forecast evaluation (future phase)

| Metric | Proposed definition | Interpretation and limitations |
| --- | --- | --- |
| MAE | Mean of absolute differences between actual and predicted target values | In target units; calculate only on unseen chronological evaluation periods |
| WAPE (%) | Sum of absolute forecast errors / sum of actual target values * 100 | Only use with nonnegative actuals and a positive actual total; otherwise report undefined and choose a suitable alternative |
| Forecast bias | Mean of (prediction - actual) | Positive values mean overprediction; report target units and evaluate at the agreed grain |

Record target, horizon, training cutoff, evaluation dates, aggregation, and baseline alongside any future score. Actual sales and unconstrained demand are distinct targets. Returns and negative net sales may require a separate modeling policy. No metric alone proves inventory savings.

## Inventory planning (conditional on data availability)

| Metric | Proposed definition | Required fields and limitations |
| --- | --- | --- |
| Days of stock cover | Usable on-hand units / expected average daily demand | Same product, location, and units; undefined for zero daily demand; document forecast window |
| Reorder point | Expected demand during replenishment lead time + safety stock | Requires documented lead time and a justified safety-stock method; lead-time units must match demand frequency |
| Inventory position | Usable on-hand units + confirmed on-order units - backordered units | Requires consistent stock snapshot timing and reliable open-order and backorder records |

These inventory definitions describe planning methods only. Until supporting data exists, do not label a product as an observed stockout, compute an observed service level, or claim inventory improvements.
