-- What is the size and price coverage of the historical training subset?
CREATE VIEW report_01_overall_summary AS
SELECT count(*) AS item_store_days, count(DISTINCT calendar_date) AS calendar_days,
    count(DISTINCT item_id) AS products, count(DISTINCT store_id) AS stores,
    min(calendar_date) AS first_date, max(calendar_date) AS last_date,
    sum(units_sold) AS total_units, sum(priced_units) AS priced_units,
    sum(unpriced_units) AS unpriced_units,
    sum(estimated_gross_sales_value) AS estimated_gross_sales_value,
    count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    count(*) FILTER (WHERE NOT is_price_missing) AS priced_rows,
    100.0 * count(*) FILTER (WHERE NOT is_price_missing) / nullif(count(*), 0) AS price_row_coverage_pct,
    100.0 * sum(priced_units) / nullif(sum(units_sold), 0) AS price_unit_coverage_pct
FROM v_sales_enriched;
