# Phases 7A–7B: SmartRetail AI Streamlit application

## What is implemented

The application has four Streamlit pages, interactive Plotly charts, filters, KPI functions and verified CSV loaders. Original reporting remains read-only. Phase 7B adds a separate **Interactive scenario planner** below the inventory reference report. Only **Calculate Scenario** runs the existing simulator with copied hypothetical assumptions; no model is fitted or forecast regenerated. No historical dataset, model, forecast, SQL result, Power BI export, original scenario parameter or PBIX is changed. See the [scenario-planning user guide](scenario_planning_guide.md) for inputs, formulas, defaults, downloads and manual checks.

Streamlit **1.67.0** was inspected and supports `st.Page`/`st.navigation`. This version and Plotly **7.1.0** are pinned to match the validated APIs. Plotly is the only newly added dependency; the previously installed Streamlit version is unchanged. The navigation architecture follows the official [Page/navigation model](https://docs.streamlit.io/develop/concepts/multipage-apps/page-and-navigation). Streamlit serves the Plotly charts directly; no external chart service is used.

## Start from Windows PowerShell

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\verify_environment.py
.\.venv\Scripts\python.exe -m streamlit run app\main.py
```

Open **http://localhost:8501** if the browser does not open automatically. Keep PowerShell running while using the app; press **Ctrl+C** there to stop that server. The app binds to localhost, with usage-stat collection disabled. Do not launch using `python app/main.py`: Streamlit needs its own runner for widgets/navigation/cache.

If .venv is missing, create it using the Phase 1 README setup first. An environment is not a dataset: installing packages does not create validated exports. This foundation requires the completed project outputs already present on disk.

## File-by-file architecture

| File | Purpose / decision |
| --- | --- |
| app/main.py | Entry point, page configuration, sidebar and four file-based st.Page registrations. Its small import bootstrap resolves the sibling app/src packages reliably |
| app/data.py | Manifest-checked, read-only CSV loading; required columns, dates, keys, counts and accounting contracts; in-memory st.cache_data |
| app/analytics.py | Pure filtering and recomputed sales/product/forecast/inventory metrics, separated from widgets for direct testing |
| app/scenarios.py | Session-only adapter: validates copied assumptions, materializes defaults and calls the existing simulator/accounting helpers |
| app/scenario_ui.py | Explicit-submit form, reset, persistent session inputs/results, charts and seven browser CSV downloads |
| app/components.py | Shared headings, page-scoped filters, KPI cards, number formatting, Plotly styling and friendly errors |
| app/views/sales.py | Historical sales overview and category/date filtering |
| app/views/products.py | Historical ranks, contribution, one-product trend, weekday exposure normalization and CV |
| app/views/forecasts.py | Frozen holdout comparison, selection-aware metrics, error chart and model table |
| app/views/inventory.py | Frozen default report plus the independent interactive planner below it |
| app/__init__.py | Marks app as an importable Python package; no loading/training side effect |
| .streamlit/config.toml | Localhost address, light theme, blue accents, readable colors and disabled usage statistics |
| tests/test_streamlit_app.py | Loader/schema/cache/filter/metric tests, real-data reconciliation and Streamlit AppTest page/widget coverage |
| tests/test_scenario_planner.py | 26 new scenario input, accounting, leakage, default-reconciliation and UI state/preservation tests |
| scripts/smoke_streamlit.py | Own hidden localhost server; health/HTML checks; optional --planner drives real form, downloads, navigation and reset |
| docs/streamlit_setup.md | This setup, behavior, provenance, troubleshooting and manual acceptance guide |

Phase 7A updated README.md, AGENTS.md, requirements.txt and src/verify_environment.py. Phase 7B updates the README, working scope, inventory page, sidebar, shared chart accessibility labels, smoke script and this guide; it adds two planner modules, tests and the user guide. No new runtime dependency, pipeline export or model artifact is created. The original app/.gitkeep placeholder remains harmless.

The views directory is intentionally not named pages: navigation is explicitly managed by st.navigation, rather than mixing legacy automatic page discovery with the new router. Each script registers/executes its own rendering function through the shared error handler. Native Streamlit containers/columns and one theme keep styling simple and responsive, without fragile DOM selectors or third-party UI components.

## Exact data sources and grains

| Source | Use and grain |
| --- | --- |
| data/exports/bi/fact_sales.csv | 191,300 historical training item-store-date rows, date_key 1–1913, six source measures/audit fields plus keys |
| data/exports/bi/dim_product.csv | 100 unique item_id rows with dept_id and cat_id |
| data/exports/bi/dim_store.csv | Unique store_id/state_id dimension; CA_1 is validated |
| data/exports/bi/dim_date.csv | 1,913 historical date_key rows with calendar_date/month_start/weekday/iso_weekday |
| data/exports/analytics_manifest.json | SQL source CSV schemas, row counts and checksums |
| data/exports/forecasting/powerbi/forecast_comparison.csv | 2,800 unique holdout item/store/date_key rows, actual_units once and baseline_predicted_units/lightgbm_predicted_units side by side |
| Its reporting_manifest.json | Forecast-report checksum and provenance |
| data/exports/inventory/powerbi/illustrative_weekly_review/inventory_daily.csv | 5,600 scenario/policy/item/store/date_key counterfactual inventory rows; no actual-demand column |
| Same folder / inventory_demand.csv | Unique 2,800-row observed_sales_proxy_units table, not duplicated per policy |
| Same folder / inventory_orders.csv | 420 newly placed simulated orders with order/arrival date keys |
| Same folder / dim_inventory_policy.csv | seasonal_naive_7 / Seasonal naive; lightgbm_recursive / LightGBM |
| Same folder / dim_inventory_scenario.csv | Fixed illustrative_weekly_review metadata and hypothetical labels |
| data/exports/inventory/illustrative_weekly_review/inventory_recommendations.csv | 800 item-policy-review rows, including explicit blocked_forecast_horizon decisions |
| Same folder / inventory_assumptions.csv | 100 scenario/item/store origin-assumption rows, identical across policies |
| data/exports/inventory/powerbi/illustrative_weekly_review/inventory_bi_manifest.json | Exact paths, schemas/counts and hashes of the seven inventory imports |

All names/types were inspected, not guessed. The fact_sales fields used are units_sold, estimated_gross_sales_value, sell_price, priced_units, unpriced_units and is_price_missing. Dimension joins use one-to-many validation and do not multiply rows. Forecast calendar_date is already present; no weekly price fact is rejoined. Inventory CSV paths are taken from the verified Phase 6B manifest.

The app does not open the DuckDB file, raw M5 CSVs or LightGBM model. It uses SQL's validated exports and pure shared functions from src/forecasting.py, src/inventory_simulation.py and src/powerbi_inventory.py. Importing those helpers does not execute their command-line builders. The planner additionally reads config/inventory_scenarios.json without editing it. Only an explicit Calculate Scenario submit calls simulate_product; it never calls the file-writing inventory CLI, train or predict. Immutable CSV caching is separate from per-session scenario state; scenario outputs are not shared/cached between users.

## Integrity and caching

Each access checks the consumed file's SHA-256 against its manifest before using a cache entry. The digest, path and validation contract participate in the cache key. The cache is memory-only and returns independent copies, preventing a filtered view from mutating another page's data. A changed CSV is rejected even if an older cache entry exists.

Required fields, non-null unique keys, strict ISO dates, expected row counts, numeric validity, period boundaries, product/store/date foreign keys, coverage flags and inventory fulfillment accounting are checked. Missing files or corrupt schemas produce a helpful message instead of mock data. Missing listed prices remain missing; all-unpriced estimated value is undefined rather than invented as zero.

The app validates the data it consumes; it does not rerun every previous pipeline or treat mutable PBIX files as immutable CSV contracts. UI loading writes no original file. Charts and tables recalculate from the verified rows in memory.

## Using Page 1: Sales Overview

This page is **training only**, 29 January 2011–24 April 2016. It never appends holdout sales to historical units. Defaults reproduce:

- Total units **2,383,118**.
- Estimated historical gross sales value **4,279,610.52**.
- Average daily assortment units **1,245.75**.
- Price row coverage **95.31%**.

Use the Categories multiselect and inclusive Date range. Clearing all categories means an empty selection, not an implicit reset to all. The app shows a clear no-observations message and no KPI cards. Select both date endpoints when editing a range.

Charts show monthly units, category volume and estimated listed-price sales value. Boundary months may be partial. Gross sales value sums only priced rows and is **not profit, verified receipts or net sales**; no currency symbol is assumed because provenance has not independently established currency. Unit coverage is separately available in the data expander.

## Using Page 2: Product Performance

Category, product and date filters define the ranking cohort. Product=All products is an explicit option; select an ID to focus on it. Top/bottom lists contain up to 10 products, break unit ties by item_id, and describe only the selected high-volume catalog, not all M5 products.

Category contribution is **share of units in the current app selection**. With all categories it matches SQL's 89.70% FOODS share. Selecting only FOODS makes its selected-scope share 100%; this differs intentionally from the earlier Power BI catalog-share measure whose denominator ignores product/category filters. The chart title labels the selection denominator so the two definitions are not confused.

The one-product inspection dropdown affects only its daily history chart, while the upper filters control the whole page. Weekday bars divide aggregate units by distinct observed dates of that weekday; they do not merely compare weekday totals with unequal exposure.

CV is population daily-unit standard deviation / mean for a product/store, with zero-sales observations included. Zero means give undefined CV. A one-day selection has zero population variability when units are positive. CV describes observed historical variation, not forecast error, a calibrated inventory risk or proof of stockouts.

## Using Page 3: AI Demand Forecasting

This is the **final historical holdout**, 25 April–22 May 2016, origin 24 April 2016. Defaults reproduce:

| Metric | LightGBM | Seasonal naive |
| --- | ---: | ---: |
| Actual units | 32,343 | same single observed total |
| Predicted units | 27,933.54 | 30,156.00 |
| MAE, units/item-day | 4.532192 | 5.783929 |
| WAPE | 39.236115% | 50.072659% |
| Mean signed bias | -1.574808 | -0.781071 |

Relative WAPE reduction is **21.641638%**. Lower absolute errors coexist with stronger net underprediction. Product/date/category filters recompute scores from finalized predictions; they never retrain the model, re-predict targets or select a new configuration.

MAE uses item-day absolute errors, WAPE pools their absolute errors over actual units, and bias is mean(prediction − actual). WAPE is undefined when actual units total zero; relative reduction is undefined for zero/undefined baseline WAPE. The cards use a dash for undefined values, not zero or infinite accuracy. No 100%−WAPE accuracy claim is made.

The daily line chart sums actuals once, plus each model's predictions. Aggregate lines can hide offsetting product errors. The product-error chart shows up to 15 highest ML MAEs in the selected scope, with the full table in an expander; no favorable examples are silently selected. The static warning is explicitly a full-cohort reference, while card values reflect current filters.

## Using Page 4: Inventory Decision Support

The scenario is fixed to **illustrative_weekly_review**. Select one policy for cards/recommendations. The side-by-side comparison and stock trend show both alternatives for the same category/product/date scope. Observed demand is read from the unique demand fact and is **never added across the two counterfactuals**.

| Default simulated result | Seasonal naive | LightGBM |
| --- | ---: | ---: |
| Shortage units | 5,645 | 6,330 |
| Stockout product-days | 414 | 490 |
| Immediate unit fill rate | 82.55% | 80.43% |
| Average total ending stock | 5,186.64 | 4,855.68 |
| Holding cost | 2,904.52 CU | 2,719.18 CU |
| Ordering cost | 422.00 CU | 418.00 CU |
| Shortage penalty | 28,225.00 CU | 31,650.00 CU |
| Total simulated cost | 31,551.52 CU | 34,787.18 CU |
| Blocked reviews | 100 | 100 |

Fill rate is immediate fulfillment / unique observed proxy demand, not an average of product percentages. Average total stock is sum of ending stock / distinct selected dates, not the average of 2,800 product-day rows. Policy costs remain undefined if assumptions are unpriced.

The example has generally 100 starting units/item, 3-day lead, 7-day review, 10 safety units, MOQ 12 and pack 6. FOODS_1_004 has documented overrides and a hypothetical PO. Costs use arbitrary **hypothetical CU**, not actual Walmart expenses, profit or savings. The expander displays the selected products' origin assumptions read-only.

There were 100 blocked reviews per policy because the 28-day forecasts could not cover the complete remaining lead+review interval. Blank targets and blocked statuses must stay visible. Date filters summarize part of the already frozen run; they do not restart stock balances or compute new replenishment decisions. The default LightGBM scenario incurred 685 more shortage units and 3,235.66 CU more simulated cost, despite better forecast errors. Censoring and terminal-horizon behavior limit interpretation.

## Tests and smoke checks

Phase 7A validation on 2026-11-16: **178 pytest tests passed in 55.37 seconds**, including 17 new application tests; **28 SQL checks passed**; environment verification passed with Python 3.12.10, Streamlit 1.67.0 and Plotly 7.1.0. The standalone startup smoke check returned HTTP 200 / `ok` for health and HTTP 200 for the application HTML, then stopped its own server. Source fingerprint comparisons passed through app navigation and reruns. No manual browser visual/accessibility acceptance has been performed by these checks.

Phase 7B validation on 2026-11-16: the latest full run had **204 pytest tests pass in 40.69 seconds**, including 26 new planner tests; **28 SQL checks passed**. After the final PO parsing type correction, the 26 focused planner tests passed again in **7.37 seconds**. Static checks on all seven edited/new Python files passed with the optional development tool ty 0.0.104. The extended running-server smoke passed scenario submission, all seven CSV downloads, data grains, navigation/session persistence and reset, with no console warnings/tracebacks. Default scenario results reconciled to the existing frozen outputs. Original source fingerprints remained unchanged through custom calculations. Browser visual/accessibility acceptance remains manual.

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pytest tests\test_streamlit_app.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py --planner
```

Streamlit's [AppTest](https://docs.streamlit.io/develop/api-reference/app-testing/st.testing.v1.apptest) executes all four file-based pages, switches navigation, changes widgets and checks runtime errors/metrics. It is not a real browser. Tests cover hashes/schema failures, cache-copy isolation, empty filters, SQL/baseline/ML metric reconciliation, CV/weekday patterns, unique inventory demand, selected-policy results, missing-file messages, and preservation through navigation/reruns. Guards reject model training/prediction regeneration and simulation without explicit submit. Planner tests separately confirm that only valid submissions call the original engine.

The standalone smoke script checks HTTP health and the app HTML on a temporary localhost port, then terminates only its own server. It does not open a GUI, publish the application or stop another running user server. A passing health endpoint alone does not prove a page's Python/JavaScript rendered; AppTest supplies the separate Python page/widget checks.

## Common errors

- **Missing verified export/manifest:** follow the relevant earlier-phase instructions to prepare it outside this app. Do not substitute random rows or change CSV totals. The message names the missing path.
- **Checksum mismatch:** investigate the source/manifest discrepancy. Do not edit the expected hash to hide an unknown data change. The app will not serve a stale cached result as a fallback.
- **No categories/products/dates match:** restore a category or All products, then widen the inclusive date range. Empty selections are deliberate and safe.
- **Only one endpoint selected:** choose an end date; this temporary widget state does not trigger a failed KPI calculation.
- **Missing st.Page/st.navigation or chart width errors:** run installation with the exact project interpreter and pinned requirements. Verify Streamlit 1.67.0 / Plotly 7.1.0.
- **ModuleNotFoundError:** use the virtual environment interpreter, launch the app with `-m streamlit`, and keep this repository structure. The main bootstrap resolves app/src imports; data paths resolve from the repository, not an assumed working directory.
- **Port already in use:** use `--server.port 8502` and open that localhost port. Do not stop unrelated Python processes.
- **pytest Windows temporary-link cleanup denial:** run from a terminal with access to your own temporary directory. This environment required an approved out-of-sandbox test run; no original data deletion is needed.

## Manual browser acceptance still required

1. Open localhost:8501, visit all pages, and confirm charts/legends/tooltips render in your browser.
2. Verify default cards against the reference tables, then select one product and a date subset. Confirm navigation keeps training and holdout widget states separate.
3. Clear Categories: verify a helpful empty-state message and no misleading zero metrics. Restore selections.
4. Switch inventory policy: demand stays single-copy, but shortages/costs change to the proper policy. Review blocked rows and hypothetical warnings.
5. Check desktop and narrow-window layout, text contrast, keyboard access to controls, long product labels, date entry and Plotly zoom/hover behavior. AppTest does not validate visual appearance or assistive-technology behavior.
6. Inspect server logs for unexpected runtime errors; confirm no new upstream datasets/models or PBIX changes.

The owner reports a deployed [synthetic demonstration](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/); see [deployment configuration](streamlit_deployment.md) and [current validation limits](portfolio_validation.md). Original M5 data remains local/private. No application authentication or live data refresh service is configured. Sources stay read-only; scenario results are temporary, per-session calculations and browser downloads.

## Phase 7B and remaining work

The interactive form, hypothetical stock/PO/supplier/cost inputs, identical-assumption policy comparison, session persistence, charts and CSV downloads are implemented. Follow [the scenario guide](scenario_planning_guide.md) for full instructions and manual acceptance. Durable scenario storage/versioning, authentication/hosting, custom per-product editors, backlog controls and operational integrations remain future work. Model retraining is never an implicit scenario action.
