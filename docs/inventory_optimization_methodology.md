# Phase 6A: model-assisted inventory planning and replenishment simulation

## Business problem and scope

A forecast does not directly tell a retailer how much to order. Replenishment also needs current stock, purchase-order timing, lead time, review cadence, safety stock, and ordering constraints. This phase implements a transparent periodic-review order-up-to rule and a daily accounting simulator. It is a **model-assisted policy simulation**, not a mathematical optimizer, a live purchasing system, or a proven optimal inventory policy.

The source forecasts and observed sales are real project outputs. **Inventory balances, purchase orders, lead times, service assumptions, and financial rates in the examples are hypothetical**, not Walmart records. Generated purchase orders are simulation records only; none are sent to a supplier. Observed M5 sales are used as a demand proxy and may already be censored by unknown real stockouts.

Existing raw/processed datasets, the LightGBM model, baseline/ML forecasts, SQL/database files, forecasting/Power BI exports and PBIX reports are read-only inputs. No production model is retrained, no frozen prediction is changed, and no safety-stock/policy parameter is selected using final holdout outcomes.

## Inspected sources and exact mappings

The project rules, baseline/LightGBM methodology, existing modules, dependencies, and actual prediction/evaluation schemas were inspected. No inventory module existed previously. Existing forecasting, integrity, and table-key helpers are reused rather than copying model training or evaluation logic.

The main input is the validated wide table:

`data/exports/forecasting/powerbi/forecast_comparison.csv`

It has 2,800 unique `(item_id,store_id,date_key)` rows, CA_1, 100 products, keys 1914–1941, ISO dates 2016-04-25–2016-05-22. Relevant fields:

| Exact field | Use |
| --- | --- |
| item_id, store_id, date_key, calendar_date, d | Item-store-day identity; date_key is an M5 day number |
| baseline_predicted_units | Frozen seasonal-naive point forecast |
| lightgbm_predicted_units | Frozen clamped recursive LightGBM point forecast |
| actual_units | Observed historical sales, used only after that day's decision |
| forecast_origin_day_number | 1913, verified before simulation |

Model labels remain `seasonal_naive_7` and `lightgbm_recursive`. The separate original files were also inspected: Phase 5A `baseline_predictions.csv` has day_number/date/d/prediction; Phase 5B `final_predictions.csv` adds raw_prediction and recursion/origin fields; `holdout_evaluation.parquet` has model, units_sold, prediction and errors. Sales are integer counts; ML forecasts remain floating-point estimates. Source checksum chains connect the reporting table to those original predictions, models and actuals.

The pipeline verifies those frozen inputs. It snapshots the **current** state of all protected files before running and compares hashes afterward. PBIX files may legitimately have been edited by the user since Phase 5C, so their current state is protected rather than requiring an outdated dashboard hash. No source file is opened for writing.

## Configuring assumptions before a run

Edit **config/inventory_scenarios.json**, not a source dataset. The default scenario was specified before the first simulation and was not adjusted after seeing results. A second independently specified example illustrates backlog accounting; it is not selected as a better policy.

Each scenario has scenario_id, input_status, description, cost_unit, shortage_mode, product defaults, and optional item/store overrides. Scenario IDs are safe filename identifiers. Overrides use actual item/store IDs and fail if duplicated or unknown. Every policy reads the **same materialized input objects** for each product, including the same initial purchase orders and lead times.

| Field | Meaning / validation |
| --- | --- |
| on_hand_units | Initial usable physical units, whole number ≥0 |
| outstanding_orders | List of unique order_id, positive whole quantity, ISO arrival_date |
| initial_backorders | Known initial backlog, whole ≥0; only allowed in backorder mode |
| lead_time_days | Whole calendar days, 0–365; 0 is idealized same-day receipt |
| review_period_days | Whole calendar days, 1–365; first review is simulation day 1 |
| safety_stock_method | fixed_quantity only in this phase |
| safety_stock_units | Explicit buffer units, whole ≥0 |
| minimum_order_quantity | MOQ when an order is needed, whole ≥0 |
| order_pack_size | Positive whole units per pack |
| holding_cost_per_unit_day | Nonnegative finite assumed rate or null |
| shortage_penalty_per_unit | Nonnegative finite assumed rate or null |
| ordering_cost_per_order | Nonnegative finite fixed assumed cost per positive order or null |

