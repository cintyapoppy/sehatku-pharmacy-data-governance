# Q3 — Data Governance Framework

## Q3a. RACI matrix

R = Responsible (does the work), A = Accountable (owns the decision; only one per activity), C = Consulted, I = Informed.

| Activity | Store Manager / Pharmacist in Charge | Data Engineer | DGQA Analyst | BI Analyst | CTO | IT Operations |
| --- | --- | --- | --- | --- | --- | --- |
| 1. Define DQ rules | C | C | **A/R** | C | I | I |
| 2. Implement DQ rules in the pipeline | I | R | **A** | I | I | C |
| 3. Approve schema changes | I | R | C | C | **A** | C |
| 4. Monitor daily DQ scores | I | I | **A/R** | C | I | I |
| 5. Handle data incidents | C | R | **A** | I | I | R |
| 6. Maintain the data catalog | C | R | **A/R** | C | I | I |
| 7. Enter correct operational data in POS / inventory | **A/R** | I | C | I | I | C |
| 8. Set data access policy and classification | I | C | R | I | **A** | R |

Why it is set up this way:

- **The DGQA Analyst is accountable for rules, monitoring, incidents and the catalog.** Today nobody "owns" data quality at SehatKu, so problems bounce between teams. One party must own it end to end, even when the technical fix is done by a data engineer.
- **The Data Engineer is Responsible, not Accountable, for implementing rules.** Engineers build the pipeline, but what counts as "correct" is decided by DGQA with the business. This stops rules being bent for technical convenience.
- **The CTO is accountable for schema changes and access policy.** Both affect Finance, BI, pharmacy operations and compliance, so the decision sits with someone who has authority across functions.
- **The Store Manager / Pharmacist in Charge is accountable for operational input.** Negative stock and broken opening balances (Q2b) start in the stores. Without accountability at the source, DGQA only keeps cleaning up downstream.
- **IT Operations is Responsible during incidents.** Many incidents come from infrastructure (POS offline, failed jobs), as the missing snapshot days at APT007 and APT015 show.

## Q3b. Data catalog entry — `raw.products`

**Table:** `raw.products` (Product Master)
**Description:** master list of every SKU sold in SehatKu's 20 pharmacies, its app and delivery partners. One row = one SKU.
**Business purpose:** single source of truth for selling price, category (for category reports and promotions), prescription status (what may be sold without a prescription), supplier (for reordering) and shelf life (for expiry planning).

| Column | Business definition | Rule / domain | Sensitivity |
| --- | --- | --- | --- |
| product_id | Internal SKU code used by POS, inventory and sales; never changes once created | `SKU` + 5 digits, unique, NOT NULL | Internal |
| product_name | Name on the receipt and in the app | No leading/trailing/double spaces; not all lower case; unique after normalisation | Public |
| category | Main product group for reporting and promotions | ∈ {OTC, Limited OTC, Prescription, Vitamins & Supplements, Medical Devices, Personal Care, Mother & Baby} | Public |
| sub_category | More detailed group (e.g. Antibiotic) | Must exist in the sub-category reference for its category | Public |
| supplier_id | Main supplier used for reordering | FK to `raw.suppliers` | Internal |
| unit_price | Current list price per unit, in rupiah, before discount | > 0, NOT NULL, within 10× of its category median | Internal (shown publicly, but price history and strategy are internal) |
| unit_of_measure | Selling unit; defines what `quantity` means in sales | ∈ {STRIP, BOTTLE, PCS, TUBE, BOX} | Public |
| shelf_life_days | Expected shelf life from receipt, used for expiry planning | 30–1,825 days | Internal |
| requires_prescription | Product can only be sold with a doctor's prescription | Boolean, NOT NULL; **must be True when category = Prescription** | Public (regulatory) |

