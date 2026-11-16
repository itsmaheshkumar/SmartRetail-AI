# Power BI Desktop setup: SmartRetail AI

This guide builds the three-page report manually from existing validated exports. **No PBIX has been generated or verified by Codex.** The DAX and Power Query text is prepared for Desktop acceptance; Python tests validate its input contracts and reference arithmetic, not execution inside Power BI.

## 1. Check the inputs before opening Desktop

Open Windows PowerShell and run:

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m src.powerbi_qa
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe -m pytest -q
```

The first command inspects all 21 CSV exports, checks hashes/types/keys/joins, and compares report reference calculations with existing SQL outputs. It writes only `docs/powerbi_validation.md` and `powerbi/export_inventory.md`. The other commands verify the persisted SQL model and the test suite. This phase does not rerun ingestion, overwrite historical exports, or train a model.

Actual Phase 4 validation: **60 tests passed in 17.24 seconds**, **39 export/reference checks passed**, and the existing **28 SQL checks passed**. The initial sandboxed pytest process reached all tests but failed during Windows temporary-link cleanup; the permitted rerun completed with exit code 0. These outcomes do not imply Desktop, DAX/M, theme, or PBIX acceptance. No such runtime was available through a connected document session.

If QA fails because a source hash changed, stop report assembly and investigate the changed source; do not edit CSV totals to make a card match. Do not use **Combine files / Folder** import on the export root: it mixes different grains and duplicate CSV/Parquet formats.

## 2. Exact import list and schema

Import these four CSVs only, using these exact table names:

| Relative path from project root | Power BI table | Historical row count | Primary key |
| --- | --- | ---: | --- |
| `data/exports/bi/fact_sales.csv` | `fact_sales` | 191,300 | `(item_id,store_id,date_key)` |
| `data/exports/bi/dim_product.csv` | `dim_product` | 100 | `item_id` |
| `data/exports/bi/dim_store.csv` | `dim_store` | 1 | `store_id` |
| `data/exports/bi/dim_date.csv` | `dim_date` | 1,913 before calendar padding | `date_key`; `calendar_date` also unique |

`fact_sales.csv` already contains the correctly matched weekly price and nullable estimated daily value. **Do not import `fact_weekly_price.csv` into this report**, merge it again, or join by week alone. The 16 files in `data/exports/analytics/` are fixed-snapshot QA references, not extra fact tables. Importing/relating their totals could duplicate measures or make slicers appear to work while showing fixed historical totals.

All 21 actual CSVs and every exact column/type are catalogued in [powerbi/export_inventory.md](../powerbi/export_inventory.md). The machine-readable relationship specification is [powerbi/model.json](../powerbi/model.json); it is documentation/test input, not a file that Desktop can open as a report.

### Import clicks

1. Open Power BI Desktop and choose **Blank report**.
2. Choose **File → Options and settings → Options → Current file → Data Load**. Disable **Auto date/time** for this file. Under Relationships, disable automatic relationship detection if offered; you will create exactly three relationships manually.
3. Under **Current file → Regional settings**, choose **English (United States)** for import. This matches dot decimal numbers. You can format the report differently later.
4. Choose **Home → Get data → Text/CSV**. Browse to `data/exports/bi/fact_sales.csv`.
5. In the preview, confirm UTF-8 and comma delimiter; choose **Transform Data** rather than immediately loading.
6. In Power Query's left query list, rename the query exactly `fact_sales` if necessary. Check that the first row contains headers, not a data row. If headers are `Column1`, etc., choose **Home → Use First Row as Headers** once.
7. Repeat **Home → New Source → Text/CSV** for `dim_product.csv`, `dim_store.csv`, and `dim_date.csv`. Rename them exactly as in the table above.
8. Keep only these four report queries enabled for load. A parameter created below is not a data table.

These steps follow Microsoft's [Text/CSV connector](https://learn.microsoft.com/en-us/power-query/connectors/text-csv) and [data type/locale guidance](https://learn.microsoft.com/en-us/power-query/data-types). Desktop pane labels vary by release; use the visual's Build/Format panes or their on-object equivalents.

## 3. Set types without changing values

In each query, select the column header, then **Transform → Data type** (or right-click → **Change Type**). Replace any incorrect automatically created **Changed Type** step. For decimal parsing errors use **Change Type → Using Locale → Fixed decimal number → English (United States)**. Do not use Replace Errors, Fill Down, or Fill Up to hide a parsing problem.

| Table | Exact columns | Power Query type |
| --- | --- | --- |
| fact_sales | `item_id`, `store_id`, `price_status` | Text |
| fact_sales | `date_key`, `units_sold`, `priced_units`, `unpriced_units` | Whole Number |
| fact_sales | `sell_price`, `estimated_gross_sales_value` | Fixed Decimal Number; keep nulls |
| fact_sales | `is_price_missing` | True/False |
| dim_product | `item_id`, `dept_id`, `cat_id` | Text |
| dim_store | `store_id`, `state_id` | Text |
| dim_date | `date_key`, `wm_yr_wk`, `year`, `month`, `iso_weekday`, `source_wday`, `snap_CA`, `snap_TX`, `snap_WI` | Whole Number |
| dim_date | `calendar_date`, `month_start` | Date |
| dim_date | `d`, `weekday`, `event_name_1`, `event_type_1`, `event_name_2`, `event_type_2` | Text; optional event blanks may be null |

There should be zero conversion errors. Missing prices must remain null, not 0. `is_price_missing` should display `true`/`false`, not the text strings. Identifiers are labels, even when they contain digits.

### Prepare the date table without changing the CSV

The imported dates are unique and contiguous but cover only partial years. To meet full-year calendar guidance, the supplied Power Query script pads **calendar metadata only** to 2011-01-01 through 2016-12-31. It does not add sales, load holdout actuals, alter existing date keys, or write to any source file. Padded dates have no fact rows and have blank original event/week/SNAP metadata.

1. In Power Query choose **Home → Manage Parameters → New Parameter**.
2. Name it **ProjectRoot**, choose **Text**, and set Current Value to `C:\Users\itsma\Documents\SmartRetail-AI` without a trailing backslash. Click **OK**.
3. Select the existing **dim_date** query. Choose **Home → Advanced Editor**.
4. Open [powerbi/dim_date.pq](../powerbi/dim_date.pq) in an editor, copy the entire file, and replace the existing dim_date query text. Click **Done**. This changes only the report query, not `dim_date.csv`.
5. Expected preview: 2,192 calendar dates. `Has Historical Rows` is True for exactly 1,913 dates; the rest are calendar padding. The original dates keep their original `date_key`; padded keys follow the same days-since-2011-01-28 convention, including zero/negative keys before the first observed date.
6. Check `calendar_date` and `month_start` are Date; `date_key`, `Year Month Sort` are Whole Number; `Has Historical Rows` is True/False; `Year Month` is Text. Confirm the source dates/keys were not changed.
7. Choose **Home → Close & Apply**. If the transformation reports an error, stop and inspect it; the M code has not been executed in Desktop by Codex.

Microsoft recommends [full-year date tables](https://learn.microsoft.com/en-us/power-bi/guidance/model-date-tables). Do not count the padded days as observed selling days. The measures use fact-date counts and complete historical month checks for this reason.

## 4. Create the star schema

Open **Model view** (relationship diagram icon on the left). Choose **Manage relationships** and inspect any detected links. Keep exactly these three active relationships; remove any incorrect automatically created report-model relationship before proceeding. This removes a report link, not a source file or table.

Choose **New**, select the two columns, and set the following values:

| One side | Many side | Cardinality | Cross-filter direction | Active |
| --- | --- | --- | --- | --- |
| `dim_product[item_id]` | `fact_sales[item_id]` | One to many (1:*) | Single, dimension → fact | Yes |
| `dim_store[store_id]` | `fact_sales[store_id]` | One to many (1:*) | Single, dimension → fact | Yes |
| `dim_date[date_key]` | `fact_sales[date_key]` | One to many (1:*) | Single, dimension → fact | Yes |

Some dialogs show the tables reversed and label cardinality Many to one (*:1); that is the same relationship if the dimension remains the unique side. Do not accept many-to-many or Both direction. The diagram must show **1** beside each dimension and **\*** beside fact_sales. Product/state/date context should flow into the fact, without facts filtering other dimensions.

The automated QA checks unique non-null dimension keys, daily fact uniqueness, and zero orphan foreign keys on the actual CSVs. After calendar padding, verify those relationships again in Desktop. Padded keys remain unique and introduce no fact rows.

See Microsoft's [relationship guidance](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-create-and-manage-relationships) for dialog details.

### Date configuration and field organization

1. Select **dim_date** in Table/Data view. Choose **Table tools → Mark as date table → Mark as date table**, then select **calendar_date** and confirm. In releases with Calendar options, find the equivalent date-table setting there.
2. Desktop must accept unique, non-null, contiguous Date values. Verify 2011-01-01 through 2016-12-31 in the query, including padding. Microsoft documents the [marking validation checks](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-date-tables).
3. Select `dim_date[weekday]`. Choose **Column tools → Sort by column → iso_weekday**. This produces Monday–Sunday; M5's `source_wday` uses a different convention.
4. Select `dim_date[Year Month]` and sort it by **Year Month Sort**. Use month_start as the actual Date axis where possible.
5. In Model view set numeric keys to **Don't summarize**. Hide fact foreign keys, raw fact numeric columns, and technical date fields (`date_key`, `d`, `source_wday`, sort keys) from Report view after configuration. This reduces accidental use of implicit sums; the measures can still reference hidden columns.
6. Create a hierarchy: right-click `dim_product[cat_id]` → **Create hierarchy** → name it **Product hierarchy**. Add `dept_id`, then `item_id` using **Add to hierarchy**.
7. Optionally create a date hierarchy with `year`, `month_start`, `calendar_date`. Use these explicit columns, not an automatically generated Date Hierarchy. For MoM use month_start or Year Month, never month number alone across years.

## 5. Add every DAX measure

Open [powerbi/measures.dax](../powerbi/measures.dax). It contains all ten requested measures and four helpers. In Desktop:

1. Select **fact_sales** in the Data pane so it is the measure's home table.
2. Choose **Modeling → New measure** (or right-click fact_sales → **New measure**).
3. Copy **one** `Measure Name = ...` definition from the file, paste it into the formula bar, and press Enter. Do not paste all definitions as one measure. Comments can be omitted.
4. Repeat in file order so dependent measures already exist. A calculator icon identifies a measure; do not create calculated columns for these aggregations.
5. Select each measure, then **Measure tools → Format**. Use the table below. Percentage measures return ratios; format as Percentage rather than multiplying them by 100 again.
6. If your installation uses localized DAX separators, select default English separators in regional options or adapt separators consistently. No table/column names should be translated.

| Measure (exact name) | Display format | Filter behavior / SQL reference |
| --- | --- | --- |
| Total Units Sold | Whole Number `#,0` | Sum daily units in date/product/store context; SQL 01/04/07 |
| Estimated Gross Sales Value | Decimal `#,0.00` | Sums exported nullable daily estimate; all-unpriced groups stay blank; SQL 01/04 |
| Average Daily Units Sold | Decimal `#,0.00` | Units / distinct fact dates; total across selected products/stores per observed date, not average per product; SQL 10 totals / dates or SQL 04 at a product |
| Average Selling Price | Decimal `#,0.00` | Estimated value / priced units only; unit-weighted listed price, not simple mean price or transaction ASP; SQL 01 components |
| Month-over-Month Growth % | Percentage `0.00%` | Unit growth, only one fully visible and fully observed month plus a complete prior month; prior date filters cleared intentionally; SQL 08 divided by 100 |
| Category Contribution % | Percentage `0.00%` | Numerator respects current context; denominator clears ALL product filters but keeps dates/store; SQL 02 with product filters cleared |
| Price Row Coverage % | Percentage `0.00%` | Priced fact rows / all fact rows; all-unpriced group = 0%; empty context = blank; SQL 01/14 divided by 100 |
| Price Unit Coverage % | Percentage `0.00%` | Priced units / total units; zero-unit groups = blank; SQL 01/14 divided by 100 |
| Product Rank | Whole Number `0` | Descending units; unique item-ID tie break; selected-product cohort via ALLSELECTED; item rows only; SQL 05/16 when slicers cleared |
| Weekday Sales Trend | Decimal `#,0.00` | Average daily units in each weekday context; weekday must be on axis, sorted by ISO day; SQL 09 |
| Bottom Product Rank | Whole Number `0` | Same cohort as Product Rank, ascending units; SQL 06 |
| Daily Units Standard Deviation | Decimal `#,0.00` | Population standard deviation across observed daily totals for one item and one store; zero days retained; one date = 0; SQL 12 |
| Product Demand Volatility | Decimal `0.00` (not %) | Standard deviation / average daily units; one item/store only; zero mean = blank; SQL 12 CV |
| Missing Price Rows | Whole Number `#,0` | Unpriced fact row count for coverage tooltips; SQL 01/14 |