Whole quantities are capped at 1 billion to reject unreasonable/overflow-prone inputs; fractional units, booleans as numbers, negatives, infinities and unknown fields are rejected. Overflowing cost calculations fail. Outstanding orders arriving before simulation start must be resolved explicitly, not silently treated as new arrivals. Arrival dates are whole calendar dates. Known future POs after the 28-day horizon are allowed and remain in the ending pipeline.

input_status is `hypothetical` for both examples. User-entered real-world values without verification should use `user_supplied_unverified`; changing that label alone does not validate their provenance. Keep a source/date record before using the system operationally.

### Default illustrative_weekly_review assumptions

- Lost-sales mode, supplier lead time **3 days**, review period **7 days**, so protection period **10 days**.
- Each item starts with **100 units**, safety stock **10 units**, MOQ **12**, pack size **6**.
- FOODS_1_004 is an explicitly hypothetical override: on-hand **25**, safety stock **5**, MOQ **6**, pack size **6**, plus **24 units arriving 2016-04-27** under HYPOTHETICAL_PO_001.
- Total initial on-hand: **9,925 units**. Total initial on-order: **24 units**. No initial backorders.
- Holding rate **0.02 CU/unit/day**; shortage penalty **5 CU/newly unfilled unit**; ordering cost **2 CU/positive simulated order**. CU means arbitrary hypothetical cost units, not observed dollars or verified costs.

The illustrative_backorders scenario uses the same generic default rates/lead/review/MOQ/pack values, backorder mode, and a FOODS_1_004 override with 6 initial backorders and the example PO. It is available for explicit exploration; the headline results below concern only illustrative_weekly_review. Do not choose among scenarios by finding whichever gives the most favorable final-holdout result.

## Replenishment calculations

At a review's start-of-day state, after scheduled arrivals but before today's sales:

1. **Book inventory position** = on-hand + all outstanding order units − known backorders.
2. **Protection period P** = lead time L + review period R.
3. **Protection forecast D** = sum of the frozen model forecasts for dates `[review day, review day + P − 1]`.
4. **Safety stock S** = the configured fixed quantity.
5. **Target inventory position** = D + S.
6. **Raw suggested order** = max(0, target − decision inventory position).
7. If raw order >0, apply `ceil(max(raw order, MOQ) / pack size) × pack size`. If raw order =0, order zero even if MOQ is positive.

With normal on-order timing, the decision position equals book inventory position. An initial PO can arrive **after** the protection interval. Such units remain in book position but cannot satisfy that interval's demand, so the implementation also reports:

`effective_inventory_position = on-hand + POs due within protection interval − backorders`

The reorder rule uses this effective position and exports late_on_order_units plus a warning. This documented timing adjustment prevents a far-future PO from suppressing a currently needed order. It does not cancel that PO; later receipts can still create excess stock. Even a timely PO can arrive too late for some early-period demand, which the daily simulation exposes. Expedites, cancellation, supplier capacity and shelf-life are not modeled.

Negative **inventory position** is valid when backlog exceeds supply. Physical on-hand and order quantities are never negative. Forecast estimates are not rounded or altered; only the final physical order is rounded upward to pack/MOQ requirements.

### Explicit forecast-horizon rule

No demand is extrapolated beyond d_1941. If the full P-day protection forecast is unavailable, the review is **blocked_forecast_horizon**, order quantity is 0, and target/forecast demand/raw quantity are blank. This is a blocked decision, not a claim that no replenishment is needed.

For the default L=3/R=7 assumptions, reviews occur 25 April, 2 May, 9 May and 16 May. The final review requires forecasts through 25 May, beyond the available 22 May endpoint. Therefore **100 product reviews per policy are blocked**, **200 total**. Known scheduled arrivals still occur; sales and inventory accounting continue through day 28. End-of-horizon run-off is a material limitation: this is not a steady-state or terminal-value-complete inventory comparison.

For a longer operational simulation, obtain a legitimate longer forecast or explicitly design an alternative horizon policy before running. Do not fill missing days with actual sales, zero demand, or undocumented repeated forecasts.

## Safety stock and uncertainty

