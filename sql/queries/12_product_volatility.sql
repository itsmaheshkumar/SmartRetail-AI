-- Population CV is descriptive variability, not forecasting error or stockout risk.
CREATE VIEW report_12_product_volatility AS
WITH variability AS (
    SELECT item_id, store_id, stddev_pop(units_sold) AS daily_units_stddev,
        stddev_pop(units_sold) / nullif(avg(units_sold), 0) AS coefficient_of_variation
    FROM v_sales_enriched GROUP BY item_id, store_id
)
SELECT p.*, v.daily_units_stddev, v.coefficient_of_variation,
    CASE WHEN v.coefficient_of_variation IS NULL THEN 'undefined_zero_mean'
         WHEN v.coefficient_of_variation >= 1 THEN 'cv_at_least_1'
         ELSE 'cv_below_1' END AS variability_band
FROM report_04_product_performance p
JOIN variability v ON v.item_id = p.item_id AND v.store_id = p.store_id;
