-- Source validation runs BEFORE DISTINCT is used to extract dimensions.
INSERT INTO dim_product SELECT DISTINCT item_id, dept_id, cat_id FROM input_sales;
INSERT INTO dim_store SELECT DISTINCT store_id, state_id FROM input_sales;
INSERT INTO dim_date
SELECT DISTINCT day_number, d, CAST(date AS DATE), wm_yr_wk, year, month,
    CAST(date_trunc('month', date) AS DATE), CAST(isodow(date) AS TINYINT), weekday, wday,
    event_name_1, event_type_1, event_name_2, event_type_2, snap_CA, snap_TX, snap_WI
FROM input_sales;
INSERT INTO fact_sales
SELECT item_id, store_id, day_number, units_sold, price_status FROM input_sales;
-- MAX collapses repeated daily copies only AFTER null/value consistency checks.
-- All-null groups remain NULL, never zero. No raw CSV is re-read or re-joined.
INSERT INTO fact_weekly_price
SELECT item_id, store_id, wm_yr_wk, CAST(max(sell_price) AS DECIMAL(12,2))
FROM input_sales GROUP BY item_id, store_id, wm_yr_wk;
