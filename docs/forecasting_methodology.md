# Phase 5A: forecasting foundation and seasonal-naive baseline

This document records the Phase 5A baseline. The implemented Phase 5B model and its independent outputs are documented in [lightgbm_methodology.md](lightgbm_methodology.md); all baseline artifacts and scores below remain unchanged.

## Scope and target

This phase forecasts **observed daily unit sales**, per item/store, for 28 days. Sales are not necessarily unconstrained customer demand: stock availability, lost sales, and inventory are not observed. There is no Random Forest, LightGBM, fitted preprocessing, hyperparameter search, or claim of inventory improvement.

The established cohort is 100 items at Walmart M5 store CA_1. The working Power BI report, SQL warehouse/exports, original processed Parquet files, and raw datasets are left intact. All new generated data, metrics, manifests, and charts live under `data/exports/forecasting/`, which is already excluded from Git.

## Inspection and data contract

The existing structure, AGENTS.md, dependencies, existing tests, and actual Parquet schemas were inspected. No prior forecasting implementation existed. Both files have 25 columns: the six source identifiers; `d`, `units_sold`, `day_number`, `date`; calendar attributes, event fields and SNAP flags; plus `sell_price`, `price_status`, `is_price_missing`, and `split`.

The forecasting target contract deliberately projects only:

| Column | Meaning and type |
| --- | --- |
| `item_id` | Product identifier, string |
| `store_id` | Store identifier, string |
| `date` | Actual daily timestamp, midnight |
| `d` | Original M5 label, e.g. d_1913 |
| `units_sold` | Nonnegative int64 daily target, including zeros |
| `day_number` | Derived int32 M5 day number for ordering and boundaries |

Identifiers/date fields are exact inspected names, not renamed guesses. Dates must equal 2011-01-28 plus the M5 day number. Item-store-day and item-store-date keys must be unique. Every item-store must cover the same contiguous date grid. Null, fractional, negative, or infinite sales fail validation. Missing rows are not interpreted as zero sales; observed zero rows are retained without filling or trimming.

The `inspect` command checks holdout keys without loading its sales column. The separate evaluation command validates holdout units after predictions have been finalized. Verified production contracts:

| Dataset | Days | Dates | Rows | Per item |
| --- | --- | --- | ---: | ---: |
| Training | d_1–d_1913 | 2011-01-29–2016-04-24 | 191,300 | 1,913 dates |
| Holdout | d_1914–d_1941 | 2016-04-25–2016-05-22 | 2,800 | 28 dates |

The item-store sets must be identical, containing exactly the same 100 items and only CA_1. No holdout row is appended to the training artifact.

## Baseline equation and forecast origin

Let T be the final known day and h the forecast offset (1 through 28). The baseline is:

`prediction(T+h) = sales(T - 6 + ((h - 1) modulo 7))`

The last seven known observations repeat four times. The final origin is d_1913 (24 April 2016), so the only unit values used by the final baseline come from **d_1907–d_1913**. Predictions cover d_1914–d_1941. The forecast contains exactly 100 × 28 = 2,800 rows, with zeros where the corresponding known weekday has zero sales. No clipping or imputation is needed because source units are nonnegative.

The second, third, and fourth weeks repeat known training values; they never switch to actual holdout sales. `source_day_number` on each prediction exposes the exact historical observation used. The pure forecasting function first truncates history to the origin, then validates it. Tests change later sales to null and verify predictions remain identical.

Prediction records contain the daily keys, `prediction`, `horizon` (1–28), `origin_day_number`, `origin_date`, `source_day_number`, and `model = seasonal_naive_7`. There is no `units_sold` field in the finalized prediction file.

## Training-only rolling-origin validation

Default: three expanding-history, non-overlapping 28-day folds, shared by **all 100 products**:

| Fold | Known history | Origin | Validation days | Validation dates | Scored rows |
| --- | --- | --- | --- | --- | ---: |
| 1 | d_1–d_1829 | 2016-01-31 | d_1830–d_1857 | 2016-02-01–2016-02-28 | 2,800 |
| 2 | d_1–d_1857 | 2016-02-28 | d_1858–d_1885 | 2016-02-29–2016-03-27 | 2,800 |
| 3 | d_1–d_1885 | 2016-03-27 | d_1886–d_1913 | 2016-03-28–2016-04-24 | 2,800 |

Each fold predicts the complete next 28-day batch from its origin. Earlier fold validation observations may become known history at the next origin, which is appropriate for rolling-origin evaluation. A baseline only needs the last seven known days, but the fold plan records the full available history for the later ML pipeline. `--folds N` requests the last N non-overlapping training windows and fails if fewer than seven history days remain before the first origin.

