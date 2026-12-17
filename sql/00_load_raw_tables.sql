-- =====================================================================
-- Load the raw SehatKu tables into PostgreSQL (14+)
-- Run from the repository root:
--   psql -d <your_db> -f sql/00_load_raw_tables.sql
-- =====================================================================

CREATE SCHEMA IF NOT EXISTS raw;
CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;   -- levenshtein()

DROP TABLE IF EXISTS raw.stores, raw.suppliers, raw.products,
    raw.customers, raw.transactions, raw.transaction_items,
    raw.inventory_daily;

CREATE TABLE raw.stores (
    store_id    VARCHAR(10),
    store_name  VARCHAR(100),
    city        VARCHAR(50),
    opened_date DATE
);

CREATE TABLE raw.suppliers (
    supplier_id   VARCHAR(10),
    supplier_name VARCHAR(100)
);

CREATE TABLE raw.products (
    product_id            VARCHAR(10),
    product_name          VARCHAR(150),
    category              VARCHAR(50),
    sub_category          VARCHAR(50),
    supplier_id           VARCHAR(10),
    unit_price            NUMERIC(14, 2),
    unit_of_measure       VARCHAR(10),
    shelf_life_days       INTEGER,
    requires_prescription BOOLEAN
);

CREATE TABLE raw.customers (
    customer_id       VARCHAR(12),
    full_name         VARCHAR(100),
    phone             VARCHAR(20),
    email             VARCHAR(100),
    city              VARCHAR(50),
    registration_date DATE,
    member_tier       VARCHAR(20)
);

CREATE TABLE raw.transactions (
    transaction_id VARCHAR(12),
    store_id       VARCHAR(10),
    customer_id    VARCHAR(12),
    transaction_ts TIMESTAMP,
    channel        VARCHAR(30),
    payment_method VARCHAR(20),
    total_amount   NUMERIC(14, 2)
);

CREATE TABLE raw.transaction_items (
    transaction_id VARCHAR(12),
    line_no        INTEGER,
    product_id     VARCHAR(10),
    quantity       INTEGER,
    unit_price     NUMERIC(14, 2),
    discount_pct   NUMERIC(5, 2),
    subtotal       NUMERIC(14, 2)
);

CREATE TABLE raw.inventory_daily (
    snapshot_date    DATE,
    store_id         VARCHAR(10),
    product_id       VARCHAR(10),
    opening_stock    NUMERIC(10, 2),
    received         NUMERIC(10, 2),
    sold             NUMERIC(10, 2),
    expired_writeoff NUMERIC(10, 2),
    closing_stock    NUMERIC(10, 2)
);

\copy raw.stores FROM 'data/raw/stores.csv' WITH (FORMAT csv, HEADER true)
\copy raw.suppliers FROM 'data/raw/suppliers.csv' WITH (FORMAT csv, HEADER true)
\copy raw.products FROM 'data/raw/products.csv' WITH (FORMAT csv, HEADER true)
\copy raw.customers FROM 'data/raw/customers.csv' WITH (FORMAT csv, HEADER true)
\copy raw.transactions FROM 'data/raw/transactions.csv' WITH (FORMAT csv, HEADER true)
\copy raw.transaction_items FROM 'data/raw/transaction_items.csv' WITH (FORMAT csv, HEADER true)
\copy raw.inventory_daily FROM 'data/raw/inventory_daily.csv' WITH (FORMAT csv, HEADER true)

SELECT 'transactions' AS table_name, COUNT(*) FROM raw.transactions
UNION ALL SELECT 'transaction_items', COUNT(*) FROM raw.transaction_items
UNION ALL SELECT 'inventory_daily', COUNT(*) FROM raw.inventory_daily
UNION ALL SELECT 'customers', COUNT(*) FROM raw.customers
UNION ALL SELECT 'products', COUNT(*) FROM raw.products;
