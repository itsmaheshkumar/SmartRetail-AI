# SQL analytics: observed training-subset results

Generated UTC: 2026-11-14T17:59:17.350717+00:00

Scope: the processed training Parquet only, d_1 through d_1913. No holdout file is read.
This is the historically selected subset, not all M5 products or all stores.
Estimated historical gross sales value = daily units × recorded weekly listed price, only where price exists. It is not profit, net sales, or a transaction receipt. Amounts use source price currency units; currency provenance is not independently verified.

## Totals and coverage

| item_store_days | calendar_days | products | stores | first_date | last_date | total_units | priced_units | unpriced_units | estimated_gross_sales_value | unpriced_rows | priced_rows | price_row_coverage_pct | price_unit_coverage_pct |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 191300 | 1913 | 100 | 1 | 2011-01-29 | 2016-04-24 | 2383118 | 2383118 | 0 | 4279610.52 | 8981 | 182319 | 95.31 | 100.00 |

Price row coverage and unit coverage differ: unpriced zero-sales days still reduce row coverage. All-unpriced groups have NULL estimated value, including groups with zero units. No missing value is filled.

## Category contribution

| cat_id | total_units | unit_share_pct | estimated_gross_sales_value | priced_value_share_pct | unpriced_rows | unpriced_units |
| --- | --- | --- | --- | --- | --- | --- |
| FOODS | 2137550 | 89.70 | 4062602.54 | 94.93 | 8351 | 0 |
| HOBBIES | 205431 | 8.62 | 101814.11 | 2.38 | 119 | 0 |
| HOUSEHOLD | 40137 | 1.68 | 115193.87 | 2.69 | 511 | 0 |

## Top products by units

| store_id | item_id | total_units | estimated_gross_sales_value | unpriced_rows |
| --- | --- | --- | --- | --- |
| CA_1 | FOODS_3_090 | 127203 | 172614.54 | 0 |
| CA_1 | FOODS_3_586 | 87691 | 139590.18 | 0 |
| CA_1 | FOODS_3_252 | 74971 | 114033.58 | 0 |
| CA_1 | FOODS_3_120 | 61899 | 308257.02 | 364 |
| CA_1 | FOODS_3_714 | 54080 | 82085.40 | 0 |
| CA_1 | FOODS_3_587 | 51717 | 131022.76 | 0 |
| CA_1 | FOODS_3_808 | 46094 | 46105.82 | 0 |
| CA_1 | FOODS_2_197 | 40698 | 130959.66 | 0 |
| CA_1 | FOODS_3_080 | 39145 | 62047.30 | 0 |
| CA_1 | FOODS_3_555 | 37871 | 60315.68 | 0 |

## Bottom products within the selected subset

| store_id | item_id | total_units | estimated_gross_sales_value | unpriced_rows |
| --- | --- | --- | --- | --- |
| CA_1 | HOBBIES_1_189 | 12319 | 5840.52 | 0 |
| CA_1 | FOODS_2_021 | 12358 | 10070.70 | 0 |
| CA_1 | FOODS_3_547 | 12359 | 2478.10 | 14 |
| CA_1 | FOODS_3_313 | 12490 | 22759.26 | 35 |
| CA_1 | FOODS_1_043 | 12617 | 23065.74 | 336 |
| CA_1 | HOUSEHOLD_1_535 | 12693 | 88470.21 | 14 |
| CA_1 | FOODS_3_752 | 12702 | 2554.00 | 7 |
| CA_1 | FOODS_3_511 | 12799 | 85265.02 | 238 |
| CA_1 | HOUSEHOLD_1_334 | 12840 | 12557.78 | 497 |
| CA_1 | HOBBIES_1_295 | 12894 | 6083.46 | 0 |

## Largest complete-month unit increases and decreases

Only adjacent complete months qualify. Partial first/last months and zero prior units give NULL growth. Value growth additionally requires full price-row coverage in both months.

