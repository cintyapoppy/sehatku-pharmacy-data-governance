-- =====================================================================
-- Q2a. Reconcile transaction headers vs line items
--
-- Rules
--   * Aggregate items FIRST, then join. Joining first and summing after
--     repeats total_amount once per item line (fan-out).
--   * FULL OUTER JOIN catches both orphan directions:
--       ORPHAN_TXN   = header without items
--       ORPHAN_ITEMS = items without header
--   * Tolerance: |difference| <= Rp 1 (rounding)
-- =====================================================================

-- 1) Every transaction that does not reconcile
WITH items AS (
    SELECT
        transaction_id,
        SUM(subtotal) AS items_total,
        COUNT(*)      AS item_lines
    FROM raw.transaction_items
    GROUP BY transaction_id
),
recon AS (
    SELECT
        COALESCE(t.transaction_id, i.transaction_id) AS transaction_id,
        t.channel,
        t.total_amount                  AS header_total,
        i.items_total,
        t.total_amount - i.items_total  AS difference,
        CASE
            WHEN t.transaction_id IS NULL THEN 'ORPHAN_ITEMS'
            WHEN i.transaction_id IS NULL THEN 'ORPHAN_TXN'
            WHEN ABS(t.total_amount - i.items_total) <= 1 THEN 'MATCH'
            ELSE 'MISMATCH'
        END AS flag
    FROM raw.transactions AS t
    FULL OUTER JOIN items AS i
        ON i.transaction_id = t.transaction_id
)
SELECT *
FROM recon
WHERE flag <> 'MATCH'
ORDER BY ABS(COALESCE(difference, 0)) DESC, transaction_id;

-- 2) Summary for Finance: how many transactions, how many rupiah
WITH items AS (
    SELECT
        transaction_id,
        SUM(subtotal) AS items_total
    FROM raw.transaction_items
    GROUP BY transaction_id
),
recon AS (
    SELECT
        t.total_amount,
        i.items_total,
        CASE
            WHEN t.transaction_id IS NULL THEN 'ORPHAN_ITEMS'
            WHEN i.transaction_id IS NULL THEN 'ORPHAN_TXN'
            WHEN ABS(t.total_amount - i.items_total) <= 1 THEN 'MATCH'
            ELSE 'MISMATCH'
        END AS flag
    FROM raw.transactions AS t
    FULL OUTER JOIN items AS i
        ON i.transaction_id = t.transaction_id
)
SELECT
    flag,
    COUNT(*) AS n_txn,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_txn,
    SUM(total_amount) AS sum_header_total,
    SUM(items_total)  AS sum_items_total,
    SUM(COALESCE(total_amount, 0) - COALESCE(items_total, 0))
        AS net_difference,
    SUM(ABS(COALESCE(total_amount, 0) - COALESCE(items_total, 0)))
        AS abs_difference
FROM recon
GROUP BY flag
ORDER BY n_txn DESC;
