"""
Generate the synthetic raw tables for SehatKu Pharmacy.

SehatKu Pharmacy is a FICTIONAL chain of 20 pharmacies in East Java
with an app and delivery partners. Every value below is random.
Data quality issues are injected on purpose (see INJECTED ISSUES).

Outputs (data/raw/)
-------------------
stores.csv, suppliers.csv, products.csv, customers.csv,
transactions.csv, transaction_items.csv, inventory_daily.csv

Usage
-----
    python src/generate_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
rng = np.random.default_rng(SEED)

CITIES = ["Surabaya", "Sidoarjo", "Gresik", "Malang", "Mojokerto"]

# category -> (sub categories, unit, price range, shelf life range days)
CATALOG = {
    "OTC": (["Pain Relief", "Cough & Cold", "Digestive"],
            "STRIP", (4_000, 35_000), (540, 1095)),
    "Limited OTC": (["Antihistamine", "Antifungal"],
                    "STRIP", (8_000, 45_000), (540, 1095)),
    "Prescription": (["Antibiotic", "Hypertension", "Diabetes"],
                     "STRIP", (15_000, 180_000), (540, 1095)),
    "Vitamins & Supplements": (["Vitamin C", "Multivitamin"],
                               "BOTTLE", (25_000, 250_000), (365, 730)),
    "Medical Devices": (["Thermometer", "Mask", "Test Kit"],
                        "PCS", (5_000, 350_000), (730, 1825)),
    "Personal Care": (["Skin Care", "Oral Care"],
                      "TUBE", (12_000, 120_000), (365, 1095)),
    "Mother & Baby": (["Baby Care", "Formula"],
                      "BOX", (30_000, 400_000), (180, 730)),
}
PRODUCT_WORDS = {
    "Pain Relief": ["Paracetamol 500mg", "Ibuprofen 400mg"],
    "Cough & Cold": ["Cough Syrup 100ml", "Cold Relief Tablet"],
    "Digestive": ["Antacid Tablet", "Oral Rehydration Salt"],
    "Antihistamine": ["Cetirizine 10mg", "Loratadine 10mg"],
    "Antifungal": ["Miconazole Cream", "Ketoconazole Cream"],
    "Antibiotic": ["Amoxicillin 500mg", "Cefadroxil 500mg"],
    "Hypertension": ["Amlodipine 5mg", "Captopril 25mg"],
    "Diabetes": ["Metformin 500mg", "Glimepiride 2mg"],
    "Vitamin C": ["Vitamin C 1000mg", "Vitamin C Effervescent"],
    "Multivitamin": ["Multivitamin Adult", "Multivitamin Kids"],
    "Thermometer": ["Digital Thermometer", "Infrared Thermometer"],
    "Mask": ["Surgical Mask 50pcs", "KN95 Mask 10pcs"],
    "Test Kit": ["Blood Glucose Strip", "Pregnancy Test"],
    "Skin Care": ["Moisturizer 50ml", "Sunscreen SPF50"],
    "Oral Care": ["Toothpaste Sensitive", "Mouthwash 250ml"],
    "Baby Care": ["Baby Oil 100ml", "Diaper Rash Cream"],
    "Formula": ["Infant Formula 400g", "Growing Up Milk 800g"],
}
FIRST = ["Agus", "Bambang", "Dewi", "Eko", "Fitri", "Hadi", "Indra",
         "Joko", "Kurnia", "Lina", "Mira", "Nur", "Oktavia", "Rina",
         "Sari", "Tono", "Umi", "Wahyu", "Yudi", "Zainal", "Ratna",
         "Bagus", "Citra", "Dimas", "Endah", "Fajar", "Gita", "Hendra",
         "Ilham", "Januar", "Kiki", "Lukman", "Melati", "Nanda", "Puji",
         "Rahmat", "Satria", "Taufik", "Vina", "Wening", "Yanti",
         "Anton", "Bella", "Danu", "Erna", "Galih", "Hesti", "Irma"]
MIDDLE = ["Adi", "Ayu", "Budi", "Dwi", "Eka", "Putra", "Putri", "Sri",
          "Tri", "Nur", "Dian", "Rizki", "Wahyu", "Indah", "Bayu",
          "Arif", "Maya", "Rudi", "Yuli", "Ari"]
LAST = ["Prasetyo", "Wulandari", "Setiawan", "Kartika", "Susanto",
        "Hartono", "Anggraini", "Purnomo", "Rahayu", "Gunawan",
        "Handoko", "Lestari", "Utomo", "Saputri", "Wijaya", "Santika",
        "Kurniawan", "Hidayati", "Firmansyah", "Pratiwi", "Nugroho",
        "Puspita", "Sulistyo", "Maharani", "Syahputra", "Ramadhani"]


def build_stores():
    return pd.DataFrame({
        "store_id": [f"APT{i:03d}" for i in range(1, 21)],
        "store_name": [f"SehatKu {c} {i}" for i, c in zip(
            range(1, 21), np.resize(CITIES, 20))],
        "city": np.resize(CITIES, 20),
        "opened_date": pd.to_datetime("2016-01-01") + pd.to_timedelta(
            rng.integers(0, 2500, 20), unit="D"),
    })


def build_suppliers():
    return pd.DataFrame({
        "supplier_id": [f"SUP{i:02d}" for i in range(1, 11)],
        "supplier_name": [f"PBF Distributor {c}" for c in "ABCDEFGHIJ"],
    })


def build_products():
    rows, n = [], 1
    for cat, (subs, uom, (lo, hi), (slo, shi)) in CATALOG.items():
        for sub in subs:
            for name in PRODUCT_WORDS[sub]:
                for brand in ["SehatKu", "Generic"]:
                    rows.append({
                        "product_id": f"SKU{n:05d}",
                        "product_name": f"{brand} {name}",
                        "category": cat,
                        "sub_category": sub,
                        "supplier_id": f"SUP{rng.integers(1, 11):02d}",
                        "unit_price": float(
                            round(rng.integers(lo, hi) / 500) * 500),
                        "unit_of_measure": uom,
                        "shelf_life_days": int(rng.integers(slo, shi)),
                        "requires_prescription": cat == "Prescription",
                    })
                    n += 1
    p = pd.DataFrame(rows)

    # ---- INJECTED ISSUES: products --------------------------------
    p.loc[4, "category"] = "OTc"                        # casing typo
    p.loc[34, "category"] = "Vitamns & Supplements"    # typo
    p.loc[11, "unit_price"] = 0                         # free product
    p.loc[47, "unit_price"] = np.nan                    # missing price
    p.loc[22, "unit_price"] = p.loc[22, "unit_price"] * 25  # outlier
    p.loc[9, "product_name"] = p.loc[9, "product_name"] + " "
    p.loc[38, "product_name"] = p.loc[38, "product_name"].lower()
    # same product entered twice under a new SKU, different format
    twin = p.loc[0].copy()
    twin["product_id"] = f"SKU{len(p) + 1:05d}"
    twin["product_name"] = "sehatku paracetamol 500mg  "
    p = pd.concat([p, twin.to_frame().T], ignore_index=True)
    # prescription drug flagged as not needing a prescription
    rx = p.index[p["category"] == "Prescription"]
    p.loc[rx[1], "requires_prescription"] = False
    p.loc[rx[6], "requires_prescription"] = False
    # OTC product flagged as prescription-only
    p.loc[2, "requires_prescription"] = True
    # unrealistic shelf life
    p.loc[50, "shelf_life_days"] = 7300
    p.loc[60, "shelf_life_days"] = 0
    p.loc[55, "unit_of_measure"] = "BTL"                # not in domain
    return p


def phone_variant(num, k):
    """Same mobile number written in the formats seen in the source."""
    body = num[1:]  # without the leading 0
    return [num, f"+62{body}", f"62{body}",
            f"0{body[:3]}-{body[3:7]}-{body[7:]}"][k]


def build_customers(n=1500):
    first = rng.choice(FIRST, n)
    middle = np.where(rng.random(n) < 0.85, rng.choice(MIDDLE, n), "")
    last = rng.choice(LAST, n)
    nums = [f"08{rng.integers(11, 99)}{rng.integers(1_000_000, 9_999_999)}"
            for _ in range(n)]
    fmt = rng.choice(4, n, p=[0.55, 0.25, 0.12, 0.08])
    reg = pd.to_datetime("2019-01-01") + pd.to_timedelta(
        rng.integers(0, 2372, n), unit="D")        # until 2025-06-30
    email = [f"{a.lower()}.{b.lower()}{i}@mail.id"
             for i, (a, b) in enumerate(zip(first, last), start=1)]
    c = pd.DataFrame({
        "customer_id": [f"MBR{i:06d}" for i in range(1, n + 1)],
        "full_name": [" ".join(w for w in (a, m, b) if w)
                      for a, m, b in zip(first, middle, last)],
        "phone": [phone_variant(x, k) for x, k in zip(nums, fmt)],
        "email": email,
        "city": rng.choice(CITIES, n),
        "registration_date": reg.date,
        "member_tier": rng.choice(
            ["REGULAR", "SILVER", "GOLD", "PLATINUM"], n,
            p=[0.6, 0.25, 0.11, 0.04]),
    })
    c.loc[rng.choice(n, 140, replace=False), "email"] = None

    # ---- INJECTED ISSUES: customers -------------------------------
    # same person registered twice (same phone, different format)
    for a, b in [(120, 860), (402, 1333)]:
        c.loc[b, "phone"] = phone_variant(
            "0" + c.loc[a, "phone"].lstrip("+").removeprefix("62")
            .removeprefix("0").replace("-", ""), 1)
        c.loc[b, "full_name"] = c.loc[a, "full_name"]
        c.loc[b, "city"] = c.loc[a, "city"]
    # same person, new phone, name typed slightly differently
    c.loc[999, "full_name"] = c.loc[77, "full_name"].lower() + " "
    c.loc[999, "full_name"] = c.loc[999, "full_name"].replace("a", "e", 1)
    c.loc[999, "city"] = c.loc[77, "city"]
    c.loc[10, "registration_date"] = pd.Timestamp("2027-03-01").date()
    c.loc[11, "registration_date"] = pd.Timestamp("2015-05-20").date()
    c.loc[[300, 301], "member_tier"] = ["GOLDEN", "silver"]
    c.loc[[500, 501], "email"] = ["dewi.lestari@mail", "eko_utomo.mail.id"]
    c.loc[[700], "city"] = ["Surabaja"]
    c.loc[[701], "full_name"] = [None]
    return c


def build_transactions(stores, products, customers, n=12_000):
    p = products.dropna(subset=["unit_price"])
    p = p[p["unit_price"] > 0]
    ts = pd.to_datetime("2025-07-01") + pd.to_timedelta(
        rng.integers(0, 184 * 24 * 60, n), unit="min")
    channel = rng.choice(["POS", "App", "Delivery Partner"], n,
                         p=[0.7, 0.18, 0.12])
    member = rng.random(n) < 0.65
    t = pd.DataFrame({
        "transaction_id": [f"TRX{i:08d}" for i in range(1, n + 1)],
        "store_id": rng.choice(stores["store_id"], n),
        "customer_id": np.where(
            member, rng.choice(customers["customer_id"], n), None),
        "transaction_ts": ts.strftime("%Y-%m-%d %H:%M:%S"),
        "channel": channel,
        "payment_method": rng.choice(
            ["Cash", "Debit", "QRIS", "E-Wallet"], n),
    })
    items = []
    for tid in t["transaction_id"]:
        k = rng.integers(1, 5)
        pick = p.sample(k, random_state=int(rng.integers(1e9)))
        for line, (_, prod) in enumerate(pick.iterrows(), start=1):
            qty = int(rng.integers(1, 4))
            disc = float(rng.choice([0, 0, 0, 0.05, 0.10]))
            sub = round(qty * prod["unit_price"] * (1 - disc), 2)
            items.append((tid, line, prod["product_id"], qty,
                          prod["unit_price"], disc, sub))
    it = pd.DataFrame(items, columns=[
        "transaction_id", "line_no", "product_id", "quantity",
        "unit_price", "discount_pct", "subtotal"])
    tot = it.groupby("transaction_id")["subtotal"].sum()
    t["total_amount"] = t["transaction_id"].map(tot).round(2)

    # ---- INJECTED ISSUES: transactions ----------------------------
    dp = t.index[t["channel"] == "Delivery Partner"]
    t.loc[dp[[3, 17, 40]], "total_amount"] += 5_000   # delivery fee
    t.loc[250, "total_amount"] = -18_500             # refund overwrote
    t.loc[4_321, "total_amount"] = round(t.loc[4_321, "total_amount"] * 10, 2)
    # header without items, and items without header
    it = it[it["transaction_id"] != "TRX00007777"]
    ghost = it[it["transaction_id"] == "TRX00001234"].copy()
    ghost["transaction_id"] = "TRX00099999"
    it = pd.concat([it, ghost], ignore_index=True)
    return t, it


def build_inventory(stores, products, days=45):
    dates = pd.date_range("2025-11-17", periods=days, freq="D")
    rows = []
    for s in stores["store_id"]:
        for pid in products["product_id"]:
            stock = float(rng.integers(20, 120))
            for d in dates:
                opening = stock
                if rng.random() < 0.03:      # stock count adjustment
                    opening += float(rng.integers(-6, 5))
                received = float(rng.choice([0] * 8 + [48, 96]))
                sold = float(rng.poisson(4))
                expired = float(rng.choice([0] * 30 + [1, 2]))
                closing = opening + received - sold - expired
                rows.append([d.date(), s, pid, opening, received,
                             sold, expired, closing])
                stock = closing if closing > 0 else 0.0
    inv = pd.DataFrame(rows, columns=[
        "snapshot_date", "store_id", "product_id", "opening_stock",
        "received", "sold", "expired_writeoff", "closing_stock"])

    # ---- INJECTED ISSUES: inventory -------------------------------
    inv.loc[5_000, "closing_stock"] += inv.loc[5_000, "sold"]  # sale not deducted
    inv.loc[33_333, "closing_stock"] = -10                    # placeholder
    inv.loc[50_505, "closing_stock"] = 999                    # typo
    # missing snapshot days (POS offline at some stores)
    gaps = inv[(inv["store_id"].isin(["APT007", "APT015"]))
               & (inv["snapshot_date"].astype(str).isin(
                   ["2025-12-06", "2025-12-07"]))].index
    inv = inv.drop(gaps).reset_index(drop=True)
    return inv


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    stores = build_stores()
    suppliers = build_suppliers()
    products = build_products()
    customers = build_customers()
    trx, items = build_transactions(stores, products, customers)
    inv = build_inventory(stores, products)

    for name, df in [
        ("stores", stores), ("suppliers", suppliers),
        ("products", products), ("customers", customers),
        ("transactions", trx), ("transaction_items", items),
        ("inventory_daily", inv),
    ]:
        df.to_csv(RAW / f"{name}.csv", index=False)
        print(f"{name:<18} {len(df):>7,} rows")


if __name__ == "__main__":
    main()
