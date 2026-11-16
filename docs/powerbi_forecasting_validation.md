# Phase 5C forecast reporting validation

Generated UTC: 2026-11-15T16:30:05.291690+00:00

Single wide CSV: `data/exports/forecasting/powerbi/forecast_comparison.csv`.

Validated 2,800 unique item-store-date rows, 100 products, 28 dates, non-null predictions, and actuals stored once.
Both prediction columns exactly match the original frozen forecast CSV values. CSV read-back preserves all values.
Reconciled all overall metrics plus 131 product/category/horizon contexts to Phase 5B results.
Validated non-null unique dimension keys, zero orphans and the Python reference of the existing padded calendar (2192 dates). Actual Power BI/M relationships still require Desktop verification.

| Metric | Baseline | LightGBM |
| --- | --- | --- |
| mae | 5.7839285714285715 | 4.532191684439502 |
| wape_pct | 50.0726586896701 | 39.236115129798115 |
| signed_bias | -0.7810714285714285 | -1.5748083226592582 |
| predicted_units | 30156.0 | 27933.536696554074 |
| actual_units | 32343.0 | 32343.0 |
| absolute_error | 16195.0 | 12690.136716430605 |

Relative WAPE improvement: 21.641638%.
LightGBM improves absolute errors but has stronger negative net bias. No model tuning/retraining or prediction adjustment occurred.

The manifest records original source/model/PBIX hashes unchanged before/after export. DAX and visual interaction behavior are NOT executed by this validation; complete manual acceptance in powerbi_forecasting_setup.md.
