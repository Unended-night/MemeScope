# -*- coding: utf-8 -*-
"""只读导出 xlsx 全量成因/原意/现意文本，供人工归类和弱标签词典设计。"""
import os
import pandas as pd

ROOT = r"E:\MemeScope"
XLSX = os.path.join(ROOT, "150个梗.xlsx")
OUT = os.path.join(ROOT, "lifecycle_analysis", "label_modeling", "xlsx_成因全文.txt")

df = pd.read_excel(XLSX)
print("COLUMNS:", df.columns.tolist())
# 定位列：第0列序号, 第1列名称, 后续按表头
cols = df.columns.tolist()
name_c = cols[1]
cause_c = cols[2]
time_c = cols[3]
orig_c = cols[4]
now_c = cols[5]
lines = []
for i, row in df.iterrows():
    lines.append("[{:03d}] 名称={}".format(i + 1, row[name_c]))
    lines.append("  成因: {}".format(str(row[cause_c]).replace("\n", " ")))
    lines.append("  原意: {}".format(str(row[orig_c]).replace("\n", " ")))
    lines.append("  现意: {}".format(str(row[now_c]).replace("\n", " ")))
with open(OUT, "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
print("WROTE", OUT, "lines", len(lines))
