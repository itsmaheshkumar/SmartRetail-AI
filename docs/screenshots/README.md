# Screenshot capture plan

**Status: no screenshots captured or fabricated by Phase 8C.** This directory contains instructions only. Add reviewed images later; do not create broken image embeds in README before the files exist.

Capture at a readable desktop size with consistent browser zoom, chart titles and date/product scope. Crop account avatars, emails, usernames, local paths, bookmarks, browser profiles, Cloud settings/logs, credentials and unrelated tabs. Never remove the synthetic-data notice or hypothetical CU/horizon warning to make a screenshot look like a real business outcome.

## Seven requested views

| Proposed filename (not yet present) | What to capture | Required disclosure and status |
| --- | --- | --- |
| streamlit-sales-overview.png | Synthetic Sales Overview: KPI row, monthly units/category chart and scope | Synthetic notice visible once; default full toy history; pending manual capture |
| streamlit-product-performance.png | Top/bottom products, weekday pattern and one DEMO_* trend | Synthetic notice, category/product selection and volatility context; pending |
| streamlit-demand-forecasting.png | Synthetic actual-versus-rule lines and model comparison | Non-ML Demo level forecast / Demo seasonal repeat labels, dates and synthetic notice; do not overlay M5 scores; pending |
| streamlit-inventory-planner.png | Completed two-policy scenario with assumptions, KPIs, trend and reorder/blocked rows | Hypothetical CU, synthetic demand, selected products and blocked-review warning visible; pending |
| powerbi-sales-overview.png | Executive sales KPIs, trend and category contribution | Permission review required for any M5-derived visual; otherwise use a separately created, clearly labeled synthetic-only report; pending |
| powerbi-forecasting.png | Actual/forecast comparison, errors and filter scope | Same permission condition; do not suggest toy forecasts are the trained M5 model; pending |
| powerbi-inventory.png | Policy comparison, stock/shortages and cost components | Same permission condition; retain hypothetical costs, unique-demand policy context and horizon limitation; pending |

## Streamlit procedure

1. Open the [owner-supplied live demo](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/) or launch locally with SMARTRETAIL_MODE=demo. Confirm DEMO_STORE and DEMO_* products; do not use local real-data mode for public captures.
2. After reviewing/pushing the Phase 8C change yourself, refresh the hosted app and confirm one synthetic notice per page. Local tests do not prove an unpushed cloud revision has changed.
3. Use the full synthetic date range for the overview. For product/forecast captures, record any selected product/date scope in the caption.
4. For the planner, select two invented products, compare both toy policies and Calculate Scenario. Capture the calculated assumptions snapshot and last-completed-result context, not mismatched unsent draft inputs.
5. Check that all numbers come from the visible app; never alter a score, fabricate a chart or paste offline results into a synthetic screenshot.
6. Save a PNG using the proposed filename only after privacy review. Add meaningful alt text and a caption stating data mode, scope and capture date when embedding it in README.

Caption template: "Synthetic retail demonstration — [page], [selected scope], captured [date]. Figures are generated demonstration data; inventory quantities/costs are hypothetical and do not represent Walmart operations."

## Power BI procedure and permission boundary

PBIX files can embed source records. Keep both working reports private and unchanged. A screenshot can also disclose restricted information through product names/IDs, data tables, tooltips, export previews or drill-through. Hiding names is not automatically permission to publish the remaining values.

If the applicable terms/rights holder permit the chosen offline aggregates, record that authorization and inspect the capture for row-level/private information. Otherwise leave the Power BI slots pending. A possible future alternative is a new throwaway PBIX using independently synthetic data and the project's reporting definitions; **no such report or screenshot is claimed to exist here**. Do not overwrite the validated reports or relabel synthetic charts as M5 findings.

Before staging images, review the pixels, caption, metadata and filename; verify there are no embedded location/account details. Do not copy existing private charts from data/exports just because they are already PNG files. See [data_licensing.md](../data_licensing.md).

## Final acceptance checklist

- One synthetic notice, readable labels and no clipped KPIs on each Streamlit capture.
- No personal information, restricted source rows, credentials or local filesystem paths.
- Synthetic and offline-authorized visuals clearly separated, with hypothetical costs qualified.
- No unverified savings, real stockout claims, fake deployment URL or fabricated image.
- Actual image files exist before README links are added; scan them manually because text secret scans cannot inspect pixels.
