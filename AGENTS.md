# Working instructions

## Scope and collaboration

- Work in small, reviewable phases. Complete the requested phase before expanding scope.
- The current authorized phase is Phase 7B: extend the existing Streamlit inventory page with explicit-submit, hypothetical scenario planning. Reuse the validated inventory simulator; keep custom inputs/results in per-user session memory and browser downloads. Do not retrain models, regenerate forecasts, tune policies on holdout outcomes, or change original scenario JSON, historical/forecast/SQL/inventory/Power BI outputs or PBIX files. No simulation on refresh/navigation without Calculate Scenario. Keep unique demand, hypothetical costs, observed-sales limitations, negative bias and blocked-horizon warnings visible.
- Keep daily sales and weekly prices at their defined grains. Reject conflicting weekly prices and duplicate daily facts. Label units multiplied by listed prices as estimated historical gross sales value, never profit or observed net sales. Report missing price coverage without imputation.
- Product selection must use only sales before `d_1914`. Keep `d_1914` through `d_1941` in a separate holdout output; never use these sales for selection or model training.
- Explain the purpose of every major new file and important programming decision in plain language for a learner aiming for Data Analyst / Business Analyst roles.
- Explain what changed, why it changed, how it was checked, and any validation limits.
- Preserve existing user work. Ask before deleting important files, datasets, notebooks, or artifacts. Do not overwrite meaningful work without inspecting it.

## Data and analytical integrity

- Never commit raw datasets. Keep raw source files local in `data/raw/`; verify ignore rules before staging data.
- Keep generated datasets, databases, model artifacts, secrets, and local environment files out of Git. Commit only reviewed, intentionally selected non-sensitive outputs if later explicitly requested.
- Never fabricate metrics, model scores, findings, or business outcomes. Distinguish proposals, assumptions, observed results, and estimates clearly.
- Record source provenance, license, grain, date coverage, units, and known limitations when real data is introduced.
- Preserve original data. Make cleaning and transformation decisions explicit and reproducible.
- Agree on metric definitions and validate input quality before presenting business conclusions.

## Forecasting and leakage prevention

- Split forecasting data chronologically. Never use future observations to create historical features or choose transformations.
- Fit imputers, scalers, encoders, feature selection, and models only on training data within each evaluation split.
- Use lags and rolling windows that contain only information available at the forecast origin. Do not use actual future demand or availability as inputs.
- Evaluate against appropriate simple baselines and document forecast horizon, split dates, and limitations. Do not imply that sales equal unconstrained demand without evidence.

## Engineering and validation

- Prefer clear Python, pandas, DuckDB/SQL, and small reusable functions. Keep notebooks exploratory and move reusable logic into `src/` when needed.
- Run checks appropriate to the change. Use pytest for meaningful data-processing, SQL, and model behavior once implemented; use the environment script for setup verification.
- Report actual check outcomes. If a check cannot run, state why; never report an unexecuted check as passed.
- Document Windows PowerShell commands and use the project's virtual environment interpreter.
- Keep dependencies intentional. Explain additions and record reproducible versions once the environment has been validated.