| store_id | month_start | total_units | previous_units | units_mom_pct | estimated_value_mom_pct |
| --- | --- | --- | --- | --- | --- |
| CA_1 | 2011-10-01 | 38589 | 29340 | 31.52 | NULL |
| CA_1 | 2014-03-01 | 37324 | 32557 | 14.64 | 15.87 |
| CA_1 | 2015-05-01 | 36877 | 32576 | 13.20 | 20.58 |

| store_id | month_start | total_units | previous_units | units_mom_pct | estimated_value_mom_pct |
| --- | --- | --- | --- | --- | --- |
| CA_1 | 2015-11-01 | 30459 | 37808 | -19.44 | -17.14 |
| CA_1 | 2013-10-01 | 40860 | 50072 | -18.40 | -7.58 |
| CA_1 | 2015-02-01 | 31117 | 37396 | -16.79 | -18.67 |

## Weekday patterns

| store_id | weekday | observed_calendar_days | total_units | average_store_units_per_weekday | unpriced_rows |
| --- | --- | --- | --- | --- | --- |
| CA_1 | Sunday | 274 | 442116 | 1,613.56 | 1283 |
| CA_1 | Saturday | 274 | 430845 | 1,572.43 | 1283 |
| CA_1 | Friday | 273 | 341498 | 1,250.91 | 1283 |
| CA_1 | Monday | 273 | 319155 | 1,169.07 | 1283 |
| CA_1 | Tuesday | 273 | 287915 | 1,054.63 | 1283 |
| CA_1 | Thursday | 273 | 281847 | 1,032.41 | 1283 |
| CA_1 | Wednesday | 273 | 279742 | 1,024.70 | 1283 |

Daily averages normalize different counts of weekdays; they are for the selected store assortment, not per product or a causal weekday effect.

## Highest relative daily-unit variability

| store_id | item_id | average_daily_units | daily_units_stddev | coefficient_of_variation | unpriced_rows |
| --- | --- | --- | --- | --- | --- |
| CA_1 | HOBBIES_1_278 | 6.95 | 12.64 | 1.82 | 0 |
| CA_1 | FOODS_3_785 | 13.39 | 23.90 | 1.78 | 0 |
| CA_1 | FOODS_3_511 | 6.69 | 9.56 | 1.43 | 238 |
| CA_1 | HOBBIES_1_268 | 9.88 | 13.90 | 1.41 | 0 |
| CA_1 | HOBBIES_1_370 | 7.61 | 10.68 | 1.40 | 0 |
| CA_1 | FOODS_3_030 | 9.00 | 12.44 | 1.38 | 0 |
| CA_1 | FOODS_3_313 | 6.53 | 8.98 | 1.38 | 35 |
| CA_1 | HOBBIES_1_048 | 7.25 | 9.69 | 1.34 | 119 |
| CA_1 | FOODS_3_752 | 6.64 | 8.79 | 1.32 | 7 |
| CA_1 | FOODS_3_711 | 8.41 | 11.13 | 1.32 | 0 |

CV uses population standard deviation divided by mean daily units, retaining zero-sales days. Zero means yield NULL. CV is descriptive, not forecast accuracy or proof of inventory risk. Coverage and product lifetime can affect it.

## Validation

Passed 28 source/reconciliation SQL checks. Every exported CSV and Parquet was read back and compared with EXCEPT ALL in both directions (including duplicate multiplicity).

Database primary keys, foreign keys, and checks enforce dimension relationships and daily/weekly grains. Weekly price conflicts, mixed null/value weeks, and inconsistent dimension attributes fail before aggregation. The weekly price table represents only weeks observed in the training file, including null-price weeks.

Training source SHA-256: `d52d4e2664eb629c09fda81aa3e8ccd1acf82036c0253bfef6290d6667ff8f4b`. The input hash was unchanged after the run. The export manifest records table schemas, counts, and file hashes.

Historical comparisons describe association only. Later forecasting must use only information available at each origin; the descriptive warehouse and audit flags are not a training feature set.
