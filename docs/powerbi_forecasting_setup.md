# Phase 5C: integrate the frozen forecasts into Power BI Page 3

Status: validated reporting export, DAX definitions, relationship specification, and manual instructions. **No PBIX was opened or modified automatically. No production model was retrained, tuned, or used to generate new predictions.** Existing sales pages and all Phase 5A/5B artifacts remain unchanged.

This is a historical 28-day holdout evaluation, 25 April–22 May 2016, with forecast origin 24 April 2016. The target is observed unit sales, not unconstrained demand. Do not label it a live future forecast or an inventory recommendation.

## 1. Run the reporting-only build

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m src.powerbi_forecasting
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
```

Do **not** run the ML train/predict commands for this phase. The reporting build reads frozen outputs, verifies model/prediction/evaluation/source fingerprints, and creates only the new reporting CSV/manifest and validation document. It compares exact original prediction values and original holdout actuals row by row. Repeating the command rebuilds this reporting export only, not any source model or forecast.

The full existing pytest suite includes synthetic and temporary acceptance-model training tests from Phase 5B. Those do not retrain/replace the frozen production model and do not tune it using final holdout results.

## 2. Import this one new CSV

**Exact file:** `C:\Users\itsma\Documents\SmartRetail-AI\data\exports\forecasting\powerbi\forecast_comparison.csv`

**Power BI table name:** `forecast_comparison`

Grain: one row per `(item_id, store_id, date_key)`, with **one actual and both predictions**. There are 2,800 rows, 100 products, store CA_1, and 28 dates per product. Actuals are not repeated once per model. Repeated numeric values, such as zero sales on different days, are legitimate; duplicate keys are not.

Do not import or append the original long `bi_forecasts.csv` and `bi_actuals.csv` as additional sources for these Page 3 measures. Do not append comparison rows to historical fact_sales. Keep all existing Page 1/2 data and measures intact.

### Inspected source files and exact mappings

The actual schemas and sample dates were inspected before building the reporting layer:

| Frozen source | Original fields used | New reporting mapping |
| --- | --- | --- |
| `data/exports/forecasting/lightgbm/bi_actuals.csv` (2,800 rows) | `item_id`, `store_id`, `date_key`, `date`, `d`, `units_sold` | Keys unchanged; `date` → `calendar_date`; `units_sold` → `actual_units` |
| `data/exports/forecasting/lightgbm/bi_forecasts.csv` (5,600 rows) | Same keys, `date`, `d`, `origin_day_number`, `origin_date`, `horizon`, `model`, `prediction` | `model=seasonal_naive_7` → `baseline_predicted_units`; `model=lightgbm_recursive` → `lightgbm_predicted_units` |
| `data/exports/forecasting/baseline_predictions.csv` | `day_number`, daily keys, `prediction`, origin/horizon, model | Independent exact-value check of baseline; day_number maps to date_key |
| `data/exports/forecasting/lightgbm/final_predictions.csv` | `day_number`, daily keys, `prediction`, `raw_prediction`, origin/horizon, recursion audit metadata, model | Independent exact-value check of LightGBM; use the already-clamped `prediction`, not raw_prediction |
| `data/exports/forecasting/lightgbm/holdout_comparison.csv` | `model`, `rows`, `actual_units`, `predicted_units`, `mae`, `wape_pct`, `signed_bias`, relative improvement fields | Overall reconciliation reference, not a report fact |
| Phase 5B `product_errors.csv`, `category_errors.csv`, `horizon_errors.csv` | Model/group keys and metrics | 131 product/category/horizon reconciliation contexts, not extra model facts |
| `data/processed/sales_holdout.parquet` | Daily keys, `units_sold` | Read-only row-level actual-value check |

Source calendar dates and origin dates use `YYYY-MM-DD`, e.g. `2016-04-25`. M5 date keys are day numbers, not YYYYMMDD integers. Model identifiers are exactly **seasonal_naive_7** and **lightgbm_recursive**. The frozen selected candidate is **balanced_l1**.

Each source must have unique keys at its declared grain. Missing actuals/predictions, extra models, wrong origins, negative/nonfinite predictions, and mismatched date coverage fail the build. No SUM/mean pivot is used to hide duplicate source forecasts. No prediction is filled, re-rounded, clipped again, calibrated, or regenerated.

### Complete reporting schema and Power Query types

| Exact output column(s) | Meaning | Desktop Power Query type |
| --- | --- | --- |
| `item_id`, `store_id` | Original dimension keys | Text |
| `date_key` | M5 day number 1914–1941 | Whole Number, Don't summarize |
| `calendar_date` | Actual target date | Date |
| `d` | Original M5 label, d_1914–d_1941 | Text |
| `actual_units` | Observed sales once per item-store-date | Whole Number |
| `baseline_predicted_units` | Frozen seasonal-naive forecast | Decimal Number |
| `lightgbm_predicted_units` | Frozen recursive ML forecast | Decimal Number |
| `baseline_absolute_error`, `lightgbm_absolute_error` | abs(prediction − actual), calculated before aggregation | Decimal Number |
| `baseline_signed_error`, `lightgbm_signed_error` | prediction − actual | Decimal Number |
| `forecast_origin_day_number` | 1913 for this frozen run | Whole Number |
| `forecast_origin_date` | 2016-04-24 | Date |
| `horizon` | Offset 1–28 | Whole Number |
| `baseline_model`, `lightgbm_model` | Original model identifiers | Text |
| `lightgbm_candidate` | balanced_l1 | Text |
| `evaluation_scope` | holdout_d1914_d1941 | Text |

Use **Decimal Number**, not Fixed Decimal/Currency, for forecasts and errors. Fixed Decimal would round stored estimates to four decimal places. Set display precision later without rounding data in Power Query. Preserve full floating-point estimates for reconciliation; actual units remain whole numbers.

## 3. Work in a copy of the existing report

1. Open the existing working `powerbi/SmartRetail_AI.pbix` in Power BI Desktop.
2. Immediately choose **File → Save as** and save a separate **SmartRetail_AI_Forecasting.pbix** in the powerbi folder. Work only in this copy; do not overwrite the original PBIX. Existing Git rules exclude both PBIX files because they contain data.
3. Confirm Pages 1 and 2 still show the existing executive/product views. Record their baseline totals before changing the copy.
4. Choose **Home → Get data → Text/CSV** and select the new `forecast_comparison.csv` path above.
5. Confirm UTF-8 and comma delimiter, then choose **Transform Data**. Rename the query exactly **forecast_comparison**.
6. Set types from the complete schema table above. Use **Change Type → Using Locale → English (United States)** if decimal/date interpretation is wrong. Do not replace errors or fill values to suppress a parsing problem.
7. Check the preview for null prediction/actual columns and conversion errors: there should be none. Do not merge this query with any existing fact or dimension in Power Query; relationships are sufficient.
8. Choose **Close & Apply**. The new table must contain exactly 2,800 rows. No existing table's rows should change.

## 4. Verify padded dim_date before relationships

The exported historical `data/exports/bi/dim_date.csv` has **only 1,913 dates** ending 24 April 2016; by itself it cannot support the holdout relationship. The existing [powerbi/dim_date.pq](../powerbi/dim_date.pq) query pads calendar metadata in Power BI to full years, 1 January 2011–31 December 2016 (2,192 rows). Its date_key formula is days since 2011-01-28, preserving historical keys.

1. Open **Transform Data**, select **dim_date**, and inspect the final query result. Filter calendar_date temporarily to `2016-04-25` and verify date_key **1914**; check `2016-05-22` gives **1941**. Remove these temporary query filters before applying.
2. If your existing query already pads the calendar, keep it unchanged. If it does not, use the supplied `dim_date.pq` and `ProjectRoot` parameter as described in [powerbi_setup.md](powerbi_setup.md). Apply this only in the new PBIX copy, retaining any user custom date columns/transformations appropriately. Do not replace the historical CSV or append fake sales.
3. Verify date_key and calendar_date are unique and non-null. Padded dates have no historical fact rows. Do not fabricate original M5 week, SNAP, or event values for padding.
4. In Table/Data view select dim_date → **Table tools → Mark as date table** (or **Calendar options**, depending on release), choosing **calendar_date**. Retain the existing date-table configuration if already correct.
5. The Python validator checks a reference calendar derived using the existing M query's date range/key convention. It **does not execute Power Query or inspect the actual PBIX**. Verify the actual query and relationships yourself.

## 5. Create three active relationships

Open **Model view → Manage relationships → New**. Add only:

| One (unique) side | Many side | Cardinality | Direction | Active |
| --- | --- | --- | --- | --- |
| `dim_product[item_id]` | `forecast_comparison[item_id]` | 1:* | Single: dimension → comparison | Yes |
| `dim_store[store_id]` | `forecast_comparison[store_id]` | 1:* | Single: dimension → comparison | Yes |
| `dim_date[date_key]` | `forecast_comparison[date_key]` | 1:* | Single: dimension → comparison | Yes |

Both date keys must be Whole Number, both product/store keys Text. Some dialogs show the reverse table order as *:1; ensure the dimension is still the unique side. Keep all existing dimension → historical fact_sales relationships. Do not use Both direction, many-to-many, or direct fact_sales ↔ forecast_comparison relationships. Do not connect weekly prices or long forecast exports to this new table.

The specification is also in [powerbi/forecasting_model.json](../powerbi/forecasting_model.json), a reviewable contract rather than a Desktop import format. The new table stores both models on the same row, so no model selector or model dimension is needed for this page.

## 6. Add the DAX measures

Select forecast_comparison → **Modeling → New measure**. Paste **one** definition at a time from [powerbi/forecasting_measures.dax](../powerbi/forecasting_measures.dax), in file order. Use measures, not calculated columns. All actual DAX definitions are included below for direct reference:

```dax
Actual Holdout Units = SUM ( forecast_comparison[actual_units] )

