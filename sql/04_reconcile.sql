-- All checks return violation counts; Python fails the build on any nonzero count.
SELECT 'fact_row_count' AS check_name,
    abs((SELECT count(*) FROM input_sales) - (SELECT count(*) FROM fact_sales)) AS violations
UNION ALL
SELECT 'enriched_join_row_count', abs((SELECT count(*) FROM fact_sales) - (SELECT count(*) FROM v_sales_enriched))
UNION ALL
SELECT 'units_reconcile', CASE WHEN (SELECT sum(units_sold) FROM input_sales)
    IS NOT DISTINCT FROM (SELECT sum(units_sold) FROM fact_sales) THEN 0 ELSE 1 END
UNION ALL
SELECT 'decimal_value_reconcile', CASE WHEN
    (SELECT sum(CAST(units_sold AS BIGINT) * CAST(sell_price AS DECIMAL(12,2))) FROM input_sales)
    IS NOT DISTINCT FROM (SELECT sum(estimated_gross_sales_value) FROM v_sales_enriched) THEN 0 ELSE 1 END
UNION ALL
SELECT 'missing_price_rows_reconcile', abs((SELECT count(*) FROM input_sales WHERE sell_price IS NULL)
    - (SELECT count(*) FROM v_sales_enriched WHERE is_price_missing))
UNION ALL
SELECT 'unpriced_units_reconcile', CASE WHEN
    (SELECT sum(CASE WHEN sell_price IS NULL THEN units_sold ELSE 0 END) FROM input_sales)
    IS NOT DISTINCT FROM (SELECT sum(unpriced_units) FROM v_sales_enriched) THEN 0 ELSE 1 END
UNION ALL
SELECT 'no_unpriced_value_invention', count(*) FROM v_sales_enriched
WHERE is_price_missing AND estimated_gross_sales_value IS NOT NULL
UNION ALL
SELECT 'row_level_source_reconciliation', count(*) FROM input_sales s
JOIN v_sales_enriched f ON f.item_id = s.item_id AND f.store_id = s.store_id AND f.date_key = s.day_number
WHERE f.units_sold IS DISTINCT FROM s.units_sold
    OR f.sell_price IS DISTINCT FROM CAST(s.sell_price AS DECIMAL(12,2))
    OR f.calendar_date IS DISTINCT FROM CAST(s.date AS DATE)
UNION ALL
SELECT 'category_units_reconcile', abs((SELECT sum(total_units) FROM report_02_category_contribution)
    - (SELECT sum(units_sold) FROM fact_sales))
UNION ALL
SELECT 'product_units_reconcile', abs((SELECT sum(total_units) FROM report_04_product_performance)
    - (SELECT sum(units_sold) FROM fact_sales))
UNION ALL
SELECT 'monthly_units_reconcile', abs((SELECT sum(total_units) FROM report_07_monthly_sales)
    - (SELECT sum(units_sold) FROM fact_sales))
UNION ALL
SELECT 'weekday_units_reconcile', abs((SELECT sum(total_units) FROM report_09_weekday_patterns)
    - (SELECT sum(units_sold) FROM fact_sales))
UNION ALL
SELECT 'monthly_values_reconcile', CASE WHEN (SELECT sum(estimated_gross_sales_value) FROM report_07_monthly_sales)
    IS NOT DISTINCT FROM (SELECT sum(estimated_gross_sales_value) FROM v_sales_enriched) THEN 0 ELSE 1 END
UNION ALL
SELECT 'category_values_reconcile', CASE WHEN (SELECT sum(estimated_gross_sales_value) FROM report_02_category_contribution)
    IS NOT DISTINCT FROM (SELECT sum(estimated_gross_sales_value) FROM v_sales_enriched) THEN 0 ELSE 1 END;
