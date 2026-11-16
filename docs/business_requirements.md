# Business requirements

## Purpose and current status

SmartRetail AI is a portfolio project exploring how retail sales analysis, demand forecasting, and inventory planning can support business decisions. This document describes proposed requirements, not results from an operating retailer.

Phase 1 established the repository and environment verification. Phase 2 added ingestion and cleaning of the local `sales_train_evaluation.csv`, `calendar.csv`, and `sell_prices.csv` files, documented in [data_transformations.md](data_transformations.md). The SQL phase adds a training-only DuckDB warehouse, 16 business queries, reconciliation tests, and BI-ready exports, documented in [sql_analytics.md](sql_analytics.md). Model training, dashboards, application development, and claims of business improvement remain outside this phase.

Phase 4 prepares a Power BI model, measures, and three-page report specification using only the existing exports. See [powerbi_setup.md](powerbi_setup.md). The actual PBIX must still be assembled and verified in Desktop; the third page is a forecasting/inventory placeholder. No historical data is changed and no predictions are generated.

The observed source grain is one item-store series with daily unit counts, plus daily calendar information and weekly prices. It is not transaction-line data. Order counts, average order value, net sales after discounts/returns, and inventory availability cannot be established from these files.

## Intended users and questions

| Intended user | Proposed question | Potential decision |
| --- | --- | --- |
| Business analyst | How do sales vary over time, products, and stores? | Identify segments for investigation |
| Retail manager | Which products contribute the most sales? | Review assortment and promotional priorities |
| Inventory planner | What might future sales look like? | Compare replenishment scenarios |
| Inventory planner | Which products might be understocked or overstocked? | Review stock levels if reliable inventory data is available |

## Data requirements to validate in a later phase

- Select a real, legally usable dataset and document its source and license.
- Establish the grain: ideally one transaction line with a stable key, transaction date, product, store, quantity, and sales amount or unit price. Actual available fields may require revising scope.
- Confirm currency, time zone, units, date range, cancellations, returns, discounts, tax treatment, and duplicate handling.
- Check missing values, invalid dates, duplicate keys, coverage gaps, and whether absent rows mean zero sales or missing reporting.
- Inventory planning requires reliable on-hand stock, supplier lead time, and replenishment assumptions. Do not claim observed stockouts or inventory savings without supporting data.
- Sales can understate demand when stock is unavailable. Forecast outputs must identify whether the target is observed sales or demand supported by additional data.

## Deliverable roadmap

1. A documented data-quality review and reproducible preparation pipeline (implemented in Phase 2).
2. DuckDB SQL answering agreed business questions using validated KPI definitions (implemented in the SQL phase).
3. A Power BI dashboard whose totals reconcile with the analytical outputs.
4. Forecasting compared with a simple baseline using chronological holdouts and leakage-safe features.
5. Inventory scenarios with explicit assumptions and a Streamlit interface, if available data supports them.

Items 3 through 5 remain planning items. None of these deliverables implies a claim of business improvement or forecasting performance.

## Foundation acceptance criteria

- The requested folders and documentation exist.
- The PowerShell setup instructions isolate dependencies in `.venv`.
- The verification script checks Python, declared Python dependencies, and required directories; it returns a nonzero exit code for failures.
- Raw data and generated artifacts are excluded from Git by default.
- No model, dashboard, fabricated data, or business result is created.

## Questions to resolve before analysis

- Phase 2 uses M5-shaped local files, store CA_1, and 100 products ranked only by d_1 through d_1913 units. Raw download provenance and license still need confirmation.
- Transaction statuses and return policies are unavailable in these aggregated unit-sales files. Which proposed KPIs should be removed or redefined for this source?
- What sales target, aggregation grain, forecast horizon, and refresh cadence support the business decision?
- Is inventory and lead-time data available, or must inventory work be limited to clearly labeled scenarios?
- Which evaluation metrics and business acceptance criteria are appropriate? No accuracy or savings targets have been claimed.