The cohort was selected in Phase 2 using all d_1–d_1913 sales. Consequently earlier folds are evaluation on this **fixed, retrospectively selected high-volume cohort**, not an unbiased simulation of how products would have been selected at each historical origin. No future sales enter forecast values, but product-selection survivorship can influence these earlier-fold summaries. A future historical product-selection study would need origin-specific selection using only data available then. The final holdout remains outside the original selection boundary.

No baseline configuration is selected from holdout scores. Future model decisions should use the training folds, not repeated holdout tuning.

## Metrics, signs, and zero denominators

For each scored item-store-day, let error = prediction − actual and N be the number of scored rows:

- **MAE** = sum(abs(error)) / N. Units: units per item-store-day. Zero-sales rows contribute normally; an actual of zero does not cause division by zero.
- **Overall WAPE (%)** = 100 × sum(abs(error)) / sum(actual). The denominator is the total observed units, not the number of rows. All actuals are nonnegative. If the actual total is zero, WAPE is undefined even if the forecast is also zero: JSON stores `null` and CSV stores a blank.
- **Signed forecast bias** = sum(error) / N. Positive means overforecasting; negative means underforecasting. Units: units per item-store-day. This is a mean error, not a percentage or the total forecast-minus-actual difference.

Missing/nonfinite values, negative vectors, empty inputs, or mismatched vector lengths fail metric calculation. There is no per-row MAPE, which would be undefined on many zero-sales observations.

The holdout summary is micro-aggregated across all 2,800 item-store-days. Pooled CV MAE/bias use all 8,400 validation rows. Pooled CV WAPE sums all absolute errors and actual units across folds; it is **not** the mean of item WAPEs or fold WAPEs. Product and horizon metric exports allow diagnosis without changing the global weighting.

## Actual measured baseline results

These values were calculated by running the code on the existing data; they are not model targets or fabricated portfolio results:

| Evaluation | Rows | MAE | Overall WAPE (%) | Signed mean bias |
| --- | ---: | ---: | ---: | ---: |
| Training fold 1 | 2,800 | 5.994643 | 54.230881 | -1.459643 |
| Training fold 2 | 2,800 | 6.125357 | 56.549837 | -0.133214 |
| Training fold 3 | 2,800 | 6.343571 | 57.627669 | 0.495000 |
| Pooled training folds | 8,400 | 6.154524 | 56.131246 | -0.365952 |
| Final holdout | 2,800 | 5.783929 | 50.072659 | -0.781071 |

Holdout actual units total **32,343**; predicted units total **30,156**. The baseline underforecasts this period by 2,187 total units. That total difference is distinct from signed mean bias (−2,187 / 2,800).

Results establish a baseline for later comparison; they do not establish an ML improvement, demand accuracy under stock constraints, inventory savings, or statistical significance. Three recent folds do not fully describe multi-year seasonal performance.

## Separate forecast and evaluation lifecycle

1. `predict` opens only the training file and its own output artifacts. It does not open or hash the holdout file. It writes CV results, the model-ready training projection, finalized predictions, and **forecast_manifest.json last**.
2. The manifest fingerprints the training file and all finalized artifacts, including both prediction formats. Evaluation rejects stale/tampered artifacts or changed training data before opening holdout actuals.
3. `evaluate` loads finalized predictions, then holdout actuals. It verifies equal cohorts, complete target dates, and exact one-to-one keys. Only this function joins final predictions to holdout units.
4. It writes separate evaluation outputs, charts, and an evaluation manifest referencing the exact forecast-manifest hash. It never changes finalized predictions.

Reruns replace only the named generated files under forecasting/. A new `predict` run does not delete prior evaluation files; treat those as stale until `evaluate` is rerun and its manifest points to the current forecast manifest. Writes are sequential, not a filesystem transaction: require successful completion and matching fingerprints before consuming outputs. Manifests detect accidental changes; they are not a security signature or immutable model registry.

## File purposes and output map

| Created or updated source file | Purpose / decision |
| --- | --- |
| `src/forecasting.py` | Pure data contracts, seasonal-naive function, metric calculation, actuals join, and synchronized fold generation; no filesystem access |
| `src/forecast_pipeline.py` | Separate inspect/predict/evaluate commands, hashed artifacts, output serialization, and evaluation-only charts |
| `tests/test_forecasting.py` | Synthetic edge/leakage tests plus read-only real-data contract tests and a prediction I/O guard; no invented business results |
| `docs/forecasting_methodology.md` | Target definition, formulas, boundaries, measured scores, limitations, output schemas, and rerun instructions |
| `requirements.txt` / `src/verify_environment.py` | Add/check matplotlib for standard headless PNG charts; other dependencies are reused |
| `src/powerbi_qa.py` | Compatibility correction: inventory only bi/ and analytics/ CSVs; forecasting/ has a separate grain and is not imported into the existing dashboard |
| `AGENTS.md` / `README.md` | Record current authorized Phase 5A scope and instructions while preserving earlier work |