- **Classification:** Internal. No personal data, but pricing and supplier terms are commercially sensitive. (Compare `raw.customers` = **Confidential**, because names, phones and emails are personal data under UU PDP.)
- **Data Owner:** Head of Merchandising & Category Management (prices, categories, suppliers). The **Head of Pharmacy Operations** co-approves any change to `requires_prescription`.
- **Data Steward:** DGQA Analyst (rules and quality), supported by category managers for content checks.
- **Technical Custodian:** Data Engineer.
- **Upstream:** ERP / merchandising system (new SKUs, price changes) → ingestion pipeline with rules R1–R2 → `raw.products`. Reference: `raw.suppliers`.
- **Downstream:** POS (till price and prescription prompt), app and delivery-partner catalogues, `raw.transaction_items` and `raw.inventory_daily` (FK `product_id`), BI dashboards (sales by category, margin, expiry write-offs), Finance (stock valuation).
- **Refresh:** daily batch at 02:00 plus on-demand price updates.

### Data quality SLA

| Dimension | Target | Related rule |
| --- | --- | --- |
| Completeness | Required columns 100% filled; > 99.5% overall | R1 |
| Uniqueness | `product_id` 100% unique; normalised names ≥ 99.9% unique | — |
| Validity | Valid category 100%; `unit_price` > 0 for 100% | R1, R2 |
| Consistency | Prescription flag matches category 100%; every `product_id` in sales/inventory exists in master 100% | R2 |
| Accuracy | Price outliers ≤ 0.5%, each reviewed by the category manager | R1 |
| Timeliness | Price changes visible within 24 hours; daily job finished before 05:00 | — |

An SLA breach automatically opens an incident (Q3c). Scores come from `dq_profiler.py`.

## Q3c. Data incident management

| Stage | Owner | Actions | SLA |
| --- | --- | --- | --- |
| 1. Detection | Automated (scheduled DQ checks and Q2 reconciliation); also reports from BI, Finance or stores | Checks run after each load. A FAIL or SLA breach creates a ticket automatically (Jira / ServiceNow) with the check, record count and sample rows. Manual reports come through a form or the `#data-incident` channel | Detected ≤ 1 hour after the job finishes |
| 2. Triage | DGQA Analyst | Confirm it is not a false positive. Set severity: **P1** = money, external reporting, personal data or regulatory exposure (revenue mismatch, wrong prescription flag); **P2** = disrupts operations (negative stock); **P3** = cosmetic (extra spaces). Assign an owner, mark affected dashboards "data under investigation", inform stakeholders | P1 ≤ 1 h, P2 ≤ 4 h, P3 ≤ 1 business day |
| 3. Investigation | Data Engineer + DGQA, with IT Ops or the store as needed | Trace lineage upstream: source system, ingestion or transformation? Size the impact (transactions, rupiah, stores). Find the root cause, e.g. for TRX00000030 (+Rp 5,000) check whether delivery fees are stored on the header only | P1 ≤ 1 day, P2 ≤ 3 days, P3 ≤ 1 week |
| 4. Resolution | Data Engineer (data and pipeline fix); business owner approves corrections | Correct data with an audit trail (no silent overwrite). Fix the cause (new ingestion rule, store SOP). Re-run the DQ checks to verify. Tell stakeholders the incident is closed | P1 ≤ 2 days, P2 ≤ 5 days, P3 ≤ 2 weeks |
| 5. Post-mortem | DGQA Analyst (facilitator), all involved; summary to CTO | For P1/P2: blameless post-mortem (timeline, root cause, impact, fixes). Add new checks to the profiler or ingestion rules, update catalog and SLA, track monthly incident trends | ≤ 5 business days after resolution |

**Worked example from Q2.** The daily reconciliation finds 5 mismatches worth +Rp 3.99M → DGQA sets **P1** because Finance revenue is affected → the Data Engineer finds a till typo (×10), a refund that overwrote a sale, and delivery fees stored only on the header → fixes: refunds become separate transactions, delivery fees become a `DELIVERY_FEE` item line, and the POS asks for confirmation above Rp 2M → the post-mortem adds the ingestion rule "`total_amount` = SUM(items) ± Rp 1, otherwise quarantine".