The only safety-stock method implemented is an explicit fixed unit quantity. It is a **business assumption**, not estimated inventory, a calibrated service level, a model confidence bound, or an optimal buffer. Neither the final holdout errors nor its negative bias are used to alter safety stock.

Training-only rolling residuals exist and could support a later uncertainty method, but that optional method is deliberately not implemented in this phase. A valid extension would need origin-specific protection-period error distributions, enough observations, clear quantile/service assumptions, and checks for dependence, item heterogeneity and censoring. Overall WAPE alone cannot be treated as a safety-stock quantity or uncertainty interval.

## Daily simulation timing and accounting

For each product and each forecast policy, use an independent state initialized from the same configuration. Reviews use frozen forecasts generated at d_1913; forecasts are not updated with holdout actuals.

Each calendar day:

1. Carry prior ending physical stock/backlog into beginning balances.
2. Receive all previously scheduled orders due at the **start of this day** and remove them from the pending pipeline.
3. If it is a review day, compute the recommendation using current stock, pending POs, known backlog and frozen forecasts. Do not read today's sales for this decision.
4. Place a positive simulated order once; schedule arrival at `order date + L calendar days`. If L=0, receive it immediately before fulfillment and charge its fixed ordering cost once.
5. Use available stock to clear known backlog first, if enabled.
6. Reveal **only today's observed sales value** as the retrospective demand proxy. Immediately fulfill min(remaining stock, today's sales). Record unfilled quantity as a new shortage.
7. In lost-sales mode discard the unserved demand; in backorder mode carry it as backlog. Never make on-hand negative.
8. Record ending inventory, backlog, pending supply and costs. Continue to the next day.

All actual values may be checked for input validity before looping, but no future actual value enters ordering calculations. Tests perturb today's and later actual sales and verify the morning recommendations through that day are unchanged. Later orders may legitimately change because earlier realized consumption changed known inventory.

Ledger identities checked for every product/policy:

- `begin inventory + arrivals − immediate fulfillment − backlog fulfillment = end inventory`.
- `immediate fulfillment + new shortage = observed-sales proxy`.
- `initial on-hand + all receipts − all stock-issued fulfillment = final on-hand`.
- `initial on-order + newly placed orders − all receipts = final on-order` (including zero-lead receipts).
- Backorder mode: `initial backlog + all new shortages − later backlog fulfillment = final backlog`.
- Every day's beginning inventory equals the previous day's ending inventory.

## Cost and KPI definitions

Holding cost = **end-of-day physical units × assumed holding rate**. Shortage penalty = **new shortage units × assumed penalty**. Backlogged units are not penalized again every day; later fulfillment does not erase their original service failure. Ordering cost = assumed fixed cost for each new positive replenishment order. Initial PO ordering costs are treated as sunk and excluded.

Total simulated cost = holding + shortage + new ordering costs. Acquisition cost of starting stock and replenishments, actual retail margins, salvage/terminal value, expediting, taxes and supplier constraints are excluded. Costs are hypothetical CU, not real financial outcomes.

If a rate is null, the component and total cost remain undefined; they do not become zero. known_cost_subtotal reports explicitly partial known components. Complete cost comparisons are valid only when all rates are supplied. Zero is an allowed **explicit** rate. Charts state unavailability rather than drawing missing costs as zero.

| KPI | Definition |
| --- | --- |
| Suggested reorder units | Pack/MOQ-adjusted quantity at each review; filter first review for initial recommendation |
| stockout_product_days | Count of product-days with positive new shortage, not days with zero ending stock |
| calendar_days_with_shortage | Number of dates with at least one product shortage; at most 28 |
| shortage_units | Sum of new unfilled proxy demand |
| unit_fill_rate_pct | 100 × immediate fulfilled units / observed-sales proxy units; undefined if total proxy demand is zero |
| average_inventory_units_per_product_day | Mean ending physical stock across item-days |
| average_total_inventory_units | Sum of all ending physical stock / 28 dates; average store-assortment stock, not per product |
| holding/shortage/ordering/total costs | Defined above; never silently average or fill undefined costs |

Fill rate measures immediate service, even in backorder mode. A later delivery that clears backlog does not turn the original same-day shortage into an immediate fill. Existing initial backlog is not added to the 28-day demand denominator. Never average product fill percentages to calculate the store fill rate: sum fulfilled units and demand first.