No learned model artifact is written to models/: a seasonal-naive baseline is a deterministic rule, not a fitted estimator.

All generated files below are relative to `data/exports/forecasting/`:

| File | Contents |
| --- | --- |
| `model_ready_train.parquet` | 191,300 rows of only keys, observed units, and derived day number; no holdout, prices, or leakage-prone audit flags |
| `baseline_predictions.parquet` / `.csv` | 2,800 finalized target rows without actual units |
| `forecast_manifest.json` | Forecast origin/horizon, versions, training/artifact hashes, and holdout-access flag |
| `validation_folds.csv` | Exact synchronized origin and target boundaries |
| `validation_predictions.parquet` | 8,400 fold predictions with training-only validation actuals/errors, source day, and fold number |
| `validation_metrics.csv` | One score row per fold |
| `validation_product_metrics.csv` | One score row per fold/item/store |
| `validation_summary.json` | Properly pooled validation scores |
| `holdout_evaluation.parquet` / `.csv` | 2,800 actual/prediction joins with signed and absolute error |
| `holdout_metrics.json` | Overall holdout scores and unit totals |
| `holdout_product_metrics.csv` | One score row per item/store; zero-actual WAPE stays blank |
| `holdout_horizon_metrics.csv` | Score by forecast offset 1–28 |
| `dataset_checks.json` | Verified training/holdout cohort, row, and per-item day counts |
| `baseline_results.md` | Generated readable CV and final holdout scores |
| `evaluation_manifest.json` | Exact forecast-manifest/holdout/evaluation-output fingerprints |
| `charts/holdout_total_units.png` | Last 28 training days plus actual and predicted aggregate holdout units with an origin marker |
| `charts/holdout_product_examples.png` | Actual/predicted lines for the three largest products by training units, never selected by holdout error |
| `.matplotlib/` | Local font-cache metadata only, kept inside ignored outputs |

The aggregate chart can look much better than item-level metrics because opposite product errors offset when summed. The reported MAE/WAPE always use item-store-day errors before aggregation. Charts are evaluation outputs and explicitly display actuals only after the actuals join.

## Ready for a later ML model, without building one yet

The model-ready projection is a **target history**, not a precomputed supervised feature matrix. Later features must be generated separately inside each fold. Lag and rolling features must exclude the target and all observations after the forecast origin. A shifted rolling mean is appropriate for one-step historical rows, but simply reading actual t−1 for forecast offsets 2–28 would leak future actuals. Use an explicitly designed direct-horizon or recursive forecasting strategy.

Fit imputers, encoders, scalers, feature selection, and models using only each fold's known history. Static item identifiers can be predictors, but any encodings fitted from target statistics must also respect cutoffs. Existing price-history coverage flags use full source coverage and are excluded here. Future calendar/price features require evidence they were available at the forecast origin. Do not merge holdout actuals back into this training projection or use them to choose models/hyperparameters.

## Exact Windows PowerShell commands

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src\verify_environment.py

# Read-only cohort/date inspection; holdout units are not loaded.
.\.venv\Scripts\python.exe -m src.forecast_pipeline inspect

# Training-only validation and 2,800 finalized future predictions.
.\.venv\Scripts\python.exe -m src.forecast_pipeline predict --folds 3

# Separate evaluation: holdout actuals are joined only now.
.\.venv\Scripts\python.exe -m src.forecast_pipeline evaluate

# Full regression suite and existing SQL/Power BI checks.
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe -m src.powerbi_qa
```

Expected prediction output begins `Finalized 2800 predictions, d_1914..d_1941; holdout not opened.` Expected evaluation output reports MAE 5.7839285714285715 and WAPE 50.0726586896701 for the unchanged source files. Test outcomes are reported in the project README after the actual completed regression run, not inferred from code inspection.

Completed full regression run: **88 passed in 19.42 seconds**. Existing SQL reconciliation: **28 checks passed**. A separate fingerprint audit matched all 48 original raw-file, processed-file, warehouse, and CSV/Parquet SQL-export hashes against their earlier manifests. All eight finalized forecast artifact hashes still matched after evaluation. The user's PBIX was not opened or written by this phase. The earlier Power BI inventory check was narrowed to its original SQL export folders after its first run correctly flagged the newly added forecasting CSVs as outside the old manifest; its checks and all prior tests remain intact.