LightGBM Predicted Units = SUM ( forecast_comparison[lightgbm_predicted_units] )

Baseline Predicted Units = SUM ( forecast_comparison[baseline_predicted_units] )

LightGBM Absolute Error = SUM ( forecast_comparison[lightgbm_absolute_error] )

Baseline Absolute Error = SUM ( forecast_comparison[baseline_absolute_error] )

LightGBM MAE =
DIVIDE ( [LightGBM Absolute Error], COUNTROWS ( forecast_comparison ) )

Baseline MAE =
DIVIDE ( [Baseline Absolute Error], COUNTROWS ( forecast_comparison ) )

LightGBM WAPE = DIVIDE ( [LightGBM Absolute Error], [Actual Holdout Units] )

Baseline WAPE = DIVIDE ( [Baseline Absolute Error], [Actual Holdout Units] )

Forecast Bias =
DIVIDE (
    [LightGBM Predicted Units] - [Actual Holdout Units],
    COUNTROWS ( forecast_comparison )
)

Relative WAPE Improvement =
VAR BaselineError = [Baseline WAPE]
VAR ModelError = [LightGBM WAPE]
RETURN
    IF (
        NOT ISBLANK ( BaselineError ) && NOT ISBLANK ( ModelError ),
        DIVIDE ( BaselineError - ModelError, BaselineError )
    )
