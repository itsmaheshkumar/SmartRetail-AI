# Data provenance and redistribution review

Review date: 2026-11-16. This document records evidence and unresolved permissions; it does not grant a license to third-party data or certify legal clearance.

## Source identification

The local filenames (`sales_train_evaluation.csv`, `calendar.csv`, `sell_prices.csv`), M5 keys and schemas are consistent with the Walmart M5 Forecasting – Accuracy dataset. This is a schema identification, not proof of the actual download source or the terms accepted by the downloader. The existing ingestion fingerprints detect local changes but do not establish ownership or download provenance.

Authoritative source locations checked:

- [Official Kaggle competition overview](https://www.kaggle.com/competitions/m5-forecasting-accuracy/overview).
- [Official competition data page](https://www.kaggle.com/competitions/m5-forecasting-accuracy/data).
- [Official competition rules](https://www.kaggle.com/competitions/m5-forecasting-accuracy/rules).
- [Mcompetitions organizer repository](https://github.com/Mcompetitions/M5-methods): describes the competition data, benchmarks, methods and organizer-provided download location. Its public availability is not an explicit redistribution license for this project's local files.

The official Kaggle data and rules URLs returned no readable terms to the automated browser on this review date. Therefore this audit does **not** confirm an exact license, non-commercial-use clause, commercial-use permission or redistribution right. A third-party mirror's license, another participant's notebook license, or a general Kaggle license label cannot be substituted for the applicable terms of these source files.

## Repository policy

| Material | Treatment |
| --- | --- |
| Raw Walmart/M5 files and downloaded archives | Local only; excluded from Git |
| Cleaned subsets, Parquet, warehouses and row-level CSV exports | Local only; transforming/subsetting does not establish redistribution permission |
| Forecast/holdout tables, simulation ledgers and downloadable scenario artifacts | Local/generated; not cleared for public redistribution by this audit |
| Trained models and model manifests | Local only; do not assume removing CSV files resolves all data-use/model-sharing obligations |
| PBIX/PBIT | Excluded; imported data can be embedded in a report even when external CSVs are ignored |
| Screenshots, product rankings, aggregate metrics, generated Markdown reports | Review the applicable terms before public publication; aggregated presentation is not a blanket license exemption. Existing numerical results remain unchanged |
| Original Python, SQL, DAX/M, schemas, hypothetical configuration and explanatory documentation | Source/documentation candidates, subject to ownership, attribution, privacy and any embedded-result review |
| Dependencies and assistant skill packages | Do not vendor the virtual environment or machine-local skills. Third-party software keeps its own license |

Keeping artifacts out of Git does not itself authorize a publicly hosted Streamlit service that exposes those artifacts or permits downloads. Public hosting and report sharing need a separate review. This project is an educational portfolio, not an endorsed Walmart product; do not imply affiliation or real financial savings.

## What the owner must confirm before public data/artifact sharing

1. Record the actual download URL/source, download date, file version and source-provided checksums if any. Keep private account details and credentials out of the record committed to Git.
2. Sign in personally if needed and inspect the applicable official rules and data-use terms. Record their version/date and the permitted purposes, sharing/redistribution, attribution and derivative/model restrictions. Do not bypass access controls or infer agreement from a successful download.
3. Obtain clarification or permission from the appropriate rights holder if redistribution of data, predictions, model artifacts, embedded reports or dashboards remains unclear.
4. Use links and instructions so other users obtain their own authorized copy. Do not upload local CSVs to GitHub, Releases, LFS or a mirror to work around the exclusion.
5. Review public-facing aggregates, images and downloads separately. A local commit is not public distribution, but a later push to a public repository is.

## Source-code license is a separate decision

No root LICENSE file exists in the audited project. No MIT, Apache or Creative Commons license has been assigned automatically. Select a code license only after confirming ownership and any copied-code obligations; explicitly exclude third-party datasets/artifacts from that grant. Hypothetical inventory assumptions are labeled as such, not Walmart records.

GitHub explains that a public repository is not automatically open-source licensed; absent a license, default copyright rules apply. See [GitHub's licensing guide](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository). A future source-code license must not imply that the M5 data shares that license.
