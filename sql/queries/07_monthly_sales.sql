-- Expose partial months; observed calendar-day counts are not fact row counts.
CREATE VIEW report_07_monthly_sales AS
SELECT store_id, month_start, count(DISTINCT calendar_date) AS observed_calendar_days,
    count(DISTINCT calendar_date) = day(last_day(month_start)) AS is_complete_month,
    sum(units_sold) AS total_units, sum(estimated_gross_sales_value) AS estimated_gross_sales_value,
    count(*) AS item_store_days, count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(priced_units) AS priced_units, sum(unpriced_units) AS unpriced_units
FROM v_sales_enriched GROUP BY store_id, month_start;
