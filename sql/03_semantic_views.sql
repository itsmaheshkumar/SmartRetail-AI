CREATE VIEW v_sales_enriched AS
SELECT f.item_id, p.dept_id, p.cat_id, f.store_id, s.state_id, f.date_key,
    d.d, d.calendar_date, d.month_start, d.year, d.month,
    d.iso_weekday, d.weekday, d.wm_yr_wk,
    f.units_sold, w.sell_price, f.price_status,
    w.sell_price IS NULL AS is_price_missing,
    CASE WHEN w.sell_price IS NOT NULL THEN f.units_sold * w.sell_price
         ELSE NULL END AS estimated_gross_sales_value,
    CASE WHEN w.sell_price IS NOT NULL THEN f.units_sold ELSE 0 END AS priced_units,
    CASE WHEN w.sell_price IS NULL THEN f.units_sold ELSE 0 END AS unpriced_units
FROM fact_sales f
JOIN dim_product p ON p.item_id = f.item_id
JOIN dim_store s ON s.store_id = f.store_id
JOIN dim_date d ON d.date_key = f.date_key
LEFT JOIN fact_weekly_price w ON w.item_id = f.item_id AND w.store_id = f.store_id
    AND w.wm_yr_wk = d.wm_yr_wk;

-- Export these derived daily measures with the daily fact for straightforward BI.
-- Do not also relate the weekly-price export directly to the daily BI fact.
CREATE VIEW bi_fact_sales AS
SELECT item_id, store_id, date_key, units_sold, sell_price,
    estimated_gross_sales_value, priced_units, unpriced_units,
    is_price_missing, price_status FROM v_sales_enriched;
