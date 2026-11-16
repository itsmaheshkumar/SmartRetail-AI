"""Build, reconcile, export, and inspect the training-only DuckDB warehouse."""

import argparse
import json
import tempfile
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from src.ingest import ROOT, sha256

SQL_DIR = ROOT / "sql"
QUERY_FILES = sorted((SQL_DIR / "queries").glob("*.sql"))
BI_TABLES = {"dim_product": "dim_product", "dim_store": "dim_store", "dim_date": "dim_date",
             "fact_sales": "bi_fact_sales", "fact_weekly_price": "fact_weekly_price"}


def literal(value: str | Path) -> str:
    """Quote SQL string literals, including Windows filenames containing apostrophes."""
    return "'" + str(value).replace("'", "''") + "'"


def execute_file(connection, filename: str) -> None:
    connection.execute((SQL_DIR / filename).read_text(encoding="utf-8"))


def load_input(connection, source: Path) -> None:
    connection.execute("CREATE OR REPLACE TEMP TABLE input_sales AS SELECT * FROM read_parquet(?)",
                       [str(source.resolve())])


def check_sql(connection, filename: str) -> list[dict]:
    rows = connection.execute((SQL_DIR / filename).read_text(encoding="utf-8")).fetchall()
    checks = [{"check": name, "violations": int(n)} for name, n in rows]
    failures = [c for c in checks if c["violations"] != 0]
    if failures:
        raise ValueError(f"{filename} failed: {failures}")
    return checks


def build_warehouse(connection, source: Path) -> list[dict]:
    """Build in a new database; caller owns transaction and publication."""
    load_input(connection, source)
    checks = check_sql(connection, "00_validate_source.sql")
    execute_file(connection, "01_schema.sql")
    execute_file(connection, "02_load.sql")
    execute_file(connection, "03_semantic_views.sql")
    for path in QUERY_FILES:
        connection.execute(path.read_text(encoding="utf-8"))
    return checks + check_sql(connection, "04_reconcile.sql")


