"""
The ORIGINAL data quality script used by the team before this project.

Kept here on purpose as the "before" picture: it only checks NULLs and
fully identical rows. docs/01_data_quality_profiling.md explains why it
misses almost every real issue in the SehatKu data.

Usage
-----
    python src/naive_dq_check.py
"""

import pandas as pd

products = pd.read_csv("data/raw/products.csv")
customers = pd.read_csv("data/raw/customers.csv")

print("Products - null values:")
print(products.isnull().sum())
print("Products - duplicate rows:", products.duplicated().sum())

print("\nCustomers - null values:")
print(customers.isnull().sum())
print("Customers - duplicate rows:", customers.duplicated().sum())
