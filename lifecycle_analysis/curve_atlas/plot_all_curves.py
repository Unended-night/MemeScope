# -*- coding: utf-8 -*-
"""
MemeScope 全部 149 个梗的月度出现曲线「图谱」大图。

输出（均在脚本所在目录）：
  全部词条曲线总览.png    一张大图 = 149 个小面板（small multiples），按四类分组
  四类曲线形态热力图.png  149 行 x 11 月，逐行按峰值归一化，一眼看全所有形态
  四类曲线叠加大图.png    2x2，每类全部曲线叠加 + 均值线，检查类内是否同形
  面板索引.csv            每个梗在大图中的行列位置，便于按名字定位
  说明.md                 口径、读图方法与限制

数据只读：monthly_curves.csv 与 pattern_replication/四类归类简表.csv；不改动任何既有文件。
"""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
CURVES = BASE / "monthly_curves.csv"
LABELS = BASE / "pattern_replication" / "四类归类简表.csv"

CATS = ["平滑衰退", "振荡衰退", "平台维持", "持续增长"]
CAT_EN = {"平滑衰退": "Smooth Decay", "振荡衰退": "Oscillatory Decay",
          "平台维持": "Plateau", "持续增长": "Sustained Growth"}
COLORS = {"平滑衰退": "#2F6FB5", "振荡衰退": "#E07A2F",
          "平台维持": "#2E9E7B", "持续增长": "#8B5CF6"}
CAT_NOTE = {"平滑衰退": "峰值后单调回落", "振荡衰退": "本数据中多为「带噪声的快衰」，非真振荡",
            "平台维持": "峰值后维持较高水平", "持续增长": "多为峰值落在窗口末月的右截断"}

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.autolayout"] = False
plt.rcParams["savefig.dpi"] = 150

MONTHS = ["2025-11", "2025-12", "2026-01", "2026-02", "2026-03", "2026-04",
          "2026-05", "2026-06", "2026-07", "2026-08", "2026-09"]
MONTH_SHORT = [m[2:].replace("-", "-") for m in MONTHS]  # 25-11 ... 26-09
X = np.arange(len(MONTHS))
NCOL = 7


def load():
    c = pd.read_csv(CURVES)
    t = pd.read_csv(LABELS)
    c = c[c["month"].isin(MONTHS)].copy()
    # 每个梗一行 11 月曲线，缺失补 0（本数据实际无缺失）
    wide = (c.pivot_table(index="meme_id", columns="month", values="rate_per_1000",
                          aggfunc="sum", fill_value=0.0)
              .reindex(columns=MONTHS, fill_value=0.0))
    wide_mentions = (c.pivot_table(index="meme_id", columns="month", values="mentions",
                                   aggfunc="sum", fill_value=0.0)
                       .reindex(columns=MONTHS, fill_value=0.0))
    names = c.drop_duplicates("meme_id").set_index("meme_id")["meme_name"].to_dict()

    rel_order = {"高": 0, "中": 1, "低": 2}
    t = t.copy()
    t["可靠性序"] = t["可靠性"].map(rel_order).fillna(9)
    t["峰值月序"] = t["峰值月"].apply(lambda m: MONTHS.index(m) if m in MONTHS else -1)
    t["类别序"] = t["四类标签中文"].apply(lambda p: CATS.index(p) if p in CATS else 9)
    t = t.sort_values(["类别序", "可靠性序", "峰值月序", "meme_id"]).reset_index(drop=True)

    rows = []
    for _, r in t.iterrows():
        mid = r["meme_id"]
        y = wide.loc[mid].to_numpy(dtype=float)
        rows.append({
            "meme_id": mid, "名称": r["名称"], "类别": r["四类标签中文"],
            "可靠性": r["可靠性"], "峰值月": r["峰值月"],
            "排除": bool(not r["是否参与训练"]),
            "排除原因": r["排除原因"] if isinstance(r["排除原因"], str) else "",
            "y": y, "提及总数": int(wide_mentions.loc[mid].sum()),
            "峰值率": float(y.max()),
        })
    return pd.DataFrame(rows), names


def short_name(s, n=9):
    s = str(s)
    return s if len(s) <= n else s[:n] + "…"


