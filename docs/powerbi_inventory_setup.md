# Phase 6B: Power BI Inventory Optimization & Decision Support

This is a reporting-preparation kit for **Page 4**, not an automatically built report. The working PBIX, earlier pages, historical/forecast data, inventory scenarios, simulation results and production model remain unchanged. DAX, Power Query and visuals must be accepted manually in Desktop.

The entire example concerns **hypothetical inventory and supplier/cost assumptions** evaluated against observed M5 sales as a possibly censored demand proxy. Do not label results as actual Walmart stockouts, verified costs, financial savings or a proven optimal policy.

## 1. Build and validate the reporting layer only

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m src.powerbi_inventory
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
```

Do not rerun inventory simulation, change parameters, retrain LightGBM, or regenerate forecasts for Phase 6B. The builder checks the frozen Phase 6A manifest, inspects all eight CSVs, validates accounting/assumptions, creates five projections/dimensions, and reuses two existing CSVs. No new dependency is required.

The full regression suite includes earlier synthetic/temporary model-training tests. Those never replace the frozen production model or select parameters from final holdout outcomes. Reporting code itself never calls model fitting, prediction, replenishment planning or the daily simulator.

## 2. Exact files to import

Use the project root `C:\Users\itsma\Documents\SmartRetail-AI`. Import **these seven tables**, with the exact query names below:

| Relative CSV path | Power BI query name | Rows | Grain / key |
| --- | --- | ---: | --- |
| `data/exports/inventory/powerbi/illustrative_weekly_review/inventory_daily.csv` | inventory_daily | 5,600 | scenario_id + policy + item_id + store_id + date_key |
| `data/exports/inventory/powerbi/illustrative_weekly_review/inventory_demand.csv` | inventory_demand | 2,800 | item_id + store_id + date_key, **one actual proxy observation** |
| `data/exports/inventory/powerbi/illustrative_weekly_review/inventory_orders.csv` | inventory_orders | 420 | scenario_id + policy + item_id + store_id + order_id |
| `data/exports/inventory/powerbi/illustrative_weekly_review/dim_inventory_policy.csv` | dim_inventory_policy | 2 | policy |
| `data/exports/inventory/powerbi/illustrative_weekly_review/dim_inventory_scenario.csv` | dim_inventory_scenario | 1 | scenario_id |
| `data/exports/inventory/illustrative_weekly_review/inventory_recommendations.csv` | inventory_reviews | 800 | scenario_id + policy + item_id + store_id + date_key |
| `data/exports/inventory/illustrative_weekly_review/inventory_assumptions.csv` | inventory_assumptions | 100 | scenario_id + item_id + store_id; independent of policy |

The last two are **existing unchanged exports**, not newly simulated data. Do not combine CSVs using a Folder connector: these files have different grains.

### What changed in the new BI projections

- inventory_daily preserves original inventory/service/cost fields but **removes observed_sales_proxy_units**. That field was repeated for counterfactual policies in the simulation ledger.
- inventory_demand stores the observed sales proxy **once**, totalling 32,343 units. It has no policy/scenario relationship because actual sales do not change when a counterfactual is selected.
- inventory_orders preserves the original order events and adds **order_date_key** and **arrival_date_key**, derived from actual ISO date fields using the established M5 day-number convention. Order ID alone is not globally unique: different products can have the same simulated date-based ID.
- dim_inventory_policy has `policy`, `policy_label`, `policy_sort`. Keys are exactly **seasonal_naive_7** and **lightgbm_recursive**, with labels **Seasonal naive** and **LightGBM**.
- dim_inventory_scenario has scenario_id, scenario_label, description, input_status, cost_unit, shortage_mode, start_date, end_date. The only exported scenario is **illustrative_weekly_review**, `hypothetical`, `CU_hypothetical`, `lost_sales`.

The kit covers one fixed 100-product, 28-day cohort, dates 25 April–22 May 2016 / d_1914–d_1941. Demand is shared across the same cohort/period; importing additional scenarios or periods later requires updating the reporting builder/contracts, not blindly appending mismatched files.

### Existing files used as reconciliation references, not additional report facts

| Phase 6A file | Grain / decision |
| --- | --- |
| inventory_policy_comparison.csv | Two whole-period policy totals. Do not import into the interactive model: it cannot respond to product/date slicers |
| inventory_product_comparison.csv | 200 whole-period product-policy summaries. Reference only; dates cannot filter these preaggregated rates |
| inventory_policy_differences.csv | Ten whole-period metric comparisons. Reference only; live differences are DAX |
| inventory_open_orders_end.csv | Empty ending-pipeline snapshot in this default scenario; do not import as a daily fact |
| inventory_daily_simulation.csv | Original 5,600-row ledger retained unchanged for audit; import the safer new inventory_daily projection instead |

There is no separate cost fact or blocked-count aggregate to double-count stock. Cost analysis uses daily cost columns; blocked counts use review status rows; the policy comparison visual recalculates from these facts. All original filenames, exact fields, inferred CSV types and row counts are listed in [powerbi_inventory_validation.md](powerbi_inventory_validation.md).

## 3. Open a copy and import

1. Open your current working report containing the earlier pages.
2. Immediately use **File → Save as** to create **powerbi/SmartRetail_AI_Inventory.pbix**. Work only in this copy; leave the existing report unchanged. The repository already ignores PBIX files because they embed data.
3. Record/check existing Page 1–3 totals before changing the copy. Do not remove existing tables or measures.
4. Choose **Home → Get data → Text/CSV**. Select the first file above, confirm UTF-8/comma, then **Transform Data**.
5. Rename the query exactly as in the table. Use First Row as Headers only if needed; do not promote a data row twice.
6. In Power Query use **Home → New Source → Text/CSV** for the remaining six files. Keep the query names exact even when the original recommendations file is renamed inventory_reviews.
7. Do not merge facts together in Power Query. Do not connect the original static summary files to the new facts.

## 4. Power Query types and field organization

CSV text has no native types. The manifest [inventory_bi_manifest.json](../data/exports/inventory/powerbi/illustrative_weekly_review/inventory_bi_manifest.json) records the exact schema for every import. Set types using the column icon or **Transform → Data Type**. For parsing problems use **Change Type → Using Locale → English (United States)**. Do not Fill Down or Replace Errors with zero.

| Table | Columns/groups | Type |
| --- | --- | --- |
| All applicable tables | scenario_id, policy, item_id, store_id, input_status, cost_unit, shortage_mode | Text |
| inventory_daily | calendar_date | Date |
| inventory_daily | date_key, forecast_origin_day_number, beginning_inventory_units, beginning_backorders, scheduled_arrival_units, same_day_order_arrival_units, total_arrival_units, available_before_fulfillment, backorders_fulfilled, fulfilled_units, shortage_units, ending_inventory_units, ending_backorders, ending_on_order_units, ordered_units, orders_placed | Whole Number |
| inventory_daily | forecast_units, holding_cost, shortage_penalty, ordering_cost, known_cost_subtotal, total_simulated_cost | Decimal Number |
| inventory_daily | stockout_day, costs_complete | True/False |
| inventory_daily | review_status | Text |
| inventory_demand | date_key, observed_sales_proxy_units | Whole Number |
| inventory_demand | calendar_date | Date |
| inventory_reviews | calendar_date | Date |
| inventory_reviews | date_key, protection_days, forecast_days_available, on_hand_at_review, on_order_units, backorders_at_review, inventory_position, effective_inventory_position, late_on_order_units, safety_stock_units, suggested_reorder_units | Whole Number; negative inventory position can be valid backlog, not negative physical stock |
| inventory_reviews | forecast_protection_units, target_inventory_position, raw_reorder_units | Decimal Number; **retain blanks on blocked reviews** |
| inventory_reviews | status, warning | Text |
| inventory_assumptions | on_hand_units, lead_time_days, review_period_days, safety_stock_units, minimum_order_quantity, order_pack_size, initial_backorders, initial_on_order_units | Whole Number |
| inventory_assumptions | holding_cost_per_unit_day, shortage_penalty_per_unit, ordering_cost_per_order | Decimal Number; retain null unknown rates |
| inventory_assumptions | safety_stock_method, outstanding_orders | Text; outstanding_orders is an audit JSON string, not extra daily stock |
| inventory_orders | order_id, source | Text |
| inventory_orders | quantity, order_date_key, arrival_date_key | Whole Number |
| inventory_orders | order_date, arrival_date | Date |
| dim_inventory_policy | policy, policy_label | Text |
| dim_inventory_policy | policy_sort | Whole Number |
| dim_inventory_scenario | scenario_id, scenario_label, description, input_status, cost_unit, shortage_mode | Text |
| dim_inventory_scenario | start_date, end_date | Date |

Use Decimal Number for costs/forecasts and format to two decimals later; do not round stored values in Power Query or assume a currency symbol. Quantity keys should be **Don't summarize** in the model. Hide raw fact numerics/foreign keys from report view after creating measures, so users do not accidentally sum snapshot stock or duplicate counterfactuals. Do not hide fields before setting relationships/types.

Click **Close & Apply**. Check table row counts against the import list.

## 5. Relationships: a multi-fact star, not fact-to-fact joins

Keep existing dim_product, dim_store and padded dim_date tables. Every new relationship below is **active, 1:* and Single direction from dimension to fact**. Do not accept autodetected 1:1/Both links simply because one snapshot currently has unique values.

| Many-side table | Dimension → fact key pairs |
| --- | --- |
| inventory_daily | dim_product[item_id] → item_id; dim_store[store_id] → store_id; dim_date[date_key] → date_key; dim_inventory_scenario[scenario_id] → scenario_id; dim_inventory_policy[policy] → policy |
| inventory_reviews | The same five pairs as inventory_daily |
| inventory_orders | Product/store/scenario/policy pairs above; **dim_date[date_key] → order_date_key** |
| inventory_assumptions | Product/store/scenario pairs only; **no date or policy relationship** |
| inventory_demand | Product/store/date pairs only; **no policy or scenario relationship** |

This is 21 active single-direction relationships. There are **no relationships between inventory facts**, to historical fact_sales, to forecast comparison facts, or between these dimensions themselves. In Model view choose **Manage relationships → New** and configure each pair. Verify a 1 at the dimension and * at the fact. Remove only incorrect automatically added links in the working copy, not source tables/files.

Do not create an active date relationship to both order_date_key and arrival_date_key. Order-date filtering is used here; arrival_date remains a visible detail. Future arrival-date analysis would need an explicitly inactive relationship plus dedicated measures, or a separate role-playing date dimension. The current kit does not implement that alternative.

This design follows Microsoft's [multi-fact relationship guidance](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-create-and-manage-relationships) and [advice against fact-to-fact many-to-many joins](https://learn.microsoft.com/en-us/power-bi/guidance/relationships-many-to-many). The generated [powerbi/inventory_model.json](../powerbi/inventory_model.json) lists every exact pair; it is a specification, not an executable PBIX/PBIP.

### Padded date table and holdout dates

The historical dim_date.csv ends at d_1913 and is insufficient by itself. Keep the existing full-year [dim_date.pq](../powerbi/dim_date.pq) query in your report: its padded calendar spans 2011-01-01–2016-12-31 (2,192 dates). Verify 2016-04-25 maps to key 1914 and 2016-05-22 to 1941. Mark calendar_date as the date column if not already configured; its values must be unique, non-null and contiguous.

The Python builder verifies a reference of that padding/key rule. It does not execute M or inspect your actual Desktop model. If the report is not padded, apply the existing Phase 4 date setup instructions in the new copy while retaining user custom columns and historical keys.

## 6. DAX measures and correct aggregation

Open [powerbi/inventory_measures.dax](../powerbi/inventory_measures.dax). Select inventory_daily → **Modeling → New measure**, paste one definition at a time, and press Enter. Create helpers in file order. Measures can have inventory_daily as home table even when they reference another fact.

Core definitions, reproduced here for convenient review:

```dax
Inventory Selection Valid =
IF (
    HASONEVALUE ( dim_inventory_scenario[scenario_id] )
        && HASONEVALUE ( dim_inventory_policy[policy] )
        && COUNTROWS ( inventory_daily ) > 0,
    1, 0
)