```

The DAX file also provides **Baseline Forecast Bias**, **Forecast Comparison Rows**, and **Forecast Bias Status** helpers for comparison, QA, and a dynamic warning card.

Select each measure → **Measure tools → Format**:

- Actual Holdout Units and Forecast Comparison Rows: Whole Number `#,0`.
- Predicted units, absolute errors, MAE and bias: Decimal `#,0.00`; use six decimals temporarily for acceptance.
- Both WAPEs and Relative WAPE Improvement: Percentage `0.00%`. DAX returns ratios; do not multiply by 100 again.
- Forecast Bias Status: Text.

Every measure respects current product/category/store/date filters through dimensions. MAE divides by visible **product-day rows**, not distinct dates or products. WAPE divides the sum of product-day absolute errors by actual units. It is not an average of product WAPEs or the absolute error of store totals.

Forecast Bias is the **LightGBM mean signed error in units per item-day**, not a percentage or total shortfall. Negative means underforecasting. Relative WAPE Improvement is relative error reduction, not percentage-point difference. It is undefined if baseline WAPE is zero or either WAPE is undefined.

For no rows, MAE/WAPE/bias are blank. For rows with zero actual total, WAPE and relative improvement are blank even when forecasts have errors; MAE remains defined. A perfect baseline with WAPE zero also yields blank relative improvement. This uses the documented [DAX DIVIDE behavior](https://learn.microsoft.com/en-us/dax/divide-function-dax), without inventing zero percentages.

## 7. Remove training-only filters from Page 3 safely

1. Open the existing Page 3, **Forecasting & Inventory Planning**, in the new PBIX copy. Keep its page tab name if navigation buttons depend on it. Update its visible title to **Forecast Performance — Final Holdout**.
2. Keep Pages 1 and 2 unchanged. Remove the old Page 3 placeholder visuals only in this working copy; retain an honest inventory-planning status note.
3. Inspect the Filters pane: **Filters on this page**, **Filters on all pages**, and each visual's filters. **Has Historical Rows = True must not apply to Page 3.** Every holdout date is padding relative to the training-only fact and would be excluded by that flag.
4. If the flag currently exists under Filters on all pages, first apply the same historical True page filter to Pages 1–2 in the copy, then remove the report-wide flag. This preserves sales-page behavior while allowing holdout dates on Page 3.
5. Remove any Page 3 training date filter ending 24 April 2016. Add a page filter using **dim_date[date_key] between 1914 and 1941** and dim_store[store_id] = CA_1. Do not filter Has Historical Rows to either value on this page.
   If a report-wide date filter restricts the report to training dates, move that same restriction to Pages 1–2 in the working copy before clearing it from report scope. Preserve those pages' historical behavior rather than widening their dates silently.
6. Choose **View → Sync slicers**. For existing training-date slicers, clear both Sync and Visible for Page 3. A synced hidden slicer can still filter the page; hiding it alone is insufficient. Keep Page 1/2 synchronization as before.
7. Build new Page 3 visuals instead of copying sales visuals with hidden historical filters. Product/category slicers on Page 3 should not be synced to the executive pages unless you deliberately want cross-page selection changes. Keep them unsynced for this design.

Microsoft's [slicer guide](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-slicers) documents synchronization and edit-interaction controls. Check actual filter state in Desktop; Python cannot verify it from the PBIX.

## 8. Build every Page 3 visual

Use the existing theme and 16:9 canvas, with 24 px margins, 16 px gaps and clear labels. At 1280 × 720, use slicers across the top, KPI cards below, two line charts in the middle, errors/table below. Keep all figures labelled as observed unit sales, not profit, inventory, or unconstrained demand.

### Product/date/category selection

1. Choose a blank canvas → **Slicer**. Add `dim_product[item_id]` as a dropdown; enable Search and leave all items selected for baseline QA. This gives product-level forecast selection.
2. Add a second slicer with `dim_date[calendar_date]`, style **Between**. The page key filter restricts it to 25 April–22 May 2016. Do not use the fact's date column for the primary slicer.
3. Add an optional category dropdown using `dim_product[cat_id]`. Use dimension fields so all charts and metrics receive the same filter context.

### KPI cards

Choose **Card**, drag one measure into Values/Data, and turn Display units to **None**. Add separate cards for:

- LightGBM MAE: 2 decimals, title **LightGBM MAE (units/item-day)**.
- LightGBM WAPE: percentage, 2 decimals.
- Relative WAPE Improvement: percentage, 2 decimals, title **WAPE reduction versus baseline**.
- Actual Holdout Units: whole number.
- LightGBM Predicted Units: 2 decimals.
- Forecast Bias: signed decimal, title **LightGBM mean signed bias**.

Do not label 100% − WAPE as accuracy. Add baseline MAE/WAPE as tooltips or show them in the comparison table. Use amber for negative bias and include the numeric sign; color alone is insufficient.

### Actual versus LightGBM daily line chart

1. Choose **Line chart**.
2. X-axis: `dim_date[calendar_date]`, the column itself rather than Auto Date Hierarchy.
3. Y-axis: Actual Holdout Units and LightGBM Predicted Units.
4. X-axis Continuous, chronological sort; Y-axis title **Daily units**. Show legend and distinct series colors (actual teal, ML blue).
5. Tooltips: LightGBM MAE, LightGBM WAPE, Forecast Bias, Forecast Comparison Rows. Explain that errors are item-day errors, even when lines show summed daily units.

### Actual versus baseline daily line chart

Create a second line chart with the same X-axis and Actual Holdout Units plus Baseline Predicted Units on Y. Use the same actual color and amber/dashed baseline if available. Optionally place all three measures on a single combined chart for direct comparison, but keep legends and units explicit.

### Error by product and category

1. Choose **Clustered bar chart**. Y-axis: dim_product[item_id]; X-axis: LightGBM MAE and Baseline MAE. Sort by ML MAE descending. Use tooltips for actual units, both predicted totals, both WAPEs and bias.
2. With 100 products, use a scrollable chart or a clear **Top 10 largest LightGBM MAE** visual filter, not an unlabeled selection of favorable examples. Product slicer still permits every product. If using Top N, drag item_id into Filters on this visual → Top N → 10 by LightGBM MAE → Apply; label the restricted scope in the chart title.
3. Add a **Clustered column chart**. X-axis: dim_product[cat_id]; Y-axis: LightGBM WAPE and Baseline WAPE. Format percentages. Category WAPE is recomputed from summed item-day errors and actual units; do not average the product WAPEs.

### Model comparison table

Choose **Table** and add only these measures (no model rows are needed because this is a wide comparison): Actual Holdout Units, Baseline Predicted Units, LightGBM Predicted Units, Baseline MAE, LightGBM MAE, Baseline WAPE, LightGBM WAPE, Baseline Forecast Bias, Forecast Bias, Relative WAPE Improvement. It shows one row for the selected scope with model-labelled columns. Enable header word wrap; use compact 2-decimal formatting or a wider table. Keep the one actual column, not separate actual columns per model.

For product drill detail, add dim_product[item_id] to a separate table/matrix with the same measures; rows then show product metrics with a properly recalculated total row. Never SUM a displayed product MAE/WAPE into a total yourself.

### Limitations and underforecasting warning

Add a text box visible on the page:

> Historical holdout evaluation: CA_1, selected 100 products, 25 Apr–22 May 2016. LightGBM improves MAE/WAPE but underforecasts the total more than the baseline. This is observed sales, not unconstrained demand. No inventory savings or replenishment recommendation is implied. Inventory planning remains future work.

Add a Card using Forecast Bias Status as a dynamic warning for the current product/date selection. The static baseline warning refers to the unfiltered result; individual products can overforecast. Do not hide negative bias or apply a correction based on this holdout.

### Interactions

Select each slicer → **Format ribbon → Edit interactions** and set Filter for all Page 3 analytical visuals. For category/product charts, choose Filter (not Highlight) for detail tables so users see a coherent subset. Keep KPI cards controlled by slicers and set chart-to-card interactions to None if that matches the existing executive-page behavior. Exit Edit interactions, clear chart selections, and test each slicer.

## 9. Expected KPI acceptance, with all holdout dates/products selected

| Check | Expected value |
| --- | ---: |
| Forecast Comparison Rows | 2,800 |
| Actual Holdout Units | 32,343 |
| Baseline Predicted Units | 30,156.00 |
| LightGBM Predicted Units | 27,933.536696554074 (display 27,933.54) |
| Baseline Absolute Error | 16,195.00 |
| LightGBM Absolute Error | 12,690.136716430605 |
| Baseline MAE | 5.783929 |
| LightGBM MAE | 4.532192 |
| Baseline WAPE | 50.072659% |
| LightGBM WAPE | 39.236115% |
| Forecast Bias (LightGBM mean) | -1.574808 |
| Baseline Forecast Bias | -0.781071 |
| Relative WAPE Improvement | 21.641638% |

LightGBM's WAPE is lower by 10.836544 percentage points; the **relative** reduction is 21.641638%. Its total unit shortfall is 4,409.46 units, while the baseline shortfall is 2,187. Lower average absolute errors coexist with worse net bias.

Test the following manually before claiming dashboard completion:

1. Clear all slicer/chart selections. Check all table values above using six decimals temporarily. Python's references already reconcile; DAX must still run successfully in Desktop.
2. Set product to FOODS_3_090 and verify the page has exactly 28 comparison rows. Compare its MAE/WAPE/units with `data/exports/forecasting/lightgbm/product_errors.csv`, filtering the two model identifiers. Clear the selection afterward.
3. Select only one day: Forecast Comparison Rows should be 100. Selecting one product and one day should give 1 row, with MAE equal to that row's absolute error.
4. Select category FOODS for all dates. Compare both WAPEs with category_errors.csv (LightGBM 35.343702%, baseline 44.590608%). Clear selection.
5. Verify chart actual totals do not double: the unfiltered actual card must remain 32,343, not 64,686. Repeated actual values on different item/dates are normal; duplicate actual **keys** are not.
6. A zero-actual product/date group should show blank WAPE, not 0% or infinity. MAE may still be positive. A zero-error baseline makes relative improvement blank, not an invented percentage.
7. Temporarily inspect Has Historical Rows for a holdout date: it should be False. Confirm no True flag filter or hidden training-date slicer applies to Page 3.
8. Reopen Pages 1–2 and clear their slicers. Their existing historical totals should remain 2,383,118 units and 4,279,610.52 estimated historical value. Forecast actuals must not be appended to historical sales.
9. Save **SmartRetail_AI_Forecasting.pbix**, close and reopen it, refresh, then repeat the checks. Leave SmartRetail_AI.pbix unchanged. Record your Desktop version, validation date and manual outcomes before taking portfolio screenshots.

## 10. Automated validation and created file guide

| File | Purpose |
| --- | --- |
| `src/powerbi_forecasting.py` | Frozen-source checks, exact one-to-one reshape, dimension/padded-calendar reference checks, metric reconciliation, CSV round trip, and reporting manifest |
| `tests/test_powerbi_forecasting.py` | Duplicate/missing source rejection, no doubled actuals, error grain, filter-context arithmetic, zero denominators, date relationships, real frozen output reconciliation |
| `powerbi/forecasting_measures.dax` | Eleven requested measures and three clearly labelled helpers; one at a time into Desktop |
| `powerbi/forecasting_model.json` | Exact import, grain, relationships and page-filter contract; not an executable Power BI report |
| `data/exports/forecasting/powerbi/forecast_comparison.csv` | The **only new CSV to import**, with 2,800 wide comparison rows |
| `data/exports/forecasting/powerbi/reporting_manifest.json` | Source/model/PBIX hashes, CSV schema/hash, reconciled references, and row/date checks |
| `docs/powerbi_forecasting_validation.md` | Generated actual reconciliation findings and explicit Desktop/runtime limits |
| `docs/powerbi_forecasting_setup.md` | This beginner-friendly Page 3 build and acceptance guide |

AGENTS.md and the root README are updated for the reporting-only phase. No new dependency is needed. Existing .gitignore rules exclude generated reporting data and PBIX files. Forecast/run metadata identifies this one frozen origin; if multiple origins are introduced later, the grain and keys must include a run identifier rather than appending duplicate item-store-date rows here.

The automated build reconciles overall results plus **131 contexts** (100 products, 3 categories, 28 horizons) with original Phase 5B reports. It validates a Python reference for the existing padded calendar, not actual Power Query execution. It cannot verify DAX syntax/runtime, Desktop filter propagation, visual layout, or successful PBIX saving. Those remain the manual steps above. No claim of automatic Power BI dashboard completion is made.

Actual completed validation for this implementation: **120 tests passed in 30.07 seconds**, including all previous 104 tests, and the existing **28 SQL checks passed**. All **81 earlier original-file preservation hashes** remained unchanged, as did all **42 frozen sources/model/PBIX hashes** tracked by this reporting build. No previous test file was edited. The reporting build and tests do not establish that Desktop DAX or visuals have been verified; complete the manual acceptance steps before claiming the new dashboard page works.
