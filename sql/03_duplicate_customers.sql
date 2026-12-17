-- =====================================================================
-- Q2c. Duplicate member detection
--
-- PHONE      same number after normalisation
--            (digits only -> drop leading 62 -> drop leading 0)
--            confidence 0.95, or 1.00 when the names also match
-- NAME_CITY  same city AND similar name:
--            identical after LOWER + TRIM + collapse spaces -> 0.60
--            Levenshtein 1-2 (names >= 8 chars)             -> 0.60 - 0.10/edit
--            Lower than PHONE because common names repeat by chance.
--
-- c1.customer_id < c2.customer_id: each pair once, no self-match.
-- Blocking on city + first letter avoids a full O(n^2) self-join.
-- Needs: CREATE EXTENSION IF NOT EXISTS fuzzystrmatch;
-- =====================================================================

WITH c AS (
    SELECT
        customer_id,
        full_name,
        phone,
        email,
        city,
        LTRIM(
            REGEXP_REPLACE(
                REGEXP_REPLACE(phone, '\D', '', 'g'),
                '^62', ''
            ),
            '0'
        ) AS phone_norm,
        LOWER(TRIM(
            REGEXP_REPLACE(full_name, '\s+', ' ', 'g')
        )) AS name_norm,
        LOWER(TRIM(city)) AS city_norm
    FROM raw.customers
    WHERE full_name IS NOT NULL
),
phone_pairs AS (
    SELECT
        c1.customer_id AS customer_id_1,
        c2.customer_id AS customer_id_2,
        'PHONE'        AS match_type,
        CASE
            WHEN c1.name_norm = c2.name_norm THEN 1.00
            ELSE 0.95
        END AS confidence
    FROM c AS c1
    JOIN c AS c2
        ON c1.phone_norm = c2.phone_norm
       AND c1.customer_id < c2.customer_id
    WHERE c1.phone_norm <> ''
),
name_city_pairs AS (
    SELECT
        c1.customer_id AS customer_id_1,
        c2.customer_id AS customer_id_2,
        'NAME_CITY'    AS match_type,
        ROUND(
            0.60 - 0.10 * levenshtein(c1.name_norm, c2.name_norm),
            2
        ) AS confidence
    FROM c AS c1
    JOIN c AS c2
        ON c1.city_norm = c2.city_norm
       AND LEFT(c1.name_norm, 1) = LEFT(c2.name_norm, 1)
       AND c1.customer_id < c2.customer_id
    WHERE c1.phone_norm <> c2.phone_norm   -- PHONE pairs already found
      AND (
            c1.name_norm = c2.name_norm
         OR (
                levenshtein(c1.name_norm, c2.name_norm) <= 2
            AND LEAST(LENGTH(c1.name_norm),
                      LENGTH(c2.name_norm)) >= 8
            )
      )
)
SELECT
    p.match_type,
    p.confidence,
    p.customer_id_1,
    p.customer_id_2,
    c1.full_name AS name_1,
    c2.full_name AS name_2,
    c1.phone     AS phone_1,
    c2.phone     AS phone_2,
    c1.city      AS city
FROM (
    SELECT * FROM phone_pairs
    UNION ALL
    SELECT * FROM name_city_pairs
) AS p
JOIN raw.customers AS c1 ON c1.customer_id = p.customer_id_1
JOIN raw.customers AS c2 ON c2.customer_id = p.customer_id_2
ORDER BY p.confidence DESC, p.match_type, p.customer_id_1;

-- Summary by match type
WITH c AS (
    SELECT
        customer_id,
        LTRIM(REGEXP_REPLACE(REGEXP_REPLACE(
            phone, '\D', '', 'g'), '^62', ''), '0') AS phone_norm
    FROM raw.customers
)
SELECT
    'PHONE' AS match_type,
    COUNT(*) AS pairs
FROM c AS c1
JOIN c AS c2
    ON c1.phone_norm = c2.phone_norm
   AND c1.customer_id < c2.customer_id;