# ---------------------------------------------------------------- 主图
def make_atlas(df):
    counts = df["类别"].value_counts().reindex(CATS).fillna(0).astype(int).to_dict()
    group_rows = {c: int(np.ceil(counts[c] / NCOL)) for c in CATS}

    layout = ["title"]
    for c in CATS:
        layout.append(("group", c))
        layout += [("panel", c)] * group_rows[c]
    layout.append("footer")
    nrows = len(layout)
    # 行高：总标题 / 组标题 / 面板 / 页脚
    hr = [1.7]
    for l in layout[1:-1]:
        hr.append(0.42 if (isinstance(l, tuple) and l[0] == "group") else 1.0)
    hr.append(0.78)

    fig = plt.figure(figsize=(24, 32), dpi=150)
    gs = fig.add_gridspec(nrows=nrows, ncols=NCOL, height_ratios=hr,
                          hspace=0.34, wspace=0.20,
                          left=0.028, right=0.988, top=0.982, bottom=0.022)

    # 顶部标题区
    ax = fig.add_subplot(gs[0, :])
    ax.axis("off")
    ax.text(0.0, 0.86, "MemeScope · 全部 149 个梗的月度出现曲线总览", fontsize=22,
            fontweight="bold", color="#1A2332", va="center")
    ax.text(0.0, 0.55, "区间 2025-11 ~ 2026-09（11 个完整月） · 纵轴为每千样本提及率，已消除各月采样量差异",
            fontsize=11.5, color="#4A5568", va="center")
    ax.text(0.0, 0.27, "按 Little & Xiao (2025) 四类流程分组排列；各面板独立纵轴，只比较曲线形状；红点＝峰值月；虚线框＝未参与训练的排除词条",
            fontsize=10.2, color="#718096", va="center")
    # 图例
    x0, step = 0.545, 0.113
    for i, c in enumerate(CATS):
        x = x0 + i * step
        ax.add_patch(Rectangle((x, 0.60), 0.018, 0.22, transform=ax.transAxes,
                               facecolor=COLORS[c], edgecolor="none"))
        ax.text(x + 0.024, 0.71, f"{c} {counts[c]}", transform=ax.transAxes,
                fontsize=10.2, color=COLORS[c], fontweight="bold", va="center")

    # 面板
    idx = {"累计": 0}
    panel_records = []
    row_of_group = {}
    for ri, l in enumerate(layout[1:-1], start=1):
        if isinstance(l, tuple) and l[0] == "group":
            c = l[1]
            g = fig.add_subplot(gs[ri, :])
            g.axis("off")
            g.add_patch(Rectangle((0.0, 0.08), 1.0, 0.012, transform=g.transAxes,
                                  facecolor=COLORS[c], edgecolor="none", alpha=0.55))
            g.text(0.0, 0.52,
                   f"{c}  {CAT_EN[c]}   ·   {counts[c]} 个   ·   {CAT_NOTE[c]}",
                   fontsize=13.5, color=COLORS[c], fontweight="bold", va="center")
            row_of_group[c] = ri
            continue
        c = l[1]
        sub = df[df["类别"] == c].reset_index(drop=True)
        # 该组内的第几个面板行
        local_row = ri - row_of_group[c] - 1
        for col in range(NCOL):
            k = local_row * NCOL + col
            a = fig.add_subplot(gs[ri, col])
            if k >= len(sub):
                a.axis("off")
                continue
            r = sub.iloc[k]
            y = r["y"]
            col_c = COLORS[c]
            ymax = float(y.max()) if y.max() > 0 else 1.0
            a.set_xlim(-0.35, len(MONTHS) - 0.65)
            a.set_ylim(0, ymax * 1.20)
            a.fill_between(X, y, 0, color=col_c, alpha=0.16, linewidth=0)
            a.plot(X, y, color=col_c, lw=1.9, solid_capstyle="round",
                   alpha=0.65 if r["排除"] else 1.0)
            p = int(np.argmax(y))
            a.scatter([p], [y[p]], s=22, color="#C0392B", edgecolor="white",
                      linewidth=0.7, zorder=5, clip_on=False)
            a.set_xticks([])
            a.set_yticks([])
            a.set_facecolor("#FBFCFE")
            for sp in a.spines.values():
                sp.set_linewidth(0.7)
                sp.set_color("#D7DCE3" if not r["排除"] else "#9AA0A6")
                if r["排除"]:
                    sp.set_linestyle((0, (3, 2)))
            title = short_name(r["名称"]) + ("（排除）" if r["排除"] else "")
            a.set_title(title, loc="left", fontsize=8.6,
                        color=col_c if not r["排除"] else "#7A808A",
                        fontweight="bold", pad=2.5)
            # 峰值落在末月时红点会顶到面板右上角，故把标注放在标题行右侧，避免压住曲线
            pk = r["峰值月"][2:] if isinstance(r["峰值月"], str) else ""
            a.set_title(f"{pk} · {r['可靠性']}", loc="right", fontsize=6.8,
                        color="#6B7280", fontweight="normal", pad=2.5)
            a.text(0.02, 0.06, f"max {ymax:.1f}‰", transform=a.transAxes,
                   ha="left", va="bottom", fontsize=6.0, color="#9AA0A6",
                   bbox=dict(facecolor="white", edgecolor="none", alpha=0.78, pad=0.6))
            panel_records.append({
                "meme_id": r["meme_id"], "名称": r["名称"], "类别": c,
                "大图布局行": ri, "大图列": col + 1, "组内序号": k + 1,
                "峰值月": r["峰值月"], "峰值率每千": round(ymax, 3),
                "可靠性": r["可靠性"], "是否排除": r["排除"],
                "排除原因": r["排除原因"], "主区间提及总数": r["提及总数"],
            })
            idx["累计"] += 1

    # 页脚
    f = fig.add_subplot(gs[nrows - 1, :])
    f.axis("off")
    f.set_xlim(0, 1)
    for i, m in enumerate(MONTH_SHORT):
        px = 0.028 + (i / (len(MONTHS) - 1)) * 0.944
        f.text(px, 0.74, m, ha="center", va="center", fontsize=10.5, color="#4A5568")
    f.add_patch(Rectangle((0.028, 0.54), 0.944, 0.012, transform=f.transAxes,
                          facecolor="#CBD2DC", edgecolor="none"))
    f.text(0.0, 0.20,
           "横轴统一为 11 个完整月；2025-10 / 2026-10 为采样半月，未计入。各面板纵轴独立（左下角标注该面板峰值量级），不可跨面板比较幅度。",
           fontsize=10.2, color="#4A5568", va="center")
    f.text(1.0, 0.20, "数据源：MemeScope 主库（只读） · 归类来自 pattern_replication/四类归类简表.csv",
           fontsize=9.8, color="#718096", va="center", ha="right")

    out = ROOT / "全部词条曲线总览.png"
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    return out, pd.DataFrame(panel_records), counts


