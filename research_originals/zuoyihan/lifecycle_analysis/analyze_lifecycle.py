"""Meme 生命周期分析（独立脚本，只读访问 Release 数据包中的业务主库）。

用法：
    .venv/Scripts/python.exe analyze_lifecycle.py

输入（均只读）：
    input/memescope.sqlite3         从 v2026.12.07 Release 数据包解压得到
    ../data/catalog.json            项目词表，用于名称映射

输出（全部写入本脚本所在目录）：
    meme_metrics.csv / monthly_curves.csv / stage_table.csv / cluster_table.csv
    data_quality.csv / fig01..fig06.png / 分析报告.md

注意：本脚本不会修改、移动或删除项目团队已有的任何数据与代码。
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
DB_PATH = ROOT / "input" / "memescope.sqlite3"
CATALOG_PATH = PROJECT / "data" / "catalog.json"
OUT = ROOT

START, END = date(2025, 10, 26), date(2026, 10, 25)
SHANGHAI = timezone(timedelta(hours=8), "Asia/Shanghai")
MONTHS = []
_cur = START
while _cur <= END:
    nxt = date(_cur.year + (_cur.month == 12), _cur.month % 12 + 1, 1)
    last = min(END, nxt - timedelta(days=1))
    MONTHS.append(_cur.strftime("%Y-%m"))
    _cur = nxt
# 首月只有 2025-10-26~31（6 天），末月止于 2026-10-25；两月不足整月，
# 不做峰值/阶段/聚类的主分析，仅保留原始计数供参考。
ANALYSIS_MONTHS = MONTHS[1:-1]

# 阶段阈值：相对峰值比例。0.15 为主口径，0.10/0.20 用于敏感性说明。
STAGE_THRESHOLD = 0.15
BURST_HALF_WIDTH = 1          # 爆发期 = 峰值月 ±1 个月
MIN_TOTAL_MENTIONS = 20       # 聚类与阶段判断的最低样本量
MIN_ACTIVE_MONTHS = 4

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 150
plt.rcParams["figure.autolayout"] = True


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def published_day(row: dict) -> date | None:
    """与 backend/annual.py 的 published_day 口径一致：显式上海日期优先，其次日期文本，最后 aware 时间戳。"""
    meta = row.get("metadata")
    if isinstance(meta, str):
        try:
            meta = json.loads(meta)
        except (ValueError, TypeError):
            meta = {}
    if not isinstance(meta, dict):
        meta = {}
    explicit = meta.get("published_date_shanghai")
    if isinstance(explicit, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", explicit):
        try:
            return date.fromisoformat(explicit)
        except ValueError:
            pass
    for key in ("time_original", "published_at"):
        value = row.get(key)
        if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
    value = row.get("published_at")
    if isinstance(value, str):
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return parsed.astimezone(SHANGHAI).date() if parsed.tzinfo is not None else None
        except (ValueError, OverflowError):
            return None
    return None


def sqlite_read_only(path: Path) -> sqlite3.Connection:
    if not path.exists():
        raise FileNotFoundError(f"缺少业务主库：{path}")
    con = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def load_data() -> tuple[pd.DataFrame, dict, dict]:
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    names = {item["id"]: item["name"] for item in catalog}
    aliases = {item["id"]: item["aliases"] for item in catalog}

    con = sqlite_read_only(DB_PATH)
    log("读取 records 与 hits ...")
    df = pd.read_sql_query(
        """SELECT h.meme_id, h.record_id, h.term, h.start, h.end,
                  r.platform, r.kind, r.post_id, r.source_id, r.published_at, r.metadata,
                  r.likes, r.comments, r.shares, r.views
           FROM hits h JOIN records r ON r.id = h.record_id
           WHERE r.data_mode = 'real'""",
        con,
    )
    # 每月入库样本量（分母）：所有真实记录，按来源 ID 去重后按发表日聚合。
    rec = pd.read_sql_query(
        "SELECT id, source_id, platform, kind, published_at, metadata FROM records WHERE data_mode='real'",
        con,
    )
    con.close()
    log(f"命中行 {len(df):,}，真实记录 {len(rec):,}")

    rec["day"] = [published_day(r) for r in rec.to_dict("records")]
    rec = rec[rec["day"].notna()].copy()
    rec["day"] = pd.to_datetime(rec["day"])
    rec["month"] = rec["day"].dt.strftime("%Y-%m")
    rec = rec[rec["month"].isin(MONTHS)]
    # 与年度报表一致：按 platform+kind+source_id 去重作为样本分母。
    sample_posts = rec.drop_duplicates(["platform", "kind", "source_id"]).groupby("month").size().to_dict()

    df["day"] = [published_day(r) for r in df.to_dict("records")]
    df = df[df["day"].notna()].copy()
    df["day"] = pd.to_datetime(df["day"])
    df["month"] = df["day"].dt.strftime("%Y-%m")
    in_window = df["month"].isin(MONTHS)
    excluded_hits = int((~in_window).sum())
    df = df[in_window].copy()

    quality = {
        "db_sha256": sha256(DB_PATH),
        "hit_rows_in_window": len(df),
        "hit_rows_out_of_window": excluded_hits,
        "real_records": len(rec),
        "records_without_usable_date": int(
            pd.read_sql_query("SELECT COUNT(*) n FROM records WHERE data_mode='real'", sqlite_read_only(DB_PATH)).iloc[0]["n"]
        ) - len(rec),
        "monthly_sample_posts": sample_posts,
        "catalog_entries": len(catalog),
        "memes_with_hits": int(df["meme_id"].nunique()),
    }
    return df, {"names": names, "aliases": aliases}, quality


def build_panels(df: pd.DataFrame, sample_posts: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """返回 (月度面板, 周度面板, 月度样本分母表)。"""
    hits = df.drop_duplicates(["meme_id", "record_id"]).copy()  # 提及记录数：一记录一词条只计一次
    monthly = hits.groupby(["meme_id", "month"]).size().rename("mentions").reset_index()
    hit_rows = df.groupby(["meme_id", "month"]).size().rename("hit_rows").reset_index()
    post_hits = hits[hits["kind"] == "post"].groupby(["meme_id", "month"]).size().rename("post_mentions").reset_index()
    engagement = hits.groupby(["meme_id", "month"])[["likes", "comments", "shares", "views"]].sum().reset_index()
    platforms = (hits.groupby(["meme_id", "month", "platform"]).size()
                 .rename("n").reset_index()
                 .sort_values(["meme_id", "month", "n"], ascending=[True, True, False]))
    top_platform = platforms.drop_duplicates(["meme_id", "month"])[["meme_id", "month", "platform"]].rename(
        columns={"platform": "top_platform"})

    panel = monthly.merge(hit_rows, on=["meme_id", "month"], how="left")
    panel = panel.merge(post_hits, on=["meme_id", "month"], how="left")
    panel = panel.merge(engagement, on=["meme_id", "month"], how="left")
    panel = panel.merge(top_platform, on=["meme_id", "month"], how="left")
    panel["post_mentions"] = panel["post_mentions"].fillna(0).astype(int)

    # 完整网格：每个词条每个月都有行，0 表示样本内未命中（不是全网为 0）。
    grid = pd.MultiIndex.from_product([sorted(df["meme_id"].unique()), MONTHS], names=["meme_id", "month"])
    panel = panel.set_index(["meme_id", "month"]).reindex(grid).fillna(
        {"mentions": 0, "hit_rows": 0, "post_mentions": 0, "likes": 0, "comments": 0,
         "shares": 0, "views": 0, "top_platform": "无"}
    ).reset_index()
    for col in ["mentions", "hit_rows", "post_mentions", "likes", "comments", "shares", "views"]:
        panel[col] = panel[col].astype(int)

    df["week"] = df["day"].dt.strftime("%G-W%V")
    weekly = hits.copy()
    weekly["week"] = weekly["day"].dt.strftime("%G-W%V")
    weekly_panel = weekly.groupby(["meme_id", "week"]).size().rename("mentions").reset_index()
    return panel, weekly_panel, pd.DataFrame(sorted(sample_posts.items()), columns=["month", "sample_posts"])


def assign_stages(series: np.ndarray, threshold: float = STAGE_THRESHOLD) -> tuple[list[str], dict]:
    """按相对峰值规则划分萌芽/增长/爆发/衰退；返回每月阶段与判定明细。"""
    n = len(series)
    stages = ["衰退期"] * n
    peak = int(series.max()) if n else 0
    if peak <= 0:
        return stages, {"peak_month_index": None, "peak_value": 0, "threshold_value": 0,
                        "threshold_ratio": threshold, "first_active_index": None,
                        "last_active_index": None, "burst_window": [], "local_peak_count": 0,
                        "multi_peak": False, "peak_at_boundary": True, "reason": "样本内主曲线全为 0"}

    p = int(np.argmax(series))
    thr = max(1.0, threshold * peak)
    active = np.where(series >= thr)[0]
    first_active = int(active[0]) if len(active) else p
    last_active = int(active[-1]) if len(active) else n - 1

    # 萌芽期：首个非零月 → 首个达到阈值的月份之前
    first_nonzero = int(np.where(series > 0)[0][0])
    for i in range(first_nonzero, min(first_active, n)):
        stages[i] = "萌芽期"

    # 增长期：达到阈值之后、爆发窗之前，且整体不下降
    burst_start = max(0, p - BURST_HALF_WIDTH)
    burst_end = min(n - 1, p + BURST_HALF_WIDTH)
    for i in range(min(first_active, n), burst_start):
        stages[i] = "增长期"
    # 若阈值月晚于爆发窗，则峰值前仍标记为增长期，避免“萌芽”吞掉上升段
    for i in range(first_nonzero, burst_start):
        if stages[i] == "衰退期":
            stages[i] = "增长期"

    # 爆发期：峰值月 ±1
    for i in range(burst_start, burst_end + 1):
        stages[i] = "爆发期" if series[i] > 0 else stages[i]

    # 衰退期：爆发窗之后，直到活跃窗口末尾；之后标为衰退期（长尾低频）
    for i in range(burst_end + 1, n):
        stages[i] = "衰退期"

    # 多峰检查：局部峰（高于两侧）超过 2 个时标记，阶段模型可能不适用
    local_peaks = [i for i in range(1, n - 1) if series[i] >= series[i - 1] and series[i] >= series[i + 1] and series[i] >= thr]
    detail = {
        "peak_month_index": p,
        "peak_value": peak,
        "threshold_value": round(thr, 2),
        "threshold_ratio": threshold,
        "first_active_index": first_active,
        "last_active_index": last_active,
        "burst_window": [burst_start, burst_end],
        "local_peak_count": len(local_peaks),
        "multi_peak": len(local_peaks) > 2,
        "peak_at_boundary": p == 0 or p == n - 1,
    }
    return stages, detail


def compute_metrics(panel: pd.DataFrame, weekly: pd.DataFrame, meta: dict, quality: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    names = meta["names"]
    samples = {m: int(v) for m, v in zip(quality["monthly_sample_posts"]["month"], quality["monthly_sample_posts"]["sample_posts"])}
    rows, stage_rows, details = [], [], {}
    for meme_id, g_all in panel.groupby("meme_id"):
        g_all = g_all.sort_values("month").reset_index(drop=True)
        g_all["rate_per_1000"] = [round(1000.0 * n / samples.get(m, 1.0), 3) if samples.get(m, 0) else 0.0
                                  for n, m in zip(g_all["mentions"], g_all["month"])]
        # 主分析只使用 11 个完整月份；首尾半月保留原始计数但不参与峰值/阶段/聚类。
        g = g_all[g_all["month"].isin(ANALYSIS_MONTHS)].reset_index(drop=True)
        raw_all = g_all["mentions"].to_numpy(dtype=float)
        raw = g["mentions"].to_numpy(dtype=float)
        series = g["rate_per_1000"].to_numpy(dtype=float)
        total = int(raw_all.sum())
        total_analysis = int(raw.sum())
        peak_val = float(series.max()) if len(series) else 0.0
        p = int(np.argmax(series)) if len(series) else 0
        peak_month = ANALYSIS_MONTHS[p] if len(series) else None
        raw_peak_month = ANALYSIS_MONTHS[int(np.argmax(raw))] if len(raw) else None
        nz_all = np.where(raw_all > 0)[0]
        first_month = MONTHS[int(nz_all[0])] if len(nz_all) else None
        last_month = MONTHS[int(nz_all[-1])] if len(nz_all) else None
        active_months = int(len(nz_all))
        nz = np.where(raw > 0)[0]
        # 速度：主曲线相邻月最大增量与最大环比
        diffs = np.diff(series)
        max_abs_speed = float(diffs.max()) if len(diffs) else 0.0
        with np.errstate(divide="ignore", invalid="ignore"):
            ratios = np.where(series[:-1] > 0, diffs / np.maximum(series[:-1], 1e-9), np.nan)
        max_rel_speed = float(np.nanmax(ratios)) if np.isfinite(ratios).any() else np.nan
        # 半衰期：主曲线峰值后首次降到峰值一半的月数
        half_idx = next((i for i in range(p + 1, len(series)) if series[i] <= peak_val / 2), None)
        half_life = (half_idx - p) if half_idx is not None else (len(series) - 1 - p)
        # 每周峰值（原始计数，仅作时间精度参考）
        wg = weekly[weekly["meme_id"] == meme_id]
        peak_week, peak_week_n = (None, 0)
        if len(wg):
            wr = wg.loc[wg["mentions"].idxmax()]
            peak_week, peak_week_n = str(wr["week"]), int(wr["mentions"])
        stages, detail = assign_stages(series)
        details[meme_id] = detail
        stages_full = ["观察窗外(首尾半月)"] * len(MONTHS)
        for month, stage in zip(g["month"], stages):
            stages_full[MONTHS.index(month)] = stage
        g_all["stage"] = stages_full
        g_all["meme_name"] = names.get(meme_id, meme_id)
        g_all["heat"] = [round(100.0 * math.log1p(n) / math.log1p(max(total, 1)), 2) for n in raw_all]
        stage_rows.append(g_all)

        share = defaultdict(float)
        for i, s in enumerate(stages):
            share[s] += float(raw[i]) / total_analysis if total_analysis else 0.0
        meme_aliases = meta["aliases"].get(meme_id, [])
        max_alias_len = max((len(a) for a in meme_aliases), default=0)

        rows.append({
            "meme_id": meme_id,
            "name": names.get(meme_id, meme_id),
            "aliases": "、".join(meme_aliases),
            "max_alias_len": max_alias_len,
            "single_char_alias": bool(max_alias_len <= 1),
            "total_mentions": total,
            "total_hit_rows": int(g_all["hit_rows"].sum()),
            "post_mentions": int(g_all["post_mentions"].sum()),
            "comment_mentions": total - int(g_all["post_mentions"].sum()),
            "active_months": active_months,
            "first_month": first_month,
            "last_month": last_month,
            "span_months": (MONTHS.index(last_month) - MONTHS.index(first_month) + 1) if first_month else 0,
            "peak_month": peak_month,
            "raw_peak_month": raw_peak_month,
            "peak_week": peak_week,
            "peak_rate_per_1000": round(peak_val, 3),
            "peak_mentions": int(raw[p]),
            "peak_week_mentions": peak_week_n,
            "peak_share": round(float(raw[p]) / total_analysis, 4) if total_analysis else 0.0,
            "time_to_peak_months": p - int(nz[0]) if len(nz) else None,
            "max_monthly_increase_rate": round(max_abs_speed, 3),
            "max_relative_growth": round(max_rel_speed, 3) if np.isfinite(max_rel_speed) else None,
            "half_life_months": int(half_life),
            "top_platform": g_all.loc[g_all["mentions"].idxmax(), "top_platform"],
            "likes_sum": int(g_all["likes"].sum()),
            "comments_sum": int(g_all["comments"].sum()),
            "shares_sum": int(g_all["shares"].sum()),
            "views_sum": int(g_all["views"].sum()),
            "stage_burst_share": round(share["爆发期"], 4),
            "stage_growth_share": round(share["增长期"], 4),
            "stage_decline_share": round(share["衰退期"], 4),
            "multi_peak": details[meme_id]["multi_peak"],
            "peak_at_boundary": details[meme_id]["peak_at_boundary"],
            "enough_for_clustering": bool(total >= MIN_TOTAL_MENTIONS and active_months >= MIN_ACTIVE_MONTHS),
        })
    metrics = pd.DataFrame(rows).sort_values("total_mentions", ascending=False).reset_index(drop=True)
    stages_df = pd.concat(stage_rows, ignore_index=True)
    return metrics, stages_df, details


def cluster_curves(stages_df: pd.DataFrame, metrics: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    # 单字词形命中大量普通字面用法，作为极端离群点会主导聚类，故排除。
    eligible = set(metrics.loc[metrics["enough_for_clustering"] & ~metrics["single_char_alias"], "meme_id"])
    sub = stages_df[stages_df["meme_id"].isin(eligible)]
    piv = (sub[sub["month"].isin(ANALYSIS_MONTHS)]
           .pivot(index="meme_id", columns="month", values="rate_per_1000")
           .reindex(columns=ANALYSIS_MONTHS).fillna(0.0))
    if len(piv) < 6:
        return pd.DataFrame(), pd.DataFrame(), {"eligible": len(eligible), "reason": "合格词条不足 6 个"}
    cap = float(np.quantile(piv.to_numpy(), 0.99)) if piv.to_numpy().max() > 0 else 1.0
    X = StandardScaler().fit_transform(np.clip(piv.to_numpy(), 0, cap))
    min_size = max(3, int(0.05 * len(piv)))
    best, best_score, scores = None, -2.0, {}
    for k in range(2, min(7, len(piv))):
        km = KMeans(n_clusters=k, n_init=20, random_state=42).fit(X)
        if np.bincount(km.labels_).min() < min_size:
            scores[k] = None
            continue
        score = float(silhouette_score(X, km.labels_))
        scores[k] = round(score, 4)
        if score > best_score:
            best, best_score = km, score
    if best is None:
        return pd.DataFrame(), pd.DataFrame(), {"eligible": len(piv), "reason": "没有满足最小簇规模的 k",
                                                "silhouette_by_k": scores}
    labels = best.labels_
    names = dict(zip(metrics["meme_id"], metrics["name"]))
    rows = []
    for cid in sorted(set(labels)):
        idx = np.where(labels == cid)[0]
        members = [piv.index[i] for i in idx]
        center = X[idx].mean(axis=0)
        rep = members[int(np.argmin(np.linalg.norm(X[idx] - center, axis=1)))]
        mean_curve = piv.iloc[idx].mean(axis=0)
        peak_month = str(mean_curve.idxmax())
        early_share = float(mean_curve.iloc[:5].sum() / mean_curve.sum()) if mean_curve.sum() > 0 else np.nan
        shape = "前段集中" if early_share > 0.55 else ("后段集中" if early_share < 0.45 else "全期分布")
        rows.append({
            "cluster": int(cid),
            "n_memes": len(idx),
            "silhouette": round(float(best_score), 4),
            "mean_peak_month": peak_month,
            "early_half_share": round(early_share, 3) if np.isfinite(early_share) else None,
            "shape_label": f"{peak_month}达峰·{shape}",
            "representative_meme": rep,
            "representative_name": names.get(rep, rep),
            "members": "、".join(names.get(m, m) for m in members[:30]),
        })
    cluster_df = pd.DataFrame(rows)
    info = {"eligible": len(piv), "excluded_single_char": int((metrics["enough_for_clustering"] & metrics["single_char_alias"]).sum()),
            "cap_99pct": round(cap, 3), "min_cluster_size": min_size,
            "silhouette_by_k": scores, "chosen_k": int(best.n_clusters),
            "chosen_silhouette": round(float(best_score), 4)}
    assign = pd.DataFrame({"meme_id": piv.index, "cluster": labels})
    assign = assign.merge(cluster_df[["cluster", "shape_label", "mean_peak_month"]], on="cluster", how="left")
    assign["cluster_name"] = assign["shape_label"]
    return assign, cluster_df, info


def plot_all(metrics: pd.DataFrame, stages_df: pd.DataFrame, quality: dict, cluster_assign: pd.DataFrame, cluster_info: dict):
    top = metrics.head(10)
    name_map = dict(zip(metrics["meme_id"], metrics["name"]))
    stages_df["name"] = stages_df["meme_id"].map(name_map)
    # 图 1：Top10 月度曲线
    fig, ax = plt.subplots(figsize=(12, 6))
    for _, r in top.iterrows():
        g = stages_df[stages_df["meme_id"] == r["meme_id"]]
        ax.plot(g["month"], g["mentions"], marker="o", ms=3, lw=1.8, label=f"{r['name']} ({r['meme_id']})")
    ax.set_title("图1  Top10 月度原始提及量（受每月采样量影响，须结合图6解读）")
    ax.set_ylabel("提及记录数（同一记录一词条计一次）")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(fontsize=8, ncol=2)
    ax.grid(alpha=0.25)
    fig.savefig(OUT / "fig01_top_curves.png"); plt.close(fig)

    # 图 7：Top10 每千样本提及率（主分析口径）
    fig, ax = plt.subplots(figsize=(12, 6))
    for _, r in top.iterrows():
        g = stages_df[(stages_df["meme_id"] == r["meme_id"]) & stages_df["month"].isin(ANALYSIS_MONTHS)]
        ax.plot(g["month"], g["rate_per_1000"], marker="o", ms=3, lw=1.8,
                label=f"{r['name']} ({r['meme_id']})")
    ax.set_title("图7  Top10 每千样本提及率（11 个完整月主曲线，已抑制采样量波动）")
    ax.set_ylabel("每千条入库样本提及数")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(fontsize=8, ncol=2)
    ax.grid(alpha=0.25)
    fig.savefig(OUT / "fig07_normalized_curves.png"); plt.close(fig)

    # 图 8：Top10 多字词形归一化曲线（课堂展示建议用这张）
    multi = metrics[~metrics["single_char_alias"]].head(10)
    fig, ax = plt.subplots(figsize=(12, 6))
    for _, r in multi.iterrows():
        g = stages_df[(stages_df["meme_id"] == r["meme_id"]) & stages_df["month"].isin(ANALYSIS_MONTHS)]
        ax.plot(g["month"], g["rate_per_1000"], marker="o", ms=3, lw=1.8,
                label=f"{r['name']} ({r['meme_id']})")
    ax.set_title("图8  Top10 多字词形 Meme 每千样本提及率（建议课堂使用）")
    ax.set_ylabel("每千条入库样本提及数")
    ax.tick_params(axis="x", rotation=60)
    ax.legend(fontsize=8, ncol=2)
    ax.grid(alpha=0.25)
    fig.savefig(OUT / "fig08_multichar_curves.png"); plt.close(fig)

    # 图 2：Top30 归一化热力图
    order = metrics.head(30)["meme_id"].tolist()
    heat = stages_df[stages_df["meme_id"].isin(order)].pivot(index="meme_id", columns="month", values="mentions").reindex(order)[MONTHS]
    labels_y = [name_map.get(m, m) for m in heat.index]
    fig, ax = plt.subplots(figsize=(13, 9))
    im = ax.imshow(heat.to_numpy(), aspect="auto", cmap="YlOrRd")
    ax.set_yticks(range(len(labels_y)), labels_y, fontsize=8)
    ax.set_xticks(range(len(MONTHS)), MONTHS, rotation=60, fontsize=8)
    ax.set_title("图2  Top30 Meme 月度提及量热力图（原始样本计数）")
    fig.colorbar(im, ax=ax, shrink=0.7, label="提及记录数")
    fig.savefig(OUT / "fig02_heatmap.png"); plt.close(fig)

    # 图 3：聚类均值曲线
    if len(cluster_assign):
        fig, ax = plt.subplots(figsize=(12, 6))
        for cid, g in cluster_assign.groupby("cluster"):
            ids = g["meme_id"].tolist()
            avg = (stages_df[stages_df["meme_id"].isin(ids) & stages_df["month"].isin(ANALYSIS_MONTHS)]
                   .groupby("month")["rate_per_1000"].mean().reindex(ANALYSIS_MONTHS))
            ax.plot(ANALYSIS_MONTHS, avg, marker="o", ms=3, lw=2, label=f"簇{cid}（{len(ids)}个词条）")
        ax.set_title(f"图3  K-means 聚类均值曲线（每千样本提及率，k={cluster_info.get('chosen_k')}）")
        ax.set_ylabel("每千条样本提及数")
        ax.tick_params(axis="x", rotation=60)
        ax.legend(fontsize=9); ax.grid(alpha=0.25)
        fig.savefig(OUT / "fig03_cluster_means.png"); plt.close(fig)

    # 图 4：Top20 阶段构成
    top20 = metrics.head(20).iloc[::-1]
    fig, ax = plt.subplots(figsize=(11, 7))
    for stage, color in [("萌芽期", "#9ecae1"), ("增长期", "#a1d99b"), ("爆发期", "#ef3b2c"), ("衰退期", "#c7c7c7")]:
        col = {"萌芽期": "stage_growth_share", "增长期": "stage_growth_share",
               "爆发期": "stage_burst_share", "衰退期": "stage_decline_share"}[stage]
        vals = top20[col].fillna(0).to_numpy() if stage != "萌芽期" else np.maximum(0, 1 - top20[["stage_growth_share", "stage_burst_share", "stage_decline_share"]].sum(axis=1)).to_numpy()
        ax.barh(top20["name"], vals, left=np.zeros(len(top20)) if stage == "萌芽期" else None, color=color, label=stage)
    # 堆叠逻辑需按左端累加，重画更稳妥
    ax.clear()
    left = np.zeros(len(top20))
    for stage, col, color in [("萌芽期", "_sprout", "#9ecae1"), ("增长期", "stage_growth_share", "#a1d99b"),
                              ("爆发期", "stage_burst_share", "#ef3b2c"), ("衰退期", "stage_decline_share", "#c7c7c7")]:
        vals = (np.maximum(0, 1 - top20[["stage_growth_share", "stage_burst_share", "stage_decline_share"]].sum(axis=1)).to_numpy()
                if stage == "萌芽期" else top20[col].fillna(0).to_numpy())
        ax.barh(top20["name"], vals, left=left, color=color, label=stage)
        left += vals
    ax.set_title("图4  Top20 Meme 各阶段提及量占比（按相对峰值 15% 规则划分）")
    ax.set_xlabel("占该词条总提及量比例")
    ax.legend(loc="lower right", fontsize=9)
    fig.savefig(OUT / "fig04_stage_share.png"); plt.close(fig)

    # 图 5：达峰时间与生命周期长度
    fig, ax = plt.subplots(figsize=(10, 6))
    d = metrics[metrics["first_month"].notna()].head(60)
    ax.scatter(d["time_to_peak_months"], d["span_months"], s=np.clip(d["total_mentions"], 20, 400),
               alpha=0.6, c="#3182bd", edgecolors="white", linewidth=0.5)
    for _, r in d.head(8).iterrows():
        ax.annotate(r["name"], (r["time_to_peak_months"], r["span_months"]), fontsize=8)
    ax.set_xlabel("从首次出现到达峰的月数")
    ax.set_ylabel("首次—末次提及跨度（月）")
    ax.set_title("图5  达峰速度与存活跨度（点大小=总提及量）")
    ax.grid(alpha=0.25)
    fig.savefig(OUT / "fig05_peak_lifespan.png"); plt.close(fig)

    # 图 6：月度样本量（说明采样偏差）
    sm = quality["monthly_sample_posts"]
    fig, ax = plt.subplots(figsize=(12, 4.5))
    ax.bar(list(sm["month"]), sm["sample_posts"], color="#6baed6")
    ax.set_title("图6  每月入库真实样本量（分母；首尾月份不是整月）")
    ax.tick_params(axis="x", rotation=60)
    ax.grid(alpha=0.25, axis="y")
    fig.savefig(OUT / "fig06_sample_volume.png"); plt.close(fig)


def write_report(metrics, stages_df, quality, cluster_info, cluster_df):
    top = metrics.head(15)
    eligible_n = int(metrics["enough_for_clustering"].sum())
    lines = [
        "# Meme 生命周期分析报告",
        "",
        "> 数据依据：MemeScope `v2026.12.07` Release 数据包中的业务主库 `data/memescope.sqlite3`（私有仓库，经授权凭据下载）。",
        "> 本报告所有数字均由该库真实记录计算得到；不引用 README 的汇总数字作为实测结果。",
        "",
        "## 1. 数据口径与校验",
        "",
        f"- 业务库 SHA256：`{quality['db_sha256']}`",
        f"- 参与分析的词形命中行：{quality['hit_rows_in_window']:,}；窗口外排除 {quality['hit_rows_out_of_window']:,}。",
        f"- 真实记录（去日期不可用后）：{quality['real_records']:,}；日期不可解析 {quality['records_without_usable_date']:,}。",
        f"- 词表条目：{quality['catalog_entries']}；实际有命中的词条：{quality['memes_with_hits']}。",
        "- 时间字段：优先用 `metadata.published_date_shanghai`（上海时间），其次日期文本，最后把 aware `published_at` 转为 Asia/Shanghai；不使用采集时间代替发表时间。",
        "- 原始统计窗口：2025-10-26 至 2026-10-25（上海时间），共 13 个自然月切片。首月仅 6 天、末月止于 25 日，**峰值/阶段/聚类等主分析只用 2025-11 至 2026-09 共 11 个完整月**；首尾半月仅保留原始计数，在 `stage_table.csv` 中标记为“观察窗外(首尾半月)”。",
        "- “提及记录数”按 (词条, 记录ID) 去重；“词形命中行”保留同一记录内多次命中。",
        "- 每月入库样本量按 (platform, kind, source_id) 去重，用于计算每千样本提及率。",
        "- **每月入库真实记录数差异很大（约 3,300—39,000，见图6）**：原始提及量会随采样量放大，因此本报告的峰值、速度、阶段划分与聚类一律以「每千样本提及率」为主曲线，原始计数仅表示体量。",
        "",
        "## 2. 指标定义",
        "",
        "| 指标 | 定义 |",
        "|---|---|",
        "| 主曲线 | 每月「每千样本提及率」= `1000 × 词条当月提及记录数 / 当月入库真实样本数` |",
        "| 热度（heat） | `100×log(1+n)/log(1+max n)`，n 为词条总提及记录数；项目既有口径，表示绝对体量 |",
        "| 传播速度 | 主曲线相邻月之差 Δr；相对增速为 Δr / 上月主曲线值 |",
        "| 峰值时间 | 主曲线最高月份；`raw_peak_month` 为原始计数峰值月，二者不同即说明采样量影响明显 |",
        "| 生命周期长度 | 原始提及首次到末次的月跨度；另给活跃月数 |",
        "| 半衰期 | 主曲线峰值后首次降至峰值 50% 所需月数；未降到则记为观察窗剩余月数 |",
        "",
        "## 3. 阶段划分依据（不是预设结论）",
        "",
        f"以每个词条自身**主曲线**的峰值为基准，阈值 τ = 峰值 × {STAGE_THRESHOLD:.0%}，并设绝对下限 1 条；阶段占比按原始提及量计算，表示各阶段贡献的体量：",
        "",
        f"- **萌芽期**：首个有提及的月份到首次达到 τ 的月份之前；",
        f"- **增长期**：达到 τ 之后到爆发窗之前；",
        f"- **爆发期**：峰值月 ±{BURST_HALF_WIDTH} 个月（共最多 3 个月）；",
        "- **衰退期**：爆发窗之后的所有月份，含低频长尾。",
        "",
        "该规则完全由各词条曲线的峰值与阈值推出，不按日历月份硬性指定。τ 取 10%/15%/20% 时阶段边界可能变化；峰值落在观察窗首尾的词条无法判断完整生命周期，已在 `meme_metrics.csv` 的 `peak_at_boundary` 标记。局部峰多于 2 个的词条标记为 `multi_peak`，阶段模型对其解释力有限。",
        "",
        "## 4. 主要发现",
        "",
        f"- 样本量足以做形态分析（总提及≥{MIN_TOTAL_MENTIONS} 且活跃月≥{MIN_ACTIVE_MONTHS}）的词条共 **{eligible_n}** 个。",
        f"- 聚类对象：{cluster_info.get('eligible')} 个排除单字词形后仍合格的多字词形词条；单字词形排除 {cluster_info.get('excluded_single_char')} 个。对每千样本提及率做 99% 分位截尾（{cluster_info.get('cap_99pct')}）后标准化。",
        f"- 聚类数由轮廓系数在 k=2..6 中自动选择（每簇至少 {cluster_info.get('min_cluster_size')} 个词条），最佳 k={cluster_info.get('chosen_k')}，轮廓系数 {cluster_info.get('chosen_silhouette')}；各 k 得分见 `data_quality.csv`。",
        "- 高居前列的“给”“米”等单字词形高度疑似非梗义的普通字面命中（`single_char_alias=是`），不可直接解释为网络梗传播；课堂展示应优先看多字词形词条。",
        "- 提及量前 15 的词条：",
        "",
        "| 词条 | ID | 总提及 | 单字词形 | 活跃月 | 主曲线峰值月 | 峰值率/千样本 | 原始峰值月 | 达峰用时(月) | 半衰期(月) | 爆发期占比 | 主要平台 |",
        "|---|---|---:|---|---:|---|---:|---|---:|---:|---:|---|",
    ]
    for _, r in top.iterrows():
        flag = "是" if r["single_char_alias"] else "否"
        lines.append(f"| {r['name']} | {r['meme_id']} | {r['total_mentions']} | {flag} | {r['active_months']} | {r['peak_month']} | "
                     f"{r['peak_rate_per_1000']:.1f} | {r['raw_peak_month']} | {r['time_to_peak_months']} | "
                     f"{r['half_life_months']} | {r['stage_burst_share']:.1%} | {r['top_platform']} |")
    lines += [
        "",
        "### 聚类模式对比",
        "",
        "| 簇 | 词条数 | 均值曲线峰值月 | 前5个月占比 | 形态标签 | 代表词条 |",
        "|---|---:|---|---:|---|---|",
    ]
    for _, r in cluster_df.iterrows():
        lines.append(f"| {r['cluster']} | {r['n_memes']} | {r['mean_peak_month']} | {r['early_half_share']:.1%} | "
                     f"{r['shape_label']} | {r['representative_name']}（{r['representative_meme']}） |")
    lines += [
        "",
        "## 5. 图表索引",
        "",
        "- `fig01_top_curves.png`：Top10 月度**原始**提及量（受采样量影响）",
        "- `fig02_heatmap.png`：Top30 月度原始提及热力图",
        "- `fig03_cluster_means.png`：聚类均值曲线（每千样本提及率）",
        "- `fig04_stage_share.png`：Top20 各阶段提及量占比",
        "- `fig05_peak_lifespan.png`：达峰时间与存活跨度",
        "- `fig06_sample_volume.png`：月度入库样本量（分母变化，解释图1的后期抬升）",
        "- `fig07_normalized_curves.png`：Top10 **每千样本提及率**曲线（主分析口径）",
        "- `fig08_multichar_curves.png`：Top10 **多字词形**每千样本提及率曲线（排除单字误命中，建议课堂使用）",
        "",
        "## 6. 局限（课堂展示时必须说明）",
        "",
        "1. 这是**已入库样本**的传播曲线，不是全网热度。关键词检索、热评排序、截断、删帖和各平台入库时间不同都会造成偏差。",
        "2. 词形命中不等于确认的梗义或攻击性用义；同名条目按 ID 分开统计，不能相加。",
        "3. 点赞/评论/分享/浏览是采集时快照，不能还原历史当时的互动水平，本报告未把它们当作时序热度指标。",
        "4. 首月（2025-10）和末月（2026-10）不足整月且每千样本提及率系统性偏高，已从主分析排除，只在原始计数与热力图中保留；采样量逐月不同，已同时提供每千样本提及率。",
        "5. 阶段划分是描述性规则，不是因果模型；多峰词条和峰值在边界的词条不适合用单峰生命周期解释。",
        "6. 项目设计文档本身指出：现有样本不能证明完整生命周期、历史峰值或跨平台总体流行度。",
        "7. 单字或极短词形（如“给”“米”“寄”）会命中大量普通中文用法，`single_char_alias=是` 的词条排名不代表梗传播强度；其阶段与聚类结果尤其不可当作梗义结论。",
        "8. 聚类只使用形状特征（每千样本提及率曲线），不含语义；轮廓系数高只说明曲线形状可分，不代表簇内词条属于同一类网络梗。低活跃词条集中在零点附近也会抬高轮廓系数，课堂展示应结合均值曲线解读。",
        "9. 许多词条在观察窗开始时已有稳定提及，其萌芽期可能发生在 2025-10-26 之前；阶段表中萌芽期月份很少不等于这些梗没有萌芽期。",
        "",
        "## 7. 复现",
        "",
        "```powershell",
        "cd E:\\MemeScope\\lifecycle_analysis",
        ".venv\\Scripts\\python.exe analyze_lifecycle.py",
        "```",
        "",
        "输入库来自私有 Release `v2026.12.07` 的 `MemeScope-data-v2026.12.07.zip`，仅解压 `data/memescope.sqlite3` 到 `input/`。脚本以只读模式打开数据库，不改动团队原有数据或代码。",
    ]
    (OUT / "分析报告.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    log("开始：Meme 生命周期分析")
    df, meta, quality = load_data()
    panel, weekly, samples = build_panels(df, quality["monthly_sample_posts"])
    quality["monthly_sample_posts"] = samples
    metrics, stages_df, detail = compute_metrics(panel, weekly, meta, quality)
    cluster_assign, cluster_summary, cluster_info = cluster_curves(stages_df, metrics)
    log(f"词条指标 {len(metrics)} 行，月度面板 {len(stages_df)} 行，聚类合格 {len(cluster_assign)} 行")

    metrics.to_csv(OUT / "meme_metrics.csv", index=False, encoding="utf-8-sig")
    stages_df.to_csv(OUT / "monthly_curves.csv", index=False, encoding="utf-8-sig")
    stages_df[["meme_id", "meme_name", "month", "mentions", "hit_rows", "post_mentions",
               "rate_per_1000", "heat", "stage"]].to_csv(OUT / "stage_table.csv", index=False, encoding="utf-8-sig")
    if len(cluster_assign):
        cluster_assign.to_csv(OUT / "cluster_table.csv", index=False, encoding="utf-8-sig")
    if len(cluster_summary):
        cluster_summary.to_csv(OUT / "cluster_summary.csv", index=False, encoding="utf-8-sig")
    q = {k: v for k, v in quality.items() if k != "monthly_sample_posts"}
    for key in ["silhouette_by_k", "chosen_k", "chosen_silhouette", "eligible",
                "excluded_single_char", "cap_99pct", "min_cluster_size"]:
        q[key] = cluster_info.get(key)
    pd.DataFrame([q]).to_csv(OUT / "data_quality.csv", index=False, encoding="utf-8-sig")

    plot_all(metrics, stages_df, quality, cluster_assign, cluster_info)
    write_report(metrics, stages_df, quality, cluster_info, cluster_summary)
    log("完成：CSV / PNG / 报告已写入 lifecycle_analysis")


if __name__ == "__main__":
    main()
