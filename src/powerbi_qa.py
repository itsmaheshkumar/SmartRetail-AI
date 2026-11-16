"""Read-only CSV/model reconciliation; emits documentation, never changes data.

Python/DuckDB reference calculations are NOT execution of DAX or Power Query.
Run: python -m src.powerbi_qa
"""

import csv
import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from src.analytics import literal
from src.ingest import ROOT, sha256


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def check_model(connection, model: dict) -> list[str]:
    """Validate real CSV relations registered under the four model table names."""
    checks = []
    for table, spec in model["tables"].items():
        keys = ", ".join(spec["key"])
        nulls = " OR ".join(f"{k} IS NULL" for k in spec["key"])
        require(connection.execute(f"SELECT count(*) FROM {table} WHERE {nulls}").fetchone()[0] == 0,
                f"{table}: null keys")
        duplicates = connection.execute(f"SELECT count(*) FROM (SELECT {keys} FROM {table} GROUP BY ALL HAVING count(*) > 1)").fetchone()[0]
        require(duplicates == 0, f"{table}: duplicate keys")
        checks.append(f"{table}: unique non-null key ({keys})")
    for relation in model["relationships"]:
        require(relation["cardinality"] == "one_to_many" and relation["cross_filter"] == "single"
                and relation["active"], "Unsupported relationship specification")
        dimension, fact = relation["from_table"], relation["to_table"]
        dk, fk = relation["from_column"], relation["to_column"]
        orphans = connection.execute(f"SELECT count(*) FROM {fact} f ANTI JOIN {dimension} d ON f.{fk}=d.{dk}").fetchone()[0]
        require(orphans == 0, f"Orphan relationship: {dimension}.{dk} -> {fact}.{fk}")
        checks.append(f"Relationship {dimension}.{dk} -> {fact}.{fk}: no orphan keys")
    dates = connection.execute("SELECT count(*), count(DISTINCT calendar_date), min(calendar_date), max(calendar_date), count(*) FILTER(WHERE calendar_date IS NULL) FROM dim_date").fetchone()
    require(dates[0] > 0 and dates[4] == 0 and dates[0] == dates[1]
            and dates[0] == (dates[3] - dates[2]).days + 1, "Dates must be unique, non-null, contiguous")
    require(connection.execute("SELECT count(*) FROM dim_date WHERE date_key NOT BETWEEN 1 AND 1913").fetchone()[0] == 0,
            "Holdout/future dates in exported historical dimension")
    checks.append("Historical date range: contiguous, unique, training-only")
    return checks


def evaluate_references(connection) -> dict:
    """Reference arithmetic for the documented DAX filter contexts, no DAX engine."""
    connection.execute("""CREATE TEMP VIEW pbi_daily AS
        SELECT f.*, p.cat_id, p.dept_id, d.calendar_date, d.month_start, d.weekday, d.iso_weekday
        FROM fact_sales f JOIN dim_product p USING(item_id)
        JOIN dim_store s USING(store_id) JOIN dim_date d USING(date_key)""")
    names = ["total_units", "estimated_gross_sales_value", "average_daily_units",
             "weighted_average_selling_price", "price_row_coverage_pct", "price_unit_coverage_pct",
             "rows", "missing_price_rows"]
    values = connection.execute("""SELECT sum(units_sold), sum(estimated_gross_sales_value),
        sum(units_sold) * 1.0 / nullif(count(DISTINCT date_key),0),
        sum(estimated_gross_sales_value) / nullif(sum(priced_units),0),
        100.0 * count(*) FILTER(WHERE NOT is_price_missing) / nullif(count(*),0),
        100.0 * sum(priced_units) / nullif(sum(units_sold),0), count(*),
        count(*) FILTER(WHERE is_price_missing) FROM fact_sales""").fetchone()
    summary = dict(zip(names, values))
    connection.execute("""CREATE TEMP VIEW reference_category AS
        SELECT cat_id, sum(units_sold) AS total_units,
        100.0 * sum(units_sold) / (SELECT sum(units_sold) FROM fact_sales) AS unit_share_pct
        FROM pbi_daily GROUP BY cat_id""")
    connection.execute("""CREATE TEMP VIEW reference_product AS
        SELECT item_id, store_id, sum(units_sold) AS total_units,
            row_number() OVER(PARTITION BY store_id ORDER BY sum(units_sold) DESC, item_id) AS unit_rank,
            row_number() OVER(PARTITION BY store_id ORDER BY sum(units_sold), item_id) AS bottom_rank,
            stddev_pop(units_sold) / nullif(avg(units_sold),0) AS coefficient_of_variation
        FROM pbi_daily GROUP BY item_id, store_id""")
    connection.execute("""CREATE TEMP VIEW reference_weekday AS
        SELECT store_id, iso_weekday, sum(units_sold) / count(DISTINCT date_key) AS weekday_trend
        FROM pbi_daily GROUP BY store_id, iso_weekday""")
    connection.execute("""CREATE TEMP VIEW reference_mom AS
        WITH months AS (
            SELECT store_id, month_start, sum(units_sold) AS units,
                count(DISTINCT date_key) = day(last_day(month_start)) AS complete
            FROM pbi_daily GROUP BY store_id, month_start
        ), prior AS (
            SELECT *, lag(units) OVER w AS prior_units, lag(complete) OVER w AS prior_complete,
                lag(month_start) OVER w AS prior_month
            FROM months WINDOW w AS(PARTITION BY store_id ORDER BY month_start)
        )
        SELECT store_id, month_start, CASE WHEN complete AND prior_complete
            AND date_diff('month', prior_month, month_start)=1
            THEN 100.0 * (units-prior_units) / nullif(prior_units,0) END AS units_mom_pct
        FROM prior""")
    return summary


