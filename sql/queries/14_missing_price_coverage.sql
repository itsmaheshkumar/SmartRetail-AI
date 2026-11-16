-- Keep the units lacking price visible; never assign them a guessed value.
CREATE VIEW report_14_missing_price_coverage AS
SELECT item_id, store_id, count(*) AS observed_days,
    count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(unpriced_units) AS unpriced_units,
    count(*) FILTER (WHERE is_price_missing AND units_sold > 0) AS unpriced_positive_sales_days,
    100.0 * count(*) FILTER (WHERE NOT is_price_missing) / count(*) AS price_row_coverage_pct,
    100.0 * sum(priced_units) / nullif(sum(units_sold), 0) AS price_unit_coverage_pct
FROM v_sales_enriched GROUP BY item_id, store_id
HAVING count(*) FILTER (WHERE is_price_missing) > 0;
