-- BI time series at store-date grain.
CREATE VIEW report_10_daily_sales AS
SELECT store_id, calendar_date, sum(units_sold) AS total_units,
    sum(estimated_gross_sales_value) AS estimated_gross_sales_value,
    count(*) AS item_store_days, count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
    sum(priced_units) AS priced_units, sum(unpriced_units) AS unpriced_units
FROM v_sales_enriched GROUP BY store_id, calendar_date;