# ---------------------------------------------------------------- 热力图
def make_heatmap(df):
    order = pd.Categorical(df["类别"], categories=CATS, ordered=True)
    d = df.assign(_o=order).sort_values(["_o", "可靠性", "峰值月", "meme_id"]).reset_index(drop=True)
    M = np.vstack([r / r.max() if r.max() > 0 else r for r in d["y"].to_numpy()])
    n = len(d)

    fig = plt.figure(figsize=(13, 27), dpi=150)
    gs = fig.add_gridspec(2, 1, height_ratios=[1, 34], hspace=0.02,
                          left=0.245, right=0.84, top=0.975, bottom=0.035)
    h = fig.add_subplot(gs[0, 0]); h.axis("off")
    h.text(0.0, 0.72, "149 个梗 · 月度形态热力图", fontsize=17, fontweight="bold",
           color="#1A2332", va="center")
    h.text(0.0, 0.28, "每行按该梗自身峰值归一化（0–1）；颜色越深＝该月越接近自身峰值。按四类分组，组间以白线分隔；右侧色条标注类别；带 * 的为排除词条。",
           fontsize=9.8, color="#4A5568", va="center")

    ax = fig.add_subplot(gs[1, 0])
    ax.imshow(M, aspect="auto", cmap="YlOrRd", vmin=0, vmax=1,
              extent=(0, len(MONTHS), n, 0), interpolation="nearest")
    ax.set_xlim(0, len(MONTHS) + 2.4)
    ax.set_ylim(n, 0)
    ax.set_xticks(np.arange(len(MONTHS)) + 0.5, MONTH_SHORT, fontsize=8.5, rotation=45, ha="right")
    ax.set_yticks(np.arange(n) + 0.5)
    labels = [f"{short_name(x, 11)}" + ("  *" if e else "") for x, e in zip(d["名称"], d["排除"])]
    ax.set_yticklabels(labels, fontsize=7.2)
    for i, (lab, c) in enumerate(zip(ax.get_yticklabels(), d["类别"])):
        lab.set_color("#7A808A" if d.iloc[i]["排除"] else COLORS[c])
    ax.tick_params(axis="y", pad=4, length=0)
    ax.tick_params(axis="x", length=3)
    for sp in ax.spines.values():
        sp.set_visible(False)

    # 组分隔线与右侧组名
    pos = 0
    for c in CATS:
        cnt = int((d["类别"] == c).sum())
        if cnt == 0:
            continue
        if pos > 0:
            ax.axhline(pos, color="white", lw=2.2)
        ax.add_patch(Rectangle((len(MONTHS) + 0.12, pos + 0.05), 0.16, cnt - 0.1,
                               facecolor=COLORS[c], edgecolor="none"))
        ax.text(len(MONTHS) + 0.42, pos + cnt / 2, f"{c}  {cnt}",
                fontsize=9.6, color=COLORS[c], fontweight="bold", va="center")
        pos += cnt

    out = ROOT / "四类曲线形态热力图.png"
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    return out