def validate(exports: Path, database: Path, training: Path, model_path: Path) -> dict:
    manifest = json.loads((exports / "analytics_manifest.json").read_text(encoding="utf-8"))
    model = json.loads(model_path.read_text(encoding="utf-8"))
    require(manifest["scope"] == "train_only", "Analytics manifest is not training-only")
    require(sha256(training) == manifest["source_sha256"], "Training file hash differs from SQL manifest")
    require(sha256(database) == manifest["database_sha256"], "Warehouse file hash differs from SQL manifest")
    # Validate the SQL/BI contract only. Later phases have separate export grains
    # and manifests (e.g. forecasting/) and must not be mixed into the BI import.
    actual_paths = {str(p.relative_to(exports).with_suffix("")).replace("\\", "/")
                    for folder in ("bi", "analytics") for p in (exports / folder).rglob("*.csv")}
    require(actual_paths == set(manifest["exports"]), "CSV inventory differs from validated analytics manifest")
    inventory, checks = [], []
    with duckdb.connect() as connection:
        connection.execute(f"ATTACH {literal(database.resolve())} AS warehouse (READ_ONLY)")
        for index, (key, spec) in enumerate(sorted(manifest["exports"].items())):
            path = exports / f"{key}.csv"
            require(sha256(path) == spec["files"]["csv"]["sha256"], f"CSV hash changed: {key}")
            with path.open(encoding="utf-8", newline="") as source:
                headers = next(csv.reader(source))
            require(headers == list(spec["schema"]), f"Actual header differs from schema: {key}")
            types = "{" + ", ".join(f"{literal(n)}: {literal(t)}" for n, t in spec["schema"].items()) + "}"
            name = key.split("/")[1] if key in {t["file"][:-4] for t in model["tables"].values()} else f"csv_{index}"
            connection.execute(f"CREATE TEMP VIEW {name} AS SELECT * FROM read_csv({literal(path.resolve())}, header=true, columns={types})")
            relation = "warehouse.main." + spec["relation"]
            n = connection.execute(f"SELECT count(*) FROM {name}").fetchone()[0]
            require(n == spec["rows"], f"Row count differs: {key}")
            diff = connection.execute(f"""SELECT count(*) FROM (
                (SELECT * FROM {name} EXCEPT ALL SELECT * FROM {relation}) UNION ALL
                (SELECT * FROM {relation} EXCEPT ALL SELECT * FROM {name})
            )""").fetchone()[0]
            require(diff == 0, f"CSV/warehouse values differ: {key}")
            inventory.append({"file": f"{key}.csv", "rows": n, "columns": spec["schema"],
                              "import": key.startswith("bi/") and key != "bi/fact_weekly_price"})
            checks.append(f"{key}: hash, exact headers/types, row count, duplicate-aware SQL reconciliation")
        checks.extend(check_model(connection, model))
        summary = evaluate_references(connection)
        overall = connection.execute("SELECT total_units, estimated_gross_sales_value, price_row_coverage_pct, price_unit_coverage_pct FROM warehouse.report_01_overall_summary").fetchone()
        for key, expected in zip(["total_units", "estimated_gross_sales_value", "price_row_coverage_pct", "price_unit_coverage_pct"], overall):
            require(abs(float(summary[key]) - float(expected)) < 1e-8, f"Summary measure mismatch: {key}")
            checks.append(f"{key}: CSV measure reference agrees with SQL")
        comparisons = {
            "category_contribution": "SELECT count(*) FROM reference_category r JOIN warehouse.report_02_category_contribution s USING(cat_id) WHERE r.total_units<>s.total_units OR abs(r.unit_share_pct-s.unit_share_pct)>1e-8",
            "product_ranks": "SELECT count(*) FROM reference_product r JOIN warehouse.report_16_cumulative_contribution s USING(item_id,store_id) WHERE r.unit_rank<>s.unit_rank",
            "bottom_ranks": "SELECT count(*) FROM reference_product r JOIN warehouse.report_06_bottom_products s USING(item_id,store_id) WHERE r.bottom_rank<>s.ascending_unit_rank",
            "weekday_trend": "SELECT count(*) FROM reference_weekday r JOIN warehouse.report_09_weekday_patterns s USING(store_id,iso_weekday) WHERE abs(r.weekday_trend-s.average_store_units_per_weekday)>1e-8",
            "product_volatility": "SELECT count(*) FROM reference_product r JOIN warehouse.report_12_product_volatility s USING(item_id,store_id) WHERE (r.coefficient_of_variation IS NULL)<>(s.coefficient_of_variation IS NULL) OR abs(r.coefficient_of_variation-s.coefficient_of_variation)>1e-8",
            "month_over_month": "SELECT count(*) FROM reference_mom r JOIN warehouse.report_08_month_over_month s USING(store_id,month_start) WHERE (r.units_mom_pct IS NULL)<>(s.units_mom_pct IS NULL) OR abs(r.units_mom_pct-s.units_mom_pct)>1e-8",
        }
        for name, sql in comparisons.items():
            require(connection.execute(sql).fetchone()[0] == 0, f"Measure reference differs from SQL: {name}")
            checks.append(f"{name}: CSV calculation agrees with existing SQL result")
        categories = connection.execute("SELECT * FROM reference_category ORDER BY cat_id").fetchall()
    # This routine reads and reports only; verify that no checked CSV changed during it.
    for key, spec in manifest["exports"].items():
        require(sha256(exports / f"{key}.csv") == spec["files"]["csv"]["sha256"], f"Input changed during QA: {key}")
    return {"summary": summary, "categories": categories, "inventory": inventory, "checks": checks}