Observed Demand Proxy Units =
SUM ( inventory_demand[observed_sales_proxy_units] )

Total Simulated Shortage Units =
IF ( [Inventory Selection Valid] = 1, SUM ( inventory_daily[shortage_units] ) )

Simulated Stockout Product-Days =
IF (
    [Inventory Selection Valid] = 1,
    COALESCE ( COUNTROWS ( FILTER ( inventory_daily, inventory_daily[stockout_day] = TRUE () ) ), 0 )
)

Unit Fill Rate =
IF (
    [Inventory Selection Valid] = 1,
    DIVIDE ( SUM ( inventory_daily[fulfilled_units] ), [Observed Demand Proxy Units] )
)

Average On-Hand Inventory =
IF (
    [Inventory Selection Valid] = 1,
    DIVIDE ( SUM ( inventory_daily[ending_inventory_units] ), DISTINCTCOUNT ( inventory_daily[date_key] ) )
)

Inventory Holding Cost =
IF (
    [Inventory Selection Valid] = 1 && COUNTBLANK ( inventory_daily[holding_cost] ) = 0,
    SUM ( inventory_daily[holding_cost] )
)

Inventory Shortage Penalty =
IF (
    [Inventory Selection Valid] = 1 && COUNTBLANK ( inventory_daily[shortage_penalty] ) = 0,
    SUM ( inventory_daily[shortage_penalty] )
)

