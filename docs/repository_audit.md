# First-commit repository audit

Audit date: 2026-11-16. Scope: working-tree inventory, ignore rules, candidate content/size review and a staging preview. No files were staged, committed, deleted, pushed or published. No trained model, dataset, validated result, scenario configuration or PBIX was changed. Application code was not modified, so the previous 204-test result is historical context, not a newly executed test claim for this audit.

## Initial state and inventory

- Git is initialized on `master` with no commits, no tracked/staged files and no remote configured.
- Before changes, Git offered 103 untracked candidates. Two were machine-local assistant skill links under `.agents/` and `.claude/`; these are now ignored.
- A non-following filesystem walk inventoried 20,852 local files outside `.git`, including 20,589 virtual-environment files. It reported no filesystem errors. Two directory symlinks were identified and not followed into external skill packages.
- The original ignore rules already excluded data/raw, data/processed, data/exports and models except `.gitkeep`, plus the local environment, Python caches, databases and PBIX/PBIT files.
- The changes add assistant/config exclusions, credential/key paths, portable generated dataset/model formats, M5 filenames outside their normal directories, archive formats and database sidecars. No local file was removed.

## Reviewed candidates

After adding this report and the licensing review, 103 text/placeholder files are candidates. Their full exact list is obtained with `git ls-files --others --exclude-standard`; the staged preview uses `git add --dry-run --all`.

| Group | Candidate files | Why included |
| --- | ---: | --- |
| Root .gitignore, AGENTS.md, README.md, requirements.txt | 4 | Rules, overview and dependency declarations; AGENTS.md is shared contributor guidance, not private assistant state |
| .streamlit/config.toml | 1 | Public-safe theme/localhost settings, no secrets |
| app | 12 | Python app code and placeholder |
| config | 2 | Fixed ML candidate definitions and explicitly hypothetical inventory configuration, not trained models |
| data | 3 | Empty raw/processed/exports placeholders only |
| docs | 20 | Methodology, guides and summary/validation reports; embedded derived metrics require publication review |
| models | 1 | Empty placeholder only |
| notebooks | 1 | Empty placeholder; no notebook outputs are present |
| powerbi | 11 | DAX, M, model/schema specifications, theme and documentation; no PBIX/PBIT |
| scripts | 1 | Local smoke-check code |
| sql | 22 | Source validation, schema, business queries and placeholder |
| src | 14 | Processing, forecasting, reporting and inventory source |
| tests | 11 | Python tests and placeholder; generated fixtures belong in temporary directories |

Generated Markdown quality/validation reports and `powerbi/export_inventory.md` were inspected as text, not treated as raw datasets. SQL findings include aggregate/category/product totals. They remain numerically unchanged. These documents are candidates for a local source/documentation snapshot, **not a declaration that every embedded derived result is cleared for public redistribution**. Read [data_licensing.md](data_licensing.md) before publication.

Excluded real artifacts include `models/lightgbm/model.txt`, its model_config.json, both SmartRetail PBIX files, the raw CSVs, cleaned Parquet, DuckDB warehouse, all forecasting/inventory exports and their generated charts. The source `config/lightgbm_candidates.json` and Power BI `*_model.json` describe algorithms/relationships; they are not trained-model binaries.

## Size and credential findings

- No candidate file is 1 MiB or larger. The largest candidate is `docs/powerbi_inventory_setup.md`, 35,081 bytes.
- Non-environment files at least 10 MiB: raw sell_prices.csv (203,395,785 bytes), raw sales_train_evaluation.csv (121,736,518), the DuckDB warehouse (11,546,624), and exported BI fact_sales.csv (10,642,261). All are ignored.
- GitHub warns for files over 50 MiB and blocks regular Git files over 100 MiB; both raw sales/prices files exceed the latter. Keeping them local is appropriate regardless of size. LFS does not solve licensing or secret-disclosure concerns. See [GitHub large-file rules](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).
- A local UTF-8 pattern scan of eligible text examined private-key headers, AWS key IDs, common GitHub/provider tokens, quoted password/key/token assignments and credential-bearing URLs. No matches, undecodable files or binary candidates were found. Credential-style filenames were absent from the eligible set; no such local files were found outside the ignored environment either.
- Gitleaks/TruffleHog were not installed; this was a pattern-based review, not an exhaustive secret detector, malware scan or credential validity check. Neither linked assistant packages nor third-party virtual-environment content were content-scanned for secrets because they are excluded, not publication candidates.
- Examples in README, 11 documentation files and powerbi/dim_date.pq contain a Windows home-directory path. These are not credentials, but they disclose a local username and the M query is machine-specific. Review whether to replace them with portable examples/parameters before public publication. Paths were left intact to preserve working setup/report instructions.

