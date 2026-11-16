-- How are category units distributed across departments?
CREATE VIEW report_03_department_performance AS
SELECT cat_id, dept_id, count(DISTINCT item_id) AS products, sum(units_sold) AS total_units,
    sum(estimated_gross_sales_value) AS estimated_gross_sales_value,
    count(*) AS item_store_days, count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(priced_units) AS priced_units, sum(unpriced_units) AS unpriced_units
FROM v_sales_enriched GROUP BY cat_id, dept_id;
