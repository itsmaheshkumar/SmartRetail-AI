-- Suppress growth for incomplete/non-adjacent months or zero denominators.
CREATE VIEW report_08_month_over_month AS
WITH previous AS (
    SELECT *, lag(month_start) OVER m AS previous_month,
        lag(total_units) OVER m AS previous_units,
        lag(estimated_gross_sales_value) OVER m AS previous_estimated_value,
        lag(is_complete_month) OVER m AS previous_complete,
        lag(unpriced_rows) OVER m AS previous_unpriced_rows
    FROM report_07_monthly_sales WINDOW m AS (PARTITION BY store_id ORDER BY month_start)
)
SELECT *,
    CASE WHEN is_complete_month AND previous_complete
                   AND date_diff('month', previous_month, month_start) = 1
         THEN 100.0 * (total_units - previous_units) / nullif(previous_units, 0) END AS units_mom_pct,
    CASE WHEN is_complete_month AND previous_complete AND unpriced_rows = 0 AND previous_unpriced_rows = 0
                   AND date_diff('month', previous_month, month_start) = 1
         THEN 100.0 * (estimated_gross_sales_value - previous_estimated_value)
                     / nullif(previous_estimated_value, 0) END AS estimated_value_mom_pct
FROM previous;