# ---------------------------------------------------------------- 叠加图
def make_overlay(df):
    fig, axes = plt.subplots(2, 2, figsize=(15, 9.5), dpi=150)
    fig.suptitle("四类内部是否真的「同形」？—— 类内全部曲线叠加", fontsize=17,
                 fontweight="bold", color="#1A2332", y=0.975)
    for ax, c in zip(axes.ravel(), CATS):
        sub = df[df["类别"] == c]
        arr = np.vstack([r / r.max() if r.max() > 0 else r for r in sub["y"].to_numpy()])
        for row in arr:
            ax.plot(X, row, color=COLORS[c], lw=0.8, alpha=0.22)
        mu = arr.mean(axis=0)
        sd = arr.std(axis=0)
        ax.fill_between(X, np.clip(mu - sd, 0, None), np.clip(mu + sd, 0, None),
                        color=COLORS[c], alpha=0.10, linewidth=0)
        ax.plot(X, mu, color="#1A2332", lw=2.6, label="类内均值", zorder=4)
        ax.set_title(f"{c}  {CAT_EN[c]}   ·   n={len(sub)}", fontsize=12.5,
                     color=COLORS[c], fontweight="bold")
        ax.set_ylim(0, 1.08)
        ax.set_xticks(X, MONTH_SHORT, rotation=45, ha="right", fontsize=8)
        ax.set_ylabel("相对自身峰值", fontsize=9)
        ax.grid(axis="y", ls=":", color="#D7DCE3", lw=0.7)
        ax.set_axisbelow(True)
        for sp in ["top", "right"]:
            ax.spines[sp].set_visible(False)
        ax.legend(fontsize=8.5, loc="lower left", frameon=False)
    fig.text(0.5, 0.022,
             "每条曲线按自身峰值归一化；彩色细线为单个梗，黑线为类内均值，浅带为 ±1 标准差。类内离散度大说明「同类」并不等于形态一致。",
             ha="center", fontsize=9.6, color="#4A5568")
    fig.subplots_adjust(left=0.07, right=0.985, top=0.905, bottom=0.145, hspace=0.36, wspace=0.20)
    out = ROOT / "四类曲线叠加大图.png"
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    return out