## Verification

`git check-ignore -v` verified assistant links, raw/processed/export/model paths, both actual PBIX files, credential examples, the environment and caches. Pattern probes also checked portable data/model files and database sidecars. The four data/model `.gitkeep` files and `.streamlit/config.toml` remain eligible.

`git add --dry-run --all` completed successfully with source/text/placeholder candidates only. Git attempted a temporary index lock even for the dry-run, so this workspace required approved execution outside its read-only Git-metadata sandbox. The preview did not stage any files. `git ls-files --stage` and `git diff --cached --name-only` remained empty afterward. Branch/remote state remained unchanged.

## Recommended first local commit: commands for the owner

Run these yourself in PowerShell **after reviewing this report and the diff**. The assistant did not execute the staging, commit, branch rename, remote-add or push commands below. Do not use `git add -f` to override exclusions.

```powershell
Set-Location 'C:\Users\itsma\Documents\SmartRetail-AI'
git status --short --branch
git ls-files --others --exclude-standard
git add --dry-run --all
```

If the candidate list is still the reviewed code/documentation/placeholder list:

```powershell
git add -- .gitignore .streamlit/config.toml AGENTS.md README.md requirements.txt app config docs powerbi scripts sql src tests notebooks/.gitkeep data/raw/.gitkeep data/processed/.gitkeep data/exports/.gitkeep models/.gitkeep
git diff --cached --name-status
git diff --cached --stat
git diff --cached --check
git diff --cached
```

The explicit path list still honors .gitignore; it includes report documentation but not datasets. Stop if the staged set differs from your reviewed intent. If your Git identity is not configured, set it locally using your chosen author name and email (a GitHub-provided no-reply email can avoid publishing a personal address). Inspect those identity values yourself; they were not collected for this audit.

Only after your staged review:

```powershell
git commit -m "Initialize SmartRetail AI source, tests, and documentation"
git branch -m main
git status --short --branch
```

`branch -m` renames the local branch without forcing replacement of an existing main branch. Doing it after the first commit avoids unborn-branch compatibility issues. The rename is optional and does not publish anything.

## Later: connect an empty GitHub repository

Resolve the licensing, privacy and code-license questions below before a public push. Create an empty GitHub repository in your account; do not initialize it with a README/license/.gitignore because those would create an unrelated initial commit. Choose visibility deliberately; private is preferable while review remains incomplete. Replace YOUR_USERNAME with your actual account:

```powershell
git remote add origin https://github.com/YOUR_USERNAME/SmartRetail-AI.git
git remote -v
```

Adding a remote records a URL; it does not upload files. Authenticate using Git Credential Manager or SSH; never embed a personal access token in the URL or source files. When you independently decide the reviewed commit is ready to upload:

```powershell
git push -u origin main
```

These steps follow [GitHub's existing-code instructions](https://docs.github.com/en/migrations/importing-source-code/using-the-command-line-to-import-source-code/adding-locally-hosted-code-to-github). No remote was created or configured during this audit.

## Unresolved publication risks

1. Actual data-download provenance and applicable M5 use/redistribution terms remain unconfirmed. The official rules/data pages returned no readable text; exact permission was not inferred from mirrors or other notebooks. Review summary documents/screenshots as well as artifacts.
2. No root source-code LICENSE exists. Confirm ownership/third-party attribution and select one intentionally; it cannot relicense M5 data.
3. The secret scan was heuristic, not proof of absence. Consider an additional maintained secret scanner before publication and review the staged diff yourself.
4. Windows home paths disclose a local username and the Power Query example needs a user-specific path. They are explicitly flagged rather than silently rewritten.
5. The app cannot run from a fresh code-only clone without authorized local data and regenerated/furnished validated exports. Existing guides explain the dependency; never fix that by committing excluded datasets/models.
6. .gitignore does not protect previously tracked files, forced additions, GitHub Releases, hosted app downloads or screenshots. Keep those outside this initial commit and review each sharing route independently.
