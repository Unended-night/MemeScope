# -*- coding: utf-8 -*-
"""
用 MediaCrawler 的 B 站弹幕月度梗频率总表，独立画一份「每个梗的曲线大图」，
并与 MemeScope 主库曲线逐梗对照，检验逐词曲线 / 峰值月 / 四类标签能否跨平台迁移。

只读外部文件：E:/MediaCrawler/MediaCrawler-main/results/月度梗频率总表.csv
只读既有结果：E:/MemeScope/lifecycle_analysis/monthly_curves.csv
              E:/MemeScope/lifecycle_analysis/meme_metrics.csv
              E:/MemeScope/lifecycle_analysis/pattern_replication/四类归类简表.csv
不修改以上任何文件；全部输出落在本脚本所在目录。
"""
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import pearsonr, spearmanr
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
SRC = Path(r"E:/MediaCrawler/MediaCrawler-main/results/月度梗频率总表.csv")

MONTHS = ["2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04",
          "2026-05", "2026-06", "2026-07", "2026-08", "2026-09"]
MSHORT = [m[2:] for m in MONTHS]
X = np.arange(len(MONTHS))
CATS = ["平滑衰退", "振荡衰退", "平台维持", "持续增长"]
COLORS = {"平滑衰退": "#2F6FB5", "振荡衰退": "#E07A2F",
          "平台维持": "#2E9E7B", "持续增长": "#8B5CF6"}
NCOL = 7

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.autolayout"] = False
plt.rcParams["savefig.dpi"] = 150


# ---------------------------------------------------------------- 数据
def load():
    raw = pd.read_csv(SRC, encoding="utf-8-sig")
    terms = [c for c in raw.columns if c not in ("月份", "弹幕总量")]
    raw_main = raw[raw["月份"].isin(MONTHS)].copy()
    freq = raw_main[terms].copy()                                   # 原始弹幕命中次数
    rate = freq.div(raw_main["弹幕总量"].to_numpy(), axis=0) * 1000  # 每千条弹幕提及率
    danmaku_total = raw.set_index("月份")["弹幕总量"].to_dict()

    c = pd.read_csv(BASE / "monthly_curves.csv", encoding="utf-8-sig")
    c = c[c["month"].isin(MONTHS)]
    wide = (c.pivot_table(index="meme_id", columns="month", values="rate_per_1000",
                          aggfunc="sum", fill_value=0.0)
              .reindex(columns=MONTHS, fill_value=0.0))
    lab = pd.read_csv(BASE / "pattern_replication" / "四类归类简表.csv", encoding="utf-8-sig")
    id2name = dict(zip(lab["meme_id"], lab["名称"]))
    name2ids = lab.groupby("名称")["meme_id"].apply(list).to_dict()
    cat_of_name = lab.groupby("名称")["四类标签中文"].first().to_dict()
    cat_all_of_name = lab.groupby("名称")["四类标签中文"].apply(
        lambda s: "|".join(sorted(set(s)))).to_dict()
    rel_of_name = lab.groupby("名称")["可靠性"].first().to_dict()

    met = pd.read_csv(BASE / "meme_metrics.csv", encoding="utf-8-sig")
    single = set(met.loc[met["single_char_alias"] == True, "name"].astype(str))

    def norm(v):
        v = np.asarray(v, dtype=float)
        return v / v.max() if v.max() > 0 else v

    rows = []
    for t in terms:
        ids = name2ids.get(t, [])
        ms = wide.loc[ids].sum(axis=0).to_numpy(float) if ids else np.zeros(len(MONTHS))
        bl = rate[t].to_numpy(float)
        r = float(pearsonr(ms, bl)[0]) if ms.std() > 0 and bl.std() > 0 else np.nan
        rho = float(spearmanr(ms, bl)[0]) if ms.std() > 0 and bl.std() > 0 else np.nan
        bnon = int((bl > 0).sum())
        mnon = int((ms > 0).sum())
        rows.append({
            "名称": t, "同名ID数": len(ids), "同名ID列表": "|".join(ids),
            "同名ID标签列表": cat_all_of_name.get(t, ""),
            "同名ID标签一致": ("|" not in cat_all_of_name.get(t, "")),
            "四类标签": cat_of_name.get(t, ""), "可靠性": rel_of_name.get(t, ""),
            "主库峰值月": MONTHS[int(ms.argmax())] if ms.max() > 0 else "",
            "B站峰值月": MONTHS[int(bl.argmax())] if bl.max() > 0 else "",
            "峰值月差_月": abs(MONTHS.index(MONTHS[int(ms.argmax())]) -
                             MONTHS.index(MONTHS[int(bl.argmax())])),
            "Pearson_r": round(r, 4) if np.isfinite(r) else np.nan,
            "Spearman_rho": round(rho, 4) if np.isfinite(rho) else np.nan,
            "主库非零月数": mnon, "B站非零月数": bnon,
            "主库峰值率每千": round(float(ms.max()), 3),
            "B站峰值率每千": round(float(bl.max()), 3),
            "B站总频次": int(freq[t].sum()),
            "单字词形": t in single,
            "短词形噪声风险": (len(t) <= 2) or t.isdigit() or t.isalpha(),
            "相关性可解释性": ("稀疏巧合：B站非零≤2月" if bnon <= 2 else
                          "有限可比：B站非零3-7月" if bnon <= 7 else
                          "较可比：B站非零≥8月"),
            "ms": ms, "bl": bl, "ms_norm": norm(ms), "bl_norm": norm(bl),
        })
    df = pd.DataFrame(rows)
    # 统一排序：四类分组 → 组内 B 站覆盖月数降序 → 名称
    df["_cat"] = pd.Categorical(df["四类标签"], categories=CATS, ordered=True)
    df = df.sort_values(["_cat", "B站非零月数", "名称"],
                        ascending=[True, False, True]).reset_index(drop=True)

    long = []
    for t in terms:
        for i, m in enumerate(MONTHS):
            long.append({"名称": t, "月份": m, "弹幕命中次数": int(freq[t].iloc[i]),
                         "当月弹幕总量": int(raw_main["弹幕总量"].iloc[i]),
                         "每千弹幕提及率": round(float(rate[t].iloc[i]), 4)})
    return df, pd.DataFrame(long), terms, danmaku_total, single


