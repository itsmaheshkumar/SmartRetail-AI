-- Normalize for differing numbers of Mondays, Tuesdays, etc. in the history.
CREATE VIEW report_09_weekday_patterns AS
SELECT store_id, iso_weekday, weekday, count(DISTINCT calendar_date) AS observed_calendar_days,
    sum(units_sold) AS total_units,
    1.0 * sum(units_sold) / count(DISTINCT calendar_date) AS average_store_units_per_weekday,
    sum(estimated_gross_sales_value) AS estimated_gross_sales_value,
    count(*) AS item_store_days, count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(priced_units) AS priced_units, sum(unpriced_units) AS unpriced_units
FROM v_sales_enriched GROUP BY store_id, iso_weekday, weekday;