Inventory Ordering Cost =
IF (
    [Inventory Selection Valid] = 1 && COUNTBLANK ( inventory_daily[ordering_cost] ) = 0,
    SUM ( inventory_daily[ordering_cost] )
)

Total Simulated Inventory Cost =
IF (
    [Inventory Selection Valid] = 1 && COUNTBLANK ( inventory_daily[total_simulated_cost] ) = 0,
    SUM ( inventory_daily[total_simulated_cost] )
)

Suggested Reorder Quantity =
IF ( [Inventory Selection Valid] = 1, COALESCE ( SUM ( inventory_reviews[suggested_reorder_units] ), 0 ) )

Blocked Replenishment Reviews =
IF (
    [Inventory Selection Valid] = 1,
    COALESCE (
        CALCULATE ( COUNTROWS ( inventory_reviews ), inventory_reviews[status] = "blocked_forecast_horizon" ), 0
    )
)
```

The DAX file also contains five fixed **LightGBM minus baseline** comparisons: shortage units, total cost, fill-rate percentage points, average inventory and reorder units. Each uses this pattern:

```dax
Cost Difference ML Minus Baseline =
VAR ML =
    CALCULATE (
        [Total Simulated Inventory Cost], REMOVEFILTERS ( dim_inventory_policy ),
        dim_inventory_policy[policy] = "lightgbm_recursive"
    )
