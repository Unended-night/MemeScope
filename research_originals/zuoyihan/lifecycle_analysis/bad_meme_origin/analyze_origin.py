# -*- coding: utf-8 -*-
"""
烂梗从哪来、怎么来、发酵多久 —— 主分析脚本（数据部分）。
口径全部写死在此，输出 CSV 供绘图与 PPT 使用。

关键定义（可辩护口径）：
  - "恶意/烂梗使用" = v11.19.2 库 is_malicious=1（平台非人工确认标签，非真值）
  - "确认梗用法" = is_meme=1
  - 从哪出现：平台 / 内容类型 / 词表 category / 成因机制
  - 怎么出现：六类成因机制的恶意率与富集
  - 发酵周期：每日序列首现→峰值→回落（用 v12.07 全量序列）
输入全部只读，输出仅写本目录。
"""
import os
import json
import sqlite3
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r"E:\MemeScope"
DB11 = os.path.join(ROOT, "complete_data", "data", "memescope.sqlite3")
DB12 = os.path.join(ROOT, "lifecycle_analysis", "input", "memescope.sqlite3")
CAT = os.path.join(ROOT, "complete_data", "data", "catalog.json")
LAB = os.path.join(ROOT, "lifecycle_analysis", "label_modeling", "逐梗弱标签.csv")
DAY = os.path.join(ROOT, "lifecycle_analysis", "meme_indicators", "每日热度序列.csv")
CAL = os.path.join(ROOT, "lifecycle_analysis", "annotation_calibration", "逐梗指标_标注校准版.csv")


def ro(p):
    return sqlite3.connect("file:" + os.path.abspath(p) + "?mode=ro", uri=True)


def shanghai_hour(ts):
    if not ts:
        return None
    try:
        d = datetime.fromisoformat(ts.replace("Z", "+00:00"))
        return d.astimezone(timezone(timedelta(hours=8))).hour
    except Exception:
        return None