def write_readme(df, counts, idx_df):
    rel = df["可靠性"].value_counts().to_dict()
    excl = int(df["排除"].sum())
    boundary = int((df["峰值月"] == MONTHS[-1]).sum())
    lines = [
        "# 全部梗月度出现曲线图谱 · 说明",
        "",
        "## 1. 这张大图是什么",
        "",
        f"`全部词条曲线总览.png` 把 **{len(df)} 个梗**的月度出现曲线画进**同一张图**：每个梗一个小面板，",
        f"按四类分组（{' / '.join(f'{c} {counts[c]}' for c in CATS)}），共 7 列。",
        "配套两张辅助视角：`四类曲线形态热力图.png`（149 行 × 11 月，一眼看全峰值位置）、",
        "`四类曲线叠加大图.png`（每类全部曲线叠加 + 均值，检查类内是否同形）。",
        "`面板索引.csv` 记录每个梗在大图中的布局行列，便于按名字定位。",
        "",
        "## 2. 数据口径",
        "",
        "- 曲线来源：既有 `monthly_curves.csv` 的 `rate_per_1000`（每千样本提及率），",
        "  即该月命中数 ÷ 当月样本数 × 1000，用来消除各月爬取样量差异。",
        f"- 区间：**{MONTHS[0]} ~ {MONTHS[-1]}，11 个完整月**；2025-10 / 2026-10 为采样半月，不计入。",
        f"- 覆盖：{len(df)} 个梗 × 11 月全部有值，无缺失、无全零曲线；与 `pattern_replication/四类归类简表.csv` 的 149 个 ID 一一对应。",
        "- 主库只读，未修改团队数据与任何既有结果。",
        "",
        "## 3. 怎么读主图",
        "",
        "- **每个面板独立纵轴**：只看形状，不要跨面板比高低；面板左下角 `max N‰` 标出该梗的峰值量级。",
        "  例：单字词形「给」峰值约 153‰，绝大多数梗在个位数到十几‰，共用纵轴会把小梗压成直线。",
        "- **红点**＝该梗峰值月；右上角 `26-05 · 高` 依次是峰值月与归类可靠性（高 / 中 / 低）。",
        "- **虚线灰框 + （排除）**：4 个未参与训练的词条（3 个单字词形误命中 + 1 个样本不足），曲线仍画出但请勿据此下结论。",
        "- 组标题给出类别名、英文、词条数和一句话提醒；顶部有四类配色图例，底部有统一月份轴。",
        "",
        "## 4. 必须一起看的限制",
        "",
        f"- 四类标签是**仿 Little & Xiao (2025) 流程的方法演示性标签**，不是本数据自然浮现的稳定分类：",
        "  本数据 silhouette 最优在 k=2（0.404），k=4 仅 0.316。",
        f"- 最大类「振荡衰退」{counts['振荡衰退']} 个是匈牙利算法**强制配对**的产物（被迫倍数 3.019，峰后回升次数 0），",
        "  本质是带月度噪声的快速衰退，不是论文定义的振荡。",
        f"- 「持续增长」{counts['持续增长']} 个中大量峰值落在 {MONTHS[-1]}（窗口末月），属于右截断，不能说它们仍在增长；",
        f"  全表峰值落在末月的共 {boundary} 个。",
        f"- 归类可靠性：高 {rel.get('高', 0)} / 中 {rel.get('中', 0)} / 低 {rel.get('低', 0)}；",
        "  去月末、每日等权、随机降采样三种口径下四类标签一致率仅 0.331 / 0.566 / 0.593。",
        f"- 排除词条 {excl} 个；同名条目未合并，共现与归类都不等于因果机制。",
        "",
        "## 5. 复现",
        "",
        "```",
        "cd E:/MemeScope/lifecycle_analysis",
        ".venv/Scripts/python.exe curve_atlas/plot_all_curves.py",
        "```",
        "",
        "脚本只读 `monthly_curves.csv` 与 `pattern_replication/四类归类简表.csv`，输出全部落在本目录。",
        "",
    ]
    (ROOT / "说明.md").write_text("\n".join(lines), encoding="utf-8")
    idx_df.to_csv(ROOT / "面板索引.csv", index=False, encoding="utf-8-sig")


def main():
    df, names = load()
    atlas, idx_df, counts = make_atlas(df)
    heat = make_heatmap(df)
    over = make_overlay(df)
    write_readme(df, counts, idx_df)
    print("词条数 =", len(df))
    print("四类分布 =", counts)
    print("可靠性 =", df["可靠性"].value_counts().to_dict())
    print("排除 =", int(df["排除"].sum()), "| 峰值在末月 =", int((df["峰值月"] == MONTHS[-1]).sum()))
    for p in (atlas, heat, over):
        print("输出:", p.name, f"({p.stat().st_size / 1024 / 1024:.2f} MB)")


if __name__ == "__main__":
    main()
