# SmartRetail AI: from sales analysis to replenishment decisions

[Source repository](https://github.com/itsmaheshkumar/SmartRetail-AI) · [Live synthetic demonstration](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/) · [Resume summary](resume_project.md)

The supplied live URL returned an HTTP 200 Streamlit page during Phase 8C verification. This verifies reachability, not browser-rendered charts or an availability SLA. The owner reports successful deployment; the public demo uses independent synthetic data. All business findings below concern the **separate offline Walmart M5 case study**, not the online toy forecasts.

## 1. Executive summary

SmartRetail AI connects sales reporting, demand forecasting and hypothetical inventory decisions in one reproducible portfolio workflow. The offline case study analyzes **191,300 daily records for 100 products at store CA_1**, totaling **2,383,118 units** and **4,279,610.52 estimated historical gross sales value** in source price units.

A global LightGBM model reduced final-holdout WAPE from **50.072659%** to **39.236115%**, a **21.64% relative reduction**. Yet a replenishment simulation using its forecasts produced **6,330 shortage units**, compared with **5,645** for the seasonal-naive policy, under identical hypothetical inventory assumptions. This finding shows why a useful business evaluation must go beyond a forecasting score.

This is a project demonstrating analytical and engineering skills, not paid Walmart work, a production deployment of its model, or proof of actual cost savings. Original datasets, trained artifacts and PBIX files remain private.

## 2. Business objectives

- Explain sales concentration, product performance, seasonality and missing-price coverage for a clearly scoped cohort.
- Compare a simple repeat-week baseline with a leakage-safe model on exactly the same 28-day targets.
- Translate forecasts into understandable reorder decisions and evaluate service/cost trade-offs under stated assumptions.
- Provide Power BI reporting definitions and an interactive Streamlit experience for stakeholders.
- Make metric definitions, data lineage and validation limits visible so a reviewer can challenge the conclusions.

For a Data Analyst, the work demonstrates cleaning, SQL, KPI reconciliation and visualization. For a Business Analyst, it demonstrates problem framing, assumptions, acceptance criteria, business trade-offs and decision communication.

## 3. Data preparation

The source filenames and schema match the Walmart M5 competition: daily unit-sales history, calendar attributes and weekly listed prices. Actual download provenance and redistribution permission remain unconfirmed; see [the licensing review](data_licensing.md). Public demo inputs are independently generated formulas rather than masked, resampled or transformed Walmart rows.

The historical cohort contains the top 100 products at CA_1 ranked using sales before **d_1914** only. This is a high-volume selected cohort, not a random sample of Walmart's assortment. The processing pipeline inspects source types, preserves raw CSVs, melts daily columns into tidy item-store-date records and keeps daily zeros.

Calendar joins use `d`. Price joins use `(store_id, item_id, wm_yr_wk)`. Duplicate daily facts and conflicting weekly prices are rejected. Missing prices remain null rather than being filled. Training ends at **d_1913 / 2016-04-24**; final holdout actuals **d_1914–d_1941 / 2016-04-25–2016-05-22** are saved separately.

The validated training table contains **191,300 rows = 100 × 1,913 days**. The holdout has **2,800 rows = 100 × 28 days**. Parquet outputs and source fingerprints support reproducibility. [Detailed transformations](data_transformations.md)

## 4. Exploratory analysis and SQL

DuckDB serves a validated star schema: `fact_sales`, `dim_product`, `dim_store` and `dim_date`. Sixteen business queries use joins, grouped aggregates, HAVING, conditional expressions, CTEs and window functions. Analyses include category/department contribution, top/bottom products, complete-month growth, weekday exposure, rolling trends, demand volatility and missing-price coverage.

Total historical units reconcile to **2,383,118**. Estimated historical gross sales value is **4,279,610.52**, calculated only where listed price exists. Price row coverage is **95.31%**, while unit coverage is **100%** because the missing-price rows in this cohort have zero sales. This does not justify filling missing prices or treating price availability as a forecast input.

The value is **not profit, net sales or transaction receipts**. No currency symbol is assumed. Foods account for **89.70%** of units in the selected cohort; this does not establish Walmart-wide category contribution. [SQL methodology](sql_analytics.md) · [Observed SQL findings](sql_analytics_report.md)

Power BI reporting uses shared dimensions and separates historical, forecast and inventory facts. The padded date dimension keeps holdout dates accessible. Relationships avoid direct fact-to-fact joins, and inventory alternatives do not duplicate the demand denominator. Desktop DAX/visual acceptance remains a separate manual check; Python tests do not prove a PBIX renders correctly.

## 5. Demand forecasting methodology

The seasonal-naive baseline repeats the last seven known daily sales values through the 28-day horizon. The global LightGBM model shares information across products through categorical identifiers and historical/calendar features:

- Lagged sales at 7, 14 and 28 days.
- Rolling means and population standard deviations over 7, 14 and 28 days, shifted to exclude target-day sales.
- Item/store identifiers and known calendar fields, including weekday, month and day of year.

There are 18 features. Full-window requirements omit the first 28 targets, leaving **188,500 eligible rows** for final fitting. No future listed price or full-history coverage flag enters prediction features.

The model forecasts recursively: earlier predicted values enter the history buffer for later horizon days. It never uses actual future holdout demand to construct these features. Negative predictions are clamped to zero and remain floating-point expected quantities, not rounded transaction counts.

Two predeclared LightGBM candidates are compared using the same three chronological 28-day rolling-origin folds as the baseline, all inside training history. Pooled validation MAE selects the candidate. The selected model is refitted, predictions are finalized, then holdout actuals are joined in a separate evaluation step. There is no holdout-driven parameter search or retry-to-win loop. [Full methodology](lightgbm_methodology.md)

## 6. Validation and model results

| Final holdout metric | Seasonal naive | LightGBM |
| --- | ---: | ---: |
| Evaluated product-days | 2,800 | 2,800 |
| MAE, units/product-day | 5.783929 | 4.532192 |
| WAPE | 50.072659% | 39.236115% |
| Mean signed bias, prediction − actual | -0.781071 | -1.574808 |
| Predicted units | 30,156.00 | 27,933.54 |
| Observed units | 32,343 | 32,343 |

MAE is `mean(abs(prediction − actual))`. WAPE is `sum(abs(prediction − actual)) / sum(actual) × 100`; it is undefined when observed units total zero. Mean signed bias is `mean(prediction − actual)`; negative means underforecasting. Item-day errors are computed before aggregation so offsetting product errors do not cancel.

Relative WAPE reduction is **21.641638%**, rounded to **21.64%**; the absolute reduction is **10.836544 percentage points**. These are distinct descriptions, not a claim that the model is "79% accurate." Lower WAPE did not eliminate stronger negative bias.

The working tree's current automated outcomes, source reconciliation and hosted-link verification limits are recorded in [portfolio validation](portfolio_validation.md). No new model fitting or production-artifact regeneration is needed to review the saved results.

## 7. Inventory decision support

The **illustrative_weekly_review** scenario is a fixed periodic-review, lost-sales simulation. Generic inputs are 100 initial units/item, lead time 3 days, review every 7 days, safety stock 10, MOQ 12 and pack size 6, with documented product overrides and an initial PO. Holding/shortage/ordering rates are arbitrary hypothetical CU. Both policies use identical starting assumptions.

Protection period = lead + review. Target position = forecast over that period + safety stock. Reorder shortfall = max(0, target − effective inventory position), then apply MOQ/pack rounding for positive orders. Late POs stay in the pipeline but do not suppress an order for a protection interval they cannot serve.

Scheduled arrivals occur before the review. The review uses frozen forecasts and the current inventory state; only afterward does that day's observed sales proxy consume stock. Earlier observed demand can change later stock balances, but future actuals cannot enter today's ordering decision. Inventory, PO, fulfillment and cost conservation are checked daily.

| Hypothetical result | Seasonal-naive-driven | LightGBM-driven |
| --- | ---: | ---: |
| Shortage units | 5,645 | 6,330 |
| Stockout product-days | 414 | 490 |
| Unit fill rate | 82.55% | 80.43% |
| Average total on-hand | 5,186.64 | 4,855.68 |
| Total simulated cost | 31,551.52 CU | 34,787.18 CU |
| Blocked product reviews | 100 | 100 |

LightGBM had **685 additional shortage units**, **76 additional stockout product-days** and **3,235.66 CU additional simulated cost**. This is evidence about this counterfactual scenario only, not actual Walmart stockouts, actual expenses or a causal trial.

The interactive planner lets users change hypothetical stock, POs, supplier/review timing, safety stock, MOQ/pack and rates, comparing both policies with one unique demand table. Calculations run only on explicit submit, remain in session memory and download as CSV. The public app substitutes only independently synthetic inputs through explicit server configuration, never as a silent real-data fallback. [Inventory methodology](inventory_optimization_methodology.md) · [Planner guide](scenario_planning_guide.md)

## 8. Key business findings

1. **Measure the business decision, not just the prediction.** The model with lower MAE/WAPE performed worse in this replenishment scenario; both forecasting and inventory KPIs are needed.
2. **Distinguish magnitude from direction of error.** Underforecasting matters when shortages are penalized. Lower absolute error can coexist with lower total predicted units.
3. **Respect data grain.** Weekly listed prices, daily sales and policy alternatives require different keys and denominators; careless joins can create plausible but inflated totals.
4. **Make assumptions visible.** Cost rates, stock balances, lead times, safety stock and terminal blocking materially affect an inventory comparison. They are hypothetical, not discovered M5 inventory facts.

A stakeholder recommendation is to validate forecast-to-inventory decisions across additional earlier origins and independently specified policy assumptions before operational use. It is not to blindly adopt LightGBM or tune this final holdout until its inventory cost looks favorable.

## 9. Limitations

The cohort is one store and 100 historically selected products. Sales are a potentially censored demand proxy, not measured unconstrained demand. The final holdout is only 28 days. L1 regression targets a conditional median, which is a plausible contributor to underprediction for skewed demand, but the project does not isolate it as the cause of shortages.

Safety stock is fixed, not a calibrated service-level guarantee. Supplier capacity, perishability, cancellation and real purchase execution are absent. Reviews are blocked when the remaining forecast cannot cover lead + review, producing 100 blocked reviews per policy. Ending inventory/POs have no terminal valuation; this is not steady-state inventory performance.

Original data-use/redistribution permissions and a root code license remain unresolved. No restricted record or PBIX is published for this case-study preparation. The public demo's toy scores are not evidence of the real model's performance. Browser/Power BI visual and accessibility acceptance remain manual.

## 10. Future improvements

- Evaluate inventory outcomes over multiple earlier origins without selecting policies on the final holdout.
- Explore training-only forecast uncertainty, quantile loss and service-level buffers under a predeclared evaluation plan.
- Examine category/product heterogeneity, cross-store generalization and inventory-assumption sensitivity.
- Add deliberate scenario persistence and access controls before considering shared operational use.
- Capture reviewed screenshots, confirm licensing and complete manual browser/Power BI acceptance before presenting the portfolio as visually verified.
