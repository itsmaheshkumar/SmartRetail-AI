-- Bottom ten within the selected high-volume subset, not the entire catalog.
CREATE VIEW report_06_bottom_products AS
WITH ranked AS (
    SELECT *, row_number() OVER (PARTITION BY store_id ORDER BY total_units, item_id) AS ascending_unit_rank
    FROM report_04_product_performance
)
SELECT * FROM ranked WHERE ascending_unit_rank <= 10;