## Actual default-scenario simulation results

These are **executed counterfactual results under the fixed hypothetical assumptions**, not observed real inventory performance:

| KPI | Seasonal-naive-driven | LightGBM-driven |
| --- | ---: | ---: |
| Observed-sales proxy units | 32,343 | 32,343 |
| Immediate fulfilled units | 26,698 | 26,013 |
| Simulated shortage units | 5,645 | 6,330 |
| Stockout product-days (of 2,800) | 414 | 490 |
| Calendar days with ≥1 shortage | 20 | 24 |
| Unit fill rate | 82.546455% | 80.428532% |
| Average store-assortment ending stock | 5,186.64 | 4,855.68 |
| Average ending units per product-day | 51.866429 | 48.556786 |
| Total units ordered | 17,754 | 16,830 |
| Positive orders placed | 211 | 209 |
| Ending on-hand units | 1,005 | 766 |
| Hypothetical holding cost | 2,904.52 CU | 2,719.18 CU |
| Hypothetical shortage penalty | 28,225.00 CU | 31,650.00 CU |
| Hypothetical ordering cost | 422.00 CU | 418.00 CU |
| Total simulated cost | 31,551.52 CU | 34,787.18 CU |
| Horizon-blocked product reviews | 100 | 100 |

LightGBM-driven orders were 924 units lower. Holding cost was 185.34 CU lower and ordering cost 4 CU lower, but shortage penalty was 3,425 CU higher. Net **simulated** cost was **3,235.66 CU higher**, with **685 more shortage units** and **76 more stockout product-days**. Fill rate was lower by about **2.117924 percentage points**.

Thus the model with lower forecasting MAE/WAPE did **not** give the better inventory outcome in this scenario. Its stronger negative bias is consistent with lower order quantities, but this simulation does not prove a single causal explanation: initial balances, pack constraints, lead timing and terminal horizon behavior also matter.

Business recommendations supported by this exercise:

- Evaluate inventory service and cost jointly with forecast MAE/WAPE; do not choose an operational policy on accuracy alone.
- Obtain verified SKU-level stock, open orders, supplier calendars, costs and service requirements before any operational use. Flat example balances and buffers do not represent a retailer's actual assortment.
- Obtain forecasts covering every L+R review window before treating the 28-day comparison as operational or steady-state evidence. The blocked terminal reviews and run-off materially constrain conclusions.
- Investigate bias/uncertainty methods using training-only validation in a separately authorized phase. Do not use these holdout shortages to retrofit a favorable safety-stock quantity or claim savings.

No model winner, real stockout reduction, actual cash saving, or validated optimal policy is claimed.

## File purposes and output grains

| Source/config file | Purpose |
| --- | --- |
| `src/inventory_planning.py` | Validated immutable per-product inputs, example materialization, MOQ/pack adjustment, and forecast-only order-up-to calculation |
| `src/inventory_simulation.py` | Daily event loop, lost-sales/backorder accounting, cost completeness and KPI functions |
| `src/inventory_pipeline.py` | Reads frozen reporting data, applies identical scenarios, exports ledgers/reviews/KPIs, checks original-file hashes, generates charts |
| `config/inventory_scenarios.json` | Explicit hypothetical default/override/PO examples fixed before execution |
| `tests/test_inventory.py` | Edge cases, no-future-sales decision tests, conservation, cost math, deterministic repeatability and real output acceptance |
| `docs/inventory_optimization_methodology.md` | This business/technical learning guide, formulas, real simulation results and limitations |

No new Python dependency is required. Core code is deliberately split so a later Streamlit form can call pure planning/simulation functions without fitting a forecasting model or writing historical inputs.