def write_docs(result: dict) -> None:
    lines = ["# Power BI CSV inventory", "", "Generated by `python -m src.powerbi_qa` from all actual CSV headers and validated SQL schemas.",
             "Types below are the intended SQL types, enforced during CSV read-back; CSV itself has no embedded types.", ""]
    for entry in result["inventory"]:
        lines += [f"## {entry['file']}", "", f"Rows: {entry['rows']:,}. Import into report: {'YES' if entry['import'] else 'NO; reconciliation reference only'}.",
                  "", "| Exact column | Validated SQL type |", "| --- | --- |"]
        lines += [f"| {name} | {dtype} |" for name, dtype in entry["columns"].items()]
        lines.append("")
    (ROOT / "powerbi/export_inventory.md").write_text("\n".join(lines), encoding="utf-8")
    lines = ["# Phase 4 export and measure-reference validation", "",
             f"Generated UTC: {datetime.now(timezone.utc).isoformat()}", "",
             f"Passed {len(result['checks'])} checks; inspected all {len(result['inventory'])} CSV exports.", "",
             "This validates CSV data, schemas, relationships, and SQL/Python reference arithmetic. It does NOT execute DAX or Power Query and does NOT verify visuals, interactions, theme loading, or a PBIX. Desktop acceptance steps remain manual in powerbi_setup.md.", "",
             "## Observed KPI references (no report filters)", "", "| Reference | Actual |", "| --- | --- |"]
    lines += [f"| {key} | {value} |" for key, value in result["summary"].items()]
    lines += ["", "## Category unit contribution", "", "| cat_id | total_units | share (%) |", "| --- | --- | --- |"]
    lines += [f"| {cat} | {units} | {share:.6f} |" for cat, units, share in result["categories"]]
    lines += ["", "## Passed checks", ""] + [f"- {check}" for check in result["checks"]]
    lines += ["", "All historical CSVs, the training Parquet, and DuckDB are read-only inputs. Raw files and holdout data are not loaded. No predictions or inventory outcomes were generated.", ""]
    (ROOT / "docs/powerbi_validation.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    result = validate(ROOT / "data/exports", ROOT / "data/processed/smartretail.duckdb",
                      ROOT / "data/processed/sales_train.parquet", ROOT / "powerbi/model.json")
    write_docs(result)
    print(f"{len(result['checks'])} Power BI export/reference checks passed across {len(result['inventory'])} CSV files.")
    for name, value in result["summary"].items():
        print(f"{name}: {value}")
    print("DAX/Power Query and PBIX acceptance must be completed in Power BI Desktop.")


if __name__ == "__main__":
    main()
