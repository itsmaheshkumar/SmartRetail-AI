# Phase 8C: portfolio validation and remaining acceptance

Review date: 2026-11-16. This report separates executed checks, saved offline evidence and manual acceptance. No commit, push, deployment, visibility change, model retraining or original-artifact regeneration was performed by this phase.

## Executed checks

| Check | Actual result |
| --- | --- |
| Full local pytest suite | **212 passed in 56.50 seconds** |
| DuckDB/SQL source and reconciliation checks | **28 passed** |
| Static checks on all four edited/new Python files | Passed: UI helper, demo tests, clean-room verifier and documentation checker |
| Real-data Streamlit server smoke | HTTP health/HTML, scenario submit, seven CSV downloads, navigation, session persistence and reset passed |
| Fresh minimal-environment, code-only synthetic verification | Four pages, single notice, scenario, CSV serialization, navigation and reset passed without copied private datasets/models/config/PBIX |
| Synthetic real-server smoke inside the clean room | HTTP health/HTML, scenario submit, all seven CSV downloads and navigation/reset passed |

The clean-room command uses the already validated .venv-demo runtime with only app/requirements.txt, copying app/src into a temporary directory. It does not require the full offline ML stack. Standalone loader/AppTest startup emits expected Streamlit missing-runtime/cache-context notices; the actual server smoke completed without warning/traceback. No test result is presented as an automatic visual/accessibility or Power BI Desktop check.

### Reproduce the checks in Windows PowerShell

Run from the repository root with the full local environment and private exports available for integration checks:

```powershell
$env:SMARTRETAIL_MODE = 'local'
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m src.analytics check
.\.venv\Scripts\python.exe scripts\smoke_streamlit.py --planner
.\.venv-demo\Scripts\python.exe scripts\verify_demo.py --smoke
.\.venv\Scripts\python.exe scripts\check_docs.py
```

The complete suite includes chronological leakage, forecast-metric reconciliation, saved-model loading, inventory accounting and before/after source fingerprints. It may fit small synthetic test fixtures, but never refits/replaces the original production model. Real-input integration checks cannot be reproduced from a code-only clone without independently obtaining authorized local inputs.

## Duplicate-notice correction

The source displayed the same disclosure twice: app/main.py emitted a warning, then app/components.py emitted it again from heading(). The entrypoint now owns the **single exact notice**. The page helper retains a concise synthetic caption and hides M5-specific subtitles in demo mode, without repeating the disclosure. Keeping the notice in the entrypoint preserves it even when a page has an empty selection or a loading error.

Tests count exactly one disclosure across warnings/info messages on all four pages and after empty-category filtering. The clean-room navigation check also verifies one notice on each page. Local mode's heading/calculations remain unchanged; no other interface layout was modified. This working-tree correction is not claimed live until the owner reviews, commits and pushes it.

## Live URL verification and limits

