# Phase 4 report design

Status: implementation specification and supporting files, not a generated or verified PBIX. The visual build and Desktop acceptance remain manual. Follow [powerbi_setup.md](powerbi_setup.md).

## Shared design and behavior

Use three pages, 16:9, 1280 × 720. Keep 24 px outer margins and 16 px visual gaps. Import `powerbi/theme.json`: navy text on a light background, blue primary series, teal secondary series, amber for incomplete price coverage. Use category colors consistently: FOODS blue, HOBBIES teal, HOUSEHOLD amber. Use Segoe UI; page titles 24–28 pt, visual titles 12–14 pt, axis text at least 10 pt. Use high contrast labels, tooltips, and descriptive alt text; never communicate coverage by color alone.

Keep these qualifications visible on Pages 1–2: **CA_1 · selected 100 products · historical training data** and **Value = units × recorded weekly price; estimated, not profit**. The unfiltered historical period is 29 Jan 2011–24 Apr 2016. Never label observed unit sales as unconstrained demand or inventory availability.

Page 1 and Page 2 use page filters `dim_date[Has Historical Rows] = True` and `dim_store[store_id] = CA_1`. Date/category slicers sync between these two pages. Page 3 is a planning placeholder and does not receive those synced slicers. All measures recalculate from the daily fact, not from imported static SQL summaries. SQL summaries are QA references.

Create tooltips using actual measures: Total Units Sold, Estimated Gross Sales Value, Price Row Coverage %, Price Unit Coverage %, Missing Price Rows. Include price coverage wherever value is displayed. Turn on visual titles and give axis units explicitly. Use neutral number formatting without an assumed currency symbol; source currency provenance remains unverified.

## Page 1 — Executive Sales Overview

Business purpose: show the size, trend, mix, and leaders of the selected historical assortment.

| Visual | Suggested position (x,y,w,h) | Exact fields / measures | Formatting and intent |
| --- | --- | --- | --- |
| Title/subtitle text | 24,12,1000,48 | Executive Sales Overview; scope/estimate qualifications | Navigation buttons to Pages 2 and 3 at top right |
| Date slicer | 24,64,380,64 | `dim_date[calendar_date]` | Between; historical dates only |
| Category slicer | 424,64,300,64 | `dim_product[cat_id]` | Dropdown, multi-select allowed |
| Units card | 24,144,230,88 | `[Total Units Sold]` | Whole number; display units None for QA |
| Estimated value card | 270,144,300,88 | `[Estimated Gross Sales Value]` | 2 decimals; title includes “Estimated” |
| Average daily units card | 586,144,230,88 | `[Average Daily Units Sold]` | 2 decimals |
| Coverage card | 832,144,196,88 | `[Price Row Coverage %]` | 2 percentage decimals; amber when below 100% |
| Unit coverage card | 1044,144,212,88 | `[Price Unit Coverage %]` | 2 percentage decimals |
| Monthly trend combo chart | 24,248,800,230 | X: `dim_date[month_start]`; columns: `[Total Units Sold]`; line: `[Estimated Gross Sales Value]` | Separate labelled axes, month date not auto hierarchy; tooltip MoM and coverage; partial first/last months labelled in subtitle |
| Category contribution bar | 840,248,416,230 | Y: `dim_product[cat_id]`; X: `[Category Contribution %]` | Percentage labels; full-catalog denominator; tooltip units/value/coverage |
| Top products table | 24,494,1232,170 | `dim_product[item_id]`, `[Product Rank]`, units, estimated value, weighted ASP, both coverages | Filter `[Product Rank] <= 10`; sort ascending rank |
| Footer text | 24,680,1232,28 | Estimated historical value; missing prices remain blank; training-only scope | No fabricated improvement statement |

The category share denominator always includes all 100 products for the selected dates/store, even when a category is selected. Label it **Share of all selected-catalog units**. If a category slicer shows only FOODS, the contribution remains its share of the complete selected catalog, not 100% of the slicer selection.

MoM is a tooltip or monthly matrix value, not a full-history KPI card: it is undefined for multiple months. It also stays blank for partial months or zero previous-month units.

## Page 2 — Product Performance Analytics

Business purpose: compare products, investigate variability, and drill into category/department/item detail without implying a forecast.

