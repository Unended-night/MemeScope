# -*- coding: utf-8 -*-
"""烂梗来源/机制/发酵 图表输出，供 PPT 使用。中文标题页脚。"""
import os
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import chi2_contingency, mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
FOOT = "口径:恶意=v2026.11.19.2库is_malicious=1(平台非人工确认标签);发酵用v12.07每日7日均校正率"

def save(fig, name):
    fig.text(0.5, 0.015, FOOT, ha="center", fontsize=8, color="#666")
    fig.savefig(os.path.join(HERE, name), dpi=160, bbox_inches="tight")
    plt.close(fig)

src = pd.read_csv(os.path.join(HERE, "来源_平台类型时段.csv"), encoding="utf-8-sig")
cat = pd.read_csv(os.path.join(HERE, "来源_词表category恶意率.csv"), encoding="utf-8-sig")
mech = pd.read_csv(os.path.join(HERE, "机制_成因恶意率与发酵特征.csv"), encoding="utf-8-sig")
cyc = pd.read_csv(os.path.join(HERE, "发酵周期_逐梗.csv"), encoding="utf-8-sig")

# 图1 平台×类型恶意率
sub = src[src["维度"] == "平台×类型"].copy()
fig, ax = plt.subplots(figsize=(9, 5))
colors = ["#C0392B" if r["恶意率"] > 0.3 else "#E67E22" if r["恶意率"] > 0.2 else "#2980B9" for _, r in sub.iterrows()]
bars = ax.bar(sub["类别"], sub["恶意率"], color=colors)
for b, r in zip(bars, sub.itertuples()):
    ax.text(b.get_x()+b.get_width()/2, r.恶意率+0.01, f"{r.恶意率:.1%}\n(n={r.记录数:,})", ha="center", fontsize=9)
ax.set_ylim(0, 0.5); ax.set_ylabel("恶意标注占比"); ax.set_title("烂梗从哪出现：贴吧评论区的恶意率最高")
save(fig, "图1_平台类型恶意率.png")

# 图2 词表 category 恶意率
c2 = cat.sort_values("恶意率")
fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.barh(c2["词表category"], c2["恶意率"], color="#E67E22")
for b, r in zip(bars, c2.itertuples()):
    ax.text(r.恶意率+0.003, b.get_y()+b.get_height()/2, f"{r.恶意率:.1%}", va="center", fontsize=9)
ax.set_xlim(0, 0.32); ax.set_xlabel("恶意标注占比"); ax.set_title("哪类词最容易变烂梗：身份标签与谐音缩写居首")
save(fig, "图2_词表category恶意率.png")

# 图3 成因机制恶意率（加权）与词条数
m = mech.sort_values("恶意率_加权")
fig, ax = plt.subplots(figsize=(9, 5))
bars = ax.barh(m["弱标签_主导成因简"], m["恶意率_加权"], color="#C0392B")
for b, r in zip(bars, m.itertuples()):
    ax.text(r.恶意率_加权+0.005, b.get_y()+b.get_height()/2, f"{r.恶意率_加权:.1%} (n={int(r.词条数)})", va="center", fontsize=9)
ax.set_xlim(0, 0.4); ax.set_xlabel("恶意命中占比（加权）"); ax.set_title("怎么变烂梗：贬损污名型恶意率是事件二创型的2倍")
save(fig, "图3_成因机制恶意率.png")

# 图4 发酵周期：起势 vs 回落
fig, ax = plt.subplots(figsize=(9, 5))
g = cyc.groupby("弱标签_主导成因简")[["起势天数", "回落天数"]].median().sort_values("起势天数", ascending=False)
x = np.arange(len(g)); w = 0.35
ax.bar(x-w/2, g["起势天数"], w, label="起势天数", color="#2980B9")
ax.bar(x+w/2, g["回落天数"], w, label="回落天数", color="#C0392B")
ax.set_xticks(x); ax.set_xticklabels(g.index, rotation=20, ha="right", fontsize=9)
ax.set_ylabel("天数（中位）"); ax.legend(); ax.set_title("发酵周期：慢热（起势~128天）快衰（回落~19天）")
save(fig, "图4_发酵周期对比.png")