VAR Baseline =
    CALCULATE (
        [Total Simulated Inventory Cost], REMOVEFILTERS ( dim_inventory_policy ),
        dim_inventory_policy[policy] = "seasonal_naive_7"
    )
RETURN IF ( NOT ISBLANK ( ML ) && NOT ISBLANK ( Baseline ), ML - Baseline )
```

Only the policy dimension is cleared. Scenario, product, store and date filters stay applied. REMOVEFILTERS clears the whole policy dimension so a policy_label slicer does not accidentally intersect the forced counterpart. Comparisons intentionally ignore the chosen policy slicer; label them **LightGBM minus baseline, same scenario/product/date scope**. Positive cost/shortage difference means worse for ML, not savings. Negative average-stock difference means less stock, not automatically better performance.

### Formats and interpretation

| Measure(s) | Format / interpretation |
| --- | --- |
| Shortage, stockout product-days, reorder units, blocked reviews, Inventory Product-Day Rows, Observed Demand Proxy Units | Whole Number #,0; display units None during QA |
| Unit Fill Rate | Percentage 0.00%; weighted numerator/denominator, never AVG of product percentages |
| Average On-Hand Inventory | Decimal #,0.00; average **total selected-product** ending units per observed day, not AVG of 2,800 rows |
| Inventory Holding Cost, Inventory Shortage Penalty, Inventory Ordering Cost, Total Simulated Inventory Cost | Decimal #,0.00; titles include hypothetical CU; missing costs remain blank |
| Cost/average-inventory difference | Decimal with signs; hypothetical CU for cost |
| Shortage/reorder difference | Signed whole number |
| Fill Rate Difference PP ML Minus Baseline | Decimal `0.00" pp"`; already multiplied by 100, do not use Percentage format |
| Ending On-Hand Units | Decimal/whole; use ONLY on a daily date axis, blank for multi-day totals |
| Inventory Selection Status, Inventory Cost Status | Text cards/warnings |

Primary KPIs require one scenario and one policy **in filter context**. With no/multiple policies, they return blank instead of summing counterfactuals. The current scenario dimension has one row, so its default all-values context is already one scenario. A policy comparison visual places policy_label on its rows/axis, giving one policy context per row/bar; its grand total would mix policies and should be disabled.

Observed Demand Proxy Units is intentionally independent of policy and stored once: it remains 32,343 with no policy selected, not 64,686. Unit Fill Rate uses that unique denominator and the selected policy's immediate fulfilled units. Zero observed demand yields blank fill rate. No inventory rows yields blank primary KPIs, not a false zero.

Stocks are snapshots: do not SUM ending stock over days as a KPI. Use Average On-Hand Inventory across a selected period, or Ending On-Hand Units on dim_date[calendar_date] to show each day's balance. The latter is guarded against multi-day totals. Costs/shortages are additive across disjoint product-days **within one scenario/policy**. Costs remain undefined if any selected row's required component is unpriced; do not turn blanks into free inventory.

Suggested Reorder Quantity sums suggested units over the **selected review dates**. All 28 days selected gives cumulative 17,754 / 16,830 units, not a single current order. A blocked review contributes zero suggested order but its target remains blank and status explicitly blocked. On a non-review day, reorder units/blocked count are 0 when valid daily inventory observations exist. Assumption snapshots are origin inputs; dates do not filter them because they have no date relationship.

Date/product slicers summarize a subset of the **same frozen simulation**; they do not restart inventory balances, recompute a replenishment policy or change initial assumptions. The subset retains the state transitions established in the full 28-day run.

## 7. Page 4 layout and filters

Create a fourth page named exactly **Inventory Optimization & Decision Support**. Use the existing theme; a 1600×900 16:9 canvas gives room for readable tables/charts. Use 24 px margins, 16 px gaps, navy text, a light background, blue/teal policy colors and amber warnings. Use consistent policy colors and at least 10–11 pt labels. Add alt text and do not rely on red/green alone.

Suggested arrangement:

- Header y=16: page title and **Hypothetical scenario — observed sales used as a demand proxy**.
- Slicers y=72: scenario, policy, product and date.
- KPI row y=144: shortages, stockout product-days, fill rate, average stock, total simulated cost, blocked reviews.
- Main row y=256: daily stock trend on the left; baseline/ML comparison matrix on the right.
- Analysis row y=492: product shortages and cost breakdown.
- Detail row y=708: recommendations table plus an assumptions panel or collapsible/scrollable section.
- Footer y=864: hypothetical costs, negative-bias and horizon-block warnings. Use a tooltip/second line if text needs more height; never hide the limitations in tiny text.

### Make holdout dates available

1. Keep dim_date[date_key] between **1914 and 1941** as a Page 4 filter and dim_store[store_id] = CA_1.
2. **Do not apply Has Historical Rows = True on Page 4.** All holdout dates are padding relative to the training-only sales fact.
3. Inspect report-wide filters too. If historical True or training-only date ranges apply report-wide, first preserve them as page filters on Pages 1–2 in this new copy, then remove the report-wide restriction. Keep Page 3/4 holdout dates accessible; do not silently widen executive-page sales filters.
4. Open **View → Sync slicers**. Disable both Sync and Visible for training-date slicers on Page 4. Hidden synced slicers can still filter a page. New inventory policy/scenario slicers should affect Page 4 only; they must not alter earlier sales/forecast pages.

## 8. Build each visual, with exact fields

### Slicers

1. Add a Slicer with dim_inventory_scenario[scenario_label], Dropdown style, Single select. Select Illustrative weekly review.
2. Add a Slicer with dim_inventory_policy[policy_label], Single select, Select all off. Select LightGBM initially; save that selection. Sort policy_label by policy_sort in Column tools.
3. Add a searchable product dropdown using **dim_product[item_id]**, not a fact key. Allow multiple products; initially select all.
4. Add a Between date slicer using **dim_date[calendar_date]**, not Auto Date Hierarchy. The page key filter limits it to the 28 holdout dates.
5. Optionally add dim_product[cat_id] for category exploration, keeping it unsynced to earlier pages.

### KPI cards

Choose Card and add one measure per visual: Total Simulated Shortage Units, Simulated Stockout Product-Days, Unit Fill Rate, Average On-Hand Inventory, Total Simulated Inventory Cost and Blocked Replenishment Reviews. Use None display units and two decimals for rates/costs/stock. Title the cards with units: **Stockout product-days**, not “days” alone; 490 refers to product-days out of 2,800, not 490 calendar days.

Add Inventory Selection Status and Inventory Cost Status as text cards near the header/footer. Clearing policy should hide primary metrics with a selection prompt. Do not force those blanks to zero. A separate Observed Demand Proxy Units card can show the unique 32,343-unit reference regardless of policy selection.

### Baseline versus LightGBM comparison

Create a Matrix with **dim_inventory_policy[policy_label]** in Rows and these measures in Values: Total Simulated Shortage Units, Unit Fill Rate, Average On-Hand Inventory, Total Simulated Inventory Cost, Blocked Replenishment Reviews. Turn off row/column grand totals and subtotals; policy totals are not meaningful. Enable header wrap and preserve two-decimal labels.

For a second compact comparison, add Card visuals for Shortage Difference ML Minus Baseline and Cost Difference ML Minus Baseline, labelled **ML minus baseline**. Add Fill Rate Difference PP ML Minus Baseline to the comparison tooltip. Differences retain product/date/scenario scope and intentionally ignore the policy selector.

### Daily inventory trend

Create a Line chart: X=dim_date[calendar_date] (column, chronological), Y=Ending On-Hand Units, tooltip=Unit Fill Rate, Total Simulated Shortage Units and Total Simulated Inventory Cost. For selected-policy view leave Legend empty; it responds to the policy slicer. For an optional two-policy trend add dim_inventory_policy[policy_label] to Legend and disable the policy slicer's interaction with this visual. The legend then supplies one policy context per line.

Do not use unguarded SUM of a raw ending-stock column in a card. Do not combine stock level and shortage rate on a single unlabeled axis.

### Shortage units by product

Create a Clustered bar chart: Y=dim_product[item_id], X=Total Simulated Shortage Units. Add stockout product-days, fill rate and costs to Tooltips. Sort descending shortage. For readability use a clearly labelled **Top 10 simulated shortage products** filter (item_id → Top N → 10 by shortage measure), or keep a scrollable all-products chart. The product slicer still allows inspecting every item.

### Simulated cost breakdown

Create a Stacked column chart: X=dim_inventory_policy[policy_label], Y measures=Inventory Holding Cost, Inventory Shortage Penalty and Inventory Ordering Cost. Title **Hypothetical CU — cost components**, format two decimals and use a legend. Disable policy-slicer interaction so both policies remain visible; each bar still has its own policy context. Product/date/scenario slicers should filter it. Unknown cost components must remain blank and accompanied by Inventory Cost Status, not replaced with zero.

### Reorder recommendations by product

Create a Table with dim_product[item_id], inventory_reviews[calendar_date], inventory_reviews[status], forecast_protection_units, target_inventory_position and Suggested Reorder Quantity. Raw review numerics must be Don't summarize. Scenario/policy/product/review-date keys define one source row; include policy_label if needed for context. Add Blocked Replenishment Reviews to Tooltips.

Set **Inventory Selection Valid = 1** as a visual-level filter on raw review/detail tables so clearing the policy does not expose mixed counterfactual rows. Use all review dates initially (four per product). To show initial recommendations only, set a visual-level review-date filter to **2016-04-25**, not a page-wide filter that would also shrink all KPIs.

Blocked rows on 2016-05-16 must show status **blocked_forecast_horizon**, blank target and zero suggested quantity. Do not label them “no order needed”. The cumulative reorder card for all review dates is not the same as an initial-review-only detail table.

### Assumptions and warnings

Create an assumptions Table with dim_product[item_id] and inventory_assumptions fields: on_hand_units, initial_on_order_units, lead_time_days, review_period_days, safety_stock_units, minimum_order_quantity and order_pack_size. Use Don't summarize for raw fields and select a product for a readable row. The current single scenario/store gives one assumption row per item. Keep this table independent of the policy slicer: the inputs are identical for both policies, and date selection does not change origin assumptions.

Show this visible description:

> Hypothetical inventory and cost inputs, not Walmart inventory records: generally 100 starting units/item, 3-day lead time, 7-day reviews, 10 safety units, MOQ 12 and pack 6. FOODS_1_004 overrides: on-hand 25, safety 5, MOQ 6 and a 24-unit PO. Rates are 0.02 CU holding/unit/day, 5 CU/new shortage unit and 2 CU/order. See selected-product assumptions for details.

Keep this separate visible warning:

> Full default-scenario reference: LightGBM has stronger negative forecast bias and produces 685 more simulated shortage units and 3,235.66 CU higher simulated cost, despite better MAE/WAPE. This is not proof of actual stockout changes or financial savings.

And the horizon limitation:

> 100 replenishment reviews per policy were blocked because the remaining forecast did not cover lead time + review period. No extrapolation occurred. End-of-horizon run-off materially limits interpretation; inventory planning is a scenario exercise, not a proven optimal policy.

These texts describe the full default scenario, not every filtered product. Individual selected items/dates may show different comparisons. Keep that reference scope in the label rather than implying the fixed numbers recalculate.

## 9. Visual interaction rules

Select each slicer → **Format → Edit interactions**:

| Slicer | Filters | Must not filter |
| --- | --- | --- |
| Scenario | All inventory facts/visuals through its relationships | Unique observed-demand storage is not scenario-dependent; do not add a direct relationship to it |
| Policy | Main cards, selected-policy daily trend, shortages and review/order details | Comparison matrix, two-policy cost chart, optional two-policy trend; assumptions are policy-independent |
| Product/category/date | All responsive inventory/unique-demand visuals | Assumption snapshots intentionally ignore date; do not force a date link |

Use None on the policy slicer's interaction with dedicated two-policy visuals. Do **not** put a fixed policy filter in Filters on this page/report: that would remove the other policy even when Edit interactions is None. Comparison delta measures already remove policy filters explicitly.

For chart selections, either choose Filter on the detail table or None; avoid ambiguous partial highlighting for reconciled KPIs. Keep main cards slicer-driven, with chart-to-card interaction None if desired. Clicking blank canvas clears chart selections. Add Page 4 to the existing Page navigator in the copy, and test navigation with Ctrl+click while editing. Do not remove earlier pages.

## 10. Unfiltered KPI reconciliation

Use all 100 products and all 28 dates. Select one policy for cards; the comparison matrix displays both:

| Measure | Seasonal naive | LightGBM |
| --- | ---: | ---: |
| Observed Demand Proxy Units | 32,343 | 32,343 |
| Inventory Product-Day Rows | 2,800 | 2,800 |
| Total Simulated Shortage Units | 5,645 | 6,330 |
| Simulated Stockout Product-Days | 414 | 490 |
| Unit Fill Rate | 82.546455% | 80.428532% |
| Average On-Hand Inventory | 5,186.642857 | 4,855.678571 |
| Inventory Holding Cost | 2,904.52 CU | 2,719.18 CU |
| Inventory Shortage Penalty | 28,225.00 CU | 31,650.00 CU |
| Inventory Ordering Cost | 422.00 CU | 418.00 CU |
| Total Simulated Inventory Cost | 31,551.52 CU | 34,787.18 CU |
| Suggested Reorder Quantity, all reviews | 17,754 | 16,830 |
| Blocked Replenishment Reviews | 100 | 100 |

Fixed differences, LightGBM minus baseline: shortage **+685**, cost **+3,235.66 CU**, fill rate **−2.117924 pp**, average inventory **−330.964286 units**, reorder units **−924**. Less inventory alone is not a service/cost improvement.

These are whole-period reference totals from frozen Phase 6A. Do not average the source CSV's product percentages or add the two policy demand totals. Cost figures are hypothetical CU, not profit or actual financial savings. Stockout product-days count new daily shortages, not every zero-stock observation; zero demand does not create a stockout day.

## 11. Manual Desktop acceptance and saving

1. With all dates/products, select each policy and check the table above. Use six decimals temporarily for fill rate/average stock. Confirm unique demand is never 64,686.
2. Clear policy selection: primary KPI cards should be blank with the selection message. Unique demand remains 32,343. Comparison rows still work if their slicer interaction is None.
3. Select one product and one date: average inventory must equal that product's ending stock; fill rate must be immediate fulfillment divided by that day's observed proxy, not an average of percentages.
4. Choose a non-review day such as 2016-04-26: suggested reorder quantity and blocked count should be zero, not a carried-forward review. Keep daily stock visible.
5. Choose 2016-05-16: there should be 100 blocked reviews per policy for all items. Targets are blank, not fabricated valid values.
6. Select FOODS_1_004: assumption table should show on-hand 25, initial on-order 24, lead 3, review 7, safety 5, MOQ 6, pack 6. Changing policy must not change these assumptions.
7. Check the cost decomposition sums to total and the two-policy comparison ignores only the policy slicer, retaining product/date/scenario filters. Unknown costs in a future valid scenario must show undefined totals.
8. Verify previous sales and forecast pages still reconcile, with their existing date filters, relationships and slicers. No historical fact should contain holdout inventory rows.
9. Save the new **SmartRetail_AI_Inventory.pbix**, close, reopen and refresh it. Recheck relationships, KPI values, warnings and interactions. Leave the original PBIX untouched. Record Desktop version/date and actual manual outcomes before claiming portfolio completion.

Python verifies data/schema/grains, 21 relationship contracts against source dimensions and a padded-calendar reference, 200 product-policy ledgers, cost/assumption formulas, policy KPIs, order/review alignment and CSV values. It **does not run DAX or M, inspect rendered visuals, or verify the PBIX**. Those are the acceptance steps above.

## 12. Created files and audit artifacts

| File | Purpose |
| --- | --- |
| src/powerbi_inventory.py | Reporting-only builder, source inspection, projections, key/accounting/KPI reconciliation and preservation audit |
| tests/test_powerbi_inventory.py | Policy separation, unique demand, selected scopes, missing costs/zero demand, date keys, accounting and preservation |
| powerbi/inventory_measures.dax | All core/guard/comparison/helper measures, ready to paste one at a time |
| powerbi/inventory_model.json | Exact seven imports, schemas, 21 relationship pairs and scope notes; specification only |
| docs/powerbi_inventory_setup.md | This beginner-friendly Page 4 guide |
| docs/powerbi_inventory_validation.md | Generated actual results, all eight original CSV schemas/grains and validation limits |
| data/exports/inventory/powerbi/illustrative_weekly_review/*.csv | Five newly generated BI tables, listed in the exact import table |
| data/exports/inventory/powerbi/illustrative_weekly_review/inventory_bi_manifest.json | Original/source/export hashes, schema/types, reference KPIs and preservation status |

AGENTS.md and README are updated for Phase 6B. No original inventory/forecast/model/SQL/PBIX file is rewritten. No configuration is adjusted using holdout performance. The design is decision support for hypothetical scenarios, not evidence of actual Walmart operational improvements.

Actual completed validation: **161 tests passed in 33.72 seconds**, including all previous 151 tests, with no warnings. The existing **28 SQL checks passed**. All **159 protected file fingerprints** remained unchanged, including source simulation exports, forecasts, trained model, SQL and existing Power BI files. No earlier test file was edited in this phase. The inventory reporting builder does not execute DAX/M or assemble a PBIX; complete the manual Desktop checks above.
