# -*- coding: utf-8 -*-
"""只读探查:semantic_review 的 usage_function / evidence reading 分布,辅助设计弱标签。"""
import json
import os
from collections import Counter

ROOT = r"E:\MemeScope"
d = json.load(open(os.path.join(ROOT, "data", "semantic_review.json"), encoding="utf-8"))

uf = Counter()
for dr in d["definition_reviews"]:
    for s in dr.get("senses", []):
        uf[s.get("usage_function", "")] += 1
print("=== usage_function (all senses) ===")
for k, v in uf.most_common(60):
    print("{:>4d}  {}".format(v, repr(k)))

# 每个词是否有 network sense 及其 usage_function
net_uf = Counter()
for dr in d["definition_reviews"]:
    for s in dr.get("senses", []):
        if s.get("key") == "network":
            net_uf[s.get("usage_function", "")] += 1
print("=== network-sense usage_function ===")
for k, v in net_uf.most_common(40):
    print("{:>4d}  {}".format(v, repr(k)))

# evidence reading 标签
rd = Counter()
for e in d["evidence"]:
    rd[e.get("reading", "")] += 1
print("=== evidence reading ===")
for k, v in rd.most_common():
    print("{:>4d}  {}".format(v, repr(k)))

# 显性烂梗字样
print("=== 含'烂梗'字样的 xlsx 成因 ===")
import pandas as pd
df = pd.read_excel(os.path.join(ROOT, "150个梗.xlsx"))
cols = df.columns.tolist()
for i, row in df.iterrows():
    txt = str(row[cols[2]]) + str(row[cols[5]])
    if "烂梗" in txt:
        print("[{:03d}] {} :: {}".format(i + 1, row[cols[1]], str(row[cols[2]])[:100]))