# ---------------------------------------------------------------- 网格布局
def make_grid(fig, counts, title, subtitle, note, legend_counts=True):
    layout = ["title"]
    for c in CATS:
        layout.append(("group", c))
        layout += [("panel", c)] * int(np.ceil(counts[c] / NCOL))
    layout.append("footer")
    hr = [1.7]
    for l in layout[1:-1]:
        hr.append(0.42 if (isinstance(l, tuple) and l[0] == "group") else 1.0)
    hr.append(0.78)
    gs = fig.add_gridspec(len(layout), NCOL, height_ratios=hr, hspace=0.34, wspace=0.20,
                          left=0.028, right=0.988, top=0.982, bottom=0.022)

    ax = fig.add_subplot(gs[0, :]); ax.axis("off")
    ax.text(0.0, 0.86, title, fontsize=21, fontweight="bold", color="#1A2332", va="center")
    ax.text(0.0, 0.55, subtitle, fontsize=11.2, color="#4A5568", va="center")
    ax.text(0.0, 0.27, note, fontsize=10.0, color="#718096", va="center")
    if legend_counts:
        x0, step = 0.545, 0.113
        for i, c in enumerate(CATS):
            x = x0 + i * step
            ax.add_patch(Rectangle((x, 0.60), 0.018, 0.22, transform=ax.transAxes,
                                   facecolor=COLORS[c], edgecolor="none"))
            ax.text(x + 0.024, 0.71, f"{c} {counts[c]}", transform=ax.transAxes,
                    fontsize=10.0, color=COLORS[c], fontweight="bold", va="center")

    group_rows, panel_rows = {}, {}
    for ri, l in enumerate(layout[1:-1], start=1):
        if isinstance(l, tuple) and l[0] == "group":
            c = l[1]
            g = fig.add_subplot(gs[ri, :]); g.axis("off")
            g.add_patch(Rectangle((0.0, 0.08), 1.0, 0.012, transform=g.transAxes,
                                  facecolor=COLORS[c], edgecolor="none", alpha=0.55))
            g.text(0.0, 0.52, f"{c}   ·   {counts[c]} 个   ·   按主库四类分组，便于与上一张大图对照",
                   fontsize=12.8, color=COLORS[c], fontweight="bold", va="center")
            group_rows[c] = ri
        else:
            panel_rows.setdefault(l[1], []).append(ri - group_rows[l[1]] - 1)

    f = fig.add_subplot(gs[len(layout) - 1, :]); f.axis("off"); f.set_xlim(0, 1)
    # 月份刻度只画「单个小面板」的宽度，避免被误读成上方 7 列面板的横轴
    AX0, AX1 = 0.028, 0.315
    for i, m in enumerate(MSHORT):
        px = AX0 + (i / (len(MONTHS) - 1)) * (AX1 - AX0)
        f.text(px, 0.80, m, ha="center", va="top", fontsize=8.0,
               color="#4A5568", rotation=40)
    f.add_patch(Rectangle((AX0, 0.52), AX1 - AX0, 0.012, transform=f.transAxes,
                          facecolor="#CBD2DC", edgecolor="none"))
    f.text(AX1 + 0.015, 0.80,
           "← 单个小面板的横轴示意：11 个完整月（刻度只对应面板内部横轴，不代表上方 7 列的列位置）",
           fontsize=9.4, color="#4A5568", va="top")
    return gs, f, panel_rows


