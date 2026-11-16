-- Rank units, not incompletely priced value. Include the 80% crossing item.
CREATE VIEW report_16_cumulative_contribution AS
WITH running AS (
    SELECT *, row_number() OVER r AS unit_rank,
        sum(total_units) OVER (PARTITION BY store_id ORDER BY total_units DESC, item_id
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cumulative_units,
        sum(total_units) OVER (PARTITION BY store_id) AS store_total_units
    FROM report_04_product_performance
    WINDOW r AS (PARTITION BY store_id ORDER BY total_units DESC, item_id)
)
SELECT *, 100.0 * cumulative_units / nullif(store_total_units, 0) AS cumulative_unit_share_pct,
    CASE WHEN store_total_units = 0 THEN 'undefined_zero_total'
         WHEN 1.0 * (cumulative_units - total_units) / store_total_units < 0.8
         THEN 'leading_80pct_including_crossing_item' ELSE 'remaining_units' END AS contribution_segment
FROM running;