def export_relation(connection, relation: str, destination: Path) -> dict:
    """Round-trip both file formats with exact types and duplicate-aware comparison."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    # All relation names come from our fixed mappings and repository SQL filenames.
    schema = [(row[0], row[1]) for row in connection.execute(f"DESCRIBE {relation}").fetchall()]
    row_count = connection.execute(f"SELECT count(*) FROM {relation}").fetchone()[0]
    files = {}
    for extension in ["parquet", "csv"]:
        path = destination.with_suffix(f".{extension}")
        options = "FORMAT PARQUET, COMPRESSION ZSTD" if extension == "parquet" else "FORMAT CSV, HEADER TRUE"
        # A deterministic order makes exported rows easy to compare between runs.
        connection.execute(f"COPY (SELECT * FROM {relation} ORDER BY ALL) TO {literal(path)} ({options})")
        if extension == "parquet":
            reader = f"read_parquet({literal(path)})"
        else:
            columns = "{" + ", ".join(f"{literal(n)}: {literal(t)}" for n, t in schema) + "}"
            reader = f"read_csv({literal(path)}, header=true, columns={columns})"
        differences = connection.execute(f"""
            SELECT count(*) FROM (
                (SELECT * FROM {relation} EXCEPT ALL SELECT * FROM {reader})
                UNION ALL
                (SELECT * FROM {reader} EXCEPT ALL SELECT * FROM {relation})
            )
        """).fetchone()[0]
        if differences:
            raise ValueError(f"Export reconciliation failed: {path}")
        files[extension] = {"filename": str(path.name), "sha256": sha256(path)}
    return {"relation": relation, "rows": row_count, "schema": dict(schema), "files": files}


def markdown_table(connection, query: str) -> str:
    result = connection.execute(query)
    names = [c[0] for c in result.description]
    rows = result.fetchall()
    def cell(value):
        if value is None:
            return "NULL"
        if isinstance(value, float):
            return f"{value:,.2f}"
        return str(value).replace("|", "\\|")
    return "\n".join(["| " + " | ".join(names) + " |", "| " + " | ".join(["---"] * len(names)) + " |"]
                     + ["| " + " | ".join(map(cell, row)) + " |" for row in rows])


def analytics_report(connection, checks: list[dict], source_hash: str) -> str:
    lines = ["# SQL analytics: observed training-subset results", "",
             f"Generated UTC: {datetime.now(timezone.utc).isoformat()}", "",
             "Scope: the processed training Parquet only, d_1 through d_1913. No holdout file is read.",
             "This is the historically selected subset, not all M5 products or all stores.",
             "Estimated historical gross sales value = daily units × recorded weekly listed price, only where price exists. It is not profit, net sales, or a transaction receipt. Amounts use source price currency units; currency provenance is not independently verified.", "",
             "## Totals and coverage", "",
             markdown_table(connection, "SELECT * FROM report_01_overall_summary"), "",
             "Price row coverage and unit coverage differ: unpriced zero-sales days still reduce row coverage. All-unpriced groups have NULL estimated value, including groups with zero units. No missing value is filled.", "",
             "## Category contribution", "",
             markdown_table(connection, "SELECT cat_id, total_units, unit_share_pct, estimated_gross_sales_value, priced_value_share_pct, unpriced_rows, unpriced_units FROM report_02_category_contribution ORDER BY total_units DESC"), "",
             "## Top products by units", "",
             markdown_table(connection, "SELECT store_id, item_id, total_units, estimated_gross_sales_value, unpriced_rows FROM report_05_top_products ORDER BY store_id, unit_rank"), "",
             "## Bottom products within the selected subset", "",
             markdown_table(connection, "SELECT store_id, item_id, total_units, estimated_gross_sales_value, unpriced_rows FROM report_06_bottom_products ORDER BY store_id, ascending_unit_rank"), "",
             "## Largest complete-month unit increases and decreases", "",
             "Only adjacent complete months qualify. Partial first/last months and zero prior units give NULL growth. Value growth additionally requires full price-row coverage in both months.", "",
             markdown_table(connection, "SELECT store_id, month_start, total_units, previous_units, units_mom_pct, estimated_value_mom_pct FROM report_08_month_over_month WHERE units_mom_pct IS NOT NULL ORDER BY units_mom_pct DESC LIMIT 3"), "",
             markdown_table(connection, "SELECT store_id, month_start, total_units, previous_units, units_mom_pct, estimated_value_mom_pct FROM report_08_month_over_month WHERE units_mom_pct IS NOT NULL ORDER BY units_mom_pct LIMIT 3"), "",
             "## Weekday patterns", "",
             markdown_table(connection, "SELECT store_id, weekday, observed_calendar_days, total_units, average_store_units_per_weekday, unpriced_rows FROM report_09_weekday_patterns ORDER BY store_id, average_store_units_per_weekday DESC"), "",
             "Daily averages normalize different counts of weekdays; they are for the selected store assortment, not per product or a causal weekday effect.", "",
             "## Highest relative daily-unit variability", "",
             markdown_table(connection, "SELECT store_id, item_id, average_daily_units, daily_units_stddev, coefficient_of_variation, unpriced_rows FROM report_12_product_volatility ORDER BY coefficient_of_variation DESC NULLS LAST, item_id LIMIT 10"), "",
             "CV uses population standard deviation divided by mean daily units, retaining zero-sales days. Zero means yield NULL. CV is descriptive, not forecast accuracy or proof of inventory risk. Coverage and product lifetime can affect it.", "",
             "## Validation", "",
             f"Passed {len(checks)} source/reconciliation SQL checks. Every exported CSV and Parquet was read back and compared with EXCEPT ALL in both directions (including duplicate multiplicity).", "",
             "Database primary keys, foreign keys, and checks enforce dimension relationships and daily/weekly grains. Weekly price conflicts, mixed null/value weeks, and inconsistent dimension attributes fail before aggregation. The weekly price table represents only weeks observed in the training file, including null-price weeks.", "",
             f"Training source SHA-256: `{source_hash}`. The input hash was unchanged after the run. The export manifest records table schemas, counts, and file hashes.", "",
             "Historical comparisons describe association only. Later forecasting must use only information available at each origin; the descriptive warehouse and audit flags are not a training feature set.", ""]
    return "\n".join(lines)


def run(source: Path, database: Path, exports: Path, report_path: Path,
        quality_path: Path | None = None) -> dict:
    source_hash = sha256(source)
    if quality_path is not None:
        quality = json.loads(quality_path.read_text(encoding="utf-8"))
        if quality["outputs"]["train"]["file_sha256"] != source_hash:
            raise ValueError("Training Parquet does not match the Phase 2 validated hash; rerun ingestion")
    database.parent.mkdir(parents=True, exist_ok=True)
    # A failed build leaves the previously published database/exports intact.
    with tempfile.TemporaryDirectory(prefix="analytics_build_", dir=database.parent) as scratch:
        scratch = Path(scratch)
        staged_database = scratch / "smartretail.duckdb"
        connection = duckdb.connect(str(staged_database))
        try:
            connection.execute("BEGIN TRANSACTION")
            checks = build_warehouse(connection, source)
            connection.execute("CREATE TABLE analytics_metadata (key VARCHAR PRIMARY KEY, value VARCHAR NOT NULL)")
            connection.executemany("INSERT INTO analytics_metadata VALUES (?, ?)", [
                ("source_sha256", source_hash), ("scope", "train_only"),
                ("source_path", str(source.resolve())), ("duckdb_version", duckdb.__version__)])
            manifest = {"generated_utc": datetime.now(timezone.utc).isoformat(),
                        "scope": "train_only", "source_sha256": source_hash,
                        "duckdb_version": duckdb.__version__, "checks": checks, "exports": {}}
            for filename, relation in BI_TABLES.items():
                key = f"bi/{filename}"
                manifest["exports"][key] = export_relation(connection, relation, scratch / "exports" / key)
            for path in QUERY_FILES:
                key = f"analytics/{path.stem}"
                manifest["exports"][key] = export_relation(connection, f"report_{path.stem}", scratch / "exports" / key)
            report_text = analytics_report(connection, checks, source_hash)
            connection.execute("COMMIT")
        finally:
            connection.close()
        if sha256(source) != source_hash:
            raise ValueError("Processed input changed during analytics build")
        # Publish only pipeline-owned files after all validations have passed.
        database_bytes = sha256(staged_database)
        manifest["database_sha256"] = database_bytes
        exports.mkdir(parents=True, exist_ok=True)
        for staged in (scratch / "exports").rglob("*"):
            if staged.is_file():
                destination = exports / staged.relative_to(scratch / "exports")
                destination.parent.mkdir(parents=True, exist_ok=True)
                staged.replace(destination)
        staged_database.replace(database)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report_text, encoding="utf-8")
        (exports / "analytics_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Built {database}; {len(checks)} SQL checks passed.")
    print(f"Exported {len(manifest['exports'])} tables in CSV and Parquet to {exports}.")
    print(f"Analysis report: {report_path}")
    print("Training input unchanged. Holdout and raw files were not read or modified.")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["build", "check", "query"], nargs="?", default="build")
    parser.add_argument("--name", choices=[p.stem for p in QUERY_FILES], help="Business query to display")
    args = parser.parse_args()
    source = ROOT / "data/processed/sales_train.parquet"
    database = ROOT / "data/processed/smartretail.duckdb"
    if args.command == "build":
        run(source, database, ROOT / "data/exports", ROOT / "docs/sql_analytics_report.md",
            ROOT / "data/exports/data_quality_report.json")
        return
    with duckdb.connect(str(database), read_only=True) as connection:
        recorded_hash = connection.execute("SELECT value FROM analytics_metadata WHERE key='source_sha256'").fetchone()[0]
        if recorded_hash != sha256(source):
            raise ValueError("Processed data changed since warehouse build; rebuild before use")
        if args.command == "check":
            load_input(connection, source)
            checks = check_sql(connection, "00_validate_source.sql") + check_sql(connection, "04_reconcile.sql")
            print(f"{len(checks)} SQL checks passed against current training input.")
        else:
            if not args.name:
                parser.error("query requires --name; see --help for available query names")
            print(connection.execute(f"SELECT * FROM report_{args.name} ORDER BY ALL").fetchdf().to_string(index=False))


if __name__ == "__main__":
    main()