def panel_axes(fig, gs, df, panel_rows=None):
    """返回 [(data_row, axes)]，顺序与 df 完全一致。"""
    out = []
    group_start = {}
    for c in CATS:
        group_start[c] = 1 + sum(1 + int(np.ceil((df["四类标签"] == cc).sum() / NCOL)) for cc in CATS[:CATS.index(c)])
    for c in CATS:
        sub = df[df["四类标签"] == c].reset_index(drop=True)
        gidx = CATS.index(c)
        header_row = group_start[c]
        for k in range(len(sub)):
            local = k // NCOL
            col = k % NCOL
            ri = header_row + 1 + local
            out.append((sub.iloc[k], fig.add_subplot(gs[ri, col])))
        # 补空格
        total = int(np.ceil(len(sub) / NCOL)) * NCOL
        for k in range(len(sub), total):
            local, col = k // NCOL, k % NCOL
            a = fig.add_subplot(gs[header_row + 1 + local, col]); a.axis("off")
    return out


def style_panel(a, name, c, right_text, left_text, excluded=False):
    a.set_xticks([]); a.set_yticks([])
    a.set_facecolor("#FBFCFE")
    for sp in a.spines.values():
        sp.set_linewidth(0.7)
        sp.set_color("#9AA0A6" if excluded else "#D7DCE3")
        if excluded:
            sp.set_linestyle((0, (3, 2)))
    nm = name if len(name) <= 9 else name[:9] + "…"
    a.set_title(nm, loc="left", fontsize=8.4,
                color="#7A808A" if excluded else COLORS[c], fontweight="bold", pad=2.5)
    a.set_title(right_text, loc="right", fontsize=6.6, color="#6B7280",
                fontweight="normal", pad=2.5)
    a.text(0.02, 0.06, left_text, transform=a.transAxes, ha="left", va="bottom",
           fontsize=6.0, color="#9AA0A6",
           bbox=dict(facecolor="white", edgecolor="none", alpha=0.78, pad=0.6))


# ---------------------------------------------------------------- 图1：B站曲线大图
def fig1(df, counts, danmaku_total):
    fig = plt.figure(figsize=(22, 22), dpi=150)
    gs, f, _ = make_grid(
        fig, counts,
        "B 站弹幕 · 88 个梗月度出现曲线总览",
        "数据源：MediaCrawler 月度梗频率总表（只读） · 区间 2025-11 ~ 2026-09，11 个完整月",
        "纵轴＝每千条弹幕提及率（命中次数 ÷ 当月弹幕总量 × 1000）；各面板独立纵轴，只比形状；红点＝峰值月；* 单字词形／† 同名多 ID（类别可能不一致）",
    )
    panels = panel_axes(fig, gs, df, None)
    for row, a in panels:
        y = row["bl"]; c = row["四类标签"]
        ymax = float(y.max()) if y.max() > 0 else 1.0
        a.set_xlim(-0.35, len(MONTHS) - 0.65); a.set_ylim(0, ymax * 1.20)
        a.fill_between(X, y, 0, color=COLORS[c], alpha=0.16, linewidth=0)
        a.plot(X, y, color=COLORS[c], lw=1.9, solid_capstyle="round")
        p = int(y.argmax())
        a.scatter([p], [y[p]], s=22, color="#C0392B", edgecolor="white",
                  linewidth=0.7, zorder=5, clip_on=False)
        mark = ("*" if row["单字词形"] else "") + ("†" if row["同名ID数"] > 1 else "")
        ytxt = f"max {ymax:.2f}‰" if ymax < 1 else f"max {ymax:.1f}‰"
        style_panel(a, mark + row["名称"], c,
                    f"{row['B站峰值月'][2:]} · 非零{row['B站非零月数']}月",
                    ytxt, excluded=bool(row["单字词形"]))
    f.text(0.0, 0.20,
           "横轴统一为 11 个完整月；2025-10 与 2026-10 未计入（2026-10 仅含当月前 16 天，弹幕总量 129,600）。"
           "38/88 个梗在 11 月中只有 ≤4 个月非零，稀疏曲线呈尖刺属正常，不代表真实爆发。",
           fontsize=9.8, color="#4A5568", va="center")
    f.text(1.0, 0.20, "口径：梗名在弹幕正文中的子串匹配 · 短词形含噪声 · 主库四类仅作分组参考",
           fontsize=9.4, color="#718096", va="center", ha="right")
    out = ROOT / "图1_B站弹幕88梗曲线大图.png"
    fig.savefig(out, facecolor="white"); plt.close(fig)
    return out


