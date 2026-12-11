# -*- coding: utf-8 -*-
"""
补算：贴吧、微博、B站恶意率，并生成PPT用对照图。

口径：
  - 严格平台恶意率：records.platform='tieba' / 'wb'，is_meme IS NOT NULL。
  - B站严格平台：标注库中 platform='bilibili' 的记录数为 0，因此不能计算真正的 B站平台恶意率。
  - B站相关文本（代理口径）：text/context/url 中出现 b站、bilibili、哔哩哔哩、b23.tv 的去重记录。
    这是“提到B站”的文本代理，不是 B站平台用户行为，也不是 B站平台恶意率。

输入只读；输出仅写入 bad_meme_origin 目录。
"""
import csv
import os
import sqlite3

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FuncFormatter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"E:\MemeScope"
DB11 = os.path.join(ROOT, "complete_data", "data", "memescope.sqlite3")
CSV_OUT = os.path.join(HERE, "平台恶意率_三口径.csv")
PROXY_OUT = os.path.join(HERE, "B站代理_来源平台构成.csv")
PNG_OUT = os.path.join(HERE, "图7_三平台恶意率对照.png")

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

BILI_KEYS = ["b站", "bilibili", "哔哩哔哩", "b23.tv"]


def ro(path):
    return sqlite3.connect("file:" + os.path.abspath(path) + "?mode=ro", uri=True)


def ratio(a, b):
    return a / b if b else 0.0


