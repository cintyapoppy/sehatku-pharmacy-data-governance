"""
SehatKu Pharmacy - Data Quality Profiler
========================================
Runs checks on six data quality dimensions (Completeness, Uniqueness,
Validity, Consistency, Accuracy, Timeliness) for the products and
customers tables, and writes a structured report:

    one row per check -> dimension, table, column, check_description,
    failed_rows, total_rows, fail_pct, threshold_pct, result (PASS/FAIL)

plus a score per table x dimension (% of checks that PASS).

Usage
-----
    python src/dq_profiler.py data/raw --as-of 2025-12-31
"""

import argparse
from datetime import date
from pathlib import Path
import re

import pandas as pd

# --------------------------------------------------------------------
# Reference domains (in production: read from the data catalog)
# --------------------------------------------------------------------
VALID_CATEGORIES = {
    "OTC", "Limited OTC", "Prescription", "Vitamins & Supplements",
    "Medical Devices", "Personal Care", "Mother & Baby",
}
VALID_UOM = {"STRIP", "BOTTLE", "PCS", "TUBE", "BOX"}
VALID_TIERS = {"REGULAR", "SILVER", "GOLD", "PLATINUM"}
VALID_CITIES = {"Surabaya", "Sidoarjo", "Gresik", "Malang", "Mojokerto"}
SHELF_LIFE_RANGE = (30, 1825)            # days
PROGRAM_START = pd.Timestamp("2019-01-01")  # loyalty program launch
PHONE_CANONICAL = re.compile(r"^08\d{8,11}$")
EMAIL_PATTERN = re.compile(r"^[\w.+-]+@[\w-]+(\.[\w-]+)*\.[A-Za-z]{2,}$")
DIMENSIONS = ["Completeness", "Uniqueness", "Validity",
              "Consistency", "Accuracy", "Timeliness"]


# --------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------
def normalize_phone(s: pd.Series) -> pd.Series:
    """'+62812...', '62812...', '0812-...' -> '0812...' (digits only)."""
    digits = s.astype("string").str.replace(r"\D", "", regex=True)
    digits = digits.str.replace(r"^62", "", regex=True).str.lstrip("0")
    return ("0" + digits).where(digits.str.len() > 0)


def is_blank(s: pd.Series) -> pd.Series:
    return s.isna() | (s.astype("string").str.strip() == "")


class DQReport:
    def __init__(self):
        self.rows = []

    def add(self, dimension, table, column, description,
            n_fail, n_total, threshold=0.0):
        """threshold = max share of failing rows still tolerated."""
        rate = n_fail / n_total if n_total else 0.0
        self.rows.append({
            "dimension": dimension,
            "table": table,
            "column": column,
            "check_description": description,
            "failed_rows": int(n_fail),
            "total_rows": int(n_total),
            "fail_pct": round(rate * 100, 2),
            "threshold_pct": round(threshold * 100, 2),
            "result": "PASS" if rate <= threshold else "FAIL",
        })

    def to_frame(self) -> pd.DataFrame:
        df = pd.DataFrame(self.rows)
        df["dimension"] = pd.Categorical(
            df["dimension"], DIMENSIONS, ordered=True)
        return df.sort_values(["table", "dimension"]).reset_index(drop=True)


