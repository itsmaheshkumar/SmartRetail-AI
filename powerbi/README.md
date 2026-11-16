# Power BI source kit

Start with [the Desktop setup guide](../docs/powerbi_setup.md). **This folder does not contain a generated/verified PBIX or an executable PBIP project.**

| File | Purpose and use |
| --- | --- |
| `model.json` | Exact four-table import/relationship contract used by QA; not a Desktop model import format |
| `measures.dax` | Ten requested measures plus four helpers; paste one definition at a time into New measure |
| `dim_date.pq` | Replace the report's dim_date Power Query with this text; pads only calendar metadata to full years |
| `theme.json` | Import with View → Themes → Browse for themes; no data or report visuals embedded |
| `acceptance_queries.dax` | Optional Desktop DAX query view checks after adding the measures; not executed by Python |
| `export_inventory.md` | Generated complete inventory of all 21 real CSV headers, types, counts, and import decisions |

Report layouts and the future model proposal are in [powerbi_report_design.md](../docs/powerbi_report_design.md). Read-only export/SQL checks and their limits are in [powerbi_validation.md](../docs/powerbi_validation.md).

Run `python -m src.powerbi_qa` using the project's virtual environment to refresh metadata-only QA documents. This does not modify historical exports, DuckDB, raw files, or holdout data. No new dependencies were added in this phase.

After manual Desktop acceptance, save and reopen `SmartRetail_AI.pbix` here. Existing ignore rules keep PBIX files out of Git because they contain imported data. Record Desktop version and actual manual results before claiming report completion.
