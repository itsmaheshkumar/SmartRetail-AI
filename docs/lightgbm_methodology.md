# Phase 5B: global LightGBM sales forecasting

## Scope and preserved work

Phase 5B uses the existing CA_1/100-product cohort and Phase 5A rolling origins. The target remains **observed unit sales**, not unconstrained demand. No future prices, stock, lost-sales estimates, or inventory savings are inferred. The historical Parquet files, raw CSVs, all SQL exports, baseline artifacts, and working Power BI files remain unchanged.

Source data is `data/exports/forecasting/model_ready_train.parquet`: 191,300 rows with `item_id`, `store_id`, `date`, `d`, `units_sold`, and `day_number`. Its checksum is verified against the Phase 5A forecast manifest before use. The same manifest also protects baseline predictions and validation artifacts. Final holdout actuals are loaded only in a separate evaluation command.

The original [forecasting methodology](forecasting_methodology.md) still describes the baseline and the common metrics. This document extends it; baseline code, outputs, and tests are retained.

## File responsibilities

| Source file | Purpose and decisions |
| --- | --- |
| `config/lightgbm_candidates.json` | Two predeclared CPU-sized candidates, shared deterministic parameters, and pooled validation MAE selection rule |
| `src/ml_forecasting.py` | Shifted supervised features, categorical encoding, LightGBM fit, recursive inference, and ML forecast validation; no file access |
| `src/ml_pipeline.py` | Separate train/select, predict/finalize, and evaluate/report commands; native model files, manifests, CSVs and charts |
| `tests/test_ml_forecasting.py` | Feature timing/parity, recurrence, nonnegativity, categorical consistency, saved-model loading, reproducibility, real artifact boundaries, and no-holdout-read guards |
| `src/forecasting.py` | Small compatible extension: evaluation accepts a prediction validator. The baseline validator remains the default, with all existing callers/tests unchanged |
| `requirements.txt`, `src/verify_environment.py` | Install/check LightGBM 4.7.0; the rest of the validated stack is reused |
| `AGENTS.md`, `README.md` | Current authorized scope, reproduction commands, actual outcomes, and limitations |

No SQL analytics, historical inputs, Power BI files, or earlier test files were changed.

## Features and timing

The global model shares trees across all products and learns product differences from native categorical identifiers. It does not fit a separate model per product.

| Features | Training row at target day t | Recursive forecast at target day T+h |
| --- | --- | --- |
| `item_id`, `store_id` | Unordered categories learned only from the fold's known history | Reuse saved category levels/order; unknown identifiers fail |
| `day_of_week`, `month`, `day_of_year` | Calendar information for t | Calendar information for the target date, available without its actual sales |
| `day_of_month`, `iso_week`, `is_weekend`, `time_index` | Other deterministic calendar fields; time_index is M5 day number | Same deterministic calculation for target dates |
| `lag_7`, `lag_14`, `lag_28` | Sales at t−7, t−14, t−28 within the same item/store | Read from known history or earlier predictions in the buffer; never future actuals |
| `rolling_mean_7`, `_14`, `_28` | `units.shift(1).rolling(window).mean()` within item/store | Mean of the most recent window values in the history/prediction buffer |
| `rolling_std_7`, `_14`, `_28` | Shifted population standard deviation, ddof=0, excluding t | Population standard deviation of the same buffer windows |

These are 18 features in a fixed saved order. Zero-sales observations are preserved. All windows require their full length, so targets d_1–d_28 are omitted rather than filling unknown lags. Final fitting uses **188,500 eligible rows**, targets d_29–d_1913. Calendar/ID values are not fitted from holdout data, and no imputer, scaler, or target encoder is used.

Dates and identifiers go through the same preparation contract as Phase 5A: contiguous synchronized histories, exact M5 date mapping, nonnegative whole sales, and unique item/store/day keys. The native categorical levels are sorted and stored in model_config.json; they are not treated as ordinal numeric quantities. store_id is constant for this dataset, so it may have zero split importance.

