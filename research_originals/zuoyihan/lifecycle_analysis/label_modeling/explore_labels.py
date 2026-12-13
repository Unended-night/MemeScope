# -*- coding: utf-8 -*-
"""只读探查:语义标注 usage_function / xlsx 成因文本分布，为烂梗成因建模准备弱标签。"""
import json
import os
import sys
from collections import Counter
import pandas as pd

ROOT = r"E:\MemeScope"
ANNO = os.path.join(ROOT, "data", "semantic_review.json")
XLSX = os.path.join(ROOT, "150个梗.xlsx")
CAL = os.path.join(ROOT, "lifecycle_analysis", "annotation_calibration", "逐梗指标_标注校准版.csv")

d = json.load(open(ANNO, encoding="utf-8"))

print("=== definition_reviews count ===", len(d["definition_reviews"]))
uf = Counter()
sk = Counter()
sample_reviews = []
for dr in d["definition_reviews"]:
    for s in dr.get("senses", []):
        uf[s.get("usage_function", "")] += 1
        sk[s.get("key")] += 1
    if len(sample_reviews) < 3:
        sample_reviews.append(dr)
print("=== sense key counts ===")
for k, v in sk.most_common():
    print(k, v)
print("=== usage_function counts ===")
for k, v in uf.most_common(40):
    print(repr(k), v)
print("=== sample definition_review keys ===")
for dr in sample_reviews:
    print(dr.get("id"), list(dr.keys()))
    print("  senses:", [(s.get("key"), s.get("usage_function")) for s in dr.get("senses", [])])

df = pd.read_excel(XLSX)
print("=== xlsx shape ===", df.shape)
print("=== xlsx columns ===", df.columns.tolist())
print(df.head(3).to_string())
col = df.columns[1]
print("=== 成因文本 sample 40 (col=%s) ===" % col)
for i, x in enumerate(df[col].astype(str).head(40)):
    print(i, repr(x[:160]))

cal = pd.read_csv(CAL, encoding="utf-8-sig")
print("=== cal shape ===", cal.shape)
print("=== cal numeric cols ===")
for c in cal.columns:
    if pd.api.types.is_numeric_dtype(cal[c]):
        print(c, "nonnull", cal[c].notna().sum(), "min", round(cal[c].min(), 4), "max", round(cal[c].max(), 4))
