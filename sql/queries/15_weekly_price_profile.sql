-- Unweighted average of observed weekly prices, NOT a daily-weighted average.
CREATE VIEW report_15_weekly_price_profile AS
SELECT w.item_id, w.store_id, p.cat_id, count(*) AS observed_weeks,
    count(w.sell_price) AS priced_weeks,
    count(*) FILTER (WHERE w.sell_price IS NULL) AS unpriced_weeks,
    min(w.sell_price) AS minimum_weekly_price, max(w.sell_price) AS maximum_weekly_price,
    avg(w.sell_price) AS average_observed_weekly_price, count(DISTINCT w.sell_price) AS distinct_prices
FROM fact_weekly_price w JOIN dim_product p ON p.item_id = w.item_id
GROUP BY w.item_id, w.store_id, p.cat_id;