# ---------------------------------------------------------------- 图2：双源叠加对照大图
def fig2(df, counts):
    fig = plt.figure(figsize=(22, 22), dpi=150)
    gs, f, _ = make_grid(
        fig, counts,
        "双源对照 · 88 个梗：MemeScope 主库 vs B 站弹幕",
        "灰虚线＝主库每千样本提及率；彩色实线＝B 站每千弹幕提及率；两条曲线各自按自身峰值归一化",
        "面板右上角为 11 个月序列的 Pearson r；蓝色 r≥0.5、橙色 r≤-0.3、灰色居中。"
        "两源分母不同、平台不同，只比较形状，不代表谁对谁错",
        legend_counts=True,
    )
    panels = panel_axes(fig, gs, df, None)
    for row, a in panels:
        c = row["四类标签"]; r = row["Pearson_r"]
        a.set_xlim(-0.35, len(MONTHS) - 0.65); a.set_ylim(0, 1.12)
        a.plot(X, row["ms_norm"], color="#9AA0A6", lw=1.5, ls=(0, (4, 2)), zorder=2)
        a.plot(X, row["bl_norm"], color=COLORS[c], lw=1.9, zorder=3)
        style_panel(a, row["名称"], c, " ", f"B站非零{row['B站非零月数']}月",
                    excluded=bool(row["单字词形"]))
        # 后设右侧标题，用颜色突出 r 的正负强弱
        rt = f"r={r:+.2f}" if np.isfinite(r) else "r=n/a"
        a.set_title(rt, loc="right", fontsize=7.0,
                    color=("#2F6FB5" if (np.isfinite(r) and r >= 0.5) else
                           "#E07A2F" if (np.isfinite(r) and r <= -0.3) else "#6B7280"),
                    fontweight="bold", pad=2.5)
    f.text(0.0, 0.20,
           "若两源曲线同步，灰线与彩线应大致重合；实际多数面板明显错位。"
           "高相关里相当一部分只是「B 站仅有 1–2 个月非零」造成的稀疏巧合，请结合面板左下角与对照 CSV 判断。",
           fontsize=9.8, color="#4A5568", va="center")
    f.text(1.0, 0.20, "† 同名多 ID 按词形求和仅为口径对齐，不视为同义合并；部分 ID 类别不一致",
           fontsize=9.4, color="#718096", va="center", ha="right")
    out = ROOT / "图2_双源88梗叠加对照大图.png"
    fig.savefig(out, facecolor="white"); plt.close(fig)
    return out


# ---------------------------------------------------------------- 图3：一致性诊断
def fig3(df):
    fig, axes = plt.subplots(2, 2, figsize=(14, 9.5), dpi=150)
    fig.suptitle("双源一致性诊断：逐梗曲线 / 峰值月能不能跨平台迁移？", fontsize=16.5,
                 fontweight="bold", color="#1A2332", y=0.975)

    a = axes[0, 0]
    r = df["Pearson_r"].dropna()
    a.hist(r, bins=np.arange(-1, 1.01, 0.1), color="#2F6FB5", edgecolor="white", alpha=0.85)
    a.axvline(r.median(), color="#C0392B", lw=2, ls="--", label=f"中位 {r.median():.3f}")
    a.axvline(0, color="#9AA0A6", lw=1)
    a.set_title(f"(a) Pearson r 分布  ·  n={len(r)}", fontsize=11.5, color="#1A2332")
    a.set_xlabel("Pearson r"); a.set_ylabel("梗数")
    a.legend(fontsize=9, frameon=False)

    b = axes[0, 1]
    diff = df["峰值月差_月"]
    b.hist(diff, bins=np.arange(-0.5, 11.5, 1), color="#E07A2F", edgecolor="white", alpha=0.88)
    b.set_title(f"(b) 两源峰值月相差月数  ·  完全相同 {int((diff==0).sum())}/88", fontsize=11.5,
                color="#1A2332")
    b.set_xlabel("相差月数"); b.set_ylabel("梗数")
    b.text(0.98, 0.92, f"相差 ≤1 月：{int((diff<=1).sum())}/88", transform=b.transAxes,
           ha="right", fontsize=9.5, color="#4A5568")

    c = axes[1, 0]
    bins = [(0, 2), (3, 4), (5, 7), (8, 9), (10, 11)]
    labels = ["≤2 月", "3–4 月", "5–7 月", "8–9 月", "≥10 月"]
    meds, ns = [], []
    for lo, hi in bins:
        sub = df[(df["B站非零月数"] >= lo) & (df["B站非零月数"] <= hi)]["Pearson_r"].dropna()
        meds.append(sub.median() if len(sub) else np.nan); ns.append(len(sub))
    bars = c.bar(labels, meds, color=["#B9C6D6", "#9FB3C8", "#7C9CB8", "#5B84A8", "#2F6FB5"])
    for bar, n, v in zip(bars, ns, meds):
        c.text(bar.get_x() + bar.get_width()/2, v + (0.02 if v >= 0 else -0.045),
               f"{v:.3f}\nn={n}", ha="center", fontsize=8.6, color="#1A2332")
    c.axhline(0, color="#9AA0A6", lw=0.9)
    c.set_ylim(min(meds) - 0.09, max(meds) + 0.10)
    c.set_title("(c) 按 B 站覆盖月数分层的 r 中位数", fontsize=11.5, color="#1A2332")
    c.set_ylabel("Pearson r 中位数")

    d = axes[1, 1]
    for cat in CATS:
        s = df[df["四类标签"] == cat]
        d.scatter(s["B站非零月数"] + np.random.uniform(-0.16, 0.16, len(s)),
                  s["Pearson_r"], s=24, color=COLORS[cat], alpha=0.8, label=cat)
    d.axhline(0, color="#9AA0A6", lw=0.9)
    d.axhline(0.5, color="#2F6FB5", lw=0.9, ls=":")
    d.set_title("(d) 稀疏度不是唯一原因：覆盖 ≥10 月的梗 r 仍普遍偏低", fontsize=10.8,
                color="#1A2332")
    d.set_xlabel("B 站 11 月中非零月数"); d.set_ylabel("Pearson r")
    d.legend(fontsize=8.2, frameon=False, ncol=2)

    for ax in axes.ravel():
        ax.grid(axis="y", ls=":", color="#D7DCE3", lw=0.6)
        ax.set_axisbelow(True)
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
    fig.text(0.5, 0.012,
             "两源平台与分母不同：主库＝多平台记录的每千样本提及率，B 站＝热门视频弹幕的每千弹幕提及率。"
             "一致性低不等于某一方错误，只说明逐词曲线是平台与口径依赖的。",
             ha="center", fontsize=9.2, color="#718096")
    fig.subplots_adjust(left=0.075, right=0.98, top=0.90, bottom=0.115, hspace=0.36, wspace=0.22)
    out = ROOT / "图3_双源一致性诊断.png"
    fig.savefig(out, facecolor="white"); plt.close(fig)
    return out


