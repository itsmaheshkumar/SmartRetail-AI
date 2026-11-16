-- Zero sales do not establish stockouts. HAVING identifies intermittent series.
CREATE VIEW report_13_zero_sales_days AS
SELECT item_id, store_id, count(*) AS observed_days,
    count(*) FILTER (WHERE units_sold = 0) AS zero_sales_days,
    100.0 * count(*) FILTER (WHERE units_sold = 0) / count(*) AS zero_sales_day_pct,
    count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(unpriced_units) AS unpriced_units
FROM v_sales_enriched GROUP BY item_id, store_id
HAVING count(*) FILTER (WHERE units_sold = 0) > 0;