def main():
    # ---------------- 1. 平台 × 内容类型 × 标注 ----------------
    c = ro(DB11)
    df = pd.read_sql_query("""
        SELECT platform, kind, is_meme, is_malicious, published_at
        FROM records
        WHERE is_meme IS NOT NULL
    """, c)
    c.close()
    df["hour_sh"] = df["published_at"].map(shanghai_hour)
    df["恶意"] = (df["is_malicious"] == 1).astype(int)
    df["梗用法"] = (df["is_meme"] == 1).astype(int)
    base = len(df)
    print("已标注记录:", base, "恶意:", df["恶意"].sum())

    rows = []
    for dim in ["platform", "kind"]:
        for val, g in df.groupby(dim):
            rows.append({"维度": dim, "类别": val, "记录数": len(g),
                         "恶意数": int(g["恶意"].sum()),
                         "恶意率": round(g["恶意"].mean(), 4),
                         "梗用法率": round(g["梗用法"].mean(), 4)})
    # 平台×类型交叉
    for (p, k), g in df.groupby(["platform", "kind"]):
        rows.append({"维度": "平台×类型", "类别": f"{p}/{k}", "记录数": len(g),
                     "恶意数": int(g["恶意"].sum()),
                     "恶意率": round(g["恶意"].mean(), 4),
                     "梗用法率": round(g["梗用法"].mean(), 4)})
    # 小时分布
    for h, g in df.groupby("hour_sh"):
        if pd.isna(h):
            continue
        rows.append({"维度": "小时(上海时)", "类别": f"{int(h):02d}时", "记录数": len(g),
                     "恶意数": int(g["恶意"].sum()),
                     "恶意率": round(g["恶意"].mean(), 4),
                     "梗用法率": round(g["梗用法"].mean(), 4)})
    source = pd.DataFrame(rows)
    source.to_csv(os.path.join(HERE, "来源_平台类型时段.csv"), index=False, encoding="utf-8-sig")
    print("=== 来源分析 ===")
    print(source[source["维度"].isin(["platform", "kind", "平台×类型"])].to_string(index=False))

    # ---------------- 2. 词表 category × 恶意 ----------------
    # 用 hits 把记录映射到 meme_id，再关联 category
    c = ro(DB11)
    hits = pd.read_sql_query("SELECT record_id, meme_id FROM hits", c)
    c.close()
    cat = json.load(open(CAT, encoding="utf-8"))
    cat_map = {x["id"]: x.get("category", "") for x in cat}
    hits["category"] = hits["meme_id"].map(cat_map)
    flag = df.set_index("记录id") if False else None
    # df 无 id 列，重新取带 id
    c = ro(DB11)
    df2 = pd.read_sql_query("""
        SELECT id, is_meme, is_malicious FROM records WHERE is_meme IS NOT NULL
    """, c)
    c.close()
    df2["恶意"] = (df2["is_malicious"] == 1).astype(int)
    hits2 = hits.merge(df2, left_on="record_id", right_on="id", how="inner")
    catrows = []
    for k, g in hits2.groupby("category"):
        catrows.append({"词表category": k, "命中数": len(g), "恶意命中数": int(g["恶意"].sum()),
                        "恶意率": round(g["恶意"].mean(), 4)})
    cat_df = pd.DataFrame(catrows).sort_values("恶意率", ascending=False)
    cat_df.to_csv(os.path.join(HERE, "来源_词表category恶意率.csv"), index=False, encoding="utf-8-sig")
    print("\n=== 词表 category 恶意率 ===")
    print(cat_df.to_string(index=False))

    # ---------------- 3. 成因机制（我方弱标签）逐梗恶意率 ----------------
    lab = pd.read_csv(LAB, encoding="utf-8-sig")
    cal = pd.read_csv(CAL, encoding="utf-8-sig")
    # each meme: 恶意记录数 / 命中记录数（来自 v11 全部记录，不限 is_meme）
    c = ro(DB11)
    hm = pd.read_sql_query("""
        SELECT h.meme_id, r.is_malicious, r.is_meme
        FROM hits h JOIN records r ON r.id=h.record_id
    """, c)
    c.close()
    hm["恶意"] = (hm["is_malicious"] == 1).astype(int)
    mm = hm.groupby("meme_id").agg(命中数=("恶意", "size"), 恶意数=("恶意", "sum")).reset_index()
    mm["恶意率"] = (mm["恶意数"] / mm["命中数"]).round(4)
    ml = lab.merge(mm, on="meme_id", how="left").merge(
        cal[["meme_id", "爆发集中度", "峰后回落比", "疲劳信号指数", "活跃天数"]], on="meme_id", how="left")
    mech = ml.groupby("弱标签_主导成因简").agg(
        词条数=("meme_id", "count"), 总命中=("命中数", "sum"), 总恶意=("恶意数", "sum"),
        恶意率中位=("恶意率", "median"), 爆发集中度中位=("爆发集中度", "median"),
        峰后回落中位=("峰后回落比", "median"), 疲劳中位=("疲劳信号指数", "median"),
        活跃天数中位=("活跃天数", "median")).round(3).reset_index()
    mech["恶意率_加权"] = (mech["总恶意"] / mech["总命中"]).round(4)
    mech.to_csv(os.path.join(HERE, "机制_成因恶意率与发酵特征.csv"), index=False, encoding="utf-8-sig")
    print("\n=== 成因机制 × 恶意率/发酵 ===")
    print(mech.to_string(index=False))
    ml.to_csv(os.path.join(HERE, "逐梗_恶意率与成因.csv"), index=False, encoding="utf-8-sig")

    # ---------------- 4. 发酵周期 ----------------
    day = pd.read_csv(DAY, encoding="utf-8-sig")
    day["日期"] = pd.to_datetime(day["日期"])
    cyc_rows = []
    for mid, g in day.groupby("meme_id"):
        g = g.sort_values("日期")
        s = g["校正率7日均"].fillna(0).values
        dates = g["日期"].values
        if len(s) < 30 or s.sum() <= 0:
            continue
        pk = int(np.argmax(s))
        first = int(np.argmax(s > 0))
        # 峰值前达到峰值10%的时点（起势）
        thr = 0.1 * s[pk]
        pre = np.where(s[:pk+1] >= thr)[0]
        rise = int(pre[0]) if len(pre) else first
        # 峰值后跌回峰值10%的时点（回落）
        post = np.where(s[pk:] <= thr)[0]
        fall = int(pk + post[0]) if len(post) else len(s) - 1
        days = (dates[1] - dates[0]).astype("timedelta64[D]").astype(int) if len(dates) > 1 else 1
        cyc_rows.append({
            "meme_id": mid,
            "首现日": str(dates[first])[:10],
            "峰值日": str(dates[pk])[:10],
            "起势天数": max(0, (pk - rise) * days),
            "回落天数": max(0, (fall - pk) * days),
            "总周期天数": max(0, (fall - rise) * days),
            "峰值": round(float(s[pk]), 3),
        })
    cyc = pd.DataFrame(cyc_rows)
    cyc = cyc.merge(lab[["meme_id", "弱标签_主导成因简", "弱标签_风险等级"]], on="meme_id", how="left")
    cyc = cyc.merge(mm[["meme_id", "恶意率"]], on="meme_id", how="left")
    cyc["恶意组"] = pd.cut(cyc["恶意率"], [-1, 0.05, 0.15, 1.01], labels=["低(<5%)", "中(5-15%)", "高(>15%)"])
    cyc.to_csv(os.path.join(HERE, "发酵周期_逐梗.csv"), index=False, encoding="utf-8-sig")
    print("\n=== 发酵周期（全体中位）===")
    print(cyc[["起势天数", "回落天数", "总周期天数"]].median().to_string())
    print("\n=== 按成因机制 ===")
    print(cyc.groupby("弱标签_主导成因简")[["起势天数", "回落天数", "总周期天数"]].median().round(1).to_string())
    print("\n=== 按恶意率分组 ===")
    print(cyc.groupby("恶意组", observed=True)[["起势天数", "回落天数", "总周期天数"]].median().round(1).to_string())
    cyc.groupby("弱标签_主导成因简")[["起势天数", "回落天数", "总周期天数"]].median().round(1).reset_index().to_csv(
        os.path.join(HERE, "发酵周期_按成因.csv"), index=False, encoding="utf-8-sig")
    cyc.groupby("恶意组", observed=True)[["起势天数", "回落天数", "总周期天数"]].median().round(1).reset_index().to_csv(
        os.path.join(HERE, "发酵周期_按恶意分组.csv"), index=False, encoding="utf-8-sig")
    print("\nDONE")


if __name__ == "__main__":
    main()