Default output directory: **data/exports/inventory/illustrative_weekly_review/**. Every record identifies scenario/policy and labels its input status/cost unit where relevant.

| Output | Grain / purpose |
| --- | --- |
| inventory_assumptions.csv | 100 scenario/item/store rows; effective per-SKU inputs and JSON outstanding PO audit |
| inventory_recommendations.csv | 800 scenario/policy/item/store/review-date rows, including 200 explicit horizon blocks; first review gives 200 initial model-specific recommendations |
| inventory_daily_simulation.csv | 5,600 scenario/policy/item/store/date_key rows with beginning stock, arrivals, fulfillment, shortages, ending stock, orders and costs |
| inventory_orders.csv | One row per positive newly placed order, with expected arrival date; not actual purchase orders |
| inventory_open_orders_end.csv | Remaining pipeline, including POs due after simulation end; headers are retained even if empty |
| inventory_product_comparison.csv | 200 scenario/policy/item/store summaries, initial order recommendation and final balances |
| inventory_policy_comparison.csv | Two policy summaries with identical assumptions |
| inventory_policy_differences.csv | Long metric comparison with LightGBM minus baseline; values are hypothetical simulation differences |
| inventory_results.md | Generated readable scenario scores and horizon warnings |
| inventory_manifest.json | Config/source/output hashes, protected-file integrity, safety-stock/horizon rules, versions and row counts |
| charts/forecast_vs_inventory.png | Daily forecast flow versus available simulated stock; flow and stock are explicitly distinguished |
| charts/replenishment_orders_by_product.png | All 100 products' replenishment units, both policies |
| charts/daily_on_hand_inventory.png | Daily simulated closing stock by policy |
| charts/simulated_shortage_exposure.png | Daily unmet observed-sales proxy; not actual stockout evidence |
| charts/holding_vs_shortage_cost.png | Assumed holding/shortage/ordering cost components |
| charts/inventory_policy_comparison.png | Paired shortage/inventory/cost comparison |
| .matplotlib/ | Ignored local chart font cache only |

The export is deterministic under the same frozen sources/configuration. Manifest generation time changes across runs. Reruns replace only the selected scenario's named inventory outputs and never delete unrelated files. Another scenario writes to its own folder. Writes are sequential; require successful completion and a valid current manifest before consumption.

## Exact Windows PowerShell commands

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'

# Uses existing forecasts; no model fit or new prediction generation.
.\.venv\Scripts\python.exe -m src.inventory_pipeline --scenario illustrative_weekly_review

# Optional independently configured backlog example, in a separate folder.
.\.venv\Scripts\python.exe -m src.inventory_pipeline --scenario illustrative_backorders

# Tests and original SQL validation.
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
```

The inventory module itself never trains a model. Existing full-suite ML acceptance tests train small temporary test models; those do not change the frozen production estimator or select parameters using final holdout results. Current executed test totals are recorded in the README after the completed run.

Actual completed acceptance: **151 tests passed in 29.00 seconds**, including all prior analytical/model coverage and 31 inventory tests; **28 existing SQL checks passed**. The 139-file before/after audit confirmed no change to current original datasets, forecast exports, models, SQL files or Power BI files. An older Phase 5C test initially failed because the user had legitimately updated the PBIX since its old snapshot. Only that mutable PBIX assertion was excluded from the historical immutable-input contract; the current-phase PBIX hash is still checked by the new preservation audit. No historical export/manifest was rewritten to force a match, and no earlier test was deleted.

## Later Power BI and Streamlit integration

No dashboard or app is modified now. For Power BI, use inventory_daily_simulation as a separate fact with a unique `(scenario_id,policy,item_id,store_id,date_key)` grain. Connect existing dim_product/item_id, dim_store/store_id and **padded** dim_date/date_key using active single-direction dimension-to-fact relationships. These are holdout dates: do not apply Has Historical Rows = True.

Add separate scenario and policy dimensions/selectors. Require a single scenario and a single policy for demand/stock KPIs: the same observed demand appears in each counterfactual, so summing across policies doubles it. Use separate comparison measures or side-by-side policy visuals when comparing policies. Do not directly join inventory facts to sales or forecast facts. Assumptions, recommendations, orders and summaries have different grains and should not be appended to the daily ledger or joined in ways that multiply it.

Power BI fill rate = SUM(fulfilled_units)/SUM(observed_sales_proxy_units), blank for zero demand. Average store stock = SUM(ending_inventory_units)/distinct dates in a single scenario/policy. Costs are additive only within one explicitly priced scenario, with completeness checked; show unknown totals as blank. Future Streamlit inputs can edit a validated scenario object and call the same pure functions; save user assumptions separately and never overwrite original forecast/model files.