# --------------------------------------------------------------------
# Products
# --------------------------------------------------------------------
def profile_products(p, r, inventory=None, items=None):
    t, n = "products", len(p)

    # 1. COMPLETENESS
    for col in ["product_id", "product_name", "category", "supplier_id",
                "unit_price", "unit_of_measure", "shelf_life_days",
                "requires_prescription"]:
        r.add("Completeness", t, col, f"{col} is not NULL/blank",
              is_blank(p[col]).sum(), n)

    # 2. UNIQUENESS
    r.add("Uniqueness", t, "product_id", "product_id is unique (PK)",
          p["product_id"].duplicated(keep=False).sum(), n)
    name_norm = (p["product_name"].str.lower()
                 .str.replace(r"\s+", " ", regex=True).str.strip())
    r.add("Uniqueness", t, "product_name",
          "product_name unique after LOWER + TRIM + collapse spaces",
          name_norm.duplicated(keep=False).sum(), n)

    # 3. VALIDITY
    r.add("Validity", t, "category", "category in the category master",
          (~p["category"].isin(VALID_CATEGORIES)).sum(), n)
    r.add("Validity", t, "unit_of_measure",
          f"unit_of_measure in {sorted(VALID_UOM)}",
          (~p["unit_of_measure"].isin(VALID_UOM)).sum(), n)
    r.add("Validity", t, "product_id", "product_id = 'SKU' + 5 digits",
          (~p["product_id"].astype("string")
           .str.fullmatch(r"SKU\d{5}").fillna(False)).sum(), n)
    r.add("Validity", t, "unit_price", "unit_price > 0 (NULL fails)",
          (~(p["unit_price"] > 0)).sum(), n)

    # 4. CONSISTENCY
    r.add("Consistency", t, "product_name",
          "no leading/trailing/double spaces",
          (p["product_name"] != p["product_name"].str.strip()
           .str.replace(r"\s+", " ", regex=True)).sum(), n)
    r.add("Consistency", t, "product_name",
          "product_name is not all lower case",
          (p["product_name"] == p["product_name"].str.lower()).sum(), n)
    rx_flag = p["requires_prescription"].astype(str).str.lower() == "true"
    rx_cat = p["category"].str.strip().str.lower() == "prescription"
    r.add("Consistency", t, "requires_prescription, category",
          "requires_prescription = True <=> category = Prescription",
          (rx_flag != rx_cat).sum(), n)
    if items is not None:
        orphan = ~items["product_id"].drop_duplicates().isin(p["product_id"])
        r.add("Consistency", t, "product_id",
              "every product_id in transaction_items exists in products",
              orphan.sum(), len(orphan))

    # 5. ACCURACY
    lo, hi = SHELF_LIFE_RANGE
    r.add("Accuracy", t, "shelf_life_days",
          f"shelf_life_days between {lo} and {hi}",
          (~p["shelf_life_days"].between(lo, hi)).sum(), n)
    priced = p[(p["unit_price"] > 0) & p["category"].isin(VALID_CATEGORIES)]
    med = priced.groupby("category")["unit_price"].transform("median")
    outlier = (priced["unit_price"] > med * 10) | (
        priced["unit_price"] < med / 10)
    r.add("Accuracy", t, "unit_price",
          "unit_price within 1/10x - 10x of its category median",
          outlier.sum(), n)

    # 6. TIMELINESS (products have no date: use inventory activity)
    if inventory is not None:
        d = pd.to_datetime(inventory["snapshot_date"])
        last = d.max()
        recent = set(inventory.loc[d >= last - pd.Timedelta(days=7),
                                   "product_id"])
        r.add("Timeliness", t, "product_id",
              f"product has an inventory snapshot in the last 7 days "
              f"(to {last.date()})",
              (~p["product_id"].isin(recent)).sum(), n)


