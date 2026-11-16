# SmartRetail AI — Retail Analytics & Inventory Decision Support

An end-to-end portfolio project connecting retail sales analysis, leakage-safe demand forecasting and replenishment decisions. Built for Data Analyst and Business Analyst roles with **Python, SQL, DuckDB, LightGBM, Power BI and Streamlit**.

**The key finding:** lower forecasting error did not translate into better inventory outcomes. The offline LightGBM model reduced WAPE by **21.64%**, but its inventory policy produced **685 additional simulated shortage units** under the same hypothetical assumptions.

**Explore:** [Portfolio case study](docs/portfolio_case_study.md) — [Resume and interview guide](docs/resume_project.md) — [Screenshot plan](docs/screenshots/README.md)

**[Open the live synthetic Streamlit demo](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/)** — supplied by the owner; HTTP 200 Streamlit page verified. Hosted interactive/browser acceptance remains manual.

[GitHub repository](https://github.com/itsmaheshkumar/SmartRetail-AI) — Branch `main` — Entrypoint `app/main.py` — Python **3.12**

## Business problem

Retail teams need to understand which products drive sales, anticipate daily demand and decide when/how much to replenish. A forecast alone cannot answer an inventory question: stock on hand, purchase-order timing, supplier lead time, review cadence and shortage costs also matter.

This project builds a reproducible analytical workflow and tests whether better forecast accuracy improves a downstream replenishment simulation. It is a portfolio case study, not a production Walmart system, a proven inventory optimizer or evidence of actual savings.

## Two deliberately separate experiences

| | Offline M5 case study | Public Streamlit demonstration |
| --- | --- | --- |
| Data | Walmart M5-shaped local files; CA_1, 100 historically selected products | 12 invented products, DEMO_STORE, deterministic formula-generated data |
| Forecasts | Finalized seasonal-naive and global recursive LightGBM forecasts | Last-seven-day repeat and last-28-day mean; neither is ML |
| Purpose | Measure forecasting and hypothetical inventory outcomes | Explore filters, metrics and scenario planning without redistributing M5 records |
| Access | Private local data/artifacts; not included in Git | Independent synthetic inputs generated in memory |

Every demo page displays: **Demo Mode — Synthetic Retail Data. The original project was evaluated separately using the Walmart M5 dataset.** Demo figures do not reproduce or establish the offline scores below. There is no browser control to load private data, and missing real-data inputs never trigger a synthetic fallback.

## Verified offline results

These results concern the selected CA_1 cohort, not all Walmart products or a Kaggle leaderboard submission.

| Historical analysis | Verified result |
| --- | ---: |
| Historical item-store-day rows | 191,300 |
| Products / stores | 100 / 1 |
| Units sold | 2,383,118 |
| Estimated historical gross sales value | 4,279,610.52 source price units |
| Price row coverage / unit coverage | 95.31% / 100.00% |

Estimated gross sales value = units * weekly listed price where available. It is **not profit, observed net sales or verified receipts**. Currency provenance is not independently established; no dollar symbol is assigned. Missing prices are not imputed.

| Final 28-day holdout | Seasonal naive | LightGBM |
| --- | ---: | ---: |
| MAE, units/item-day | 5.783929 | 4.532192 |
| WAPE | 50.072659% | 39.236115% |
| Mean signed bias, prediction - actual | -0.781071 | -1.574808 |
| Predicted units | 30,156.00 | 27,933.54 |

Both forecasts cover the same **2,800 item-days**, with **32,343 observed units**. Relative WAPE reduction is `(50.072659 - 39.236115) / 50.072659 = approximately 21.64%`; the absolute change is approximately **10.84 percentage points**. LightGBM has lower absolute error but stronger aggregate underforecasting.

| Hypothetical inventory scenario | Seasonal-naive-driven | LightGBM-driven |
| --- | ---: | ---: |
| Shortage units | 5,645 | 6,330 |
| Stockout product-days | 414 | 490 |
| Unit fill rate | 82.55% | 80.43% |
| Total simulated cost | 31,551.52 CU | 34,787.18 CU |

The **illustrative_weekly_review** scenario gives both policies identical product-specific starting stock, POs, lead times and cost assumptions. LightGBM incurred **3,235.66 additional hypothetical CU**. This is not a real Walmart expense or actual financial saving. There were **100 horizon-blocked reviews per policy**; end-of-horizon run-off limits interpretation. Observed sales may be censored by unknown real stockouts.

## Architecture

```mermaid
flowchart TB
    subgraph Offline["Private offline case study"]
        A["Authorized local M5 CSVs"] --> B["pandas validation and Parquet\ntraining / holdout split"]
        B --> C["DuckDB star schema\n16 SQL business queries"]
        C --> D["Validated BI exports\nPower BI sales pages"]
        B --> E["Training-only rolling validation\nseasonal naive + LightGBM"]
        E --> F["Frozen 28-day predictions\nseparate holdout evaluation"]
        F --> G["Hypothetical inventory simulation"]
        G --> H["Local Streamlit and Power BI reporting"]
    end
    subgraph Public["Independent public demo"]
        I["Original synthetic formulas\nno M5 input"] --> J["Toy history and forecast rules"]
        J --> K["Streamlit: four pages\ninteractive scenario form"]
        K --> L["Shared inventory engine\nsynthetic-only CSV downloads"]
    end
```

No data-export arrow connects the offline case study to the synthetic demo. The two paths reuse code, not source records or trained artifacts.

## Technology and analytical capabilities

| Layer | Implementation |
| --- | --- |
| Data preparation | Python, pandas, NumPy, PyArrow/Parquet; schema, key, date and missing-value checks |
| Analytics engineering | DuckDB star schema, SQL reconciliation, validated CSV/Parquet BI exports |
| SQL analysis | JOIN, GROUP BY, HAVING, CASE, CTEs, ranks and rolling/window calculations across 16 business queries |
| Forecasting | Global LightGBM, chronological rolling-origin validation, recursive 28-day forecasts, baseline comparison |
| BI | Power BI, Power Query/M, DAX and shared dimensions; manual Desktop reports remain private |
| Application | Streamlit multipage navigation, Plotly, read-only cached inputs and per-session scenarios |
| Quality | pytest, fingerprints, accounting checks, AppTest and real-server smoke tests |

Sales analytics covers totals, category/department contribution, top/bottom products, monthly growth, weekday patterns, price coverage and demand volatility. Product rankings and application KPIs respond to product/date/category filters.

### Data preparation and SQL model

Product selection uses sales **before d_1914 only**. Daily sales are melted to unique `(item_id, store_id, day)` records, joined to calendar by `d`, and joined to prices by `(store_id, item_id, wm_yr_wk)`. Weekly prices retain their own grain; conflicting prices and duplicate daily facts are rejected. Zero-sales days remain in the series.

The star schema contains **fact_sales**, **dim_product**, **dim_store** and **dim_date**, with unique dimension keys and validated relationships. Historical training is **d_1 to d_1913**; the final holdout **d_1914 to d_1941** remains separate. [Transformations](docs/data_transformations.md) — [SQL guide and query catalog](docs/sql_analytics.md) — [KPI dictionary](docs/kpi_dictionary.md)

### Forecasting methodology

The seasonal-naive baseline repeats the last seven known days. LightGBM uses categorical item/store IDs, calendar fields, lags **7/14/28**, and shifted rolling means/standard deviations **7/14/28**. Its 18 features exclude target-day sales; recursive inference uses earlier predictions rather than future actuals. Future listed prices are excluded because their availability was not established.

Two fixed candidates are compared on the same **three 28-day training-only rolling-origin folds**. Selection minimizes pooled validation MAE. The selected model is refitted on **188,500 eligible rows** after lag warm-up, then predictions are frozen before holdout evaluation. No holdout-driven tuning or bias correction is performed. [Baseline methodology](docs/forecasting_methodology.md) — [LightGBM methodology](docs/lightgbm_methodology.md)

### Inventory decision support

Periodic-review protection period = lead time + review period. Target stock position = protection-period forecast + fixed safety stock. Positive shortfalls are rounded upward for MOQ and pack size. POs are received on their assumed dates; actual sales affect inventory only after that day's order decision. Conservation and cost-accounting checks run per product/policy.

The scenario planner supports selected products, either forecast or both, starting stock, POs, supplier/review timing, safety stock, MOQ/pack and hypothetical rates. Calculations run only on explicit submit; results persist in session memory with seven CSV downloads. [Inventory methodology](docs/inventory_optimization_methodology.md) — [Scenario user guide](docs/scenario_planning_guide.md)

## Application and Power BI dashboards

Streamlit pages: **Sales Overview**, **Product Performance**, **AI Demand Forecasting**, and **Inventory Decision Support**, including the interactive scenario planner. The demo's forecasting page demonstrates evaluation concepts with toy rules, not a deployed LightGBM service.

Power BI reporting covers executive sales, product performance, forecasting comparison, and inventory decision support. Forecast/inventory facts connect through shared dimensions, not direct fact-to-fact joins; holdout dates use the padded date dimension. Policy-specific rates use the correct unique-demand denominator. PBIX files are excluded because they can embed restricted records. [Sales setup](docs/powerbi_setup.md) — [Forecasting setup](docs/powerbi_forecasting_setup.md) — [Inventory setup](docs/powerbi_inventory_setup.md)

## Run locally and reproduce

Clone the repository, open PowerShell in its root, and use Python **3.12**. A code-only clone can run the synthetic demo without private assets:

```powershell
py -3.12 -m venv .venv-demo
.\.venv-demo\Scripts\python.exe -m pip install -r app\requirements.txt
$env:SMARTRETAIL_MODE = 'demo'
.\.venv-demo\Scripts\python.exe -m streamlit run app\main.py --server.address=127.0.0.1 --server.port=8502
```

Open http://localhost:8502. For the full offline pipeline, install root `requirements.txt`, set `SMARTRETAIL_MODE=local`, and obtain your own authorized data. Input filenames are sales_train_evaluation.csv, calendar.csv and sell_prices.csv under data/raw. See [Streamlit setup](docs/streamlit_setup.md) and the methodology guides above for ordered ingestion, SQL, forecasting and reporting commands. Rerunning builders replaces generated outputs; use a separate working copy when reproducing rather than overwriting validated local artifacts.

```powershell
# Full local environment; integration checks require the original local exports.
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:SMARTRETAIL_MODE = 'local'
.\.venv\Scripts\python.exe src\verify_environment.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check

# These checks run a synthetic app from a temporary code-only copy.
.\.venv-demo\Scripts\python.exe scripts\verify_demo.py --smoke
```

Tests validate schemas, chronology, leakage boundaries, forecast metrics, saved-model round trips, inventory accounting, UI/filter behavior and source preservation. Integration checks need private local data; a code-only clone does not reproduce the offline results by installing packages alone. [Current validation report](docs/portfolio_validation.md)

## Deployment

Community Cloud coordinates: repository **itsmaheshkumar/SmartRetail-AI**, branch **main**, entrypoint **app/main.py**, Python **3.12**. In Advanced settings > Secrets, use the root TOML setting `SMARTRETAIL_MODE = "demo"`. Cloud uses the reduced app/requirements.txt; do not upload offline data, trained models, PBIX or credentials. [Deployment guide](docs/streamlit_deployment.md)

The owner reports the synthetic app is deployed. The duplicate-notice correction in this local revision still requires your reviewed commit/push before it reaches the hosted app. Browser layout, accessibility and hosted-session behavior need manual acceptance; no uptime guarantee is implied.

## Screenshots

**Synthetic demonstration data only.** These supplied screenshots show invented products at DEMO_STORE, not Walmart records or the offline LightGBM results above. Inventory quantities and CU costs are hypothetical. Images fit GitHub's content width while retaining their original aspect ratios; open an image to inspect its full resolution.

### Sales overview

![Synthetic retail sales overview with category and date filters, sales KPIs and a monthly units trend](docs/screenshots/01_sales_overview.png)

*Synthetic demo — filter sales by category/date and review unit volume, estimated listed-price value, price coverage and monthly trends. These figures are separate from the verified offline M5 findings.*

### Product performance

![Synthetic product performance with DEMO product rankings, category contribution and weekday demand patterns](docs/screenshots/02_product_performance.png)

*Synthetic demo — compare top/bottom products, category contribution and weekday patterns within the selected product/date scope.*

### Demand forecasting

![Synthetic forecast evaluation comparing the demo historical-mean and seasonal-repeat rules with synthetic actual demand](docs/screenshots/03_demand_forecasting.png)

*Synthetic demo — compare two non-ML forecast rules using daily demand curves, MAE, WAPE and bias. The displayed scores are not M5 LightGBM performance.*

### Interactive inventory scenario planner

![Synthetic inventory scenario input form with DEMO products, policy selection, stock and supplier assumptions, costs and purchase orders](docs/screenshots/04_inventory_planner.png)

*Synthetic demo — configure stock, purchase orders, lead/review periods, safety stock, MOQ/pack and hypothetical CU rates before selecting Calculate Scenario. This capture shows inputs, not calculated outcomes.*

The product and forecasting captures retain the older duplicate disclosure; refresh the reviewed app revision and recapture them for a cleaner presentation. No supplied screenshot was altered or generated. Power BI captures remain pending permission or a separately prepared synthetic-only report copy. See the [capture and privacy review](docs/screenshots/README.md).

## Dataset source, privacy and limitations

The local schema matches the [Walmart M5 Forecasting — Accuracy competition](https://www.kaggle.com/competitions/m5-forecasting-accuracy). Actual download provenance and applicable redistribution terms still require confirmation. Raw/processed data, warehouses, exports, trained artifacts, PBIX, credentials and local assistant configuration remain ignored. The demo generator neither copies nor resamples M5 data. Existing summary metrics and any screenshots require their own publication review. [Data licensing review](docs/data_licensing.md) — [Repository audit](docs/repository_audit.md)

The 100-product cohort is selected using historical sales and is not representative of the entire chain. There is one final 28-day holdout, not a long-term operational trial. Sales may be availability-censored. Inventory balances, suppliers and costs are hypothetical; terminal blocking and absent terminal valuation affect policy comparison. No actual stockout reduction, real savings, production purchasing or Walmart affiliation is claimed. No root source-code LICENSE has been assigned automatically.

## Repository map

- **app/** — loaders, analytics, mode configuration, independent demo generator, reusable UI and four pages.
- **src/** — ingestion, SQL/export orchestration, forecasting and reusable inventory engine.
- **sql/** — star schema, validation and 16 business queries; **powerbi/** — DAX/M, themes and model specifications.
- **config/** — fixed ML candidates and explicitly hypothetical inventory assumptions.
- **tests/** and **scripts/** — regression, documentation and smoke/clean-room checks.
- **docs/** — case study, resume, methodology, setup, licensing, screenshots and validation evidence.
- **data/** and **models/** — ignored local artifacts; only empty directory placeholders are versioned.

## Next analytical improvements

Evaluate forecast-to-inventory decisions across earlier rolling origins, investigate training-only forecast uncertainty and quantile losses, and test sensitivity to independently specified supplier/cost assumptions. Do not reuse the final holdout to select favorable parameters. Durable scenario storage, authentication, operational integrations and wider store/product coverage remain future work.