def main():
    c = ro(DB11)
    platform_rows = c.execute("""
        SELECT platform, COUNT(*) AS n,
               SUM(CASE WHEN is_malicious=1 THEN 1 ELSE 0 END) AS mal,
               SUM(CASE WHEN is_meme=1 THEN 1 ELSE 0 END) AS meme
        FROM records
        WHERE is_meme IS NOT NULL
        GROUP BY platform
        ORDER BY n DESC
    """).fetchall()
    platform = {p: {"n": n, "mal": mal, "meme": meme} for p, n, mal, meme in platform_rows}

    cols = ["lower(COALESCE(text,''))", "lower(COALESCE(context,''))", "lower(COALESCE(url,''))"]
    conds = []
    params = []
    for col in cols:
        for key in BILI_KEYS:
            conds.append(col + " LIKE ?")
            params.append("%" + key + "%")
    cond_sql = " OR ".join(conds)

    proxy_total = c.execute(
        """
        SELECT COUNT(*) AS n,
               SUM(CASE WHEN is_malicious=1 THEN 1 ELSE 0 END) AS mal,
               SUM(CASE WHEN is_meme=1 THEN 1 ELSE 0 END) AS meme
        FROM records
        WHERE is_meme IS NOT NULL AND (""" + cond_sql + ")", params
    ).fetchone()
    proxy_by_platform = c.execute(
        """
        SELECT platform, COUNT(*) AS n,
               SUM(CASE WHEN is_malicious=1 THEN 1 ELSE 0 END) AS mal,
               SUM(CASE WHEN is_meme=1 THEN 1 ELSE 0 END) AS meme
        FROM records
        WHERE is_meme IS NOT NULL AND (""" + cond_sql + ")" + """
        GROUP BY platform
        ORDER BY n DESC
        """, params
    ).fetchall()
    c.close()

    tieba = platform.get("tieba", {"n": 0, "mal": 0, "meme": 0})
    wb = platform.get("wb", {"n": 0, "mal": 0, "meme": 0})
    bili_strict = platform.get("bilibili", {"n": 0, "mal": 0, "meme": 0})
    proxy_n, proxy_mal, proxy_meme = proxy_total
    r_tieba = ratio(tieba["mal"], tieba["n"])
    r_wb = ratio(wb["mal"], wb["n"])
    r_proxy = ratio(proxy_mal, proxy_n)
    proxy_tieba_n = next((n for p, n, _, _ in proxy_by_platform if p == "tieba"), 0)
    proxy_tieba_share = ratio(proxy_tieba_n, proxy_n)

    rows = [
        {
            "口径": "严格平台",
            "类别": "贴吧（tieba）",
            "记录数": tieba["n"],
            "恶意数": tieba["mal"],
            "恶意率": round(r_tieba, 4),
            "说明": "platform=tieba；is_meme 非空",
        },
        {
            "口径": "严格平台",
            "类别": "微博（wb）",
            "记录数": wb["n"],
            "恶意数": wb["mal"],
            "恶意率": round(r_wb, 4),
            "说明": "platform=wb；is_meme 非空",
        },
        {
            "口径": "严格平台",
            "类别": "B站（bilibili）",
            "记录数": bili_strict["n"],
            "恶意数": bili_strict["mal"],
            "恶意率": "",
            "说明": "标注库无 bilibili 平台记录，不能计算平台恶意率",
        },
        {
            "口径": "文本代理",
            "类别": "B站相关文本",
            "记录数": proxy_n,
            "恶意数": proxy_mal,
            "恶意率": round(r_proxy, 4),
            "说明": "text/context/url 含 b站、bilibili、哔哩哔哩、b23.tv，去重；非平台字段",
        },
    ]
    with open(CSV_OUT, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["口径", "类别", "记录数", "恶意数", "恶意率", "说明"])
        writer.writeheader()
        writer.writerows(rows)

    with open(PROXY_OUT, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["来源平台", "记录数", "恶意数", "恶意率", "占B站相关文本比例"])
        for p, n, mal, _ in proxy_by_platform:
            writer.writerow([p, n, mal, round(ratio(mal, n), 4), round(ratio(n, proxy_n), 4)])

    fig = plt.figure(figsize=(12, 6.75), dpi=180, facecolor="#F7F9FC")
    fig.text(0.045, 0.94, "补充页 · 平台恶意率重算", fontsize=11, color="#5B6B7C", va="top")
    fig.text(0.045, 0.875, "贴吧、微博与 B站相关文本：严格平台 + 代理口径",
             fontsize=23, fontweight="bold", color="#16324F", va="top")
    fig.text(0.045, 0.825,
             "恶意 = v2026.11.19.2 标注库 is_malicious=1；仅统计 is_meme 非空记录（n=223,679）",
             fontsize=10, color="#5B6B7C", va="top")

    ax = fig.add_axes([0.075, 0.34, 0.57, 0.43], facecolor="white")
    labels = ["贴吧\n严格平台", "微博\n严格平台", "B站相关文本\n代理口径"]
    values = [r_tieba, r_wb, r_proxy]
    colors = ["#C0392B", "#2980B9", "#E67E22"]
    bars = ax.bar(labels, values, width=0.58, color=colors)
    for bar, v, n in zip(bars, values, [tieba["n"], wb["n"], proxy_n]):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 0.012,
                f"{v:.1%}\n(n={n:,})", ha="center", va="bottom", fontsize=10, color="#16324F")
    ax.set_ylim(0, 0.50)
    ax.set_ylabel("恶意标注占比", fontsize=10, color="#16324F")
    ax.yaxis.set_major_formatter(FuncFormatter(lambda y, _: f"{y:.0%}"))
    ax.tick_params(axis="x", labelsize=10, colors="#16324F")
    ax.tick_params(axis="y", labelsize=9, colors="#5B6B7C")
    ax.grid(axis="y", color="#E4EAF2", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ["top", "right"]:
        ax.spines[spine].set_visible(False)
    for spine in ["left", "bottom"]:
        ax.spines[spine].set_color("#D8E1EC")

    panel = FancyBboxPatch((0.70, 0.34), 0.25, 0.43,
                           boxstyle="round,pad=0.018,rounding_size=0.018",
                           transform=fig.transFigure, facecolor="white",
                           edgecolor="#D8E1EC", linewidth=1)
    fig.add_artist(panel)
    fig.text(0.725, 0.735, "关键读数", fontsize=13, fontweight="bold", color="#16324F", va="top")
    fig.text(0.725, 0.685,
             f"贴吧 {r_tieba:.1%} vs 微博 {r_wb:.1%}\n差 {r_tieba/r_wb:.1f} 倍（χ²=9339，p≈0）",
             fontsize=11, color="#16324F", va="top", linespacing=1.5)
    fig.text(0.725, 0.585,
             f"B站相关文本 {r_proxy:.1%}\nn={proxy_n:,}（关键词去重）",
             fontsize=11, color="#16324F", va="top", linespacing=1.5)
    fig.text(0.725, 0.475,
             f"注意：B站平台字段为 0 条\n{proxy_tieba_share:.1%} 的代理样本来自贴吧",
             fontsize=11, color="#C0392B", va="top", linespacing=1.5)

    fig.text(0.075, 0.245,
             "口径提醒：标注库没有 bilibili 平台字段；外部 B站弹幕数据也没有恶意标注。",
             fontsize=10, color="#C0392B", va="top")
    fig.text(0.075, 0.205,
             "因此 “B站相关文本” 只能作为提及 B站 的文本代理，不能解释为 B站平台恶意率。",
             fontsize=10, color="#C0392B", va="top")
    fig.text(0.075, 0.155,
             "结论：严格平台比较仍是贴吧 vs 微博，贴吧显著更高；B站相关文本的高值主要来自贴吧评论区语境。",
             fontsize=11, color="#16324F", va="top")
    fig.text(0.045, 0.06,
             "数据来源：MemeScope v2026.11.19.2 标注库；统计为群体比例，不判定单个词条。",
             fontsize=9, color="#7A8798", va="bottom")
    fig.text(0.955, 0.06, "05", fontsize=10, color="#7A8798", ha="right", va="bottom")

    fig.savefig(PNG_OUT, dpi=180, bbox_inches=None, facecolor=fig.get_facecolor())
    plt.close(fig)

    print("=== 三口径恶意率 ===")
    for row in rows:
        print(row)
    print("=== B站代理来源构成 ===")
    for row in proxy_by_platform:
        print(row)
    print("SAVED:", CSV_OUT)
    print("SAVED:", PROXY_OUT)
    print("SAVED:", PNG_OUT)


if __name__ == "__main__":
    main()