Example first definition:

```dax
Total Units Sold =
SUM ( fact_sales[units_sold] )
```

All complete definitions are in the linked `.dax` file; its actual referenced exported columns were inspected before writing it. Derived date fields `Has Historical Rows`, `Year Month`, and `Year Month Sort` come only from the supplied M query, not from an assumed CSV schema.

### Important context decisions

MoM is unit growth, not estimated-value growth. It stays blank on a card spanning several months, on January 2011, February 2011 (its previous month is incomplete), and April 2016. If a date slicer shows only part of a month or weekday interactions select a subset of dates, growth stays blank. For a complete selected month, the prior month may be outside the date slicer and is deliberately still compared; product/store selection remains applied.

Category Contribution % uses all 100 products in its denominator even if a category/product slicer or chart selection narrows the numerator. Thus selecting only FOODS still shows its catalog share rather than 100%. Use the visual title **Share of all selected-catalog units**. Do not substitute a selected-category-only denominator and claim SQL reconciliation.

Product ranks instead use the externally selected cohort: a category selection ranks products within that category; a single selected product ranks 1. The provided implementation uses [ALLSELECTED](https://learn.microsoft.com/en-us/dax/allselected-function-dax) to retain outside selections. Use item_id alone on rank visual axes; the drill-down matrix has no rank measure. Volatility guards against fewer than two observed dates before calling [STDEVX.P](https://learn.microsoft.com/en-us/dax/stdevx-p-function-dax).

## 6. Apply the design and create pages

1. Return to **Report view**. Choose **View → Themes → Browse for themes** and open `powerbi/theme.json`. This is a theme, not a report file. Its import still needs manual verification.
2. Rename the first page **Executive Sales Overview**. Use **+** to add **Product Performance Analytics** and **Forecasting & Inventory Planning**.
3. Click a blank canvas → **Format page → Canvas settings** and choose 16:9 (or custom 1280 × 720). Use the same size on all three pages.
4. Use **Insert → Text box** for page titles, scope, and the estimate qualification. Match the positions and visual field mappings in [powerbi_report_design.md](powerbi_report_design.md).
5. On Pages 1 and 2, drag `dim_date[Has Historical Rows]` into **Filters on this page** and select True. Also add `dim_store[store_id]` with CA_1. Do not set the historical flag as a report-wide filter: the future planning page will need future dates later.

### Page 1 — build every visual

1. **KPI cards:** click a blank canvas → choose **Card**. Drag `[Total Units Sold]` into the card's Data/Values field. In **Format visual**, set Display units to **None**, decimals 0, and title **Total units sold**. Repeat for estimated gross sales value (2 decimals), average daily units (2), price row coverage (percentage, 2), and price unit coverage (percentage, 2). Resize/align cards using **Format → Align**. Keep the exact units visible during QA rather than abbreviating to millions.
2. **Monthly trend:** choose **Line and clustered column chart**. Drag `dim_date[month_start]` to X-axis; use the column itself, not Date Hierarchy. Put Total Units Sold in Column Y-axis and Estimated Gross Sales Value in Line Y-axis. Turn on a secondary axis and label the axes **Units** and **Estimated value (source price units)**. Add MoM Growth %, Price Row Coverage %, and Missing Price Rows to Tooltips. Label the chart **Monthly sales — first/last months partial**. Do not enable built-in forecasting.
3. **Category contribution:** choose **Clustered bar chart**. Put `dim_product[cat_id]` on Y-axis and Category Contribution % on X-axis. Enable percentage data labels; add units, estimated value, and both coverages to Tooltips. Sort descending contribution. Use the catalog-share title above; do not use a pie visual that renormalizes a filtered single category to 100%.
4. **Top-product table:** choose **Table**. Add `dim_product[item_id]`, Product Rank, Total Units Sold, Estimated Gross Sales Value, Average Selling Price, Price Row Coverage %, and Price Unit Coverage %. Drag Product Rank into **Filters on this visual → Advanced filtering → is less than or equal to → 10 → Apply filter**. Sort Product Rank ascending. Turn off the grand-total rank if displayed; the rank measure returns blank outside item rows.
5. **Date slicer:** choose **Slicer**, add `dim_date[calendar_date]`, and set its style to **Between**. The page filter limits it to historical dates. Set its full range for baseline QA.
6. **Category slicer:** choose another Slicer, add `dim_product[cat_id]`, and set Dropdown style. Allow multi-select and expose Clear selection. Leave all categories selected initially.

### Page 2 — build every visual

1. Copy the Page 1 date/category slicers here. Create a **Clustered bar chart** with item_id on Y-axis and Total Units Sold on X-axis. Filter Product Rank ≤ 10 and sort units descending. Add estimated value and coverage tooltips. Title it **Top 10 products by units**.
2. Duplicate the chart. Remove the Product Rank filter. Add Bottom Product Rank ≤ 10, sort units ascending, and title it **Bottom 10 within selected catalog**. Do not filter both rank measures at once.
3. Add a **Clustered column chart** with category on X and Total Units Sold on Y. Add Estimated Gross Sales Value and both coverage measures to Tooltips. Use the same category colors as Page 1.
4. Add a weekday **Clustered column chart**: weekday on X, Weekday Sales Trend on Y. Sort X by the weekday column's ISO sort configuration. Set X-axis categorical and title it **Average units per observed weekday**. This is average store-assortment sales per date, not total units or a forecast.
5. Add a **Scatter chart**: Average Daily Units Sold on X-axis, Product Demand Volatility on Y-axis, Total Units Sold on Size, item_id in the point-defining Details/Values bucket, and category in Legend. Add item_id, coverage, and missing price count to Tooltips. Verify it represents individual products rather than three category totals. The page's CA_1 filter is required for product/store volatility interpretation.
6. Add a **Matrix**. Put Product hierarchy in Rows and units, estimated value, average daily units, Product Demand Volatility, and Price Row Coverage % in Values. Use expand/drill icons above the visual to move category → department → item. Volatility is blank above a single product. In Format visual, enable +/- expand icons if desired and data bars on units. Do not put Product Rank into this hierarchy matrix.

### Page 3 — honest forecasting/inventory placeholder

Use **Insert → Text box** and optional background shapes to implement the three panels in the design specification. Copy the status **Planned for Phase 5 — predictions have not been generated**. Do not place zero-valued prediction cards, dummy rows, or sample forecast charts on the page. The future fact/run/inventory grains are specified in the design document only; no future fact tables are implemented now.

## 7. Slicers, interactions, and navigation

1. Choose **View → Sync slicers**. Select the date slicer, then check **Sync** and **Visible** for Pages 1–2 only. Repeat for category. Leave Page 3 unchecked. Microsoft's [slicer guide](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-visualization-slicers) explains these settings.
2. Select each slicer → **Format ribbon → Edit interactions**. On every analytical visual choose the **Filter** icon. Exit Edit interactions.
3. Select a chart → Edit interactions. Set filtering for its detail table/matrix. Set **None** between the top and bottom ranking charts and between ranking charts and the scatter. On Page 1 set chart-to-card interactions to None so executive cards respond to slicers. Apply the same None settings in both directions where relevant.
4. Test a category selection: units/estimated value/ranks should change, category share should keep its full-catalog denominator, weekday averages should remain average daily totals. Clear the slicer and confirm baseline cards return.
5. Add **Insert → Buttons → Navigator → Page navigator**, or separate buttons with **Action → Page navigation → Destination** for the three pages. In edit mode use Ctrl+click to test navigation. Add descriptive alt text under the visual's General properties.
6. Test matrix drill-down using its header drill controls. Use the hierarchy's expand icon to show all products under departments. Drill-through to a filtered Page 2 is optional; do not add a fourth page just for this phase.
7. Clear chart selections by clicking blank canvas before accepting totals. Use slicer erasers to clear category selections and restore the full historical date range.

## 8. Manual Desktop acceptance against SQL

These are baseline checks with all historical dates, all categories/products, and CA_1. They are **expected Desktop results from verified input arithmetic**, not evidence that Desktop has run the measures.

| Card/check | Expected display |
| --- | --- |
| Total Units Sold | 2,383,118 |
| Estimated Gross Sales Value | 4,279,610.52 |
| Average Daily Units Sold | 1,245.75 (2,383,118 / 1,913) |
| Average Selling Price | 1.80 (unrounded 1.795803027798036) |
| Price Row Coverage % | 95.31% (182,319 / 191,300) |
| Price Unit Coverage % | 100.00% |
| Missing Price Rows | 8,981 |
| FOODS Category Contribution % | 89.70% |
| First product rank | FOODS_3_090, 127,203 units, rank 1 |
| Bottom product rank | HOBBIES_1_189, 12,319 units, bottom rank 1 |
| Sunday Weekday Sales Trend | 1,613.56 (442,116 / 274 days) |
| Highest baseline CV | HOBBIES_1_278, about 1.819163 |
| October 2011 unit MoM | 31.52% |
| January 2011, February 2011, April 2016 MoM | Blank, not 0% |

Create a temporary Table visual on an existing page for month_start and MoM; compare all months with `data/exports/analytics/08_month_over_month.csv`. The SQL CSV stores percentage points (31.5235), while DAX stores a ratio (0.315235) formatted as percent. Remove the temporary QA visual after acceptance, not any source data.

For broader checks, use [powerbi/acceptance_queries.dax](../powerbi/acceptance_queries.dax) in Desktop's **DAX query view**. Run one EVALUATE block at a time after creating the measures. Compare category, weekday, monthly, and rank results with their named SQL exports. DAX query view normally runs without report visual/slicer filters; the month/weekday blocks include the historical-date filter explicitly. The acceptance queries have not been executed here. If query view is unavailable, use temporary tables/matrices with the same fields.

Also test:

- Set the date range to part of March 2014: units and weighted ASP recalculate; that month's MoM becomes blank.
- Select only FOODS: category share remains its selected-catalog share; rank 1 is the leading FOODS product for the selected dates.
- Select an interval with missing prices: missing row count remains visible and unpriced values remain blank. Check a zero-unit item-period: weighted ASP/unit coverage must be blank rather than dividing by zero.
- Clear every selection: baseline cards and all rank cohorts return. Compare at least one date/category filtered subset directly with a SQL query over the same fact/dimension rows before calling slicer behavior accepted.
- Inspect Power Query row counts: fact stays 191,300; product 100; store 1; padded calendar 2,192. No extra fact rows appear after relationships.
- Check blanks and tooltips visually, confirm Monday–Sunday ordering and chronological month ordering, and confirm Page 3 has no numeric model output.

Automated results and exact checks are in [powerbi_validation.md](powerbi_validation.md). Reconciliation tests validate reference logic and exports, not DAX syntax/runtime, M runtime, rendered visuals, filter propagation in Desktop, or file saving. Those remain the manual acceptance above.

## 9. Save and reopen the actual PBIX

1. Choose **File → Save as**, browse to the project's `powerbi` directory, and enter **SmartRetail_AI.pbix**.
2. Save, close the report, and reopen that exact file from Desktop.
3. Choose **Home → Refresh** and confirm ProjectRoot points to your local checkout. Recheck the four table counts, relationships, KPIs, and interactions. Reopen acceptance queries or temporary QA tables if necessary.
4. Save again after successful validation. The existing `.gitignore` excludes `.pbix` files because they embed data. Do not commit it or raw/exported datasets accidentally.
5. Only now take report/model screenshots for your portfolio. Write down Desktop version, validation date, and actual manual acceptance outcomes. Do not claim forecast accuracy, inventory improvement, or a generated PBIX until those artifacts/results exist.

No publishing or external sharing is required for Phase 4. Moving the project changes local CSV paths; update the query Source settings for the three direct CSV imports and the ProjectRoot parameter for dim_date, then refresh.
