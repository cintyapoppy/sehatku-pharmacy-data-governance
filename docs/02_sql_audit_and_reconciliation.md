# Q2 — SQL Auditing & Reconciliation

All queries are in [`sql/`](../sql) and were tested on **PostgreSQL 16** with the data in `data/raw/`.

```bash
psql -d <your_db> -f sql/00_load_raw_tables.sql
psql -d <your_db> -f sql/01_reconcile_transactions.sql
psql -d <your_db> -f sql/02_inventory_consistency.sql
psql -d <your_db> -f sql/03_duplicate_customers.sql
```

## Q2a. Transaction headers vs line items

Key points in the query:

- Items are **aggregated first** (`SUM(subtotal) GROUP BY transaction_id`) and joined after. Joining first and summing later repeats the header total once per item line (fan-out).
- **FULL OUTER JOIN** so that headers without items (`ORPHAN_TXN`) and items without a header (`ORPHAN_ITEMS`) are both caught.
- Rounding tolerance: `ABS(difference) <= 1`.

**Result: 11,994 of 12,000 transactions match (99.94%).** 7 records need attention:

| transaction_id | Channel | Header total | Items total | Difference | Flag | Likely cause |
| --- | --- | --- | --- | --- | --- | --- |
| TRX00004322 | POS | 4,585,000 | 458,500 | +4,126,500 | MISMATCH | Header is exactly 10× the items: an extra zero typed at the till |
| TRX00000251 | POS | −18,500 | 137,200 | −155,700 | MISMATCH | A refund overwrote the original sale instead of being booked as its own transaction |
| TRX00000030, TRX00000135, TRX00000296 | Delivery Partner | +5,000 each | | +5,000 each | MISMATCH | Delivery fee added to the header but not stored as an item line |
| TRX00007777 | App | 536,600 | — | — | ORPHAN_TXN | Header saved, item lines lost (app sync failure) |
| TRX00099999 | — | — | 30,000 | — | ORPHAN_ITEMS | Item lines with no header (duplicated batch from the POS) |

Summary for Finance: mismatches add **+Rp 3,985,800 net** (Rp 4,297,200 absolute) to header revenue; the orphan header adds Rp 536,600 that cannot be traced to products.

## Q2b. Inventory balance consistency

`LAG()` over a window per `(store_id, product_id) ORDER BY snapshot_date`, with four flags:

| Flag | Rows | Interpretation |
| --- | --- | --- |
| BALANCE_MISMATCH (difference > 0.5) | **3** | The daily equation does not hold: one row where the day's sales were not deducted (closing too high by exactly the `sold` value), one closing of −10 that looks like a placeholder, and one closing of 999 that is a typo |
| NEGATIVE_CLOSING | **511** (0.8%) | The equation balances, but more units were sold than were in stock. Physically impossible: deliveries were not recorded, or sales were booked on the wrong SKU. Most frequent at APT011 (57), APT016 (53) and APT006 (51) |
| OPENING_NE_PREV_CLOSE (consecutive days only) | **2,159** (3.5%) | Today's opening differs from yesterday's closing. Stock counts overwrite the opening without an adjustment record, so shrinkage and corrections are invisible. This is the largest issue |
| DATE_GAP | **138** | 2 days missing (6–7 Dec 2025) for every product at APT007 and APT015; continuity cannot be verified there |

The carry-over check runs only on **consecutive days** (`prev_date = snapshot_date - 1`). When a day is missing, the comparison is not like-for-like, so those cases are reported separately as `DATE_GAP`.

## Q2c. Duplicate member detection

- **Phone normalisation:** digits only → drop leading `62` → drop leading `0`. `+628174338527`, `628174338527` and `0817-4338-527` all become the same key.
- `c1.customer_id < c2.customer_id`: each pair appears once, no self-matches.
- **Blocking** on city + first letter of the name keeps the self-join far below a full O(n²) comparison.
- `levenshtein()` from the `fuzzystrmatch` extension.

### Result

| Match type | Pairs | Confidence | Reading |
| --- | --- | --- | --- |
| PHONE | **2** | 1.00 | MBR000121 ↔ MBR000861 (Zainal Prasetyo) and MBR000403 ↔ MBR001334 (Agus Setiawan): same person, same city, phone written as `08…` vs `+62…`. Strong merge candidates |
| NAME_CITY, identical name | 12 | 0.60 | Same name and city but different phone and email: mostly **different people with common names** |
| NAME_CITY, 1–2 edits | 22 | 0.40–0.50 | Includes one real typo duplicate (MBR000078 `Oktavia Dwi Lestari` ↔ MBR001000 `oktevia dwi lestari`), but most differ by a whole middle name (`Sri` vs `Ari`, `Tri` vs `Adi`) and are different people |

**Lesson from the data.** Indonesian names often share first, middle and family names, and many middle names are only 1–2 letters apart. A naive "Levenshtein ≤ 2 in the same city" rule returns 34 candidates, and almost all are false positives. Therefore:

- **Phone is the primary matching key.** Phone matches go to the steward as merge candidates.
- **Name-only matches are never merged automatically.** They go to a low-priority review queue and need a second signal (same email, same phone history, or transactions at the same store with the same payment card) before a merge.

Confidence scheme: PHONE = 0.95 (1.00 when names also match). NAME_CITY = 0.60 for identical names, minus 0.10 per edit, because a shared name and city can be coincidence.