# --------------------------------------------------------------------
# Customers
# --------------------------------------------------------------------
def profile_customers(c, r, as_of):
    t, n = "customers", len(c)

    # 1. COMPLETENESS
    for col in ["customer_id", "full_name", "phone", "city",
                "registration_date", "member_tier"]:
        r.add("Completeness", t, col, f"{col} is not NULL/blank",
              is_blank(c[col]).sum(), n)
    r.add("Completeness", t, "email",
          "email filled (optional field: tolerate <= 15% empty)",
          is_blank(c["email"]).sum(), n, threshold=0.15)

    # 2. UNIQUENESS
    r.add("Uniqueness", t, "customer_id", "customer_id is unique (PK)",
          c["customer_id"].duplicated(keep=False).sum(), n)
    phone_norm = normalize_phone(c["phone"])
    r.add("Uniqueness", t, "phone",
          "phone unique after normalisation (1 phone = 1 member)",
          phone_norm.dropna().duplicated(keep=False).sum(), n)
    emails = c["email"].dropna().str.lower()
    r.add("Uniqueness", t, "email", "email unique (when filled)",
          emails.duplicated(keep=False).sum(), len(emails))

    # 3. VALIDITY
    r.add("Validity", t, "member_tier",
          f"member_tier in {sorted(VALID_TIERS)}",
          (~c["member_tier"].isin(VALID_TIERS)).sum(), n)
    filled = c["email"].dropna()
    r.add("Validity", t, "email", "email format x@domain.tld",
          (~filled.str.match(EMAIL_PATTERN)).sum(), len(filled))
    r.add("Validity", t, "phone",
          "phone (normalised) = 08 + 8-11 digits",
          (~phone_norm.str.fullmatch(r"08\d{8,11}").fillna(False)).sum(), n)
    reg = pd.to_datetime(c["registration_date"], errors="coerce")
    r.add("Validity", t, "registration_date", "registration_date parses",
          reg.isna().sum(), n)

    # 4. CONSISTENCY
    r.add("Consistency", t, "phone",
          "phone stored in one canonical format (08...)",
          (~c["phone"].astype("string").str.match(PHONE_CANONICAL)
           .fillna(False)).sum(), n)
    r.add("Consistency", t, "city", "city in the store-area city master",
          (~c["city"].isin(VALID_CITIES)).sum(), n)

    # 5. ACCURACY
    r.add("Accuracy", t, "registration_date",
          f"registration_date not after as-of ({as_of.date()})",
          (reg > as_of).sum(), n)
    r.add("Accuracy", t, "registration_date",
          f"registration_date not before program start "
          f"({PROGRAM_START.date()})",
          (reg < PROGRAM_START).sum(), n)

    # 6. TIMELINESS: new members must keep arriving
    latest = reg[reg <= as_of].max()
    lag = (as_of - latest).days if pd.notna(latest) else 9999
    r.add("Timeliness", t, "registration_date",
          f"latest registration within 90 days of as-of "
          f"(actual {latest.date()}, lag {lag} days)",
          int(lag > 90), 1)


# --------------------------------------------------------------------
def run(folder, as_of=None):
    folder = Path(folder)
    as_of_ts = pd.Timestamp(as_of) if as_of else pd.Timestamp(date.today())
    products = pd.read_csv(folder / "products.csv")
    # phone as text: keeps the leading zero
    customers = pd.read_csv(folder / "customers.csv",
                            dtype={"phone": "string"})
    inventory = pd.read_csv(folder / "inventory_daily.csv",
                            usecols=["snapshot_date", "product_id"])
    items = pd.read_csv(folder / "transaction_items.csv",
                        usecols=["product_id"])
    r = DQReport()
    profile_products(products, r, inventory, items)
    profile_customers(customers, r, as_of_ts)
    return r.to_frame()


def summarize(report):
    """DQ score per table x dimension = % of checks that PASS."""
    return (report.assign(passed=report["result"].eq("PASS"))
            .pivot_table(index="table", columns="dimension",
                         values="passed", aggfunc="mean", observed=False)
            .mul(100).round(0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", nargs="?", default="data/raw")
    ap.add_argument("--as-of", default=None,
                    help="reference date, default today")
    ap.add_argument("--out", default="outputs/dq_report.csv")
    a = ap.parse_args()

    report = run(a.folder, a.as_of)
    pd.set_option("display.width", 220, "display.max_colwidth", 70,
                  "display.max_rows", 200)
    print(report[["dimension", "table", "column", "check_description",
                  "failed_rows", "total_rows", "result"]]
          .to_string(index=False))
    scores = summarize(report)
    print("\nDQ score (% of checks that PASS):")
    print(scores.to_string())

    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(a.out, index=False)
    scores.to_csv(Path(a.out).with_name("dq_scores.csv"))
    print(f"\nSaved {a.out}")


if __name__ == "__main__":
    main()
