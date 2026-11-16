-- Natural item/store identifiers are stable keys for this M5 snapshot.
CREATE TABLE dim_product (
    item_id VARCHAR PRIMARY KEY,
    dept_id VARCHAR NOT NULL,
    cat_id VARCHAR NOT NULL
);
CREATE TABLE dim_store (
    store_id VARCHAR PRIMARY KEY,
    state_id VARCHAR NOT NULL
);
CREATE TABLE dim_date (
    date_key INTEGER PRIMARY KEY,
    d VARCHAR UNIQUE NOT NULL,
    calendar_date DATE UNIQUE NOT NULL,
    wm_yr_wk INTEGER NOT NULL,
    year SMALLINT NOT NULL,
    month TINYINT NOT NULL,
    month_start DATE NOT NULL,
    iso_weekday TINYINT NOT NULL CHECK (iso_weekday BETWEEN 1 AND 7),
    weekday VARCHAR NOT NULL,
    source_wday TINYINT NOT NULL,
    event_name_1 VARCHAR, event_type_1 VARCHAR,
    event_name_2 VARCHAR, event_type_2 VARCHAR,
    snap_CA TINYINT NOT NULL, snap_TX TINYINT NOT NULL, snap_WI TINYINT NOT NULL
);
CREATE TABLE fact_sales (
    item_id VARCHAR REFERENCES dim_product(item_id),
    store_id VARCHAR REFERENCES dim_store(store_id),
    date_key INTEGER REFERENCES dim_date(date_key),
    units_sold BIGINT NOT NULL CHECK (units_sold >= 0),
    price_status VARCHAR NOT NULL,
    PRIMARY KEY (item_id, store_id, date_key)
);
-- A second fact at a different grain. Prices must never be summed across days.
CREATE TABLE fact_weekly_price (
    item_id VARCHAR REFERENCES dim_product(item_id),
    store_id VARCHAR REFERENCES dim_store(store_id),
    wm_yr_wk INTEGER NOT NULL,
    sell_price DECIMAL(12,2) CHECK (sell_price > 0),
    PRIMARY KEY (item_id, store_id, wm_yr_wk)
);
