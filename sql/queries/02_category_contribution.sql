-- Which categories contribute units and the priced portion of estimated value?
CREATE VIEW report_02_category_contribution AS
WITH category AS (
    SELECT p.cat_id, sum(f.units_sold) AS total_units,
        sum(f.estimated_gross_sales_value) AS estimated_gross_sales_value,
        count(*) AS item_store_days, count(*) FILTER (WHERE is_price_missing) AS unpriced_rows,
        sum(f.priced_units) AS priced_units, sum(f.unpriced_units) AS unpriced_units
    FROM v_sales_enriched f JOIN dim_product p ON p.item_id = f.item_id
    GROUP BY p.cat_id
)
SELECT *, 100.0 * total_units / nullif(sum(total_units) OVER (), 0) AS unit_share_pct,
    100.0 * estimated_gross_sales_value / nullif(sum(estimated_gross_sales_value) OVER (), 0) AS priced_value_share_pct
FROM category;
