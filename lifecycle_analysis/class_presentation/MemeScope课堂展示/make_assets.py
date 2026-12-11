"""为课堂展示生成 3 张专用图表：总体趋势、k=2 均值曲线、典型案例。只读既有结果。"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
LA = ROOT.parent.parent
ASSETS = ROOT / "assets"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 160
plt.rcParams["savefig.dpi"] = 200
plt.rcParams["figure.autolayout"] = True

MONTHS = [f"2025-{m:02d}" for m in (11, 12)] + [f"2026-{m:02d}" for m in range(1, 10)]
BLUE, MID, GRAY, RED = "#1E4FA8", "#3D7BD9", "#8B97A8", "#D9534F"

# 1) 总体趋势：四种口径的聚合每千样本提及率
e1 = pd.read_csv(LA / "robustness_analysis" / "experiment1_daily_balanced_curves.csv")
e2 = pd.read_csv(LA / "robustness_analysis" / "experiment2_month_end_curves.csv")
agg = e1.groupby("month")[["原始提及率", "每日等权提及率", "随机降采样提及率"]].sum()
agg["去月末提及率"] = e2.groupby("month")["去月末提及率"].sum()
agg = agg.reindex(MONTHS)

fig, ax = plt.subplots(figsize=(10, 4.8))
styles = [("原始提及率", BLUE, "-o", "原始计数"), ("每日等权提及率", MID, "-s", "每日等权"),
          ("随机降采样提及率", "#54A24B", "-^", "随机降采样"), ("去月末提及率", GRAY, "-x", "去月末")]
for col, color, ls, label in styles:
    ax.plot(MONTHS, agg[col], ls, color=color, ms=4, lw=2, label=label)
ax.axvline(7, color=RED, ls="--", lw=1.2, alpha=0.7)
ax.annotate("四种口径均在 2026-06 达峰", xy=(7, agg["原始提及率"].iloc[7]), xytext=(3.6, 445),
            fontsize=11, color=RED, arrowprops=dict(arrowstyle="->", color=RED, lw=1.2))
ax.set_ylabel("149 个词条提及率之和（每千样本）", fontsize=11)
ax.set_title("149 个词条聚合传播曲线：四种口径均呈先升后降", fontsize=13)
ax.tick_params(axis="x", rotation=60, labelsize=9)
ax.legend(fontsize=9, ncol=2)
ax.grid(alpha=0.25)
fig.savefig(ASSETS / "overall_trend.png")
plt.close(fig)

# 2) k=2 两类均值曲线（用每千样本提及率）
p = pd.read_csv(LA / "pattern_comparison" / "cluster_profiles.csv")
p = p[(p["分类方案"] == "曲线形状") & (p["数据口径"] == "原始") & (p["k"] == 2)]
fig, ax = plt.subplots(figsize=(10, 4.6))
for _, r in p.sort_values("簇号").iterrows():
    y = np.asarray(json.loads(r["均值每千样本提及率"]))
    n = int(r["词条数"])
    color = BLUE if n == 22 else MID
    ax.plot(MONTHS, y, marker="o", ms=4, lw=2.2, color=color,
            label=f"{'A 类（高持续）' if n == 22 else 'B 类（低基线）'}：{n} 个词条")
ax.set_ylabel("每千样本提及率均值", fontsize=11)
ax.set_title("k=2 聚类均值曲线：22 个高持续词条 vs 123 个基础词条", fontsize=13)
ax.tick_params(axis="x", rotation=60, labelsize=9)
ax.legend(fontsize=10)
ax.grid(alpha=0.25)
fig.savefig(ASSETS / "cluster_k2.png")
plt.close(fig)

# 3) 典型案例：每类 2 个（按提及量选取）
cases = [("m002", "唐／唐人", 0), ("m019", "破防", 0), ("m107", "牛来", 1), ("m049", "帕鲁", 1)]
fig, axes = plt.subplots(2, 2, figsize=(10, 6.5), sharex=True)
for ax, (mid, name, cid) in zip(axes.ravel(), cases):
    g = e1[e1["meme_id"] == mid].set_index("month").reindex(MONTHS)
    ax.plot(MONTHS, g["原始提及率"], "-o", color=BLUE, ms=3, lw=1.8, label="原始")
    ax.plot(MONTHS, g["每日等权提及率"], "--s", color=MID, ms=3, lw=1.5, label="每日等权")
    peak = g["原始提及率"].idxmax()
    ax.axvline(MONTHS.index(peak), color=RED, ls=":", lw=1)
    ax.set_title(f"{name}（{'A 高持续' if cid == 0 else 'B 基础'}）", fontsize=11)
    ax.tick_params(axis="x", rotation=60, labelsize=8)
    ax.grid(alpha=0.25)
axes[0, 0].legend(fontsize=8)
fig.suptitle("典型案例：两类各 2 个词条的实际月度曲线", fontsize=13)
fig.savefig(ASSETS / "typical_cases.png")
plt.close(fig)

print("assets generated:", sorted(p.name for p in ASSETS.glob("*.png")))