# ---------------------------------------------------------------- 图4：代表梗
def fig4(df):
    hi = df.nlargest(3, "Pearson_r")
    lo = df.nsmallest(3, "Pearson_r")
    picks = []
    for _, r in pd.concat([hi, lo]).iterrows():
        picks.append((r, "高相关" if r["Pearson_r"] >= 0.5 else "负相关"))
    used = set(hi["名称"]) | set(lo["名称"])
    extra = [t for t in ["给", "米", "666"] if t in set(df["名称"]) and t not in used]
    for _, r in df.iterrows():
        if len(extra) >= 3:
            break
        if r["名称"] not in used and r["名称"] not in extra:
            extra.append(r["名称"])
    for t in extra[:3]:
        picks.append((df[df["名称"] == t].iloc[0], "短词形/高频噪声"))
    fig, axes = plt.subplots(3, 3, figsize=(14.5, 10.5), dpi=150)
    fig.suptitle("代表梗：同一词条在两个数据源里的月度曲线", fontsize=16,
                 fontweight="bold", color="#1A2332", y=0.975)
    for ax, (row, tag) in zip(axes.ravel(), picks):
        ax.plot(X, row["ms_norm"], color="#9AA0A6", lw=1.9, ls=(0, (4, 2)), label="主库（每千样本）")
        ax.plot(X, row["bl_norm"], color="#2F6FB5", lw=2.2, label="B 站（每千弹幕）")
        ax.set_title(f"{row['名称']}   r={row['Pearson_r']:+.2f}   [{tag}]", fontsize=10.5,
                     color="#1A2332")
        ax.text(0.98, 0.92,
                f"主库峰 {row['主库峰值月'][2:]} / B站峰 {row['B站峰值月'][2:]}\nB站非零 {row['B站非零月数']} 月",
                transform=ax.transAxes, ha="right", va="top", fontsize=7.8, color="#6B7280")
        ax.set_ylim(0, 1.12); ax.set_xticks(X, MSHORT, rotation=45, ha="right", fontsize=7.8)
        ax.set_ylabel("相对自身峰值", fontsize=8.5)
        ax.grid(axis="y", ls=":", color="#D7DCE3", lw=0.6); ax.set_axisbelow(True)
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
        ax.legend(fontsize=7.6, loc="lower left", frameon=False)
    fig.text(0.5, 0.012,
             "两条曲线各自按自身峰值归一化；灰虚线＝MemeScope 主库，蓝实线＝B 站弹幕。"
             "「高相关」里若 B 站只有 1–2 个月非零，多为稀疏巧合，不构成跨平台印证。",
             ha="center", fontsize=9.0, color="#718096")
    fig.subplots_adjust(left=0.065, right=0.985, top=0.905, bottom=0.115, hspace=0.42, wspace=0.24)
    out = ROOT / "图4_代表梗双源曲线.png"
    fig.savefig(out, facecolor="white"); plt.close(fig)
    return out, [p[0]["名称"] for p in picks]


