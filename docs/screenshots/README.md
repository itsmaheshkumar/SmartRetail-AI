# Screenshot capture plan

**Current status: all four requested Streamlit PNGs are present and referenced in the main README.** These are supplied captures, not generated images. Their pixels were visually reviewed for synthetic labels, DEMO_* identifiers and obvious personal/restricted information. No image was modified. The earlier Phase 8C capture plan below now records the actual filenames and remaining Power BI slots.

## Review of supplied screenshots

| File | Original dimensions | Review |
| --- | --- | --- |
| 01_sales_overview.png | 1426 × 880 | Synthetic notice, invented store/products, KPI cards and monthly trend visible |
| 02_product_performance.png | 1618 × 826 | Synthetic product/category/weekday comparisons; older duplicate disclosure visible |
| 03_demand_forecasting.png | 1641 × 890 | Toy forecast rules and synthetic error metrics clearly distinguished from M5; older duplicate disclosure visible |
| 04_inventory_planner.png | 1581 × 725 | Synthetic inputs, hypothetical costs and PO visible; no calculated results shown |

All four passed PNG verification/full decoding and are below 150 KiB each. Their only metadata fields are standard DPI, gamma and sRGB values; all have zero EXIF entries. No visible email, account avatar, browser address/profile, filesystem path, credential or original M5 record was found. Visual/metadata review is not a forensic proof of provenance or a license grant. Supplied capture dates are not independently established.

README uses standard relative Markdown images with descriptive alt text and explicit synthetic captions. GitHub scales wide images to its content column without changing their aspect ratios; original files remain available at full resolution. No resizing, cropping, redaction or replacement was performed.

For final visual polish, manually refresh the intended app revision and recapture product/forecast pages with one notice. An optional additional planner capture can show completed results with its assumptions and horizon warnings; do not imply the current input-only capture contains those results.

Documentation validation passed across 29 Markdown files and 73 local links/image targets, with zero errors; 38 external URL references were syntax-checked, not revalidated for availability. The four expected paths match filename case exactly, and the README's verified offline-results section was checked unchanged against HEAD. The two edited Markdown files had no secret-pattern matches, and git diff --check passed. The Git dry-run proposed only the two Markdown files and these four supplied PNGs; the index remained empty. No application tests were rerun for this documentation-only change, and no source image, data/model/forecast/simulation/PBIX artifact was edited.

Capture at a readable desktop size with consistent browser zoom, chart titles and date/product scope. Crop account avatars, emails, usernames, local paths, bookmarks, browser profiles, Cloud settings/logs, credentials and unrelated tabs. Never remove the synthetic-data notice or hypothetical CU/horizon warning to make a screenshot look like a real business outcome.

## Seven requested views

| Filename | What to capture | Required disclosure and status |
| --- | --- | --- |
| 01_sales_overview.png | Synthetic Sales Overview: KPI row, monthly units and scope | Present and embedded; synthetic disclosure visible |
| 02_product_performance.png | Top/bottom products, category contribution and weekday patterns | Present and embedded; optional recapture to remove duplicate notice |
| 03_demand_forecasting.png | Synthetic actual-versus-rule lines and model comparison | Present and embedded; non-ML labels visible; optional single-notice recapture |
| 04_inventory_planner.png | Inventory scenario input form | Present and embedded; explicitly captioned as inputs rather than results |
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
