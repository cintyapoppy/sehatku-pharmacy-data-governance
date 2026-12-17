-- =====================================================================
-- Q2b. Inventory balance consistency (per store x product x day)
--
--   BALANCE_MISMATCH       closing <> opening + received - sold
--                          - expired_writeoff   (tolerance 0.5)
--   NEGATIVE_CLOSING       closing_stock < 0 (physically impossible)
--   OPENING_NE_PREV_CLOSE  today's opening <> yesterday's closing,
--                          only checked when the days are consecutive
--   DATE_GAP               a day is missing for that store x product
-- =====================================================================

-- 1) Detail of every flagged row
WITH inv AS (
    SELECT
        d.*,
        opening_stock + received - sold - expired_writeoff
            AS expected_closing,
        LAG(closing_stock) OVER w AS prev_closing,
        LAG(snapshot_date) OVER w AS prev_date
    FROM raw.inventory_daily AS d
    WINDOW w AS (
        PARTITION BY store_id, product_id
        ORDER BY snapshot_date
    )
),
flags AS (
    SELECT
        snapshot_date,
        store_id,
        product_id,
        opening_stock,
        received,
        sold,
        expired_writeoff,
        closing_stock,
        expected_closing,
        closing_stock - expected_closing AS balance_diff,
        prev_date,
        prev_closing,
        ABS(closing_stock - expected_closing) > 0.5 AS f_balance,
        closing_stock < 0                            AS f_negative,
        (prev_date = snapshot_date - 1
         AND ABS(opening_stock - prev_closing) > 0.5) AS f_carryover,
        (prev_date IS NOT NULL
         AND snapshot_date - prev_date > 1)           AS f_gap
    FROM inv
)
SELECT
    *,
    CONCAT_WS(', ',
        CASE WHEN f_balance   THEN 'BALANCE_MISMATCH' END,
        CASE WHEN f_negative  THEN 'NEGATIVE_CLOSING' END,
        CASE WHEN f_carryover THEN 'OPENING_NE_PREV_CLOSE' END,
        CASE WHEN f_gap       THEN 'DATE_GAP' END
    ) AS issues
FROM flags
WHERE f_balance OR f_negative OR f_carryover OR f_gap
ORDER BY store_id, product_id, snapshot_date;

-- 2) Summary per issue type
WITH inv AS (
    SELECT
        d.*,
        LAG(closing_stock) OVER w AS prev_closing,
        LAG(snapshot_date) OVER w AS prev_date
    FROM raw.inventory_daily AS d
    WINDOW w AS (
        PARTITION BY store_id, product_id
        ORDER BY snapshot_date
    )
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE ABS(closing_stock
            - (opening_stock + received - sold - expired_writeoff)) > 0.5
    ) AS balance_mismatch,
    COUNT(*) FILTER (WHERE closing_stock < 0) AS negative_closing,
    COUNT(*) FILTER (
        WHERE prev_date = snapshot_date - 1
          AND ABS(opening_stock - prev_closing) > 0.5
    ) AS opening_ne_prev_close,
    COUNT(*) FILTER (WHERE snapshot_date - prev_date > 1) AS date_gaps
FROM inv;

-- 3) Where do negative closings happen? (top stores)
SELECT
    store_id,
    COUNT(*) AS negative_rows
FROM raw.inventory_daily
WHERE closing_stock < 0
GROUP BY store_id
ORDER BY negative_rows DESC, store_id
LIMIT 5;
