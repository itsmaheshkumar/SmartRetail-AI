# SmartRetail AI: resume and interview content

## Project title and one-line description

**SmartRetail AI — Retail Sales Analytics, Demand Forecasting & Inventory Decision Support**

Built an end-to-end retail analytics portfolio linking validated SQL/Power BI sales reporting, leakage-safe 28-day forecasting and hypothetical replenishment scenarios, with an independently synthetic Streamlit demonstration.

**Stack:** Python (pandas, NumPy), SQL, DuckDB, Parquet, LightGBM, Power BI (DAX, Power Query), Streamlit, Plotly, pytest and Git.

[GitHub](https://github.com/itsmaheshkumar/SmartRetail-AI) · [Case study](portfolio_case_study.md) · [Live synthetic demo](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/)

## Four ATS-friendly resume bullets

- Engineered a Python/pandas and DuckDB pipeline for **191,300 daily sales records across 100 products**, preserving zero-sales days and reconciling **2,383,118 units** through a validated star schema.
- Developed **16 SQL business queries** and Power BI reporting definitions for category contribution, product rankings, monthly trends, demand volatility and price coverage, supporting analysis of **4,279,610.52 estimated historical gross sales value** in source price units.
- Built a leakage-safe **28-day global LightGBM forecast** using lag/rolling/calendar features and **3 rolling-origin validation folds**, reducing final-holdout WAPE from **50.07% to 39.24%** (**21.64% relative reduction**) across **2,800 product-days**.
- Built a **four-page Streamlit application** with an interactive replenishment planner; identified **685 additional simulated shortage units** for the LightGBM-driven policy versus the baseline under identical hypothetical inventory assumptions, demonstrating that lower forecast error did not guarantee better inventory outcomes.

These are project claims, not employment at Walmart or realized operational savings. Shorten to three bullets by merging the first two if resume space is limited. Prefer the SQL/data-quality and stakeholder-decision bullets for analyst roles; retain the forecasting bullet as supporting analytical depth. Do not describe source-price value or hypothetical CU as verified dollars/profit.

## A 60–90 second interview explanation

"I built SmartRetail AI to connect a retail reporting problem with a business decision. I used a local Walmart M5 cohort of 100 products at one store, cleaned the daily sales and weekly-price data, and built a DuckDB star schema with 16 business queries and Power BI reporting definitions.

"I then compared a repeat-week baseline with a global LightGBM forecast. Product selection and validation stayed inside the historical training period, and I froze the final 28-day forecasts before evaluating holdout sales. LightGBM reduced WAPE by about 21.64%.

"The most useful finding came downstream: under identical hypothetical inventory assumptions, the better forecasting model produced 685 more simulated shortage units. It underforecast total demand more strongly, and the ordering rules, lead times and shortage penalties changed how those errors affected service. I would not call that real Walmart savings or real stockouts.

"I built an interactive Streamlit planner to make those assumptions and trade-offs visible. The public app uses independent synthetic data and non-ML toy forecasts so I can demonstrate the interface without redistributing private M5 records or trained artifacts."

## Key technical and business questions

**Why DuckDB?** It supports local SQL analysis over analytical files with a lightweight setup. The star schema and reconciliation queries make grain, keys and metrics reviewable; no always-on database server is required.

**How did you prevent duplicate sales?** Daily facts have unique item-store-day keys. Calendar joins use d; prices join on store/item/week. Conflicting weekly prices are rejected and joins are validated so a weekly-price relationship cannot multiply daily rows.

**How did you avoid data leakage?** Product selection uses pre-d_1914 history. Lags and shifted rolling features exclude the target day. Each validation fold rebuilds features/categories within its known prefix. Recursive horizon features use previous predictions, not future actuals. Final holdout data does not choose hyperparameters or safety stock.

**Why use a seasonal-naive baseline?** Repeating the last seven known days captures a simple weekly pattern. It is understandable, cheap and evaluated on the exact same product/date grid as the ML forecast, making the comparison credible.

**Why WAPE and MAE?** MAE gives average unit error per product-day. WAPE scales total absolute error by total observed units. WAPE is undefined for zero total actual demand; rates are not averaged across product percentages. WAPE does not measure bias, a calibrated service level or a percentage of predictions that are correct.

**What does 21.64% mean?** It is relative error reduction: `(baseline WAPE − model WAPE) / baseline WAPE`. The absolute WAPE drop is about 10.84 percentage points. It is not 21.64% revenue growth or a claim of 78.36% prediction accuracy.

**Why did inventory outcomes worsen despite lower error?** Absolute-error metrics ignore error direction. LightGBM predicted 27,933.54 units versus 30,156 for the baseline against 32,343 observed units, and had more negative mean bias. Inventory decisions also depend on when errors occur, current stock, lead/review periods, POs, safety stock, MOQ/pack and shortage penalties. The L1 objective's conditional-median behavior is a plausible contributor for skewed demand, not an experimentally proven cause. The measured comparison is confined to the fixed scenario and finite horizon.

**How are replenishment quantities calculated?** Sum the forecast over lead + review, add fixed safety stock, subtract the effective inventory position and clamp at zero. Round a positive shortfall upward for MOQ/pack. Receive POs on schedule and reveal today's observed demand only after today's order decision.

**Why not correct the bias after seeing holdout results?** That would contaminate the held-out evaluation. Any correction or uncertainty method should be specified and selected using training-only validation, then assessed on a new untouched period.

**What does the inventory cost represent?** Arbitrary hypothetical CU combining holding, shortage and ordering assumptions. It is not actual Walmart expense, net profit, ROI or financial savings. Existing observed sales can also be censored by unknown stockouts.

**Is the deployed app running the real model?** No. The public demo has 12 independently invented products and two transparent non-ML forecast rules. Real LightGBM results belong to the private offline case study. This boundary avoids silently republishing original records, forecasts or model artifacts.

**What would you improve first?** Evaluate inventory KPIs across multiple earlier origins under predeclared assumptions, then explore training-only uncertainty/quantile approaches. I would also complete licensing, screenshot, browser and Power BI visual acceptance before presenting them as verified artifacts.

## Claim and presentation boundaries

Do not add actual savings, actual stockout reductions, employer/client claims, Kaggle ranking, production scale, unmeasured time savings or an accuracy percentage derived from `100 − WAPE`. There is no evidence for those claims. The root source-code license and M5 redistribution permissions are separate unresolved decisions. Use [portfolio_validation.md](portfolio_validation.md) for actual current check results rather than copying an obsolete test count into a resume.
