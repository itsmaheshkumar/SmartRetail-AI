-- Top ten per store by historical units; item_id breaks ties deterministically.
CREATE VIEW report_05_top_products AS
WITH ranked AS (
    SELECT *, row_number() OVER (PARTITION BY store_id ORDER BY total_units DESC, item_id) AS unit_rank
    FROM report_04_product_performance
)
SELECT * FROM ranked WHERE unit_rank <= 10;