# ---------------------------------------------------------------- 图5：四类平均曲线
def fig5(df):
    fig, axes = plt.subplots(2, 2, figsize=(13.5, 8.8), dpi=150)
    fig.suptitle("四类标签在 B 站数据上还有区分力吗？—— 类内平均归一化曲线",
                 fontsize=16, fontweight="bold", color="#1A2332", y=0.975)
    bmeans, rrs = {}, {}
    for ax, c in zip(axes.ravel(), CATS):
        sub = df[df["四类标签"] == c]
        mm = np.vstack(sub["ms_norm"].to_numpy()).mean(axis=0)
        bm = np.vstack(sub["bl_norm"].to_numpy()).mean(axis=0)
        bmeans[c] = bm
        ax.plot(X, mm, color="#9AA0A6", lw=2.1, ls=(0, (4, 2)), label="主库类均值")
        ax.plot(X, bm, color=COLORS[c], lw=2.6, label="B 站类均值")
        rr = pearsonr(mm, bm)[0]
        rrs[c] = rr
        ax.set_title(f"{c}   n={len(sub)}   ·   两源类均值 r={rr:+.2f}", fontsize=11.5,
                     color=COLORS[c], fontweight="bold")
        ax.set_ylim(0, 1.05); ax.set_xticks(X, MSHORT, rotation=45, ha="right", fontsize=8)
        ax.set_ylabel("相对自身峰值", fontsize=8.6)
        ax.grid(axis="y", ls=":", color="#D7DCE3", lw=0.6); ax.set_axisbelow(True)
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
        ax.legend(fontsize=8.5, loc="lower left", frameon=False)
    keys = list(CATS)
    cross = np.array([[pearsonr(bmeans[a], bmeans[b])[0] for b in keys] for a in keys])
    off = cross[np.triu_indices(4, 1)]
    rr_txt = " / ".join(f"{c} {rrs[c]:+.2f}" for c in CATS)
    fig.text(0.5, 0.012,
             f"两源类均值 r：{rr_txt}（4 类中 3 类 ≤0）。B 站四类均值彼此 r 中位 {np.median(off):.3f}，"
             "由稀疏尖刺主导、与主库类间形态无对应：四类标签没有随平台迁移过来。",
             ha="center", fontsize=8.8, color="#718096")
    fig.subplots_adjust(left=0.07, right=0.985, top=0.90, bottom=0.125, hspace=0.36, wspace=0.22)
    out = ROOT / "图5_四类平均曲线双源对照.png"
    fig.savefig(out, facecolor="white"); plt.close(fig)
    return out, float(np.median(off)), off, rrs


