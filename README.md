# SmartRetail AI

**Retail Sales Analytics, Demand Forecasting and Inventory Planning**

**Live synthetic demo:** not deployed yet — verified URL will be added after deployment.

GitHub: [itsmaheshkumar/SmartRetail-AI](https://github.com/itsmaheshkumar/SmartRetail-AI), branch `main`, entrypoint `app/main.py`. **Phase 8B prepares deployment only.** Follow the [Community Cloud deployment guide](docs/streamlit_deployment.md) for Python 3.12, the reduced cloud dependencies and manual deployment steps.

Two explicitly separate modes use the same pages. `SMARTRETAIL_MODE=local` (the default) retains the verified offline M5 results and requires private local exports. `SMARTRETAIL_MODE=demo` uses independently formula-generated synthetic retail data with two simple non-ML forecast rules. The demo reads no Walmart dataset, original forecast/model, inventory export or source scenario JSON; it has no public option to load those files. Missing real data never triggers synthetic substitution.

Test the synthetic app locally without the offline ML stack:

```powershell
py -3.12 -m venv .venv-demo
.\.venv-demo\Scripts\python.exe -m pip install -r app\requirements.txt
$env:SMARTRETAIL_MODE = 'demo'
.\.venv-demo\Scripts\python.exe -m streamlit run app\main.py --server.address=127.0.0.1 --server.port=8502
```

Open http://localhost:8502. Every page must show **Demo Mode — Synthetic Retail Data. The original project was evaluated separately using the Walmart M5 dataset.** Synthetic metrics are calculated from 12 invented products and are not the offline LightGBM scores below. Demo inventory/costs remain hypothetical. For the full local pipeline, install root `requirements.txt` as described below and explicitly use `SMARTRETAIL_MODE=local`.

Phase 8B validation: **212 tests passed**, **28 SQL checks passed**, local/demo server smoke checks passed, and a fresh runtime-only environment ran all pages/scenarios from a temporary code-only copy with no private assets. Community Cloud Linux build and browser visual acceptance remain manual. No deployment or live URL is claimed.

**Separately verified offline M5 forecasting case study:** LightGBM MAE **4.532192**, WAPE **39.236115%**, versus seasonal-naive WAPE **50.072659%** (relative reduction **21.64%**). LightGBM underpredicted total demand more strongly and produced worse inventory outcomes under the fixed offline hypothetical scenario. These results are not measurements of the synthetic online demonstration.

Before staging or publishing, read the [repository audit](docs/repository_audit.md) and [data provenance/licensing review](docs/data_licensing.md). Source code/documentation are separated from local datasets, generated outputs, models and PBIX files. Data redistribution permission and the source-code license remain unresolved; no dataset license is implied by this repository.

A learning-focused portfolio project for Data Analyst and Business Analyst roles. The planned workflow uses Python and pandas for preparation, DuckDB and SQL for analytics, Power BI for dashboards, scikit-learn for forecasting, and Streamlit for an application. pytest will support automated checks.

**Completed Phase 7B: interactive inventory scenario planner.** Four pages display verified sales, products, finalized forecasts and inventory results in local mode. Inventory Decision Support also offers a separate hypothetical what-if form, explicit Calculate Scenario action, reset, policy comparison, session persistence and seven CSV downloads. The adapter reuses the existing simulator without retraining models, regenerating forecasts or changing original exports, scenario JSON or PBIX files. Follow the [Streamlit setup](docs/streamlit_setup.md) and [scenario-planning guide](docs/scenario_planning_guide.md).

Launch from PowerShell using the existing virtual environment:

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app\main.py
```

Open `http://localhost:8501` and stop the server with Ctrl+C. All original exports must already exist; the application never substitutes mock data. LightGBM reduced forecast error but increased simulated shortages/costs under the fixed illustrative assumptions. Inventory costs are hypothetical CU, not actual Walmart expenses or savings. Existing [Power BI inventory instructions](docs/powerbi_inventory_setup.md) and the [inventory methodology](docs/inventory_optimization_methodology.md) remain available.

Phase 7A validation (2026-11-16): **178 pytest tests passed**, including 17 application tests; **28 SQL checks passed**; environment verification and localhost HTTP health/HTML smoke checks passed. The application tests cover all four pages, filters, metric reconciliation and source preservation. Manual browser layout, hover and accessibility checks remain; see the setup guide.

Phase 7B validation (2026-11-16): **204 pytest tests passed in 40.69 seconds**, including 26 new planner tests; **28 SQL checks passed**. After the final type correction, all 26 focused tests passed again; static checks passed on seven Python files. The running-server planner smoke passed submission, all seven CSV downloads, data grains, navigation persistence and reset with no console warnings/tracebacks. Custom runs preserved original fingerprints; default-mode results reproduced the frozen comparison. Browser visual/accessibility acceptance remains manual. No new runtime dependencies were added.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py --planner
```

## Repository guide

```text
SmartRetail-AI/
|-- README.md                     # Overview, setup, and project status
|-- AGENTS.md                     # Working rules for Codex and contributors
|-- requirements.txt              # Python dependencies
|-- .gitignore                    # Excludes local data, secrets, and generated files
|-- data/
|   |-- raw/                      # Original source data, kept locally
|   |-- processed/                # Local Parquet, selection manifest, and DuckDB database
|   `-- exports/                  # BI tables, analytical extracts, and manifests
|-- src/                          # Reusable processing code and environment check
|   |-- __init__.py               # Makes src importable as a Python package
|   |-- verify_environment.py     # Read-only setup checks
|   |-- ingest.py                 # CSV inspection, selection, cleaning, and validation
|   |-- analytics.py              # DuckDB build, reconciliation, exports, and query commands
|   |-- powerbi_qa.py             # Read-only SQL/BI CSV/model/reference checks
|   |-- forecasting.py           # Pure baseline, time contracts, folds, and scoring
|   |-- forecast_pipeline.py      # Separate baseline inspect/predict/evaluate commands
|   |-- ml_forecasting.py         # Shifted ML features and recursive LightGBM forecast
|   |-- ml_pipeline.py            # Training-only selection, saved model, prediction/evaluation
|   |-- inventory_planning.py     # Validated inventory inputs and forecast-only reorder policy
|   |-- inventory_simulation.py   # Daily stock, order, service and cost accounting
|   |-- inventory_pipeline.py     # Frozen-input scenario CLI, exports, checks and charts
|   `-- powerbi_inventory.py      # Reporting-only Page 4 projections, reference checks and model spec
|-- config/                       # Fixed ML search and hypothetical inventory scenarios
|-- powerbi/                      # DAX, M date query, theme, model specification, CSV inventory
|-- sql/                          # Source checks, schema, load, semantic views, reconciliation
|   `-- queries/                  # Sixteen numbered business queries
|-- notebooks/                    # Future exploratory analysis and learning notes
|-- .streamlit/config.toml         # Local theme, localhost binding, no usage telemetry
|-- app/                          # Read-only Streamlit application
|   |-- main.py                   # Four-page navigation and app entry point
|   |-- data.py                   # Fingerprint-checked cached CSV loaders and contracts
|   |-- analytics.py              # Filtered metrics; reuses validated scoring/accounting
|   |-- scenarios.py              # In-memory adapter to the existing inventory simulator
|   |-- scenario_ui.py            # Hypothetical form, session results, charts and downloads
|   |-- components.py             # Shared cards, filters, charts and error messages
|   `-- views/                    # Sales, products, forecasting and inventory pages
|-- scripts/smoke_streamlit.py     # Starts/checks/stops its own temporary local server
|-- tests/                        # Ingestion, SQL, Power BI, forecasting and inventory checks
|-- docs/
|   |-- streamlit_setup.md        # Phase 7A launch, page use, validation and limitations
|   |-- scenario_planning_guide.md # Phase 7B inputs, formulas, downloads and acceptance
|   |-- business_requirements.md  # Business questions, scope, and acceptance criteria
|   |-- kpi_dictionary.md         # Proposed metric definitions and limitations
|   |-- data_transformations.md   # Transformation decisions and output column guide
|   |-- data_quality_report.md    # Generated observed quality checks for the latest ingestion
|   |-- sql_analytics.md          # Schema, measures, query catalog, and Windows commands
|   |-- sql_analytics_report.md   # Generated actual SQL findings and coverage
|   |-- powerbi_setup.md          # Beginner Desktop build and acceptance instructions
|   |-- powerbi_report_design.md  # Three-page visual and future-model specification
|   `-- powerbi_validation.md     # Generated Phase 4 export/reference QA results
`-- models/                       # Ignored native LightGBM model/config artifacts
```

Empty folders contain `.gitkeep` files because Git tracks files, not empty directories. Data and model directories ignore everything except their placeholders. Keep datasets outside Git even after a source is selected.

## Windows PowerShell setup

Install **Python 3.12** if needed, then open PowerShell in the project folder. The verification script requires Python 3.11 or later; 3.12 is the recommended baseline for this project. Very new Python releases may not yet have compatible builds of every dependency.

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
py -3.12 --version
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\verify_environment.py
```

Using the virtual environment's Python explicitly makes it clear where packages are installed. It also avoids needing to change PowerShell's script execution policy. A virtual environment isolates this project's dependencies from other projects.

Optional activation, if your PowerShell policy already permits it:

```powershell
.\.venv\Scripts\Activate.ps1
python src\verify_environment.py
```

If `py` is unavailable, install Python with its Windows launcher, reopen PowerShell, and retry. If `python --version` already reports Python 3.12, you can use `python -m venv .venv` instead of `py -3.12 -m venv .venv`.

## Successful verification

The script prints your actual interpreter path and Python version, followed by these checks. Installed package versions appear after each package name:

```text
[PASS] Python version is 3.11 or newer
[PASS] pandas (...)
[PASS] duckdb (...)
[PASS] scikit-learn (...)
[PASS] streamlit (...)
[PASS] plotly (...)
[PASS] pytest (...)
[PASS] pyarrow (...)
[PASS] numpy (...)
[PASS] matplotlib (...)
[PASS] lightgbm (...)
[PASS] folder: data/raw
[PASS] folder: data/processed
[PASS] folder: data/exports
[PASS] folder: src
[PASS] folder: sql
[PASS] folder: notebooks
[PASS] folder: app
[PASS] folder: tests
[PASS] folder: docs
[PASS] folder: models

Environment verification passed. No data was changed.
```

Success returns exit code `0`. A missing package, failed import, unsupported Python version, or missing directory produces `[FAIL]` and exit code `1`. After a failed package check, install the requirements with the same interpreter and rerun the check. See the printed exception for incompatibility or installation details. The script works from any working directory because it resolves the repository from its own location.

Power BI Desktop is a separate Windows application; pip does not install it, and this Python check does not verify it. Installation and dashboard work are outside this phase.

## Programming decisions

- The verification script uses the Python standard library so it can diagnose missing third-party packages before they are installed. It imports each package to catch broken installations as well as missing ones.
- `scikit-learn` is the installation name; `sklearn` is its Python import name. The script handles this difference explicitly.
- Dependencies are listed without version pins during initial setup. This file is not a reproducibility lock. After a supported environment is validated, record exact versions in a later phase.
- Business requirements and KPI definitions come before analysis so later calculations answer clear questions. Any unresolved definition stays visible instead of being guessed.
- Ingestion uses bounded CSV chunks so the whole wide sales file is not retained in memory. `pyarrow` writes compressed Parquet with explicit types; NumPy supports finite-value checks and quality flags.
- Future forecasting must use chronological validation and fit preprocessing only on training data. The ingestion pipeline reserves `d_1914` through `d_1941` in a separate holdout file.

## Validation and future phases

Run `src/verify_environment.py` after installing dependencies. To rerun ingestion, SQL analytics, and tests from the project root:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m src.ingest --store CA_1 --products 100
.\.venv\Scripts\python.exe -m src.analytics build
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe -m pytest -q
```

Required local inputs: `data/raw/sales_train_evaluation.csv`, `data/raw/calendar.csv`, and `data/raw/sell_prices.csv`. The pipeline preserves raw files and checks their SHA-256 hashes before and after ingestion. Rerunning replaces only its generated Parquet, selection manifest, and quality reports. Changing `--store` or `--products` changes the subset at those same output paths.

The validated Phase 2 run produced 191,300 training rows, 2,800 holdout rows, and passed 22 tests. Successful pipeline output ends with `Raw source hashes unchanged. No model was trained.` Tests use labeled synthetic fixtures in temporary directories and do not require or alter the real CSV files.

The SQL warehouse uses only the validated training file and rejects a mismatched Phase 2 hash. Run an individual query with `.\.venv\Scripts\python.exe -m src.analytics query --name 01_overall_summary`; all 16 names and file purposes are in the [SQL guide](docs/sql_analytics.md). BI exports are in `data/exports/bi/`, analytical summaries in `data/exports/analytics/`, and the local database is `data/processed/smartretail.duckdb`.

SQL phase validation: **28 source/reconciliation SQL checks passed**, **21 tables exported in both CSV and Parquet and read back successfully**, and **49 pytest tests passed** across ingestion and SQL in 14.24 seconds on the validated run. Durations can differ on rerun.

For Phase 4, use the existing exports without rebuilding them:

```powershell
.\.venv\Scripts\python.exe -m src.powerbi_qa
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe -m pytest -q
```

Import only `data/exports/bi/fact_sales.csv`, `dim_product.csv`, `dim_store.csv`, and `dim_date.csv`. The [setup guide](docs/powerbi_setup.md) covers exact types, three single-direction relationships, every DAX measure, building the visuals, and manually saving/reopening `powerbi/SmartRetail_AI.pbix`. The [design specification](docs/powerbi_report_design.md) keeps Forecasting & Inventory Planning as an explicit placeholder without invented predictions. Python/DuckDB checks do not execute Power BI DAX/M or verify a PBIX.

Actual Phase 4 QA: **60 pytest tests passed in 17.24 seconds**, **39 Power BI export/reference checks passed**, and all existing **28 SQL checks passed**. Historical exports and their source fingerprints remain unchanged.

Run Phase 5A separately from the existing pipelines:

```powershell
.\.venv\Scripts\python.exe -m src.forecast_pipeline inspect
.\.venv\Scripts\python.exe -m src.forecast_pipeline predict --folds 3
.\.venv\Scripts\python.exe -m src.forecast_pipeline evaluate
```

All baseline outputs are under `data/exports/forecasting/`. Prediction never opens holdout data. Evaluation verifies finalized prediction fingerprints before loading holdout actuals. Actual holdout results: **MAE 5.783929**, **overall WAPE 50.072659%**, **signed mean bias -0.781071 units/item-day**. Pooled training-fold MAE is **6.154524** and WAPE **56.131246%**. These are measured baseline errors, not claims of improvement or ML performance. Open the generated `baseline_results.md` and `charts/*.png` in that output directory for detailed results.

Phase 5A regression validation: **88 tests passed in 19.42 seconds**, with the existing **28 SQL checks passed**. All **48 raw/processed/warehouse/SQL-export fingerprint checks** matched the earlier manifests, and all eight finalized forecast artifacts retained their hashes after evaluation. No existing test was removed or changed.

Later phases can compare ML forecasting methods and explore inventory scenarios and Streamlit. M5 provides observed item-store-day unit sales, not unconstrained demand, transactions, or actual inventory. SQL and Power BI measures label units multiplied by weekly prices as **estimated historical gross sales value**, with missing-price coverage; this is not profit or observed net sales.

Phase 5B commands (training selection first, prediction second, holdout evaluation last):

```powershell
.\.venv\Scripts\python.exe -m src.ml_pipeline train
.\.venv\Scripts\python.exe -m src.ml_pipeline predict
.\.venv\Scripts\python.exe -m src.ml_pipeline evaluate
```

The fixed search configuration is `config/lightgbm_candidates.json`. Native model and category/config metadata are under `models/lightgbm/`; all new metrics, predictions, BI CSVs, and five charts are under `data/exports/forecasting/lightgbm/`. LightGBM 4.7.0 is the only new dependency. The training and prediction commands do not open holdout data.

| Final holdout | MAE | WAPE | Signed mean bias | Predicted units |
| --- | ---: | ---: | ---: | ---: |
| Seasonal naive | 5.783929 | 50.072659% | -0.781071 | 30,156.00 |
| LightGBM recursive | 4.532192 | 39.236115% | -1.574808 | 27,933.54 |

Both are evaluated against **32,343 actual units**. LightGBM reduced MAE/WAPE by **21.64%**, but underforecast total sales more than the baseline. No correction or model change was made using holdout results. No inventory savings are claimed.

Phase 5B acceptance: **104 tests passed in 30.13 seconds**, including all earlier 88 tests, plus **28 existing SQL checks passed** and environment verification passed. All **81 pre-run fingerprints** for existing data, baseline artifacts, SQL exports, and Power BI files remained unchanged. Saved-model, prediction and evaluation manifest chains were verified. No earlier test file was edited.

Build Phase 5C without running training or generating new predictions:

```powershell
.\.venv\Scripts\python.exe -m src.powerbi_forecasting
.\.venv\Scripts\python.exe -m pytest -q
```

Import **only** `data/exports/forecasting/powerbi/forecast_comparison.csv` as `forecast_comparison` for Page 3. Use `powerbi/forecasting_measures.dax` and the existing padded date dimension; the historical CSV alone stops before the holdout. Do not apply `Has Historical Rows = True` or a synced training-only date slicer to Page 3. Follow the [manual guide](docs/powerbi_forecasting_setup.md) in a new PBIX copy to preserve the working executive report. The model still improves MAE/WAPE by 21.64% while showing stronger negative bias; that warning is retained in the report design.

Phase 5C acceptance: **120 tests passed in 30.07 seconds**, all **28 existing SQL checks passed**, and **131 filtered contexts** reconciled to Phase 5B. All **81 earlier preservation hashes** and the reporting build's **42 frozen source/model/PBIX hashes** remained unchanged. No prior test file was edited. DAX/M runtime and Page 3 visual acceptance remain manual, with no automatic PBIX completion claimed.

Run Phase 6A without retraining or changing predictions:

```powershell
.\.venv\Scripts\python.exe -m src.inventory_pipeline --scenario illustrative_weekly_review
.\.venv\Scripts\python.exe -m pytest -q
```

Configuration: `config/inventory_scenarios.json`. Outputs: `data/exports/inventory/illustrative_weekly_review/` (assumptions, review recommendations, daily ledger, orders, policy/product KPIs, differences, manifest and six PNG charts). A separate `illustrative_backorders` example can be run explicitly into its own folder. All inventory, supplier and cost example inputs are labelled **hypothetical**.

| Default hypothetical scenario | Seasonal-naive-driven | LightGBM-driven |
| --- | ---: | ---: |
| Shortage units | 5,645 | 6,330 |
| Stockout product-days | 414 | 490 |
| Immediate unit fill rate | 82.546455% | 80.428532% |
| Average total on-hand units | 5,186.64 | 4,855.68 |
| Total simulated cost (hypothetical CU) | 31,551.52 | 34,787.18 |

Lower forecast error did not yield better inventory service/cost in this scenario. LightGBM ordered less and held less stock, but incurred 685 more shortage units and 3,235.66 CU higher simulated cost. No real savings are claimed. There are 100 horizon-blocked reviews per policy because lead+review coverage is unavailable at the last review; forecasts are never extrapolated. This terminal run-off materially limits interpretation.

Phase 6A acceptance: **151 tests passed in 29.00 seconds** and **28 existing SQL checks passed**. All **139 current original-file fingerprints**, including the model, forecasts, SQL/Power BI exports and PBIX, remained unchanged. One legacy test's obsolete Phase 5C PBIX checksum assertion was scoped to immutable source inputs: manually maintained reports may change between phases, while the new before/after audit protects the current report during inventory runs. All original forecasting/data/model integrity checks remain in place.

Build Page 4 reporting data only:

```powershell
.\.venv\Scripts\python.exe -m src.powerbi_inventory
.\.venv\Scripts\python.exe -m pytest -q
```

Five new CSVs are under `data/exports/inventory/powerbi/illustrative_weekly_review/`; reuse the unchanged Phase 6A recommendations and assumptions files for the other two imports. See [the exact import/relationship/type/visual guide](docs/powerbi_inventory_setup.md) and `powerbi/inventory_measures.dax`. Demand is stored once (2,800 rows / 32,343 units); primary KPIs require one inventory scenario/policy, while dedicated comparison visuals show both separately. Use the padded date table, avoid historical-only filters on Page 4, and save manual work in a new PBIX copy.

Phase 6B acceptance: **161 tests passed in 33.72 seconds**, all **28 SQL checks passed**, and **159 protected fingerprints** remained unchanged. Validated all source CSV schemas, five new CSV read-backs, two unchanged imports, 21 dimension relationships, 200 product-policy ledgers and policy KPI references. No prior test file was modified. Desktop DAX/M, interactions, layout and PBIX save/reopen acceptance remain manual; no automatic dashboard completion is claimed.
