-- Run against the temporary input_sales view created by src.analytics.
-- Every result must have violations = 0; never repair conflicts with DISTINCT.
SELECT 'nonempty_input' AS check_name, CASE WHEN count(*) = 0 THEN 1 ELSE 0 END AS violations FROM input_sales
UNION ALL
SELECT 'required_values', count(*) FROM input_sales
WHERE item_id IS NULL OR store_id IS NULL OR dept_id IS NULL OR cat_id IS NULL
   OR state_id IS NULL OR id IS NULL OR d IS NULL OR date IS NULL OR day_number IS NULL
   OR wm_yr_wk IS NULL OR weekday IS NULL OR wday IS NULL OR month IS NULL OR year IS NULL
   OR snap_CA IS NULL OR snap_TX IS NULL OR snap_WI IS NULL
   OR price_status IS NULL OR is_price_missing IS NULL OR split IS NULL
UNION ALL
SELECT 'training_boundary_and_calendar', count(*) FROM input_sales
WHERE split <> 'train' OR day_number NOT BETWEEN 1 AND 1913
   OR d <> 'd_' || CAST(day_number AS VARCHAR)
   OR CAST(date AS DATE) <> DATE '2011-01-28' + CAST(day_number AS INTEGER)
   OR month <> month(date) OR year <> year(date) OR weekday <> dayname(date)
UNION ALL
SELECT 'valid_units', count(*) FROM input_sales
WHERE units_sold IS NULL OR NOT isfinite(units_sold) OR units_sold < 0 OR units_sold <> trunc(units_sold)
UNION ALL
SELECT 'valid_cent_prices', count(*) FROM input_sales
WHERE sell_price IS NOT NULL AND
      (NOT isfinite(sell_price) OR sell_price <= 0 OR sell_price >= 10000000000
       OR abs(sell_price - round(sell_price, 2)) > 0.00000001)
UNION ALL
SELECT 'price_flags', count(*) FROM input_sales
WHERE is_price_missing <> (sell_price IS NULL)
   OR (price_status = 'available') <> (sell_price IS NOT NULL)
   OR price_status NOT IN ('available', 'source_price_missing', 'no_price_history',
       'before_first_price_record', 'after_last_price_record', 'gap_in_price_records')
UNION ALL
SELECT 'unique_item_store_day', count(*) FROM (
    SELECT item_id, store_id, day_number FROM input_sales GROUP BY ALL HAVING count(*) > 1
)
UNION ALL
SELECT 'unique_item_store_date', count(*) FROM (
    SELECT item_id, store_id, CAST(date AS DATE) FROM input_sales GROUP BY ALL HAVING count(*) > 1
)
UNION ALL
SELECT 'product_attributes_consistent', count(*) FROM (
    SELECT item_id FROM (SELECT DISTINCT item_id, dept_id, cat_id FROM input_sales)
    GROUP BY item_id HAVING count(*) > 1
)
UNION ALL
SELECT 'store_attributes_consistent', count(*) FROM (
    SELECT store_id FROM (SELECT DISTINCT store_id, state_id FROM input_sales)
    GROUP BY store_id HAVING count(*) > 1
)
UNION ALL
SELECT 'date_attributes_consistent', count(*) FROM (
    SELECT day_number FROM (
        SELECT DISTINCT day_number, d, date, wm_yr_wk, weekday, wday, month, year,
            event_name_1, event_type_1, event_name_2, event_type_2, snap_CA, snap_TX, snap_WI
        FROM input_sales
    ) GROUP BY day_number HAVING count(*) > 1
)
UNION ALL
SELECT 'weekly_prices_consistent_including_nulls', count(*) FROM (
    SELECT item_id, store_id, wm_yr_wk FROM input_sales GROUP BY ALL
    HAVING count(DISTINCT sell_price) > 1
        OR (count(sell_price) > 0 AND count(sell_price) < count(*))
)
UNION ALL
SELECT 'complete_item_store_date_grid', count(*) FROM (
    SELECT item_id, store_id FROM input_sales GROUP BY ALL
    HAVING count(*) <> (SELECT count(DISTINCT day_number) FROM input_sales)
)
UNION ALL
SELECT 'contiguous_observed_dates', CASE WHEN count(DISTINCT day_number)
    <> max(day_number) - min(day_number) + 1 THEN 1 ELSE 0 END FROM input_sales;