The recursive algorithm forecasts all 100 items one target day at a time. After each day, it clamps predictions with `max(raw_prediction, 0)`, then appends those **clamped floating-point values** to the buffer. For example, at forecast day 8, lag_7 refers to the prediction made for forecast day 1. It does not refer to actual sales on day 1. Rolling features likewise incorporate prior predictions as the horizon advances. Predictions are not rounded to integer units, because they are estimates rather than recorded transaction counts.

Tests compare the first recursive feature row with the matching supervised row, verify day-8 lag behavior, and change all actual sales after a cutoff to null. Features, fitted targets, category maps, and predictions before that cutoff stay unchanged.

No selling-price feature is included because future availability has not been established. Full-history price-coverage audit flags are also excluded. Holiday/event/SNAP features are not added speculatively; deterministic date fields supply the known calendar context for this first ML model.

## Model, resources, and reproducibility

The model uses LightGBM's native Booster with `objective=regression_l1` (absolute-error loss). This targets conditional medians and aligns one-step fitting with MAE; it can underpredict total units on skewed sales distributions. Forecasts are evaluated recursively, not using one-step validation features containing future actuals.

Shared settings: learning rate 0.05, min_data_in_leaf 100, lambda_l2 1, max_bin 127, CPU only, two threads, deterministic mode, column-wise histogram construction, and fixed seed/subseeds 42. Histogram cache is limited to 128 MB; that is **not** a hard cap on total process memory. The search has only two candidates and no early stopping:

| Candidate | Leaves | Maximum depth | Boosting rounds |
| --- | ---: | ---: | ---: |
| compact_l1 | 15 | 5 | 200 |
| balanced_l1 | 31 | 6 | 300 |

