# Phase 8B: Streamlit Community Cloud deployment preparation

Live synthetic demo: **[SmartRetail AI](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/)**. The owner reports successful deployment after Phase 8B. Phase 8C verified an HTTP 200 Streamlit page at this exact supplied URL using cookie-aware HTTPS requests. The health-path probe returned HTML rather than `ok`, so no deployed runtime-health or interactive-browser pass is claimed. See [current validation](portfolio_validation.md). The local notice fix still requires your reviewed commit/push before Cloud receives it.

Target: [itsmaheshkumar/SmartRetail-AI](https://github.com/itsmaheshkumar/SmartRetail-AI), branch **main**, entrypoint **app/main.py**, **Python 3.12**. This phase prepares code and instructions only; no commit, push, deployment, repository visibility or remote change is performed.

## Architecture and mode isolation

`app/runtime.py` resolves the server-side `SMARTRETAIL_MODE` setting. Explicit environment configuration wins; otherwise a root Streamlit secrets setting is read. Allowed values are exactly `local` and `demo`. Unset means **local**, preserving the existing application. Unknown values stop with a readable configuration error, never an implicit fallback.

There is no public mode selector, upload/import button, arbitrary source path field or model training endpoint. The public demo must be deployed with `SMARTRETAIL_MODE=demo`; it cannot switch to local data through a widget/query parameter. Do not copy private datasets, models or secrets onto its server.

| Mode | Inputs and behavior |
| --- | --- |
| local | Existing manifest-verified CSVs under data/exports, original hypothetical scenario JSON, original dates/keys and calculations. Missing/corrupt sources remain errors. No synthetic substitution |
| demo | Independently formula-generated in-memory toy tables from app/demo.py, with no file/network input. Toy forecasts and hypothetical inventory use the shared analytics and original inventory simulator. No M5 data, export, original JSON or trained model is read |

Each page displays: **Demo Mode — Synthetic Retail Data. The original project was evaluated separately using the Walmart M5 dataset.** Source-specific M5 subtitles/reference numbers are suppressed in demo mode. Offline M5 results remain documented separately in README; toy metrics never inherit those numbers. Demo forecast policies are **Demo level forecast** and **Demo seasonal repeat**, not trained ML models.

`app/data.py` dispatches before touching local manifests. Immutable synthetic tables are cached in memory, separately from the CSV cache. The cached toy inventory reference is calculated on its first load only. Editable planner results stay per-session and run only on Calculate Scenario; they are not cached across users or saved to disk. Reset/navigation do not retrain or regenerate the real forecasts. All seven demo result downloads carry a `data_provenance` column; empty tables retain the column/header. Demand is stored once at item-store-date grain, separately from policy alternatives.

## Synthetic data provenance and formulas

Generator version: `synthetic_formula_v1`. No random sample, copied/resampled Walmart rows, fitted Walmart parameters, original predictions, actual price records, selected M5 products or learned model weights are inputs. There is no synthetic ML training in this phase.

- Products: DEMO_001–DEMO_012; store DEMO_STORE. Invented categories Pantry/Home/Leisure each contain four products.
- Dates: 180 history days from 2024-01-01 through 2024-06-28; 28 evaluation days 2024-06-29 through 2024-07-26. Keys are 1–180 and 181–208, not M5 day keys.
- Zero-based product index `i` and day index `t`: demand is zero when `(t+3*i) mod 19 == 0`; otherwise `2 + (i mod 5) + 3*I(weekday >= Friday) + ((t+i) mod 4)` integer units.
- Synthetic listed price: `1.25 + 0.45*i + 0.1*((t//7) mod 3)`, rounded to two decimals. For the first four days of every third product it is missing. Missing values stay missing. These arbitrary price units are not dollars, Walmart prices or profit.
- Demo seasonal repeat: repeat the final seven synthetic history observations four times.
- Demo level forecast: repeat the final 28-day historical mean for every horizon day. Both rules use history only; evaluation actuals enter only the subsequent metric calculation/simulation demand step.
- Inventory defaults independently chosen for the toy example: 35 on-hand, lead 2 days, review 5, safety 6, MOQ/pack 4, rates 0.03 CU/unit/day holding, 4 CU/shortage unit and 1.5 CU/order. DEMO_001 has a 16-unit initial PO on day 4. These are not the offline scenario's stock/cost inputs.

Counts: **2,160 historical rows**, **336 unique evaluation/demand rows**, **672 two-policy inventory rows**. MAE/WAPE/bias/costs are computed from these toy values at runtime; no toy score is presented as actual M5 ML performance or real savings. The column aliases `lightgbm_predicted_units`/`baseline_predicted_units` remain internal compatibility names for shared functions. Demo charts/policy labels explain the non-ML rules; there is no LightGBM model inside the demo.

## Dependencies and portability

The existing root requirements.txt remains the full Windows/offline processing, SQL, ML and pytest environment. **app/requirements.txt** declares the cloud runtime only: Streamlit 1.67.0, pandas 3.1.1, NumPy 2.5.4 and Plotly 7.1.0. These match the tested local versions. Transitive packages are resolved by pip, not fully locked; Streamlit still brings packages such as PyArrow itself. A separate installation passed `pip check` and ran the clean-room app without LightGBM, scikit-learn, DuckDB or Matplotlib installed.

Community Cloud gives a requirements file beside the entrypoint precedence over the root dependency file: see [official dependency discovery](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/app-dependencies). This lets cloud avoid the offline ML stack while the original local requirements still work. Do not install both files into the cloud environment or add a competing environment manager without reviewing discovery order.

Runtime paths resolve from `Path(__file__)`/the repository, not a Windows user directory. Pure simulator functions use pandas/Python; no PowerShell, Power BI Desktop, Windows service, model binary, database or external API is required in demo mode. The Windows-specific hidden-process flag in smoke scripts is guarded by `os.name`; scripts use sys.executable on Linux too. The previously fixed localhost bind was removed from config.toml so the hosting platform can manage its bind address. For private local use, pass `--server.address=127.0.0.1` explicitly.

The source was checked for platform-specific blockers, but the fresh environment and smoke execution here were **Windows Python 3.12**, not a Linux runner. The actual Community Cloud Linux build/start remains manual acceptance. No packages.txt or OS-library install is needed by the reduced demo imports.

## Windows local demo commands

Using your existing development environment:

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
$env:SMARTRETAIL_MODE = 'demo'
.\.venv\Scripts\python.exe -m streamlit run app\main.py --server.address=127.0.0.1 --server.port=8502
```

Open http://localhost:8502. Keeping port 8502 separate avoids disturbing an existing local real-data server on 8501. Stop with Ctrl+C. To return to real-data mode in this terminal:

```powershell
$env:SMARTRETAIL_MODE = 'local'
.\.venv\Scripts\python.exe -m streamlit run app\main.py --server.address=127.0.0.1
```

For a fresh runtime-only environment and source-only test:

```powershell
py -3.12 -m venv .venv-demo
.\.venv-demo\Scripts\python.exe -m pip install -r app\requirements.txt
.\.venv-demo\Scripts\python.exe -m pip check
.\.venv-demo\Scripts\python.exe scripts\verify_demo.py --smoke
```

The verification script creates a temporary copy containing app/src code and requirements only. It copies no original data, models, configuration, Power BI files or secrets, then checks all pages, a scenario, CSV serialization, navigation and reset. `--smoke` also drives a real headless server and downloads the seven CSVs inside that clean room. Temporary files are cleaned automatically; no original dataset is renamed or deleted.

## Community Cloud configuration: manual deployment steps

Follow the [official deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy):

1. Review the Git/security preview below and the privacy/licensing notes. When ready, separately review, commit and push only the intended source changes. This assistant has not done so; Cloud cannot see unpushed changes.
2. Sign in to Streamlit Community Cloud using the GitHub account with repository access. Open your workspace and click **Create app**, then choose the existing-repository option.
3. Enter repository **itsmaheshkumar/SmartRetail-AI**, branch **main**, main file **app/main.py**. Enter manually if suggestions are incomplete.
4. Open **Advanced settings**. Explicitly choose **Python 3.12**. Do not rely on the current default.
5. In **Secrets**, add exactly this root TOML setting:

```toml
SMARTRETAIL_MODE = "demo"
```

6. Save settings. This is a non-secret mode flag, but using Cloud's secrets/environment settings avoids committing a machine-local secrets.toml. Root secrets are available through the app's configuration lookup; an actual environment variable of the same name takes precedence. Do not upload local .env, Kaggle keys, data paths, model files or real dataset credentials. See [official Cloud secrets management](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/secrets-management).
7. Choose an available subdomain if desired, then **Deploy** yourself. This action starts hosting; it is outside this preparation task.
8. Read build logs: confirm app/requirements.txt versions, Python 3.12 and absence of missing offline file/ML import errors. Check the persistent synthetic notice before reviewing any metric.
9. Visit all four pages. Change category/product/date filters, clear a filter, submit/reset the planner, navigate away/back and download the seven CSVs. Check DEMO_* products/DEMO_STORE and synthetic provenance. Confirm no button can load real M5 files or change server mode.
10. Check desktop and narrow-window layout, keyboard controls, chart hover/zoom and any runtime logs. AppTest/agent API do not render browser JavaScript or establish visual/accessibility acceptance.
11. Only after verifying the actual URL and behavior, replace the README live-demo placeholder with that URL. Never invent a streamlit.app address.

## Tests and actual validation

```powershell
$env:SMARTRETAIL_MODE = 'local' # Real-data tests run locally; demo tests set their own mode.
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py --planner
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py --planner --demo
```

The demo flag in smoke commands affects only their child process; it does not switch your existing server. Each smoke uses its own temporary port/PID and stops only that process. The agent API is enabled by command line solely for that temporary test, not in the deployed configuration.

The first targeted run had one test failure: a provenance assertion assumed pending orders always contained a row, although empty CSVs correctly kept their headers. The assertion was corrected and the focused run passed 8/8. Pandas day-of-week deprecation warnings were also corrected. Subsequent full regression: **212 passed in 65.28 seconds**, **28 SQL checks passed**, and static checks passed across all 13 edited/new Python files. Local and demo running-server checks passed submission/downloads/navigation/reset with no runtime console warning/traceback. Standalone bare-mode loader/AppTest startup emits Streamlit's expected missing-runtime/cache-context notices; they are not a production-server failure.

The fresh runtime environment installed successfully, passed pip check and ran the source-only clean room, including the real-server `--smoke` option and all seven HTTP CSV downloads. The final focused 8-test rerun also verified Cloud root-secret lookup and explicit environment-variable precedence, passing in 8.74 seconds. Preservation tests hashed protected data/model/SQL/Power BI/scenario files before and after both local and demo interactions. No original assets changed. No actual Linux cloud deployment or visual browser test was performed.

## Hosting/security limitations and troubleshooting

- **Missing analytics_manifest.json or original scenario CSV:** demo mode was not enabled. Set the exact root SMARTRETAIL_MODE value, then restart/reboot the app. Do not upload private exports to solve it.
- **Unknown mode:** use exactly demo or local; there is deliberately no fallback.
- **Import/dependency failure:** verify app/requirements.txt is committed beside app/main.py and Python 3.12 is selected. Read build logs before adding full offline dependencies.
- **Changes absent:** Cloud only sees the selected GitHub branch, not uncommitted local code. Review/push manually, then confirm the expected revision.
- **Wrong port/unreachable process:** do not force the old localhost server.address in cloud settings. The managed platform supplies networking.
- **Empty filter:** restore a category/product/date; never fabricate zeros to replace absent observations.
- **Blocked reviews:** lead + review forecasts must fit the remaining 28 days. Blocking/blank targets are intentional; no actual future demand extrapolation is permitted.
- **Session lost:** scenarios are temporary per-browser session memory. Restarts, reconnections or app sleep can clear them. Download results first; no durable storage is configured.
- This is a small public synthetic demonstration, not multi-tenant production software, purchasing automation, an inventory optimizer or a real financial savings claim. Shared hosting resources/concurrent sessions and host sleep/restart behavior limit availability; no uptime or memory guarantee is made here.
- Original M5 use/redistribution rights remain unresolved in docs/data_licensing.md. The independent generator solves this demo's data-source dependency; it does not grant permission to publish original artifacts. Existing source documentation contains separately labeled offline aggregates and local path examples; review those before any new public source publication. Credentials and .env/secrets.toml remain ignored.

## Git review and proposed change scope

Created: app/runtime.py, app/demo.py, app/requirements.txt, scripts/verify_demo.py, tests/test_demo.py and this guide. Modified: mode dispatch, shared labels, forecasting/inventory pages, planner adaptation, smoke checks, README, working scope, dependency comments, ignore rules and bind configuration. Original data/model/result files are not part of the change.

```powershell
git status --short --branch
git diff --stat
git diff --check
git ls-files --others --exclude-standard
git diff --cached --name-only
git add --dry-run --all
```

The staging preview must contain only this source/configuration/documentation scope. No generated demo CSV needs committing: generation is deterministic in memory. Local .venv-demo is ignored. Do not use forced adds for datasets, artifacts, PBIX or secrets. Audit findings and final file counts are reported after these checks, without changing the index, branch, remote or visibility.

Actual final audit: **14 modified + 6 new files** proposed by `git add --dry-run --all`; **0 staged**. A UTF-8 heuristic secret scan across **109 tracked/eligible new files** found no private-key/token/quoted-credential/credential-URL patterns or unreadable files. All proposed files were below 1 MiB. Git-tracked data/models contained placeholders only; no CSV/Parquet/database/model/PBIX was proposed. Check-ignore verified real source/export/model/PBIX paths, secrets, assistant skills and .venv-demo. The synthetic generator contains no file/network read call. Branch remains main and origin remains https://github.com/itsmaheshkumar/SmartRetail-AI.git. No commit, push or remote edit occurred. Git emitted LF-to-CRLF normalization notices on Windows; `git diff --check` reported no whitespace error. The scan is not exhaustive proof of secret absence.
