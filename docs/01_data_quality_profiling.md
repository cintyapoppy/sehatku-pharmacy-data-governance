# Q1 — Data Quality Profiling

## Q1a. What is wrong with the original script

The team's existing check is [`src/naive_dq_check.py`](../src/naive_dq_check.py). On the SehatKu data it reports **0 duplicate rows** in both tables and only a few NULLs, which suggests the data is almost clean. The full profiler (Q1b) finds **19 failed checks out of 40**.

Why the script misses so much:

1. **Only 2 of 6 dimensions.** It looks at completeness (NULLs) and uniqueness (identical rows). Category typos, zero or missing prices, shelf life of 0 or 7,300 days, future registration dates and mixed phone formats are never checked.
2. **`duplicated()` on whole rows** only catches rows that are 100% identical. Real duplicates at SehatKu have **different IDs**: a member registered twice with `0817…` and `+62817…`, or a product re-entered as `sehatku paracetamol 500mg  ` under a new SKU. All of them pass.
3. **No normalisation before checking.** `SehatKu Paracetamol 500mg` and `sehatku paracetamol 500mg  ` are treated as different; so are `0817…` and `+62817…`.
4. **NULL is not the same as empty.** Blank strings, spaces and `0` prices are not counted as missing.
5. **`pd.read_csv` without `dtype`.** When a phone column holds only digits, pandas reads it as an integer and the leading `0` disappears, so the data is damaged the moment it is loaded.
6. **Unstructured output.** It only prints. There is no dimension, table, column, failed count, threshold or PASS/FAIL, so results cannot be tracked day to day or fed into a dashboard.
7. **Hard-coded and not modular.** No functions, no reference domains (valid categories, tiers), no adjustable reference date.

### The six dimensions in SehatKu's context

| Dimension | Meaning | Example at SehatKu |
| --- | --- | --- |
| Completeness | Required fields are filled | `unit_price` NULL on SKU00048 means the product cannot be sold or costed. `email` is optional, so up to 15% empty is tolerated |
| Uniqueness | One real-world entity = one record | One SKU per product; one phone number per member, otherwise loyalty points split across two accounts |
| Validity | Values follow the allowed format and domain | `category` must be in the category master (`OTc` and `Vitamns & Supplements` are not); `member_tier` in REGULAR–PLATINUM; `unit_price` > 0 |
| Consistency | Values agree across rows, columns and tables | One phone format; no stray spaces in names; a **Prescription** product must have `requires_prescription = True`; every `product_id` in sales exists in the master |
| Accuracy | Values reflect reality / make business sense | Registration not in the future; shelf life not 0 or 20 years; a Rp 3.9M strip of antibiotics is 55× the Prescription median (Rp 70,000) |
| Timeliness | Data is recent and arrives on time | Every product has a stock snapshot in the last 7 days; new members keep registering (if they stop, a feed is broken) |

## Q1b. A comprehensive profiler

[`src/dq_profiler.py`](../src/dq_profiler.py):

- `DQReport.add()` turns every check into one row: `dimension, table, column, check_description, failed_rows, total_rows, fail_pct, threshold_pct, result`.
- Each check has a **threshold** (e.g. empty email tolerated up to 15%), so PASS does not always require zero errors.
- Reference domains (categories, units, tiers, cities, shelf-life range) are constants at the top of the file; in production they come from the data catalog (Q3b).
- Phone numbers are read as text and normalised with `normalize_phone()` before checking.
- The reference date is set with `--as-of`, so results are reproducible.
- `summarize()` produces a **DQ score per table × dimension** (% of checks passing), ready for a dashboard.

```bash
python src/dq_profiler.py data/raw --as-of 2025-12-31
```

### Findings

| Table | Dimension | Finding |
| --- | --- | --- |
| products | Completeness | 1 product without a price (SKU00048) |
| products | Uniqueness | SKU00001 and SKU00069 are the same product (`SehatKu Paracetamol 500mg` vs `sehatku paracetamol 500mg  `) |
| products | Validity | 2 categories not in the master (`OTc`, `Vitamns & Supplements`); 1 unit `BTL` instead of `BOTTLE`; 2 prices ≤ 0 or NULL (SKU00012 = 0, SKU00048 = NULL) |
| products | Consistency | 2 names with extra spaces, 2 all-lower-case names; **3 prescription flags wrong**: SKU00022 and SKU00027 are Prescription drugs flagged as not needing a prescription, SKU00003 (OTC) flagged as prescription-only |
| products | Accuracy | Shelf life 7,300 days (SKU00051) and 0 days (SKU00061); 1 extreme price (SKU00023 at Rp 3,875,000, 55× the category median) |
| customers | Completeness | 1 member without a name (MBR000702); 140 empty emails (9.3%, within tolerance) |
| customers | Uniqueness | 4 records (2 pairs) share a phone number after normalisation |
| customers | Validity | 2 invalid tiers (`GOLDEN`, `silver`); 2 invalid emails |
| customers | Consistency | **722 of 1,500 phones (48.1%) not in the standard `08…` format**; 1 city typo (`Surabaja`) |
| customers | Accuracy | 1 registration in the future (MBR000011 → 2027-03-01); 1 before the program started (MBR000012 → 2015-05-20) |
| customers | Timeliness | Last valid registration 2025-06-28, while sales continue to 2025-12-31 (**186-day gap**): the member registration feed has likely stopped |

DQ score (% of checks passing):

| Table | Completeness | Uniqueness | Validity | Consistency | Accuracy | Timeliness |
| --- | --- | --- | --- | --- | --- | --- |
| customers | 86 | 67 | 50 | 0 | 0 | 0 |
| products | 88 | 50 | 25 | 25 | 0 | 100 |

## Q1c. Three data quality rules at ingestion

| Rule | Columns | Validation logic | On failure |
| --- | --- | --- | --- |
| **R1 — Valid product price** | `products.unit_price` | `unit_price IS NOT NULL AND unit_price > 0 AND unit_price < 10 × category median` | **Quarantine**: record goes to `quarantine.products` with the failure reason, not to the master; Merchandising is notified. A price cannot be guessed, and a price of 0 that passes makes the item free at the till. |
| **R2 — Category and prescription status** | `products.category`, `products.requires_prescription` | `TRIM(category)` must exist in `ref.category`. If not, look for a close match (case-insensitive, Levenshtein ≤ 2). `requires_prescription` must be `True` when category = Prescription. | Category: **fix-and-load** if exactly one candidate (`OTc` → `OTC`, `Vitamns…` → `Vitamins…`), original kept in `category_raw`; no candidate → quarantine. Prescription flag mismatch: **quarantine and notify the pharmacist in charge**, because selling a prescription-only drug without a prescription is a regulatory breach; this is never auto-fixed. |
| **R3 — Member phone and registration date** | `customers.phone`, `customers.registration_date` | Normalise phone to `08` + 8–11 digits. Reject when `registration_date > CURRENT_DATE` or `< 2019-01-01`. Check whether the normalised phone already exists. | Phone format: **fix-and-load** (keep original). Impossible date: **reject** back to the source system (it cannot be guessed). Phone already exists: **quarantine** for a merge decision by the data steward, instead of creating a second member. |

These three rules also define the data quality SLA in the data catalog (Q3b).
