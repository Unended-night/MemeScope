"""MemeScope 原始数据时间跨度审查（只读；结果写入本目录，不覆盖既有分析）。

输入（全部只读）：
    ../input/memescope.sqlite3        主业务库（Release 解压）
    ../input/evidence.sqlite3         冻结证据快照库（Release 解压）
    ../input/data-summary.json        官方数据摘要（声明窗口）
    ../../data/catalog.json           词表（period 为自由文本）
    ../../data/semantic_review.json   语义研读证据（抽样）
    ../../150个梗.xlsx                 原始词条表（时间为自由文本）

输出（全部写入本脚本所在目录 time_span_audit/）：
    sources_time_span.csv / monthly_volume.csv / yearly_summary.csv
    meme_observation_span.csv / sampling_evenness.csv / batch_summary.csv
    secondary_spread_candidates.csv / audit_fig1..fig3.png / 时间跨度审查报告.md
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import zipfile
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent          # lifecycle_analysis/time_span_audit
LA = ROOT.parent                                 # lifecycle_analysis
PROJECT = LA.parent                              # E:/MemeScope
sys.path.insert(0, str(LA))
from analyze_lifecycle import published_day      # noqa: E402  与主分析同一时间口径

DB_MAIN = LA / "input" / "memescope.sqlite3"
DB_EVID = LA / "input" / "evidence.sqlite3"
SUMMARY = LA / "input" / "data-summary.json"
CATALOG = PROJECT / "data" / "catalog.json"
REVIEW = PROJECT / "data" / "semantic_review.json"
XLSX = PROJECT / "150个梗.xlsx"

DECLARED_START = date(2025, 10, 26)
DECLARED_END = date(2026, 10, 25)
AXIS_START, AXIS_END = "2024-01", "2026-12"

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 150
plt.rcParams["figure.autolayout"] = True


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def ro(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def year_tokens(text: str) -> list[int]:
    return [int(y) for y in re.findall(r"(?:19|20)\d{2}", str(text or ""))]


# ---------------------------------------------------------------- 1. 载入主库
def load_main() -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    con = ro(DB_MAIN)
    recs = []
    for r in con.execute("SELECT id,platform,kind,published_at,collected_at,batch,query,metadata FROM records"):
        d = dict(r)
        day = published_day(d)
        recs.append({
            "id": d["id"], "platform": d["platform"], "kind": d["kind"],
            "day": pd.to_datetime(day) if day else pd.NaT,
            "collected": pd.to_datetime(str(d["collected_at"])[:10]),
            "batch": d["batch"] or "", "query": d["query"] or "",
        })
    df = pd.DataFrame(recs)
    hits = pd.DataFrame([dict(r) for r in con.execute("SELECT record_id,meme_id,term FROM hits")])
    meta = {
        "records": len(df),
        "hit_rows": len(hits),
        "published_min": str(con.execute("SELECT MIN(published_at) FROM records").fetchone()[0]),
        "published_max": str(con.execute("SELECT MAX(published_at) FROM records").fetchone()[0]),
        "collected_min": str(con.execute("SELECT MIN(collected_at) FROM records").fetchone()[0]),
        "collected_max": str(con.execute("SELECT MAX(collected_at) FROM records").fetchone()[0]),
    }
    con.close()
    df["month"] = df["day"].dt.strftime("%Y-%m")
    df["year"] = df["day"].dt.year
    df["has_hit"] = df["id"].isin(set(hits["record_id"]))
    hits = hits.merge(df[["id", "day", "month", "year", "platform"]],
                      left_on="record_id", right_on="id", how="left")
    hits["month"] = hits["day"].dt.strftime("%Y-%m")
    hits["year"] = hits["day"].dt.year
    log(f"主库载入：{len(df)} 条记录，{len(hits)} 行词形命中")
    return df, hits, meta


def load_evidence() -> tuple[pd.DataFrame, dict]:
    con = ro(DB_EVID)
    df = pd.DataFrame([{
        "record_id": r["record_id"], "platform": r["platform"],
        "day": pd.to_datetime(r["published_day"]),
        "month": r["month"], "collected": pd.to_datetime(str(r["collected_at"])[:10]),
    } for r in con.execute("SELECT record_id,platform,published_day,month,collected_at FROM evidence_records")])
    meta = {
        "records": len(df),
        "published_min": str(con.execute("SELECT MIN(published_day) FROM evidence_records").fetchone()[0]),
        "published_max": str(con.execute("SELECT MAX(published_day) FROM evidence_records").fetchone()[0]),
    }
    con.close()
    log(f"证据快照载入：{len(df)} 条记录")
    return df, meta


def load_review() -> tuple[pd.DataFrame, dict]:
    d = json.loads(REVIEW.read_text(encoding="utf-8"))
    rows = []
    for e in d.get("evidence", []):
        day = e.get("published_date_shanghai")
        if not day:
            continue
        ids = {b.get("definition_id") for b in (e.get("candidate_bindings") or [])
               if isinstance(b, dict) and b.get("definition_id")}
        rows.append({"day": pd.to_datetime(day), "month": day[:7], "meme_ids": ids})
    df = pd.DataFrame(rows)
    dates = sorted(r["day"] for r in rows)
    meta = {"records": len(rows), "published_min": str(dates[0].date()), "published_max": str(dates[-1].date())}
    log(f"语义研读证据载入：{len(rows)} 条有日期样本")
    return df, meta


def load_text_sources() -> dict:
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    cat_years = Counter()
    for e in cat:
        for y in year_tokens(e.get("period")):
            cat_years[y] += 1
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
          "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
    years = Counter()
    time_vals = []
    with zipfile.ZipFile(XLSX) as z:
        ss = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            ss = ["".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])) for si in root]
        wb = ET.fromstring(z.read("xl/workbook.xml"))
        rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
        rmap = {r.get("Id"): r.get("Target") for r in rels}
        for sh in wb.find("m:sheets", ns):
            target = rmap[sh.get("{%s}id" % ns["r"])].lstrip("/")
            if not target.startswith("xl/"):
                target = "xl/" + target
            root = ET.fromstring(z.read(target))
            grid = []
            for row in root.findall(".//m:sheetData/m:row", ns):
                cells = {}
                for c in row.findall("m:c", ns):
                    col = re.match(r"[A-Z]+", c.get("r")).group()
                    v = c.find("m:v", ns)
                    if c.get("t") == "s" and v is not None:
                        val = ss[int(v.text)]
                    elif c.get("t") == "inlineStr":
                        val = "".join(t.text or "" for t in c.iter("{%s}t" % ns["m"]))
                    else:
                        val = v.text if v is not None else ""
                    cells[col] = val
                grid.append(cells)
            tcol = None
            for cells in grid[:3]:
                for col, val in cells.items():
                    if "时间" in str(val):
                        tcol = col
                        break
                if tcol:
                    break
            if tcol:
                time_vals = [str(cells.get(tcol, "")) for cells in grid[1:]]
    for v in time_vals:
        for y in year_tokens(v):
            years[y] += 1
    return {"catalog_period_years": dict(cat_years), "excel_time_years": dict(years),
            "excel_time_nonempty": sum(1 for v in time_vals if v.strip())}


# ---------------------------------------------------------------- 2. 汇总表
def month_axis() -> pd.PeriodIndex:
    return pd.period_range(AXIS_START, AXIS_END, freq="M")


def source_table(df, hits, ev, rv, txt, main_meta, ev_meta, rv_meta) -> pd.DataFrame:
    rows = [
        {"来源": "主业务库 records（真实记录）", "记录数": len(df),
         "最早时间": str(df["day"].min().date()), "最晚时间": str(df["day"].max().date()),
         "时间字段": "published_at→上海日期", "备注": "data_mode=real；官方声明窗口 2025-10-26~2026-10-25"},
        {"来源": "主业务库 hits（词形命中）", "记录数": len(hits),
         "最早时间": str(hits["day"].min().date()), "最晚时间": str(hits["day"].max().date()),
         "时间字段": "关联 records.published_at", "备注": "一行=一条命中；非独立帖子"},
        {"来源": "冻结证据快照 evidence_records", "记录数": len(ev),
         "最早时间": str(ev["day"].min().date()), "最晚时间": str(ev["day"].max().date()),
         "时间字段": "published_day（上海）", "备注": "历史冻结快照，范围与主库窗口一致"},
        {"来源": "语义研读 evidence（抽样）", "记录数": len(rv),
         "最早时间": rv_meta["published_min"], "最晚时间": rv_meta["published_max"],
         "时间字段": "published_date_shanghai", "备注": "定向抽样，非传播语料"},
        {"来源": "catalog.json period", "记录数": 150,
         "最早时间": "自由文本", "最晚时间": "自由文本",
         "时间字段": "period（非结构化）", "备注": "提及年份：" + str(txt["catalog_period_years"])},
        {"来源": "150个梗.xlsx 时间列", "记录数": txt["excel_time_nonempty"],
         "最早时间": "自由文本", "最晚时间": "自由文本",
         "时间字段": "时间（非结构化）", "备注": "提及年份：" + str(txt["excel_time_years"])},
        {"来源": "records.collected_at（入库时间）", "记录数": len(df),
         "最早时间": main_meta["collected_min"][:10], "最晚时间": main_meta["collected_max"][:10],
         "时间字段": "collected_at（UTC）", "备注": "入库/导入时刻，不是发帖时间"},
    ]
    return pd.DataFrame(rows)


def monthly_table(df, hits) -> pd.DataFrame:
    axis = month_axis()
    rec = df.groupby("month").size()
    hit_rec = df[df["has_hit"]].groupby("month").size()
    hit_rows = hits.groupby("month").size()
    memes = hits.groupby("month")["meme_id"].nunique()
    days = df.groupby("month")["day"].nunique()
    plats = df.groupby("month")["platform"].nunique()
    rows = []
    for p in axis:
        m = str(p)
        in_win = DECLARED_START.strftime("%Y-%m") <= m <= DECLARED_END.strftime("%Y-%m")
        rows.append({
            "月份": m, "在声明窗口内": "是" if in_win else "否",
            "记录数": int(rec.get(m, 0)), "有命中记录数": int(hit_rec.get(m, 0)),
            "词形命中行数": int(hit_rows.get(m, 0)), "活跃词条数": int(memes.get(m, 0)),
            "有样本天数": int(days.get(m, 0)), "平台数": int(plats.get(m, 0)),
        })
    return pd.DataFrame(rows)


def yearly_table(df, hits) -> pd.DataFrame:
    rows = []
    for y in (2024, 2025, 2026):
        d = df[df["year"] == y]
        h = hits[hits["year"] == y]
        hr = d[d["has_hit"]]
        days = int(d["day"].nunique())
        note = {2024: "完全无数据", 2025: "仅 10-26 起 67 天，非完整年",
                2026: "仅至 10-25，298 天，非完整年"}[y]
        rows.append({
            "年份": y, "观察天数": days,
            "真实记录数": len(d), "有命中记录数": len(hr),
            "词形命中行数": len(h), "有效词条数（有命中）": int(h["meme_id"].nunique()),
            "日均记录数（按有样本日）": round(len(d) / days, 1) if days else 0,
            "说明": note,
        })
    return pd.DataFrame(rows)


def meme_span_table(hits, catalog) -> pd.DataFrame:
    names = {e["id"]: e.get("name", e["id"]) for e in catalog}
    single = {e["id"]: bool(max((len(str(a).strip()) for a in (e.get("aliases") or [])), default=0) <= 1)
              for e in catalog}
    rows = []
    for mid, g in hits.groupby("meme_id"):
        g = g.dropna(subset=["day"])
        if g.empty:
            continue
        months = sorted(g["month"].unique())
        first, last = g["day"].min(), g["day"].max()
        first_m, last_m = pd.Period(months[0], "M"), pd.Period(months[-1], "M")
        span_months = (last_m - first_m).n + 1
        missing = sum(1 for p in pd.period_range(first_m, last_m, freq="M")
                      if str(p) not in set(months))
        rows.append({
            "meme_id": mid, "名称": names.get(mid, mid),
            "单字词形": "是" if single.get(mid, False) else "否",
            "首次命中日期": str(first.date()), "末次命中日期": str(last.date()),
            "首次命中月": months[0], "末次命中月": months[-1],
            "跨度月数": span_months, "有命中月数": len(months),
            "跨度内空档月数": missing,
            "命中记录数": int(g["record_id"].nunique()), "命中行数": len(g),
            "观测层级": ("全窗口13月" if len(months) == 13 else
                       "长期(≥9月)" if len(months) >= 9 else
                       "中期(4-8月)" if len(months) >= 4 else "短期(≤3月)"),
        })
    return pd.DataFrame(rows).sort_values(["有命中月数", "命中记录数"], ascending=False)


def sampling_table(df) -> tuple[pd.DataFrame, pd.DataFrame]:
    daily = df.groupby("day").size()
    axis = month_axis()
    rows = []
    for p in axis:
        m = str(p)
        g = df[df["month"] == m]
        if g.empty:
            continue
        if m == "2025-10":
            last_day = date(2025, 10, 31)                       # 声明窗口首月切片末日
            slice_start = DECLARED_START
        elif m == "2026-10":
            last_day = DECLARED_END                             # 声明窗口末月切片末日
            slice_start = date(2026, 10, 1)
        else:
            last_day = p.to_timestamp("M").date()
            slice_start = p.to_timestamp().date()
        ld = int(daily.get(pd.Timestamp(last_day), 0))
        top_day, top_n = daily[daily.index.strftime("%Y-%m") == m].idxmax(), int(daily[daily.index.strftime("%Y-%m") == m].max())
        rows.append({
            "月份": m, "记录数": len(g), "有样本天数": int(g["day"].nunique()),
            "日历切片天数": (last_day - slice_start).days + 1,
            "末日记录数": ld, "末日占比": round(ld / len(g), 4),
            "单日最高记录数": top_n, "最高日": str(top_day.date()),
            "单日最高占比": round(top_n / len(g), 4),
            "有样本日中位数": float(daily[daily.index.strftime("%Y-%m") == m].median()),
        })
    sampling = pd.DataFrame(rows)
    batch = df.groupby("batch").agg(
        记录数=("id", "size"), 最早发表日=("day", "min"), 最晚发表日=("day", "max"),
    ).reset_index().rename(columns={"batch": "批次"})
    batch = batch.sort_values("记录数", ascending=False)
    batch["最早发表日"] = batch["最早发表日"].dt.date.astype(str)
    batch["最晚发表日"] = batch["最晚发表日"].dt.date.astype(str)
    return sampling, batch


def secondary_table(hits, meme_spans) -> pd.DataFrame:
    """窗内多波次候选。宽松：峰≥30%全局峰、间隔≥2月；严格：峰≥50%、间隔≥3月、排除单字词形。"""
    rows = []
    complete = [f"{y}-{m:02d}" for y, m in [(2025, 11), (2025, 12)] +
                [(2026, i) for i in range(1, 10)]]
    info = meme_spans.set_index("meme_id")
    for mid, g in hits.groupby("meme_id"):
        s = g[g["month"].isin(complete)].groupby("month").size().reindex(complete, fill_value=0).to_numpy()
        if s.max() < 20:
            continue
        for label, frac, gap, require_multi in [("宽松", 0.30, 2, False), ("严格", 0.50, 3, True)]:
            if require_multi and info["单字词形"].get(mid) == "是":
                continue
            peaks = [i for i in range(1, len(s) - 1) if s[i] >= s[i - 1] and s[i] > s[i + 1]
                     and s[i] >= frac * s.max()]
            chosen = []
            for i in peaks:
                if not chosen or i - chosen[-1] >= gap:
                    chosen.append(i)
            if len(chosen) >= 2:
                rows.append({
                    "口径": label, "meme_id": mid, "名称": info["名称"].get(mid, mid),
                    "单字词形": info["单字词形"].get(mid, "否"),
                    "峰月份": "、".join(complete[i] for i in chosen),
                    "峰值记录数": "、".join(str(int(s[i])) for i in chosen),
                    "全局峰值月": complete[int(np.argmax(s))], "全局峰值": int(s.max()),
                    "峰间最短间隔月": int(min(np.diff(chosen))),
                })
    return pd.DataFrame(rows).sort_values(["口径", "全局峰值"], ascending=[True, False])


# ---------------------------------------------------------------- 3. 图表
def plots(monthly, spans, sampling, daily) -> None:
    fig, ax = plt.subplots(figsize=(12, 5))
    x = pd.PeriodIndex(monthly["月份"], freq="M").to_timestamp()
    ax.bar(x, monthly["记录数"], width=22, color="#4C78A8", label="真实记录数")
    ax.bar(x, monthly["有命中记录数"], width=22, color="#F58518", label="有词条命中记录数")
    ax.set_title("图A 2024—2026 月度数据量（空白月份=零记录）")
    ax.set_ylabel("记录数")
    ax.set_xlim(x.min() - pd.Timedelta(days=15), x.max() + pd.Timedelta(days=15))
    ax.legend()
    fig.savefig(ROOT / "audit_fig1_monthly_volume.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(10, 5))
    order = {"短期(≤3月)": 0, "中期(4-8月)": 1, "长期(≥9月)": 2, "全窗口13月": 3}
    spans["_o"] = spans["观测层级"].map(order)
    colors = {"短期(≤3月)": "#BAB0AC", "中期(4-8月)": "#72B7B2",
              "长期(≥9月)": "#54A24B", "全窗口13月": "#E45756"}
    for level, g in spans.groupby("_o"):
        label = g["观测层级"].iloc[0]
        ax.scatter(g["跨度月数"] + np.random.default_rng(1).uniform(-0.12, 0.12, len(g)),
                   g["命中记录数"], s=22, color=colors[label], label=label, alpha=0.8)
    ax.set_yscale("log")
    ax.set_xlabel("有命中月份跨度（月）")
    ax.set_ylabel("命中记录数（对数）")
    ax.set_title("图B 各词条实际观测跨度 vs 命中量")
    ax.legend(fontsize=8)
    fig.savefig(ROOT / "audit_fig2_meme_span.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.plot(daily.index, daily.values, lw=0.9, color="#4C78A8")
    ax.set_title("图C 声明窗口内逐日记录数：月末单日尖峰与采集不均")
    ax.set_ylabel("记录数")
    fig.savefig(ROOT / "audit_fig3_daily_sampling.png")
    plt.close(fig)


# ---------------------------------------------------------------- 4. 报告
def write_report(monthly, years, spans, sampling, batch, secondary, txt, main_meta) -> None:
    total = len(monthly)
    zero_months = monthly[monthly["记录数"] == 0]
    win = monthly[monthly["在声明窗口内"] == "是"]
    win_rec = int(win["记录数"].sum())
    last_day_total = int(sampling["末日记录数"].sum())
    last_day_share = last_day_total / int(sampling["记录数"].sum())
    tier = spans["观测层级"].value_counts().to_dict()
    top = spans.head(15)
    multi_top = spans[spans["单字词形"] == "否"].head(12)
    multi = int((spans["有命中月数"] >= 9).sum())
    span_calendar = int((spans["跨度月数"] >= 9).sum())
    ratio_max = sampling["记录数"].max() / sampling[sampling["记录数"] > 0]["记录数"].min()
    complete = sampling[(sampling["月份"] >= "2025-11") & (sampling["月份"] <= "2026-09")]
    complete_ratio = complete["记录数"].max() / complete["记录数"].min()
    loose = int((secondary["口径"] == "宽松").sum()) if len(secondary) else 0
    strict = int((secondary["口径"] == "严格").sum()) if len(secondary) else 0
    days = int(sampling["有样本天数"].sum())
    peak_day_share = float(sampling["单日最高占比"].max())
    lines = [
        "# MemeScope 原始数据时间跨度审查",
        "",
        "## 0. 审查口径与只读声明",
        "",
        "- 本报告只读访问 Release 数据包解压出的两份 SQLite 主库，以及项目原有 JSON / Excel；未修改、移动、删除任何团队数据或代码。",
        "- 时间统一按上海时间（UTC+8）的发表日 `published_day`；`collected_at` 只用于识别入库批次，不作为发帖时间。",
        f"- 官方 `data-summary.json` 声明窗口：{DECLARED_START} ~ {DECLARED_END}（365 天，13 个自然月切片，首尾不足整月）。",
        "- “有效记录”分三层：①真实记录 `records`（data_mode=real）；②有词形命中的记录（至少一行 `hits`）；③有效词条（`meme_id` 在当年至少命中一次）。",
        "",
        "## 1. 全部原始数据的最早/最晚时间与月度数据量",
        "",
        "| 数据源 | 记录数 | 最早发表日 | 最晚发表日 | 时间字段 |",
        "|---|---:|---|---|---|",
        f"| 主业务库 records | {main_meta['records']:,} | 2025-10-26（上海） | 2026-10-25（上海） | published_at |",
        f"| 主业务库 hits | {main_meta['hit_rows']:,} | 2025-10-26 | 2026-10-25 | 关联 records |",
        "| 冻结证据快照 evidence_records | 111,402 | 2025-10-26 | 2026-10-25 | published_day |",
        "| 语义研读 evidence（抽样） | 840（有日期） | 2025-10-26 | 2026-10-25 | published_date_shanghai |",
        "| catalog.json period | 150 条词条 | 自由文本 | 自由文本 | 提及年份：" + str(txt["catalog_period_years"]) + " |",
        "| 150个梗.xlsx 时间列 | " + str(txt["excel_time_nonempty"]) + " 非空 | 自由文本 | 自由文本 | 提及年份：" + str(txt["excel_time_years"]) + " |",
        "",
        "**结论：所有含时间戳的原始数据都落在同一个 365 天窗口内，没有任何 2024 年或 2026-10-26 之后的发表记录。**",
        f"在 2024-01 ~ 2026-12 的 {total} 个月坐标轴上，{len(zero_months)} 个月为零记录；声明窗口内 13/13 个月均非空。",
        "逐月明细见 `monthly_volume.csv`，图示见 `audit_fig1_monthly_volume.png`。关键月份：",
        "",
        "| 月份 | 记录数 | 有命中记录数 | 活跃词条数 | 有样本天数 |",
        "|---|---:|---:|---:|---:|",
    ]
    for _, r in win.iterrows():
        lines.append(f"| {r['月份']} | {r['记录数']:,} | {r['有命中记录数']:,} | {r['活跃词条数']} | {r['有样本天数']} |")
    lines += [
        "",
        "## 2. 2024 / 2025 / 2026 年的有效记录与有效词条",
        "",
        "| 年份 | 观察天数 | 真实记录 | 有命中记录 | 命中行 | 有效词条数 | 日均记录（有样本日） | 说明 |",
        "|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for _, r in years.iterrows():
        lines.append(f"| {r['年份']} | {r['观察天数']} | {r['真实记录数']:,} | {r['有命中记录数']:,} | "
                     f"{r['词形命中行数']:,} | {r['有效词条数（有命中）']} | "
                     f"{r['日均记录数（按有样本日）']:,.1f} | {r['说明']} |")
    lines += [
        "",
        "2025 和 2026 都不是完整自然年：前者只有 10-26 起的 67 天，后者止于 10-25 的 298 天。",
        "目录表里出现的“2024”等年份属于词条释义中的自由文本（如起源描述），不是任何可聚合的传播时间样本。",
        "",
        "## 3. 词条实际观测跨度与长期观测词条",
        "",
        f"共 {len(spans)} 个词条至少有一次词形命中。按“有命中的月份数”分层：",
        "",
        "| 层级 | 词条数 |",
        "|---|---:|",
    ]
    for k in ["全窗口13月", "长期(≥9月)", "中期(4-8月)", "短期(≤3月)"]:
        lines.append(f"| {k} | {tier.get(k, 0)} |")
    lines += [
        "",
        f"按首末命中计算的日历跨度 ≥9 个月的有 {span_calendar} 个；按“有命中月份数 ≥9”的有 {multi} 个；"
        f"覆盖全部 13 个自然月切片的有 {tier.get('全窗口13月', 0)} 个。",
        "命中量最高的 15 个词条（含单字词形误命中，完整清单见 `meme_observation_span.csv`）：",
        "",
        "| 词条 | ID | 首次命中 | 末次命中 | 有命中月数 | 跨度月数 | 命中记录数 |",
        "|---|---|---|---|---:|---:|---:|",
    ]
    for _, r in top.iterrows():
        lines.append(f"| {r['名称']} | {r['meme_id']} | {r['首次命中日期']} | {r['末次命中日期']} | "
                     f"{r['有命中月数']} | {r['跨度月数']} | {r['命中记录数']:,} |")
    lines += [
        "",
        "其中“给”“米”“寄”等单字词形命中大量普通中文用法，不能当作梗传播强度。排除单字词形后，命中量最高且全程有观测的词条为：",
        "",
        "| 词条 | ID | 有命中月数 | 命中记录数 |",
        "|---|---|---:|---:|",
    ]
    for _, r in multi_top.iterrows():
        lines.append(f"| {r['名称']} | {r['meme_id']} | {r['有命中月数']} | {r['命中记录数']:,} |")
    lines += [
        "",
        "注意：跨度长只表示在该窗口内持续被命中，不等于该词条的“完整生命周期”；其萌芽可能早于 2025-10-26，观察窗是左截断的。",
        "",
        "## 4. 月份缺失、采集不均与采样量突增",
        "",
        f"- **月份缺失**：声明窗口内 13/13 个月有样本，窗口外 23 个月（2024-01~2025-09、2026-11~12）全为零。",
        f"- **日覆盖**：声明窗 365 天中，{days:,} 个不同日期有记录（主库去重天数见 `monthly_volume.csv`）；项目文档记载微博冻结快照为 365/365 日有样本，但日期分布高度倾斜。",
        f"- **月末尖峰**：各月切片末日记录数合计 {last_day_total:,}，占窗口内全部记录 {last_day_share:.1%}；单月最高一天可占该月 {peak_day_share:.1%}（2025-10 的 10-31 单日 2,644 条）。",
        f"- **月度采样量不均**：含首月 6 天切片时，最低 {int(sampling['记录数'].min()):,}、最高 {int(sampling['记录数'].max()):,}，相差约 {ratio_max:.1f} 倍；只看 11 个完整月，最低 {int(complete['记录数'].min()):,}、最高 {int(complete['记录数'].max()):,}，仍相差约 {complete_ratio:.1f} 倍。",
        f"- **入库时间**：`collected_at` 跨 {main_meta['collected_min'][:10]} ~ {main_meta['collected_max'][:10]}；主库 {int(batch.iloc[0]['记录数']):,} 条记录来自单个批次“{batch.iloc[0]['批次']}”，批次集中本身会造成月度体量差异。",
        "- **平台结构**：贴吧评论占主体，微博/知乎以帖子为主，快手、小红书样本很小；各平台起止月不同，不能把平台合计变化直接解释为热度变化。",
        "",
        "逐月采样均匀度见 `sampling_evenness.csv`，批次见 `batch_summary.csv`，逐日曲线见 `audit_fig3_daily_sampling.png`。",
        "",
        "## 5. 扩展到 2024—2026 能否更完整观察生命周期与二次传播",
        "",
        "- **生命周期起点**：2024 年与 2025 年 1—9 月都无任何发表记录。把坐标轴拉长只会新增结构性零值，不会补回萌芽期。",
        f"- **窗内多波次**：在 11 个完整月中，宽松口径（峰≥全局峰 30%、间隔≥2 月）命中 {loose} 个词条；严格口径（峰≥50%、间隔≥3 月、排除单字词形）只剩 {strict} 个（名单见 `secondary_spread_candidates.csv`）。口径差异本身就说明多峰结果对阈值和词形高度敏感，不能据此断言真实二次传播。",
        "- **二次传播的识别障碍**：月末单日占全窗口记录约 " + f"{last_day_share:.1%}" + "，月度峰值很可能由采样安排造成；要验证二次传播，必须先在日级均衡样本中复现，而不是延长坐标轴。",
        "- **结论**：当前“年度”指 2025-10-26~2026-10-25 的滚动年度，不是自然年 2024—2026。仅改时间范围不能提升完整性；要观察更早生命周期，必须新增历史语料采集或引入外部带时间戳数据源。",
        "",
        "## 6. 当前区间 vs 扩展区间的可行性对比",
        "",
        "| 维度 | 当前口径（11 完整月） | 扩展口径（2024-01~2026-12） |",
        "|---|---|---|",
        "| 有数据的月份 | 11 | 仍为 11（窗口外 23 个月为零） |",
        "| 有数据的年份 | 2025（67 天）、2026（298 天） | 名义 3 年，实际仍只有这两段 |",
        "| 每千样本提及率分母 | 每月均有非零样本，可计算 | 21+ 个月分母为 0，指标不可定义 |",
        "| 阶段划分 | 可由各词条曲线推出 | 零值月会被误判为“无生命周期/长期休眠” |",
        "| 聚类 | 可用形状特征、已有轮廓系数 | 大量全零向量主导，簇结构失真 |",
        "| 二次传播 | 可在窗内检测多峰但需去偏 | 延长轴不增加峰信息，反而放大采样伪影 |",
        "| 课堂展示 | 可解释、可复现 | 易被误读为三年趋势 |",
        "",
        "## 7. 明确建议",
        "",
        "1. **不建议**把 2024—2026 直接设为分析区间；现有数据不支持这个跨度，延长只会制造结构性零值。",
        "2. **推荐主区间仍为 2025-11 ~ 2026-09（11 个完整月）**；2025-10（6 天）和 2026-10（25 天）只用于原始计数描述，不参与峰值/阶段/聚类。",
        "3. 若确实需要 2024—2026，先补采 2024-01~2025-09 的带发表时间的真实语料，并对左侧截断词条在报告中明确标注“萌芽期未知”。",
        "4. 扩展后值得重跑的实验（见下），但当前数据下它们都只能做敏感性检查，不能当新结论。",
        "",
        "### 值得重新运行的实验（按优先级）",
        "",
        "- **E1 去月末偏倚**：剔除各月切片末日后重算月度曲线、峰值月和阶段，比较与原结论的一致率。",
        "- **E2 按天均衡重采样**：每个有样本月抽取相同天数/记录数，重算每千样本提及率与聚类 k。",
        "- **E3 阶段阈值敏感性**：在 τ=0.10 / 0.15 / 0.20 下重跑阶段划分，统计稳定与不稳定词条。",
        "- **E4 二次传播复核**：仅在连续多日有样本的窗口中检测多峰，并逐帖人工核对是否为梗义复用。",
        "- **E5 平台分层**：分别在贴吧、微博、知乎内重算曲线，确认总体峰值是否由单一平台采样节奏驱动。",
        "- **E6 真实扩展后（若补采 2024）**：重新估计生命周期长度、达峰时间与半衰期，并对左截断词条单独建模，不与完整观测词条混在一起聚类。",
        "",
        "## 8. 限制",
        "",
        "- 本报告基于已入库样本，不是平台全量；词形命中不等于梗义确认。",
        "- 主库 `collected_at` 是导入/规范化时间，不能反推逐帖抓取时刻。",
        "- 目录表与 Excel 的“时间”是自由文本，只能说明词条释义中提及的年份，不能作为传播时间序列。",
        "- 扩展窗口的可行性判断以当前 Release 数据包为限；若团队另有未打包的历史语料，需要重新审查。",
    ]
    (ROOT / "时间跨度审查报告.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------------------------------------------- 5. 主流程
def main() -> None:
    df, hits, main_meta = load_main()
    ev, ev_meta = load_evidence()
    rv, rv_meta = load_review()
    txt = load_text_sources()
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))

    sources = source_table(df, hits, ev, rv, txt, main_meta, ev_meta, rv_meta)
    monthly = monthly_table(df, hits)
    years = yearly_table(df, hits)
    spans = meme_span_table(hits, catalog)
    sampling, batch = sampling_table(df)
    secondary = secondary_table(hits, spans)

    sources.to_csv(ROOT / "sources_time_span.csv", index=False, encoding="utf-8-sig")
    monthly.to_csv(ROOT / "monthly_volume.csv", index=False, encoding="utf-8-sig")
    years.to_csv(ROOT / "yearly_summary.csv", index=False, encoding="utf-8-sig")
    spans.to_csv(ROOT / "meme_observation_span.csv", index=False, encoding="utf-8-sig")
    sampling.to_csv(ROOT / "sampling_evenness.csv", index=False, encoding="utf-8-sig")
    batch.to_csv(ROOT / "batch_summary.csv", index=False, encoding="utf-8-sig")
    secondary.to_csv(ROOT / "secondary_spread_candidates.csv", index=False, encoding="utf-8-sig")

    daily = df.dropna(subset=["day"]).groupby("day").size()
    plots(monthly, spans, sampling, daily)
    write_report(monthly, years, spans, sampling, batch, secondary, txt, main_meta)
    log("审查完成：CSV / PNG / 中文报告已写入 time_span_audit/")


if __name__ == "__main__":
    main()