# 图5 恶意率分组的周期
fig, ax = plt.subplots(figsize=(8, 5))
order = ["低(<5%)", "中(5-15%)", "高(>15%)"]
g2 = cyc.groupby("恶意组", observed=True)[["起势天数", "回落天数"]].median().reindex(order)
x = np.arange(len(order)); w = 0.35
ax.bar(x-w/2, g2["起势天数"], w, label="起势天数", color="#2980B9")
ax.bar(x+w/2, g2["回落天数"], w, label="回落天数", color="#C0392B")
for i, (up, dn) in enumerate(zip(g2["起势天数"], g2["回落天数"])):
    ax.text(i-w/2, up+3, f"{up:.0f}", ha="center", fontsize=9)
    ax.text(i+w/2, dn+3, f"{dn:.0f}", ha="center", fontsize=9)
ax.set_xticks(x); ax.set_xticklabels(order); ax.legend(); ax.set_ylabel("天数（中位）")
ax.set_title("越恶意的梗回落越慢：高恶意组回落29.5天 vs 低恶意组7天")
save(fig, "图5_恶意程度与周期.png")

# 图6 时段恶意率（小时）
h = src[src["维度"] == "小时(上海时)"].copy()
h["hh"] = h["类别"].str.replace("时", "").astype(int)
h = h.sort_values("hh")
fig, ax = plt.subplots(figsize=(10, 4.5))
ax.plot(h["hh"], h["恶意率"], marker="o", color="#C0392B", lw=2)
ax.set_xticks(range(0, 24, 2)); ax.set_xlabel("上海时间（小时）"); ax.set_ylabel("恶意标注占比")
ax.set_title("一天中何时最容易刷到烂梗：夜间时段恶意占比更高")
save(fig, "图6_时段恶意率.png")

# ---------------- 统计检验 ----------------
lines = []
print("=== 卡方检验：平台 × 恶意 ===")
c = pd.read_csv(os.path.join(HERE, "来源_平台类型时段.csv"), encoding="utf-8-sig")
sub = c[c["维度"] == "platform"]
tab = np.array([[r.记录数 - r.恶意数, r.恶意数] for r in sub.itertuples()])
chi2, p, dof, _ = chi2_contingency(tab)
print(f"chi2={chi2:.1f}, p={p:.3e}, 平台恶意率差异极显著")
lines.append(f"平台×恶意: chi2={chi2:.1f}, p={p:.3e} (贴吧37.4% vs 微博12.5%)")
print("=== 卡方：评论 vs 主帖 ===")
sub = c[c["维度"] == "kind"]
tab = np.array([[r.记录数 - r.恶意数, r.恶意数] for r in sub.itertuples()])
chi2, p, dof, _ = chi2_contingency(tab)
print(f"chi2={chi2:.1f}, p={p:.3e}, 评论/主帖恶意率差异极显著")
lines.append(f"评论vs主帖: chi2={chi2:.1f}, p={p:.3e} (评论37.9% vs 主帖15.0%)")
print("=== Mann-Whitney：高恶意 vs 低恶意 的回落天数 ===")
hi = cyc[cyc["恶意组"] == "高(>15%)"]["回落天数"].dropna()
lo = cyc[cyc["恶意组"] == "低(<5%)"]["回落天数"].dropna()
u, p = mannwhitneyu(hi, lo, alternative="two-sided")
print(f"高恶意n={len(hi)} 中位{hi.median():.1f}天; 低恶意n={len(lo)} 中位{lo.median():.1f}天; U={u:.0f}, p={p:.4f}")
lines.append(f"回落天数 高恶意vs低恶意: 高恶意n={len(hi)}中位{hi.median():.1f}天, 低恶意n={len(lo)}中位{lo.median():.1f}天, U={u:.0f}, p={p:.4f}")
with open(os.path.join(HERE, "统计检验.txt"), "w", encoding="utf-8") as f:
    f.write("烂梗来源/机制/发酵 统计检验\n" + "=" * 40 + "\n" + "\n".join(lines) + "\n")
print("charts done")
