-- Trailing 28 observed days only, with an explicit early-window size.
CREATE VIEW report_11_rolling_trends AS
SELECT *, count(*) OVER w AS window_days,
    avg(total_units) OVER w AS trailing_28_day_average_units,
    sum(estimated_gross_sales_value) OVER w AS trailing_28_day_estimated_value,
    sum(unpriced_rows) OVER w AS trailing_28_day_unpriced_rows
FROM report_10_daily_sales
WINDOW w AS (PARTITION BY store_id ORDER BY calendar_date ROWS BETWEEN 27 PRECEDING AND CURRENT ROW);
