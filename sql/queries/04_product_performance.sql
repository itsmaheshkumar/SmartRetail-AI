-- One record per product-store; includes zero-sales and unpriced days.
CREATE VIEW report_04_product_performance AS
SELECT item_id, store_id, cat_id, dept_id, count(*) AS observed_days,
    sum(units_sold) AS total_units, avg(units_sold) AS average_daily_units,
    sum(estimated_gross_sales_value) AS estimated_gross_sales_value,
    count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(priced_units) AS priced_units, sum(unpriced_units) AS unpriced_units
FROM v_sales_enriched GROUP BY item_id, store_id, cat_id, dept_id;
