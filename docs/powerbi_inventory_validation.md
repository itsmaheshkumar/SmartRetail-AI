# Phase 6B inventory reporting validation

Generated UTC: 2026-11-15T17:47:37.241105+00:00

Five new CSVs plus two unchanged source CSVs form the Page 4 kit. No simulation/model was run.
Unique observed demand: 2,800 rows / 32,343 units. Policy daily fact: 5,600 rows, with actual-demand column removed.
Validated keys, 21 single-direction dimension relationships, padded-date reference, 200 product ledgers, configuration/assumptions, source KPIs, review/order reconciliation and CSV read-backs.

| KPI | Seasonal naive | LightGBM |
| --- | --- | --- |
| shortage_units | 5645 | 6330 |
| stockout_product_days | 414 | 490 |
| unit_fill_rate_pct | 82.54645518350183 | 80.42853167609684 |
| average_total_inventory_units | 5186.642857142857 | 4855.678571428572 |
| holding_cost | 2904.52 | 2719.1800000000003 |
| shortage_penalty | 28225.0 | 31650.0 |
| ordering_cost | 422.0 | 418.0 |
| total_simulated_cost | 31551.52 | 34787.18 |
| suggested_reorder_units | 17754 | 16830 |
| blocked_reviews | 100 | 100 |

Protected source fingerprints unchanged: 159.
All inventory/cost examples are hypothetical. LightGBM has 685 more shortage units and 3,235.66 CU higher simulated cost; 100 reviews per policy are horizon-blocked.
DAX, M, relationships and visual interactions inside Desktop have NOT been executed/verified. No PBIX was changed. Follow powerbi_inventory_setup.md.

## Inspected source CSV inventory

### inventory_assumptions.csv — 100 rows

| Exact field | Inferred CSV type |
| --- | --- |
| scenario_id | str |
| item_id | str |
| store_id | str |
| input_status | str |
| shortage_mode | str |
| cost_unit | str |
| on_hand_units | int64 |
| lead_time_days | int64 |
| review_period_days | int64 |
| safety_stock_units | int64 |
| minimum_order_quantity | int64 |
| order_pack_size | int64 |
| initial_backorders | int64 |
| safety_stock_method | str |
| holding_cost_per_unit_day | float64 |
| shortage_penalty_per_unit | float64 |
| ordering_cost_per_order | float64 |
| initial_on_order_units | int64 |
| outstanding_orders | str |

### inventory_daily_simulation.csv — 5600 rows

| Exact field | Inferred CSV type |
| --- | --- |
| calendar_date | str |
| forecast_units | float64 |
| beginning_inventory_units | int64 |
| beginning_backorders | int64 |
| scheduled_arrival_units | int64 |
| same_day_order_arrival_units | int64 |
| total_arrival_units | int64 |
| available_before_fulfillment | int64 |
| backorders_fulfilled | int64 |
| observed_sales_proxy_units | int64 |
| fulfilled_units | int64 |
| shortage_units | int64 |
| stockout_day | bool |
| ending_inventory_units | int64 |
| ending_backorders | int64 |
| ending_on_order_units | int64 |
| ordered_units | int64 |
| orders_placed | int64 |
| review_status | str |
| holding_cost | float64 |
| shortage_penalty | float64 |
| ordering_cost | float64 |
| costs_complete | bool |
| known_cost_subtotal | float64 |
| total_simulated_cost | float64 |
| scenario_id | str |
| policy | str |
| item_id | str |
| store_id | str |
| input_status | str |
| cost_unit | str |
| shortage_mode | str |
| date_key | int64 |
| forecast_origin_day_number | int64 |

### inventory_open_orders_end.csv — 0 rows

| Exact field | Inferred CSV type |
| --- | --- |
| scenario_id | object |
| policy | object |
| item_id | object |
| store_id | object |
| order_id | object |
| arrival_date | object |
| quantity | object |
| source | object |

### inventory_orders.csv — 420 rows

| Exact field | Inferred CSV type |
| --- | --- |
| order_id | str |
| order_date | str |
| arrival_date | str |
| quantity | int64 |
| source | str |
| scenario_id | str |
| policy | str |
| item_id | str |
| store_id | str |
| input_status | str |
| cost_unit | str |
| shortage_mode | str |

### inventory_policy_comparison.csv — 2 rows

| Exact field | Inferred CSV type |
| --- | --- |
| scenario_id | str |
| policy | str |
| input_status | str |
| cost_unit | str |
| shortage_mode | str |
| product_days | int64 |
| calendar_days | int64 |
| observed_sales_proxy_units | int64 |
| fulfilled_units | int64 |
| shortage_units | int64 |
| stockout_product_days | int64 |
| calendar_days_with_shortage | int64 |
| unit_fill_rate_pct | float64 |
| average_inventory_units_per_product_day | float64 |
| average_total_inventory_units | float64 |
| total_order_units | int64 |
| orders_placed | int64 |
| blocked_review_product_days | int64 |
| holding_cost | float64 |
| shortage_penalty | float64 |
| ordering_cost | float64 |
| total_simulated_cost | float64 |
| known_cost_subtotal | float64 |
| costs_complete | bool |
| initial_on_hand_units | int64 |
| initial_on_order_units | int64 |
| ending_inventory_units | int64 |
| ending_backorders | int64 |
| ending_on_order_units | int64 |

### inventory_policy_differences.csv — 10 rows

| Exact field | Inferred CSV type |
| --- | --- |
| scenario_id | str |
| metric | str |
| baseline | float64 |
| lightgbm | float64 |
| lightgbm_minus_baseline | float64 |
| interpretation | str |

### inventory_product_comparison.csv — 200 rows

| Exact field | Inferred CSV type |
| --- | --- |
| scenario_id | str |
| policy | str |
| item_id | str |
| store_id | str |
| input_status | str |
| cost_unit | str |
| shortage_mode | str |
| product_days | int64 |
| calendar_days | int64 |
| observed_sales_proxy_units | int64 |
| fulfilled_units | int64 |
| shortage_units | int64 |
| stockout_product_days | int64 |
| calendar_days_with_shortage | int64 |
| unit_fill_rate_pct | float64 |
| average_inventory_units_per_product_day | float64 |
| average_total_inventory_units | float64 |
| total_order_units | int64 |
| orders_placed | int64 |
| blocked_review_product_days | int64 |
| holding_cost | float64 |
| shortage_penalty | float64 |
| ordering_cost | float64 |
| total_simulated_cost | float64 |
| known_cost_subtotal | float64 |
| costs_complete | bool |
| initial_on_hand_units | int64 |
| initial_on_order_units | int64 |
| initial_backorders | int64 |
| initial_suggested_reorder_units | int64 |
| ending_inventory_units | int64 |
| ending_backorders | int64 |
| ending_on_order_units | int64 |

### inventory_recommendations.csv — 800 rows

| Exact field | Inferred CSV type |
| --- | --- |
| calendar_date | str |
| protection_days | int64 |
| forecast_days_available | int64 |
| on_hand_at_review | int64 |
| on_order_units | int64 |
| backorders_at_review | int64 |
| inventory_position | int64 |
| effective_inventory_position | int64 |
| late_on_order_units | int64 |
| safety_stock_units | int64 |
| status | str |
| forecast_protection_units | float64 |
| target_inventory_position | float64 |
| raw_reorder_units | float64 |
| suggested_reorder_units | int64 |
| warning | str |
| scenario_id | str |
| policy | str |
| item_id | str |
| store_id | str |
| input_status | str |
| cost_unit | str |
| shortage_mode | str |
| date_key | int64 |