Native model text is saved with its configuration and category levels. Tests fit the same small model twice and reload it, comparing recursive predictions to 1e−12 absolute tolerance. Deterministic settings follow [LightGBM's CPU parameter guidance](https://lightgbm.readthedocs.io/en/stable/Parameters.html); bitwise equivalence across library versions, operating systems, compilers, or architectures is not promised. Installed versions and Python version are recorded alongside the model. Model persistence uses the documented [Booster save/load API](https://lightgbm.readthedocs.io/en/stable/pythonapi/lightgbm.Booster.html).

## Chronological selection and baseline comparison

The exact Phase 5A fold plan is read and checked, not reconstructed with different dates:

| Fold | Last known day | Validation targets | Eligible fitting rows |
| --- | ---: | --- | ---: |
| 1 | d_1829 | d_1830–d_1857 | 180,100 |
| 2 | d_1857 | d_1858–d_1885 | 182,900 |
| 3 | d_1885 | d_1886–d_1913 | 185,700 |

Every item uses the same boundaries. Features and category levels are rebuilt separately from each fold's prefix. Each candidate forecasts all 28 days recursively before its validation actuals are joined. No final-holdout actual is loaded or hashed in either train or predict.

Selection minimizes **pooled validation MAE** across the 8,400 item-days; an exact tie uses the predefined candidate order. On identical target rows, pooled MAE and WAPE have the same absolute-error numerator and fixed denominators, so their rankings agree. Baseline predictions are regenerated with the existing baseline function and checked against the saved Phase 5A validation predictions. Both models have exactly the same item/date target keys.

Actual pooled validation results:

| Model | MAE | WAPE (%) | Signed mean bias |
| --- | ---: | ---: | ---: |
| Seasonal naive | 6.154524 | 56.131246 | -0.365952 |
| compact_l1 | 4.900078 | 44.690293 | -1.401228 |
| balanced_l1 — selected | 4.815385 | 43.917866 | -0.882244 |

The selected model was refitted once on all eligible d_1–d_1913 history. Its configuration, model text, training-only results, and checksums were saved before final predictions. The final 2,800 forecasts were then saved and fingerprinted before holdout evaluation. No candidate, iteration count, clipping rule, or bias correction was changed after observing holdout scores.

In-sample one-step training metrics are separately labelled: MAE 4.694345, WAPE 37.637072%, signed bias −1.028894, on 188,500 rows. These use observed historical lags, are optimistic diagnostics, and must not be substituted for recursive validation or holdout metrics.

## Final holdout results and honest interpretation

| Model | MAE (units/item-day) | WAPE (%) | Mean signed bias | Predicted units | Actual units |
| --- | ---: | ---: | ---: | ---: | ---: |
| Seasonal naive | 5.783929 | 50.072659 | -0.781071 | 30,156.00 | 32,343 |
| LightGBM recursive | 4.532192 | 39.236115 | -1.574808 | 27,933.54 | 32,343 |

Relative error improvement = `100 × (baseline_error − model_error) / baseline_error`. MAE and WAPE both improved by **21.641638%**. A negative percentage would mean worse performance; a zero baseline denominator makes relative improvement undefined.

However, **total-sales bias worsened**: the model underforecasts by 4,409.46 units, versus 2,187 units for the baseline. Lower average absolute item-day error does not guarantee a better store total. The L1 objective, recursive feature drift, and skewed/intermittent product sales can contribute; this phase does not establish their causal effect. No post-holdout calibration was applied.

Category WAPE is calculated by summing **item-day absolute errors** inside each category, not taking the error of category totals:

| Category | Baseline WAPE (%) | LightGBM WAPE (%) |
| --- | ---: | ---: |
| FOODS | 44.590608 | 35.343702 |
| HOBBIES | 96.994992 | 72.064829 |
| HOUSEHOLD | 82.495345 | 64.975988 |

MAE, WAPE, and signed bias reuse Phase 5A formulas. WAPE is undefined when actual total is zero; JSON uses null and CSV a blank. No per-row MAPE is calculated. A product with all zero actuals still contributes its forecast error to overall MAE and the overall WAPE numerator.

The aggregate daily chart can hide opposing product errors; all model scores are computed at item-store-day grain. Feature gain is in-sample total tree split gain, not causality or independently measured holdout importance. The cohort was retrospectively selected from the full pre-holdout period, so earlier-fold results inherit the same cohort-selection limitation documented in Phase 5A. Only three recent validation folds and one final holdout were evaluated. No claim of statistical significance, inventory benefit, or chain-wide generalization is made.

## Generated files and grains

Model artifacts under `models/lightgbm/`:

- `model.txt`: native trained LightGBM Booster.
- `model_config.json`: selected settings, 18 feature names/order, category levels, cutoff, training row counts, postprocessing, and software versions.

Outputs below are under `data/exports/forecasting/lightgbm/`, isolated from all Phase 5A artifacts:

| Output | Purpose / grain |
| --- | --- |
| `training_metrics.json` | In-sample one-step diagnostics, explicitly distinct from 28-day validation |
| `validation_metrics.csv` | One row per candidate/fold with cutoff, training rows and recursive scores |
| `selection_summary.csv` | Pooled scores per candidate, with the predefined tie-break order |
| `validation_predictions.parquet` | 16,800 candidate/fold/item/day prediction/actual/error rows |
| `validation_comparison.csv` | Pooled selected-model versus baseline training-only comparison |
| `feature_importance.csv` | Per-feature training gain and split counts |
| `training_manifest.json` | Native model/config and training result hashes; baseline/input/feature-code fingerprints |
| `final_predictions.csv` / `.parquet` | Exactly 2,800 finalized forecasts; no actual-unit column; includes raw/clipped estimates and origin/recursion metadata |
| `prediction_manifest.json` | Binds final predictions to the frozen training manifest; records no holdout access |
| `holdout_evaluation.csv` / `.parquet` | Both models with actuals/errors: 5,600 model/item/day rows |
| `holdout_comparison.csv`, `holdout_metrics.json` | Final paired metrics, totals, and relative improvements |
| `product_errors.csv` | Both models' metrics per item/store/category |
| `category_errors.csv` | Both models' micro-aggregated category metrics |
| `horizon_errors.csv` | Both models' metrics by forecast offset 1–28 |
| `bi_forecasts.csv` | Clean 5,600-row long table: model/item/store/date_key forecast, plus origin and horizon |
| `bi_actuals.csv` | Clean 2,800-row actual sales table, actual units stored only once per item/store/date_key |
| `results.md` | Readable paired results with interpretation limits |
| `evaluation_manifest.json` | Final evaluation fingerprints and exact prediction-manifest/holdout/category-source hashes |
| `preservation_snapshot.json` | One-time pre-run audit of the 81 existing data/baseline/Power BI file fingerprints |
| `charts/actual_vs_lightgbm.png` | Aggregate daily actuals versus ML forecasts |
| `charts/baseline_vs_lightgbm.png` | Daily actuals and both models on the same axes |
| `charts/product_errors.png` | MAE comparison for all 100 products, not just favorable examples |
| `charts/category_errors.png` | Category WAPE comparison at item-day error grain |
| `charts/feature_importance.png` | All feature gain values, including zero-importance fields |
| `.matplotlib/` | Local generated plotting cache |

`forecast` fields include item_id, store_id, day_number/date/d, horizon, origin_day_number/origin_date, prediction, raw_prediction, max_actual_day_used, recursive_predictions_used and model. No actual units are present in the finalized forecast. Recursive counts are audit metadata, not explanatory features.

## Later Power BI integration, without editing the dashboard now

`bi_forecasts.csv` has unique `(model,item_id,store_id,date_key)` keys. `bi_actuals.csv` has unique `(item_id,store_id,date_key)` keys. Reuse product/store/date dimensions to filter the two facts independently; do not join forecast facts directly to actual facts, and do not sum predictions over both models. Add a model selector (single select) and use actual units only from the actuals fact to avoid doubling them.

The existing report's calendar already pads full years and can represent these dates; remove the historical-only page filter only on a future forecast page as appropriate. Model names are `seasonal_naive_7` and `lightgbm_recursive`. This phase supplies CSVs only; it does not modify the working PBIX or introduce inventory calculations.

## Reproduction and acceptance

Run from Windows PowerShell:

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\verify_environment.py

# Select on the three existing training folds, then refit through d_1913.
.\.venv\Scripts\python.exe -m src.ml_pipeline train

# Load the saved model and finalize 2,800 forecasts without holdout access.
.\.venv\Scripts\python.exe -m src.ml_pipeline predict

# Only now load actual holdout sales and create paired reports/charts.
.\.venv\Scripts\python.exe -m src.ml_pipeline evaluate

.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
```

The original Phase 5A artifacts must exist with matching fingerprints; do not overwrite them to make a failed checksum pass. The selection command accepts the original three-fold plan only. Keep config/lightgbm_candidates.json unchanged when reproducing this reported run. `train`, `predict`, and `evaluate` are separate to make the target boundary reviewable.

Re-running training replaces named Phase 5B artifacts only. Old predictions/evaluations become stale: prediction/evaluation commands reject changed manifest chains. Re-run both downstream commands after retraining. Writes are sequential, not an atomic multi-file publication, so require successful commands and current matching manifests before consumption. Fingerprints detect accidental changes, not adversarial tampering.

Automated tests cover shifted features, recursive use of predictions, clipping, chronological cutoffs, duplicate and nonnegative prediction contracts, baseline metric reuse, saved model loading, deterministic retraining/reloaded inference, final target cardinality, selection based on validation scores, and guards preventing training/prediction from loading any holdout Parquet. A one-round acceptance model is trained only inside a temporary test directory; it is never evaluated on final holdout and never replaces the reported production model. Earlier tests are preserved.

Actual final acceptance: **104 passed in 30.13 seconds**, with no warnings, including all earlier 88 tests. The existing **28 SQL checks passed**, and environment verification passed with LightGBM 4.7.0. The saved model/config and finalized prediction/evaluation fingerprint chain passed verification. All **81 original data/baseline/SQL/Power BI fingerprints** matched the pre-run preservation snapshot. No earlier test file was modified. The tests executed against the existing data and temporary acceptance outputs; no favorable metrics were inferred from passing tests.