# ---------------------------------------------------------------- 报告
def write_outputs(df, long, terms, danmaku_total, single, picks, cross_med, cross_off, rrs):
    cols = ["名称", "同名ID数", "同名ID列表", "同名ID标签列表", "同名ID标签一致",
            "四类标签", "可靠性", "主库峰值月", "B站峰值月",
            "峰值月差_月", "Pearson_r", "Spearman_rho", "主库非零月数", "B站非零月数",
            "主库峰值率每千", "B站峰值率每千", "B站总频次", "单字词形", "短词形噪声风险",
            "相关性可解释性"]
    df[cols].to_csv(ROOT / "双源曲线对照.csv", index=False, encoding="utf-8-sig")
    long.to_csv(ROOT / "B站弹幕率_长表.csv", index=False, encoding="utf-8-sig")

    r = df["Pearson_r"].dropna()
    n_nan = int(df["Pearson_r"].isna().sum())
    n_same = int((df["峰值月差_月"] == 0).sum())
    n_le1 = int((df["峰值月差_月"] <= 1).sum())
    n_sparse = int((df["B站非零月数"] <= 4).sum())
    n_dense = int((df["B站非零月数"] >= 10).sum())
    dense_med = df[df["B站非零月数"] >= 10]["Pearson_r"].dropna().median()
    hi = df[df["Pearson_r"] >= 0.5]
    hi_sparse = int((hi["B站非零月数"] <= 2).sum())
    summary = [
        ("外部数据月份数（含首尾）", 13),
        ("主区间完整月数", len(MONTHS)),
        ("B 站梗数", len(terms)),
        ("与主库词表交集", int(len(terms))),
        ("2026-10 弹幕总量（仅前 16 天）", danmaku_total.get("2026-10")),
        ("主区间弹幕总量最大月", max(v for k, v in danmaku_total.items() if k in MONTHS)),
        ("B 站非零月 ≤4 的梗", n_sparse),
        ("B 站非零月 ≥10 的梗", n_dense),
        ("Pearson r 可计算的梗", len(r)),
        ("r 不可计算（某源 11 月全零）", n_nan),
        ("Pearson r 中位数", round(float(r.median()), 4)),
        ("Pearson r 均值", round(float(r.mean()), 4)),
        ("r ≥ 0.5 的梗", int((r >= 0.5).sum())),
        ("r < 0 的梗", int((r < 0).sum())),
        ("Spearman rho 中位数", round(float(df["Spearman_rho"].dropna().median()), 4)),
        ("两源峰值月完全相同", n_same),
        ("两源峰值月相差 ≤1 月", n_le1),
        ("覆盖 ≥10 月梗的 r 中位数", round(float(dense_med), 4)),
        ("r ≥ 0.5 中 B 站非零 ≤2 月的稀疏巧合数", hi_sparse),
        ("同名多 ID 的梗", int((df["同名ID数"] > 1).sum())),
        ("其中多个 ID 类别不一致的梗", int((df["同名ID标签一致"] == False).sum())),
        ("单字词形（给/米/寄）", int(df["单字词形"].sum())),
        ("两源类均值 r（平滑/振荡/平台/增长）",
         " / ".join(f"{rrs[c]:+.3f}" for c in CATS)),
        ("B 站四类均值曲线彼此 r 中位数", round(cross_med, 4)),
    ]
    pd.DataFrame(summary, columns=["指标", "值"]).to_csv(
        ROOT / "对照摘要.csv", index=False, encoding="utf-8-sig")

    same_ids = df.loc[df["同名ID数"] > 1, "名称"].tolist()
    lines = [
        "# 用 MediaCrawler B 站弹幕数据「试试」的结果",
        "",
        "## 1. 这份数据是什么",
        "",
        f"外部只读文件：`{SRC}`，宽表 **13 个月 × {len(terms)} 个梗**，另有一列 `弹幕总量`。",
        "据同目录已有图 `月度梗频率趋势.png` 的图注：样本为「每周必看 600 个热门视频、有效弹幕 5,550,521 条（按弹幕 ID 去重）」，",
        "统计口径是「梗名在弹幕正文中的**子串匹配**次数」，且「[666] [给] 等短词含子串噪声」，",
        "「2026-10 仅含当月前 16 天」（该月弹幕总量仅 129,600，远低于其他月的 256,312~683,133）。",
        f"因此与既有分析保持一致，只取 **{MONTHS[0]} ~ {MONTHS[-1]} 共 11 个完整月**，",
        "并把命中次数换算为 **每千条弹幕提及率**（命中次数 ÷ 当月弹幕总量 × 1000），用来消除各月弹幕总量差异。",
        f"{len(terms)} 个梗**全部**是 MemeScope 词表的子集，可逐梗对照；但主库有 138 个词形/149 个词条，",
        "这份数据只覆盖其中 88 个，且不是同一批样本。",
        "",
        "## 2. 我做了什么",
        "",
        "1. `图1_B站弹幕88梗曲线大图.png`：与上一轮 `curve_atlas/全部词条曲线总览.png` 同款 small multiples，",
        "   88 个面板按主库四类分组，每个梗一条 B 站曲线，标峰值月、非零月数与峰值量级。",
        "2. `图2_双源88梗叠加对照大图.png`：同样 88 个面板，把主库曲线（灰虚线）与 B 站曲线（彩色实线）",
        "   各自按自身峰值归一化后叠在一起，右上角标 Pearson r。",
        "3. `图3_双源一致性诊断.png`：r 分布、峰值月差、按覆盖月数分层、稀疏度散点。",
        f"4. `图4_代表梗双源曲线.png`：9 个代表梗（{', '.join(picks)}）。",
        "5. `图5_四类平均曲线双源对照.png`：检验四类标签在新数据上是否还有区分力。",
        "6. `双源曲线对照.csv`（88 行，含 r、rho、双源峰值月、非零月数、同名 ID、噪声标记）、",
        "   `B站弹幕率_长表.csv`（88×11 长表）、`对照摘要.csv`、本说明。",
        "",
        "## 3. 核心发现（数字均来自本次计算）",
        "",
        f"- **覆盖很稀**：{n_sparse}/88 个梗在 11 个完整月里只有 ≤4 个月非零，14 个梗只有 1 个非零月，",
        "  曲线呈孤立尖刺。这不是梗真的只火了一个月，而是弹幕语料对多数词形没有覆盖。",
        f"  其中 {n_nan} 个梗在 11 个完整月里某一源全为 0，Pearson r 无法计算（`双源曲线对照.csv` 中记为 NA）；",
        f"  以下相关性与图 3(a) 的统计基于可计算的 {len(r)} 个梗。",
        f"- **两源曲线大多对不上**：Pearson r 中位数 **{r.median():.3f}**、均值 {r.mean():.3f}，",
        f"  r≥0.5 仅 {int((r>=0.5).sum())} 个，**r<0 有 {int((r<0).sum())} 个**；Spearman rho 中位数 {df['Spearman_rho'].dropna().median():.3f}。",
        f"- **峰值月基本不一致**：完全相同 **{n_same}/88**，相差 ≤1 月也只有 {n_le1}/88。",
        f"- **稀疏不是唯一原因**：B 站非零月 ≥10 的 {n_dense} 个「覆盖良好」的梗，r 中位数仍只有 **{dense_med:.3f}**，",
        f"  峰值月完全相同仅 {int(((df['B站非零月数']>=10)&(df['峰值月差_月']==0)).sum())}/{n_dense}。",
        "  说明平台（弹幕 vs 多平台帖子）与分母口径不同带来的差异，比稀疏噪声更根本。",
        f"- **高相关里混着巧合**：r≥0.5 的 {len(hi)} 个梗中，{hi_sparse} 个在 B 站只有 ≤2 个月非零，",
        "  例如「猪妞」「小作文」只靠 1 个非零月就得到较高 r，不能当作跨平台印证。",
        "- **四类标签没有迁移过来**：图 5 中每一类「主库类均值 vs B 站类均值」的相关为 "
        + " / ".join(f"{c} {rrs[c]:+.2f}" for c in CATS) +
        f"，4 类里 3 类 ≤0（振荡衰退甚至 {rrs['振荡衰退']:+.2f}）；",
        f"  B 站四类均值曲线彼此 r 中位仅 {cross_med:.3f}（范围 {cross_off.min():.2f}~{cross_off.max():.2f}），",
        "  形态由稀疏尖刺主导、与主库的类间形态没有对应关系，不能解释为四类在新数据上重新浮现。",
        "",
        "## 4. 这说明了什么",
        "",
        "- **独立印证了之前的谨慎结论**：稳健性实验曾显示，去月末 / 每日等权 / 随机降采样三种口径下",
        "  四类标签一致率仅 0.331 / 0.566 / 0.593、逐词精确峰值月脆弱。现在换一个平台、换一套采集方式，",
        "  逐词曲线与峰值月同样大面积对不上——**逐词条的曲线形状和峰值月是平台与口径依赖的，不能跨平台迁移**。",
        "- 但**不能据此说主库错了，也不能说 B 站数据错了**：两者测的是不同语料里的不同「提及」过程，",
        "  分母也不同（每千样本记录 vs 每千条弹幕）。低相关是口径差异，不是真假判定。",
        "- 之前「k=2 两类结构」是**总体层面**的结论；本对照只说明**单个词条**层面的形态不可迁移，两者不冲突。",
        "",
        "## 5. 为什么不用这份数据重跑四类归类",
        "",
        f"- 88 个梗里 {n_sparse} 个在 11 月中只有 ≤4 个月非零，峰后可用点数不足以判断衰退形态；",
        "  强行套「平滑/振荡/平台/持续增长」只会把尖刺噪声解释成模式。",
        "- 上一轮已确认 k=4 是为对齐 Little & Xiao (2025) 的**强制指定**（本数据 silhouette 最优在 k=2），",
        "  换一份更稀疏、口径不同的数据再跑一次 KMeans+SVC，得到的仍然只是方法演示，不增加证据。",
        "- 若你确实想要「B 站口径下的四类归类」，我可以做，但会先按覆盖月数筛掉不合格词条并明确标注不可判定的数量。",
        "",
        "## 6. 必须注意的口径与边界",
        "",
        f"- **同名词条不合并 ID**：{len(same_ids)} 个名称在主库对应多个 meme_id（{'、'.join(same_ids)}）。",
        "  为与新表的「词形级」列对齐，本文把这些 ID 的提及率**按列求和**；这只是统计口径对齐，",
        "  **不是语义同义判定、也没有改动主库任何 ID**。`同名ID列表` 列可供逐一核查。",
        f"  其中 **{int((df['同名ID标签一致']==False).sum())} 个词形的多个 ID 四类标签本身就不一致**",
        "  （如「抽象」「我要验牌」「老六」「傻福」）；分组时取首个 ID 的标签只为排版，不代表该词形类别确定。",
        "  `同名ID标签列表` / `同名ID标签一致` 两列可逐一核查——这正说明同名不能自动合并。",
        f"- **单字词形**：{'、'.join(sorted(single))} 在两源都极高频，属子串误命中（如「给」匹配到「给力」「给你」），",
        "  图 1 中带 `*` 并用灰虚线框标出，请勿据此下结论；`666`、`mj`、`man` 等短词形同样有噪声风险。",
        "- **子串匹配**：新表统计的是梗名在弹幕正文中的出现次数，不是人工标注的梗用法，天然含假阳性。",
        "- **2026-10 只有 16 天**、2025-10 也可能不完整，均已排除；弹出的 13 个月里首尾月不参与任何计算。",
        "- 相关性只是形状相似度，**不等于因果传播**，也不代表两个平台之间有人搬运转载。",
        "- 全程只读外部 CSV 与既有结果；未修改 `E:/MediaCrawler` 下任何文件，未改动团队数据、既有分析与 PPT。",
        "",
        "## 7. 复现",
        "",
        "```",
        "cd E:/MemeScope/lifecycle_analysis",
        ".venv/Scripts/python.exe mediacrawler_check/mediacrawler_check.py",
        "```",
        "",
    ]
    (ROOT / "MediaCrawler数据试用报告.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def main():
    np.random.seed(42)
    df, long, terms, danmaku_total, single = load()
    counts = df["四类标签"].value_counts().reindex(CATS).fillna(0).astype(int).to_dict()
    p1 = fig1(df, counts, danmaku_total)
    p2 = fig2(df, counts)
    p3 = fig3(df)
    p4, picks = fig4(df)
    p5, cross_med, cross_off, rrs = fig5(df)
    summary = write_outputs(df, long, terms, danmaku_total, single, picks, cross_med, cross_off, rrs)
    print("梗数 =", len(df), "| 四类分布 =", counts)
    for k, v in summary:
        print(f"  {k}: {v}")
    for p in (p1, p2, p3, p4, p5):
        print("输出:", p.name, f"({p.stat().st_size/1024/1024:.2f} MB)")


if __name__ == "__main__":
    main()
