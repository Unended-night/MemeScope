# -*- coding: utf-8 -*-
"""审阅弱标签:列出未归类与高风险样本的人工成因文本,检查词典质量。"""
import os
import pandas as pd

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)))
lab = pd.read_csv(os.path.join(HERE, "逐梗弱标签.csv"), encoding="utf-8-sig")

print("=== L0 未归类 30 条 ===")
sub = lab[lab["弱标签_主导成因"] == "L0_未归类"]
for _, r in sub.iterrows():
    print("{} {} :: {}".format(r["meme_id"], r["名称"], str(r["人工成因"])[:90]))

print("\n=== 风险=高 27 条（核对贬损判定是否合理）===")
sub2 = lab[lab["弱标签_风险等级"] == "高"]
for _, r in sub2.iterrows():
    print("{} {} [{}] :: {}".format(r["meme_id"], r["名称"], r["弱标签_主导成因简"], str(r["人工成因"])[:80]))

print("\n=== 显性写明'烂梗'但风险非高的条目 ===")
for _, r in lab.iterrows():
    txt = str(r["人工成因"]) + str(r["人工现意"])
    if "烂梗" in txt and r["弱标签_风险等级"] != "高":
        print(r["meme_id"], r["名称"], r["弱标签_风险等级"])
