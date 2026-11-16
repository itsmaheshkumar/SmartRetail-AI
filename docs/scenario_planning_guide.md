# Phase 7B: interactive inventory scenario planner

This planner asks: **under specified hypothetical stock, supplier and cost assumptions, how would the existing replenishment policy behave with each frozen forecast?** It is a retrospective what-if tool, not an optimizer or a purchasing system. Forecast accuracy improvements do not guarantee better stock availability or lower inventory costs.

## Start the app on Windows

Open PowerShell:

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app\main.py
```

Open http://localhost:8501, choose **Inventory Decision Support**, then scroll past the frozen reference report to **Interactive scenario planner**. The original report remains unchanged; its category, product, policy and date filters do not scope this separate planner.

## First run: reproduce the original assumptions

1. Click **Reset to Default**. This resets the planner and removes its last calculated result; it does not edit a source JSON or saved simulation.
2. Leave **Numeric assumption mode = Original product defaults**. The numeric fields are disabled because original per-product overrides are being retained.
3. Leave all 100 **Scenario products** selected and **Scenario forecasting policy = Compare both policies**.
4. Keep the default purchase-order CSV. It contains 24 hypothetical units for FOODS_1_004 arriving on day 3.
5. Click **Calculate Scenario**. This is the only control that runs a new simulation.
6. Review the assumptions snapshot, policy KPIs, inventory/shortage/stockout trends, recommendations and blocked-review warnings.

The adapter was checked against the existing frozen references, not tuned to improve them:

| Hypothetical outcome | Seasonal naive | LightGBM |
| --- | ---: | ---: |
| Shortage units | 5,645 | 6,330 |
| Stockout product-days | 414 | 490 |
| Unit fill rate | 82.55% | 80.43% |
| Average total ending on-hand | 5,186.64 | 4,855.68 |
| Holding cost, CU | 2,904.52 | 2,719.18 |
| Ordering cost, CU | 422.00 | 418.00 |
| Shortage penalty, CU | 28,225.00 | 31,650.00 |
| Total simulated cost, CU | 31,551.52 | 34,787.18 |
| Blocked product reviews | 100 | 100 |

Unique observed-demand proxy is **32,343 units**, displayed once above the alternatives. The LightGBM-minus-baseline simulated cost difference is **+3,235.66 hypothetical CU**. A positive difference means higher LightGBM cost, not savings. These are counterfactual scenario outcomes, not Walmart stockouts or financial expenses.

## Change hypothetical assumptions

1. Set **Numeric assumption mode = Shared custom inputs** before editing the form.
2. Select one or several products. Empty selections are rejected.
3. Choose LightGBM, Seasonal naive, or Compare both policies.
4. Enter the shared numeric settings below. They apply **separately to every selected product**, replacing all original numeric item overrides. Products do not share one inventory pool.
5. Edit purchase orders as needed. Click Calculate Scenario to submit the complete form.

| Input | Meaning and server validation |
| --- | --- |
| Starting on-hand | Usable physical units per item, whole 0–1,000,000 |
| Supplier lead time | Calendar days from order to receipt, whole 0–365; 0 is an idealized same-day receipt |
| Review period | Whole 1–365 calendar days; first review occurs on simulation day 1 |
| Safety stock | Fixed buffer units per item, whole 0–1,000,000; not a calibrated service-level estimate |
| MOQ | Minimum units if a positive order is needed, whole 0–1,000,000 |
| Pack size | Whole 1–1,000,000; positive orders round upward to this multiple |
| Holding cost | Hypothetical CU per ending-stock unit per day, finite 0–1,000,000 |
| Shortage penalty | Hypothetical CU per newly unfilled observed-demand unit, finite 0–1,000,000 |
| Ordering cost | Hypothetical CU per positive replenishment order, finite 0–1,000,000 |

The interactive phase supports the original **lost-sales** mode with zero initial backlog. It does not expose backorder mode, missing/unpriced cost rates or different custom numeric settings per product. Original-mode product overrides are retained: FOODS_1_004 starts with 25 units, safety stock 5 and MOQ 6; generic defaults are 100/10/12. Generic lead/review/pack are 3/7/6 and rates are 0.02/5/2 CU.

### Multiple outstanding purchase orders

The CSV text box supports any selected product and multiple rows:

```csv
item_id,quantity,arrival_day
FOODS_3_090,24,1
FOODS_3_090,12,5
```

Columns must be exactly in this order. Quantities are positive whole numbers up to 1,000,000. **Arrival day 1 = 2016-04-25**, day 3 = 2016-04-27, day 28 = 2016-05-22. Arrival days must be 1–365. Initial POs arrive at the start of that day before the review and fulfillment. Each row is a separate PO; repeated rows intentionally count twice. Unknown product IDs, fractions, negative numbers, day 0 and malformed headers are rejected. Limit: 1,000 rows / 100,000 characters.

Clear all text, or retain only the header, for no initial POs. POs for known but unselected products are ignored and do not prevent a one-product calculation. Inspect the completed assumptions table to see exactly which POs applied. POs after day 28 remain outstanding; they do not create forecasts or receipts inside this run. A PO beyond the protection interval is excluded from the effective decision position but remains in the outstanding pipeline.

For a simple learning example, choose only FOODS_3_090, select both policies, enter 50 starting units and the two POs above, then Calculate. This is a demonstration input, not a recommendation derived from holdout performance; no result is claimed until calculated. Change one assumption at a time to understand the accounting, without selecting an allegedly optimal policy using these same holdout sales.

## Form, state and results

- Form edits are batched: no simulation runs while typing. Submit before leaving if you want those edits sent to Python. Unsubmitted browser-only edits are not guaranteed to survive navigation.
- Submitted values and the completed result persist through Streamlit page navigation and ordinary reruns. Changing reference-report filters does not run or filter the planner.
- Mode changes rerun the page to enable/disable numeric inputs, but never simulate. Set the mode first, then fill the form.
- The result is labeled **Last completed scenario** and shows its product count, mode and exact assumptions. Draft inputs never silently relabel an old result. An invalid submit shows an error and retains the previous completed result, if present.
- Each browser session has its own state. A hard browser reload/reconnect, closed tab or server restart can lose it. No database or server-side scenario persistence is configured; download results before ending the session.
- Reset clears the completed result and restores the original product list, settings, original PO and comparison choice; it does not run another simulation.

## What the existing engine calculates

At the start of a review day, after receiving scheduled arrivals:

1. Protection period = supplier lead time + review period.
2. Book inventory position = on-hand + outstanding PO units − backlog (backlog is zero in this UI).
3. Effective decision position includes only POs arriving within the protection interval.
4. Target = sum of frozen forecasts over that interval + fixed safety stock.
5. Raw reorder = max(0, target − effective position).
6. If raw reorder is positive, order = ceil(max(raw reorder, MOQ) / pack size) × pack size. Otherwise order zero.

Only after ordering does that day's observed-sales proxy consume available stock. Fulfilled units = min(available stock, observed demand); shortage = observed demand − fulfillment. Ending stock is nonnegative, carries to tomorrow, and incurs the entered holding rate. Daily total cost = holding + shortage penalty + ordering cost. The existing engine checks stock carry-forward, PO pipeline conservation, demand accounting and cost accounting for every product-policy run.

Fill rate = total fulfilled / unique observed demand ×100, undefined when demand is zero. Average total on-hand = sum of ending product-day stock / number of calendar days (28), not mean across product-day rows. No percentage is calculated by averaging product percentages.

Both alternatives receive identical starting stock, POs and rates. Earlier observed demand can change later simulated stock positions; today's and future actual demand cannot enter today's ordering decision. The forecasts remain frozen at d_1913. No LightGBM fitting, prediction regeneration or inventory parameter search occurs.

## Forecast horizon and interpretation limits

All selected products use the same **2016-04-25–2016-05-22**, d_1914–d_1941 boundaries. There is no interactive start-date shift or shortened horizon: the reference report's date filter does not restart a custom run. If any review requires unavailable forecast days, it is blocked, target fields stay blank and order quantity is zero. If lead + review exceeds 28, even the first review is blocked. No future actuals, zeros or repeated forecasts fill the gap.

Ending on-hand and outstanding orders have no terminal value in this finite-horizon comparison. This can bias policy comparisons near the endpoint. Observed M5 sales can be censored by unknown real stockouts; they are not measured unconstrained demand. Supplier capacity, shelf life, lost customer goodwill, cancellations and live purchase execution are outside scope. The costs are arbitrary hypothetical CU, not dollars, actual expenses, profit or real savings.

## Downloads and data grains

Seven CSVs are generated as in-memory bytes and downloaded by your browser, named `interactive_<signature>_<table>.csv`. No project directory is written. The deterministic signature includes the selected configuration, policies and source snapshot; a run never reuses another user's output cache.

| Table | Grain / purpose |
| --- | --- |
| demand | One item-store-date row, without policy: observed-demand proxy counted once |
| daily | One scenario-policy-item-store-date row: stock/cost ledger, with no actual-demand column |
| comparison | One scenario-policy row: mutually exclusive alternatives, never sum across policies |
| recommendations | One scenario-policy-item-store-review date, including blocked decisions |
| orders | One scenario-policy-item-store-order ID for positive new replenishments |
| pending_orders | One scenario-policy-item-store-order ID still outstanding at day 28 |
| assumptions | One scenario-item-store row, shared by every compared policy |

Use `(item_id, store_id, date_key)` to reference unique demand from daily; choose one policy before summing demand after a join. `calendar_date` is ISO date text in downloads. Review/order/arrival dates retain their descriptive columns. Rows with the same order ID under different products/policies are separate orders. Empty orders tables retain headers.

## Code structure and validation

- `app/scenarios.py`: validates and materializes copied configuration, then calls **existing** `simulate_product`, `assert_accounting` and `summarize`. It creates no competing inventory engine or file-writing pipeline. The original CLI is not called because it writes saved output files.
- `app/scenario_ui.py`: form, reset callback, per-session state, result charts/tables and downloads. Only the submit branch calls the adapter.
- `app/views/inventory.py`: keeps the original reporting section and adds the independent planner below it.
- `tests/test_scenario_planner.py`: input errors, default reconciliation, stock/safety/lead/review changes, POs, MOQ/pack, zero demand, accounting, future-sales boundaries, reproducibility, no retraining, UI navigation/reset and protected-file preservation.

```powershell
.\.venv\Scripts\python.exe -m pytest tests\test_scenario_planner.py -q
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py --planner
```

The optional `--planner` smoke flag starts its own hidden localhost server with the agent API enabled on a temporary port, drives the form, reads downloaded CSVs, navigates away/back, resets and checks console output. It stops only its own process. The API is **not** enabled in normal app configuration. AppTest and the agent API exercise Python behavior; a browser is still needed for visual acceptance.

Actual Phase 7B checks: 204 tests passed in the latest full run (40.69 seconds), 28 SQL checks passed, and the running-server planner smoke passed. After the final PO parsing type correction, all 26 focused tests passed again (7.37 seconds). Source preservation assertions passed through scenario submission, reruns, page navigation and reset. Static checking passed for all seven edited/new Python files. The checker is development-only; it is not required to launch the app or added to requirements.txt. To repeat it optionally:

```powershell
.\.venv\Scripts\python.exe -m pip install ty==0.0.104
.\.venv\Scripts\python.exe -m ty check app/scenarios.py app/scenario_ui.py app/views/inventory.py app/main.py app/components.py scripts/smoke_streamlit.py tests/test_scenario_planner.py
```

## Manual browser acceptance and portfolio preparation

1. Reproduce the default comparison above; confirm the unique demand card is 32,343, not 64,686.
2. Select one product in custom mode; change starting stock, safety stock, lead/review, MOQ/pack, rates and POs. Submit and inspect the exact assumptions, receipt dates and rounded order quantities.
3. Try no products, malformed PO CSV and a protection period beyond 28. Confirm helpful errors/blocking rather than fabricated forecasts or negative stock.
4. Navigate to Sales Overview and back after submission. Confirm values/results remain and no new calculation runs. Change reference filters: planner outputs should remain unchanged.
5. Download the seven CSVs. Open in Excel, verify ISO dates, headers for empty tables, unique demand and separate policies. Compare selected totals to the UI.
6. Reset and confirm the result disappears, defaults return and the original reference section still reconciles.
7. Inspect charts, legends, keyboard focus, tooltips, narrow-window layout and server console in a real browser.

Before final GitHub portfolio preparation, complete those visual/accessibility checks, capture screenshots, review README claims, document local-data availability and licensing, and inspect ignore rules/staged files. Raw datasets, generated exports, models and PBIX files remain ignored. The [first-commit audit](repository_audit.md) records the earlier Git review; the current repository is on main with a configured GitHub remote. No commit or publication is performed automatically. Public hosting uses the independent synthetic mode documented in the [deployment guide](streamlit_deployment.md), not these offline M5 results. Authentication, durable saved scenarios, per-product custom editors, backorder controls and operational supplier integrations remain future work.