Owner-supplied URL: [SmartRetail AI synthetic demo](https://mainpy-vrpbv2hqriaynnnfttn5a5.streamlit.app/).

The public web fetch tool could not access the URL. A plain HTTPS request initially encountered a redirect loop; retrying with normal cookie handling and a browser User-Agent returned **HTTP 200**, at the supplied hostname, with **9,782 bytes of Streamlit HTML**. This verifies the link's reachable Streamlit page, not loaded application charts or model behavior.

A separate `/_stcore/health` request also returned HTTP 200 HTML rather than the expected `ok`. Therefore the hosted runtime-health probe is **inconclusive**, not passed. No hosted agent API was enabled or probed, and no Cloud setting was changed. The local real-server smoke's successful `ok` health response is a separate result and must not be attributed to the hosted URL.

Before applications, open the actual URL in an incognito/logged-out browser: confirm public access without your account, the synthetic notice, four usable pages, functioning filters/downloads and safe scenario reset. Inspect hosting logs if it sleeps, redirects or shows an access/wake page. Do not change repository visibility automatically to fix an access issue.

## Offline business evidence re-read during this audit

The case study and resume claims were checked against existing local saved artifacts; none was rewritten:

- data/exports/analytics/01_overall_summary.csv: 191,300 training rows, 100 products, 2,383,118 units, 4,279,610.52 estimated historical gross sales value; 95.30528% price row coverage, 100% unit coverage.
- data/exports/forecasting/lightgbm/holdout_metrics.json: baseline WAPE 50.07265869%, LightGBM WAPE 39.23611513%, LightGBM MAE 4.53219168, relative reduction 21.64163806%, both on 2,800 item-days / 32,343 observed units. Mean signed biases are -0.78107143 and -1.57480832 respectively.
- data/exports/inventory/illustrative_weekly_review/inventory_policy_comparison.csv: baseline shortage 5,645 and total simulated cost 31,551.52 CU; LightGBM shortage 6,330 and cost 34,787.18 CU; 100 blocked reviews per policy.
- config/lightgbm_candidates.json and the existing methodology: two predefined L1 candidates, training-only validation, deterministic CPU settings and a fixed selection rule. No new tuning was run.

These artifact paths are provenance pointers for the private working copy, not links that bundle files in public Git. Metrics remain offline findings; synthetic online errors are calculated from independent toy data. No original data, model, forecast, simulation, SQL or PBIX asset is changed by portfolio editing.

## Documentation, privacy and Git review

The README was rewritten around the business problem, results and reproducible architecture instead of an accumulating chronological phase log. Methodology details remain in the existing guides. New case-study/resume/screenshot guides have no fabricated images, client/employer claims, savings or Kaggle ranking.

The local-link checker covered **29 Markdown files**, **69 local links** and **38 external URL references**, with **0 errors**. It checks local path existence and external URL shape, not every external website, Markdown fragments, rendered Mermaid or screenshots. No screenshot image was present or fabricated.

The ignore policy continues to exclude original raw/processed/export/model directories except placeholders; warehouses, binaries, PBIX, .env/secrets, caches, local environments and assistant skill/configuration are excluded. Proposed source/doc changes are audited with `git add --dry-run --all`, and the index remains unchanged. A heuristic text scan is not proof of secret absence and cannot inspect future screenshot pixels.

Final text audit scanned **114 tracked/eligible new files**, finding **0 secret-pattern matches** and no unreadable/link candidates. All proposed files were below 1 MiB. The staging preview contains **8 modified + 5 new files**, all source/tests/guides; there are **0 staged files**. Check-ignore verified actual private dataset/export/model/PBIX paths plus credentials, environments and assistant skill links. No proposed path is under data, models, powerbi, config or sql. `git diff --check` passed; Windows emitted only LF/CRLF normalization notices. Branch main and the existing GitHub origin were preserved.

### Safe owner-run Git review

The following commands are instructions, not actions taken by the assistant. Inspect the preview and diff before committing; no forced add or force push is needed:

```powershell
git status --short --branch
git add --dry-run --all
git add -- AGENTS.md README.md app/components.py docs/portfolio_case_study.md docs/portfolio_validation.md docs/resume_project.md docs/screenshots/README.md docs/scenario_planning_guide.md docs/streamlit_deployment.md docs/streamlit_setup.md scripts/check_docs.py scripts/verify_demo.py tests/test_demo.py
git diff --cached --check
git diff --cached --stat
git diff --cached
```

Only after your own staged review and remaining acceptance:

```powershell
git commit -m "Polish portfolio case study and resume; show one demo notice"
git push origin main
```

After the push, check the hosted revision in a logged-out browser. This repository already has main and origin; do not reinitialize Git, rename branches or replace the remote as part of this phase.

## Remaining issues before recruiter-facing final acceptance

1. **Hosted access/rendering:** independently verify the incognito experience and hosted runtime after the owner pushes the notice correction. HTTP 200 HTML alone is not sufficient acceptance.
2. **Screenshots:** seven planned views have no captured files yet. Public Streamlit images must use synthetic data; Power BI images need applicable permission or a separately created synthetic-only report copy. Keep current private PBIX files unchanged.
3. **Licensing/provenance:** actual M5 download terms and redistribution permission remain unresolved. No root source-code LICENSE has been chosen. These are separate decisions, and aggregate screenshots/reports need their own review.
4. **Privacy/portability:** older detailed setup documents and the Power Query source still contain local home-directory examples; review them before further public publication. No new private path is necessary in the main README.
5. **BI/browser acceptance:** automated checks do not verify DAX/M execution, PBIX rendering, keyboard accessibility, small-screen layout, chart hover or screenshot contents.
6. **Reproducibility limits:** full offline dependencies are not a complete lock, exact cross-platform model equivalence is not promised, and private inputs are intentionally not bundled. The synthetic demo is the runnable code-only entry point.
7. **Analytical scope:** one selected store/cohort, one final 28-day holdout, possibly censored observed sales, hypothetical costs and finite-horizon blocked reviews limit claims. No actual Walmart stockout reduction, actual savings or operational optimization is established.

No irreversible Git/hosting action is authorized or performed automatically. See [the case study](portfolio_case_study.md), [resume wording](resume_project.md) and [screenshot checklist](screenshots/README.md).