| Visual | Suggested position | Exact fields / measures | Required behavior |
| --- | --- | --- | --- |
| Title / slicers | Same top two rows as Page 1 | Date, category; store CA_1 fixed | Synced with Page 1 |
| Top 10 units bar | 24,144,392,198 | Y `dim_product[item_id]`; X units | Visual filter `[Product Rank] <= 10`; sort units descending |
| Bottom 10 units bar | 432,144,392,198 | Y item; X units | Filter `[Bottom Product Rank] <= 10`; sort units ascending; title “Bottom 10 within selected catalog” |
| Category comparison columns | 840,144,416,198 | X category; Y units; value/coverage tooltips | No stacked price or profit measure |
| Weekday columns | 24,358,392,190 | X `dim_date[weekday]`; Y `[Weekday Sales Trend]` | Sort weekday by iso_weekday; label “Average store units per observed weekday” |
| Product variability scatter | 432,358,824,190 | X `[Average Daily Units Sold]`; Y `[Product Demand Volatility]`; size `[Total Units Sold]`; point/detail `dim_product[item_id]`; legend category | Exactly one point per product in CA_1; title “Observed daily-unit variability (CV)” |
| Drillable detail matrix | 24,564,1232,116 | Rows hierarchy category → department → item; values units, estimated value, average daily units, CV, price row coverage | Use expand/drill controls; CV blank above single-product level; conditional data bars on units |
| Footer | 24,692,1232,24 | Zero-sales days retained; variability is descriptive | No stockout or risk claims |

Some Desktop builds label the scatter point bucket **Details** and others **Values**. Put item_id in the bucket that defines individual points, not only in Tooltips. Inspect that 100 distinct points can be represented without filters; identical coordinates can overlap.

The top/bottom ranks are unique ordinals, using item ID to break unit ties, and preserve external date/category selection. A category selection therefore changes the rank cohort. Do not place category/department hierarchy levels on the rank axes; rank measures are designed for item rows. The matrix uses the hierarchy but does not contain rank measures.

## Interactions and navigation

Date/category slicers filter every analytical visual on Pages 1–2. Chart selections should filter the detail matrix. Disable top-chart ↔ bottom-chart and ranking-chart ↔ scatter interactions so selecting one item does not silently redefine the comparison universe; use slicers for deliberate cohort changes. On Page 1, disable chart-to-card filtering for stable executive cards and let slicers control cards. Prefer filtering over partial highlighting when users need reconciled numbers.

Add a Page navigator or three page-navigation buttons with accessible labels. Keep exactly the three requested pages. Use the matrix's category → department → product hierarchy for drill-down. Optional drill-through can use Page 2 as a target with `dim_product[item_id]` in Drill-through filters and a Back button; clear that drill-through context before comparing the unfiltered top/bottom ten. Do not enable drill-through until the basic slicer/rank acceptance checks pass.

## Page 3 — Forecasting & Inventory Planning

Create a designed placeholder with text and navigation only:

- Title: **Forecasting & Inventory Planning**.
- Status banner: **Planned for Phase 5 — predictions have not been generated**.
- Left panel: “Future forecast view: historical units, forecast origin, target dates, forecast horizon, and uncertainty intervals where supported.”
- Right panel: “Future inventory scenarios require verified on-hand stock, on-order stock, lead time, service target, and a documented safety-stock method.”
- Bottom panel: “No forecast accuracy, reorder quantities, stockout reductions, or savings are available yet.”

Do not create dummy forecast tables, zero-valued forecast cards, or prediction curves. Do not use Power BI's built-in forecasting on the historical line chart in this phase. Zero would look like a real forecast; an explicit status message is honest and clearer.

Future model proposal (documentation only; no tables created):

| Future object | Proposed grain / key | Relationships / rules |
| --- | --- | --- |
| `dim_forecast_run` | `forecast_run_id`, one run/origin/model/horizon | Records training cutoff and version; no claimed accuracy without evaluation |
| `fact_forecast` | `(forecast_run_id,item_id,store_id,target_date_key)` for a point forecast | Product/store/date dimensions filter it independently; run dimension selects one run to avoid summing overlapping forecasts |
| Optional forecast intervals | `(forecast_run_id,item_id,store_id,target_date_key,quantile)` | Separate quantile data so point forecasts are not duplicated |
| `fact_inventory_snapshot` | `(item_id,store_id,snapshot_date_key)` | Only if verified stock snapshots become available |
| `fact_inventory_scenario` | `(scenario_id,item_id,store_id,planning_date_key)` | Assumptions explicitly labelled; separate from observed inventory |

Use target dates for forecast display. A separate inactive origin-date relationship (or a role-playing origin date dimension) may support origin analysis later. Extend the report calendar for actual future target dates only when integrating real forecast output. Holdout actuals remain a separate evaluation source and are never appended to training data to fit a model. Do not directly relate sales facts to forecast facts; shared dimensions and a run selector prevent many-to-many duplication.

## Manual acceptance and portfolio evidence

Build the visuals in Desktop, reconcile numbers using the setup guide, test slicers and clear all selections, verify sorting and tooltips, then save and reopen `powerbi/SmartRetail_AI.pbix`. Only after reopening successfully should screenshots or portfolio statements claim a working Power BI report. This repository currently supplies the preparation files and tests, not those screenshots or a verified PBIX.
