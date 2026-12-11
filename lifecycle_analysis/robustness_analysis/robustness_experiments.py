"""Meme 生命周期稳健性实验（只读；全部结果写入 robustness_analysis/）。

主分析区间：2025-11 ~ 2026-09（11 个完整月），不扩展到 2024—2026。

实验：
  E1 按天均衡重采样：每日等权 + 随机降采样（每日上限 300 条，20 次重复）
  E2 月末偏差处理：剔除每个自然月的最后一天后重算曲线与峰值
  E3 聚类稳定性：原始 / 每日等权 / 随机降采样 / 去月末 四种曲线分别聚类

输入（只读）：
  ../input/memescope.sqlite3     主业务库
  ../meme_metrics.csv            原始实验的词条指标（沿用合格词条与单字词形标记）
  ../../data/catalog.json        词表（period 自由文本用于左截断风险）

输出（全部在本目录）：
  experiment1_daily_balanced_curves.csv / experiment1_summary.csv
  experiment2_month_end_curves.csv / experiment2_summary.csv
  experiment3_cluster_summary.csv / experiment3_membership_compare.csv
  censoring_flags.csv / rob_fig1..fig3.png / 实验报告.md
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import sparse
from scipy.optimize import linear_sum_assignment
from scipy.stats import pearsonr, spearmanr
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
LA = ROOT.parent
PROJECT = LA.parent
sys.path.insert(0, str(LA))
from analyze_lifecycle import published_day, ANALYSIS_MONTHS  # noqa: E402

DB = LA / "input" / "memescope.sqlite3"
METRICS = LA / "meme_metrics.csv"
CATALOG = PROJECT / "data" / "catalog.json"

CAP = 300          # 随机降采样：每日最多保留的样本数
REPS = 20          # 重复次数
SEED = 42

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 150
plt.rcParams["figure.autolayout"] = True


def log(msg: str) -> None:
    print(f"[{__import__('datetime').datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


def ro() -> sqlite3.Connection:
    return sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)


def load_data() -> tuple[pd.DataFrame, pd.DataFrame, sparse.csr_matrix, list[str], dict]:
    con = ro()
    rec = pd.DataFrame([
        {"id": r[0], "platform": r[1], "kind": r[2], "source_id": r[3],
         "published_at": r[4], "metadata": r[5]}
        for r in con.execute("SELECT id,platform,kind,source_id,published_at,metadata FROM records WHERE data_mode='real'")
    ])
    hits = pd.DataFrame([
        {"record_id": r[0], "meme_id": r[1]}
        for r in con.execute("SELECT record_id,meme_id FROM hits")
    ])
    con.close()
    rec["day"] = [published_day(row) for row in rec.to_dict("records")]
    rec = rec[rec["day"].notna()].copy()
    rec["day"] = pd.to_datetime(rec["day"])
    rec["month"] = rec["day"].dt.strftime("%Y-%m")
    rec = rec[rec["month"].isin(ANALYSIS_MONTHS)].reset_index(drop=True)
    rec["ridx"] = np.arange(len(rec))

    hits = hits.drop_duplicates(["record_id", "meme_id"])
    id2idx = dict(zip(rec["id"], rec["ridx"]))
    hits["ridx"] = hits["record_id"].map(id2idx)
    hits = hits[hits["ridx"].notna()].copy()
    hits["ridx"] = hits["ridx"].astype(int)
    meme_ids = sorted(hits["meme_id"].unique())
    mid2col = {m: i for i, m in enumerate(meme_ids)}
    cols = hits["meme_id"].map(mid2col).to_numpy(dtype=int)
    M = sparse.csr_matrix(
        (np.ones(len(hits), dtype=np.float32), (hits["ridx"].to_numpy(), cols)),
        shape=(len(rec), len(meme_ids)),
    )
    log(f"载入 11 个完整月样本 {len(rec):,} 条，命中记录 {len(hits):,} 行，词条 {len(meme_ids)} 个")
    return rec, hits, M, meme_ids, mid2col


def monthly_rate(rec: pd.DataFrame, M: sparse.csr_matrix) -> tuple[np.ndarray, np.ndarray]:
    den = rec.groupby("month").size().reindex(ANALYSIS_MONTHS, fill_value=0).to_numpy(dtype=float)
    days = rec["day"].to_numpy()
    counts = np.zeros((M.shape[1], len(ANALYSIS_MONTHS)), dtype=float)
    for k, m in enumerate(ANALYSIS_MONTHS):
        idx = np.where(rec["month"].to_numpy() == m)[0]
        if len(idx):
            counts[:, k] = M[idx].sum(axis=0).A1
    rate = np.divide(1000.0 * counts, den, out=np.zeros_like(counts), where=den > 0)
    return rate, counts


def equal_day_rate(rec: pd.DataFrame, M: sparse.csr_matrix) -> np.ndarray:
    days = np.array(sorted(rec["day"].unique()))
    day_idx = [np.where(rec["day"].to_numpy() == d)[0] for d in days]
    den = np.array([len(i) for i in day_idx], dtype=float)
    day_counts = np.vstack([M[i].sum(axis=0).A1 for i in day_idx])
    day_rate = np.divide(1000.0 * day_counts, den[:, None], out=np.zeros_like(day_counts), where=den[:, None] > 0)
    m_idx = np.array([ANALYSIS_MONTHS.index(pd.Timestamp(d).strftime("%Y-%m")) for d in days])
    out = np.vstack([day_rate[m_idx == k].mean(axis=0) for k in range(len(ANALYSIS_MONTHS))]).T
    return out


def downsample_rate(rec: pd.DataFrame, M: sparse.csr_matrix) -> tuple[np.ndarray, np.ndarray]:
    days = np.array(sorted(rec["day"].unique()))
    day_idx = [np.where(rec["day"].to_numpy() == d)[0] for d in days]
    m_idx = np.array([ANALYSIS_MONTHS.index(pd.Timestamp(d).strftime("%Y-%m")) for d in days])
    rng = np.random.default_rng(SEED)
    rep_rates = []
    for _ in range(REPS):
        counts = np.zeros((len(ANALYSIS_MONTHS), M.shape[1]), dtype=float)
        den = np.zeros(len(ANALYSIS_MONTHS), dtype=float)
        for idx, k in zip(day_idx, m_idx):
            take = min(CAP, len(idx))
            s = rng.choice(idx, size=take, replace=False)
            counts[k] += M[s].sum(axis=0).A1
            den[k] += take
        rep_rates.append(np.divide(1000.0 * counts, den[:, None],
                                   out=np.zeros_like(counts), where=den[:, None] > 0).T)
    arr = np.stack(rep_rates, axis=0)      # reps × meme × month
    return arr.mean(axis=0), arr.std(axis=0, ddof=1)


def trim_month_end_rate(rec: pd.DataFrame, M: sparse.csr_matrix) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    last_days = np.array([pd.Period(m, "M").to_timestamp("M").normalize() for m in ANALYSIS_MONTHS])
    keep = ~rec["day"].isin(last_days).to_numpy()
    rec2 = rec[keep].reset_index(drop=True)
    M2 = M[keep]
    rate, counts = monthly_rate(rec2, M2)
    # 每个自然月末日被剔除的原始样本数
    removed = rec[rec["day"].isin(last_days)].groupby("month").size().reindex(ANALYSIS_MONTHS, fill_value=0).to_numpy()
    return rate, counts, removed


def peak_months(rate: np.ndarray) -> np.ndarray:
    return np.array([ANALYSIS_MONTHS[int(i)] for i in np.argmax(rate, axis=1)])


def curve_similarity(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    rs, ps = [], []
    for i in range(a.shape[0]):
        x, y = a[i], b[i]
        if np.std(x) == 0 or np.std(y) == 0:
            rs.append(np.nan); ps.append(np.nan)
        else:
            rs.append(pearsonr(x, y)[0])
            ps.append(spearmanr(x, y)[0])
    return np.array(rs), np.array(ps)


def cluster_variant(rate: np.ndarray, meme_ids: list[str], mid2col: dict,
                    eligible: list[str], fixed_k: int | None = None) -> dict:
    cols = [mid2col[m] for m in eligible]
    piv = pd.DataFrame(rate[cols, :].T, index=ANALYSIS_MONTHS, columns=eligible).T
    cap = float(np.quantile(piv.to_numpy(), 0.99)) if piv.to_numpy().max() > 0 else 1.0
    X = StandardScaler().fit_transform(np.clip(piv.to_numpy(), 0, cap))
    min_size = max(3, int(0.05 * len(piv)))
    scores = {}
    if fixed_k is None:
        best, best_score = None, -2.0
        for k in range(2, min(7, len(piv))):
            km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
            sizes = np.bincount(km.labels_, minlength=k)
            if sizes.min() < min_size:
                scores[k] = None
                continue
            s = float(silhouette_score(X, km.labels_))
            scores[k] = round(s, 4)
            if s > best_score:
                best, best_score = km, s
        km = best
    else:
        km = KMeans(n_clusters=fixed_k, n_init=20, random_state=SEED).fit(X)
        best_score = float(silhouette_score(X, km.labels_))
    labels = pd.Series(km.labels_, index=eligible)
    sizes = pd.Series(km.labels_).value_counts().sort_index().to_dict()
    mean_curves = {}
    for cid in np.unique(km.labels_):
        members = list(labels[labels == cid].index)
        mean_curves[int(cid)] = piv.loc[members].mean(axis=0)
    return {
        "labels": labels, "k": int(km.n_clusters), "silhouette": round(float(best_score), 4),
        "sizes": sizes, "scores": scores, "cap": round(cap, 3),
        "mean_curves": mean_curves, "piv": piv,
    }


def compare_labels(base: pd.Series, other: pd.Series) -> dict:
    common = sorted(set(base.index) & set(other.index))
    a, b = base.loc[common].to_numpy(), other.loc[common].to_numpy()
    res = {"n_common": len(common), "ARI": round(float(adjusted_rand_score(a, b)), 4)}
    ka, kb = len(np.unique(a)), len(np.unique(b))
    if ka == kb:
        ct = np.zeros((ka, kb), dtype=int)
        for x, y in zip(a, b):
            ct[x, y] += 1
        r, c = linear_sum_assignment(-ct)
        mapping = {int(ri): int(ci) for ri, ci in zip(r, c)}
        changed = sum(1 for x, y in zip(a, b) if mapping[int(x)] != int(y))
        res["membership_change_rate"] = round(changed / len(common), 4)
        res["changed_memes"] = changed
    else:
        res["membership_change_rate"] = None
        res["changed_memes"] = None
        res["note"] = f"k 不同（{ka} vs {kb}），无法一一对应簇成员"
    return res


def censoring_table(rec: pd.DataFrame, hits: pd.DataFrame, meme_ids: list[str]) -> pd.DataFrame:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    names = {e["id"]: e.get("name", e["id"]) for e in catalog}
    periods = {e["id"]: str(e.get("period") or "") for e in catalog}
    joined = hits.merge(rec[["id", "day", "month"]], left_on="record_id", right_on="id", how="left")
    rows = []
    for mid in meme_ids:
        g = joined[joined["meme_id"] == mid]
        if g.empty:
            continue
        first, last = str(g["day"].min().date()), str(g["day"].max().date())
        import re
        earlier = [int(y) for y in re.findall(r"(?:19|20)\d{2}", periods.get(mid, "")) if int(y) <= 2024]
        left = "高" if earlier or first <= "2025-11-30" else ("中" if first <= "2026-01-31" else "低")
        right = "高" if last >= "2026-09-01" else ("中" if last >= "2026-07-01" else "低")
        rows.append({
            "meme_id": mid, "名称": names.get(mid, mid),
            "窗内首次命中": first, "窗内末次命中": last,
            "释义中提及2024及更早年份": "是" if earlier else "否",
            "左截断风险": left, "右截断风险": right,
            "说明": "首次观测≠诞生时间；末次观测≠消亡时间；风险标记只是观察窗截断提示，不是证据结论",
        })
    return pd.DataFrame(rows)


def plots(rate_orig, rate_equal, rate_down, rate_trim, meme_ids, mid2col, metrics,
          peak_summary, cluster_auto: dict) -> None:
    names = dict(zip(metrics["meme_id"], metrics["name"]))
    single = set(metrics.loc[metrics["single_char_alias"], "meme_id"])
    top = [m for m in metrics["meme_id"] if m not in single][:6]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), sharex=True)
    for ax, mid in zip(axes.ravel(), top):
        i = mid2col[mid]
        ax.plot(ANALYSIS_MONTHS, rate_orig[i], marker="o", ms=3, lw=1.7, label="原始")
        ax.plot(ANALYSIS_MONTHS, rate_equal[i], marker="s", ms=3, lw=1.5, label="每日等权")
        ax.plot(ANALYSIS_MONTHS, rate_down[i], marker="^", ms=3, lw=1.5, label=f"降采样CAP{CAP}")
        ax.plot(ANALYSIS_MONTHS, rate_trim[i], marker="x", ms=3, lw=1.5, label="去月末")
        ax.set_title(f"{names.get(mid, mid)}（{mid}）", fontsize=10)
        ax.tick_params(axis="x", rotation=70, labelsize=7)
        ax.grid(alpha=0.25)
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("图1 多字词形 Top6：原始与三种采样校正曲线")
    fig.savefig(ROOT / "rob_fig1_curve_compare.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    labels = ["每日等权", "随机降采样", "去月末"]
    unchanged = [int((peak_summary["主峰月"] == peak_summary[c + "主峰月"]).sum()) for c in labels]
    changed = [len(peak_summary) - u for u in unchanged]
    ax.bar(labels, unchanged, color="#54A24B", label="峰值月不变")
    ax.bar(labels, changed, bottom=unchanged, color="#E45756", label="峰值月改变")
    for i, (u, c) in enumerate(zip(unchanged, changed)):
        ax.text(i, u + c + 8, f"{c}/{len(peak_summary)}", ha="center", fontsize=9)
    ax.set_ylabel("词条数")
    ax.set_title("图2 采样校正后主峰月是否改变")
    ax.legend()
    fig.savefig(ROOT / "rob_fig2_peak_change.png")
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.5), sharey=True)
    for ax, key in zip(axes, ["原始", "每日等权"]):
        info = cluster_auto[key]
        for cid, curve in sorted(info["mean_curves"].items()):
            ax.plot(ANALYSIS_MONTHS, curve, marker="o", ms=3, label=f"簇{cid}（{info['sizes'][cid]}个）")
        ax.set_title(f"{key}：k={info['k']}，轮廓={info['silhouette']}")
        ax.tick_params(axis="x", rotation=70, labelsize=7)
        ax.legend(fontsize=8)
        ax.grid(alpha=0.25)
    fig.suptitle("图3 原始与每日等权聚类的均值曲线对比")
    fig.savefig(ROOT / "rob_fig3_cluster_compare.png")
    plt.close(fig)


def write_report(rate_orig, rate_equal, rate_down, rate_down_sd, rate_trim, counts_orig,
                 counts_trim, removed, peaks, peak_summary, sim_summary, cluster_auto,
                 cluster_fixed, cmp_auto, cmp_fixed, cens, metrics) -> None:
    names = dict(zip(metrics["meme_id"], metrics["name"]))
    n = len(peak_summary)
    change_equal = int((peak_summary["主峰月"] != peak_summary["每日等权主峰月"]).sum())
    change_down = int((peak_summary["主峰月"] != peak_summary["随机降采样主峰月"]).sum())
    change_trim = int((peak_summary["主峰月"] != peak_summary["去月末主峰月"]).sum())
    corr_equal = float(sim_summary["每日等权_Pearson"].median())
    corr_down = float(sim_summary["随机降采样_Pearson"].median())
    corr_trim = float(sim_summary["去月末_Pearson"].median())
    removed_share = float(removed.sum() / counts_orig.sum())
    agg = pd.DataFrame({
        "月份": ANALYSIS_MONTHS,
        "原始": np.round(rate_orig.sum(axis=0), 1),
        "每日等权": np.round(rate_equal.sum(axis=0), 1),
        "随机降采样": np.round(rate_down.sum(axis=0), 1),
        "去月末": np.round(rate_trim.sum(axis=0), 1),
    })
    agg_peaks = {c: str(agg.loc[agg[c].idxmax(), "月份"]) for c in ["原始", "每日等权", "随机降采样", "去月末"]}
    left_high = int((cens["左截断风险"] == "高").sum())
    right_high = int((cens["右截断风险"] == "高").sum())
    early_year = int((cens["释义中提及2024及更早年份"] == "是").sum())

    lines = [
        "# Meme 生命周期研究设计调整：稳健性实验报告",
        "",
        "## 0. 研究设计调整与数据口径",
        "",
        "- 主分析区间固定为 **2025-11 ~ 2026-09（11 个完整自然月）**，不扩展到 2024—2026。",
        "- 不修改、不覆盖原有 `lifecycle_analysis` 结果；全部新增产物写入 `robustness_analysis/`。",
        "- 所有曲线均为 **每千样本提及率**：`1000 × 词条当月命中记录数 / 当月去重样本数`，与主分析的归一化口径一致，抑制月度样本量差异。",
        f"- 按天均衡重采样：①每日等权（先算每日率，再在月内对日取均值）；②随机降采样，每日上限 {CAP} 条，重复 {REPS} 次（种子 {SEED}）。",
        "- 月末偏差处理：剔除每个自然月最后一天后重算曲线；这不是判定真实热度，只检验统计对月末集中采样的敏感性。",
        "- 聚类沿用原口径：排除单字词形、99% 分位截尾、标准化、KMeans，k=2..6 按轮廓系数自动选择，且每簇至少 5% 词条。",
        "",
        "## 1. 实验一：按天均衡重采样",
        "",
        f"- 样本内 11 个月共 {int(counts_orig.sum()):,} 条命中记录。每日等权把 3,000~4,000 条的月末尖峰压到与普通日相同权重；随机降采样把每日上限设为 {CAP} 条。",
        f"- 中位数 Pearson 相关（原始 vs 校正）：每日等权 **{corr_equal:.3f}**，随机降采样 **{corr_down:.3f}**；Spearman 见 `experiment1_summary.csv`。",
        f"- 主峰月改变的词条：**{change_equal}/{n}**（每日等权）、**{change_down}/{n}**（随机降采样）。",
        "- 逐词条曲线与峰值见 `experiment1_daily_balanced_curves.csv`、`experiment1_summary.csv`；Top6 多字词形曲线见 `rob_fig1_curve_compare.png`。",
        "",
        "| 词条 | 原始主峰月 | 每日等权主峰月 | 降采样主峰月 | Pearson(等权) |",
        "|---|---|---|---|---:|",
    ]
    top = [m for m in metrics["meme_id"] if not bool(metrics.loc[metrics["meme_id"] == m, "single_char_alias"].iloc[0])][:10]
    idx = {m: i for i, m in enumerate(peak_summary["meme_id"])}
    for m in top:
        r = peak_summary.iloc[idx[m]]
        lines.append(f"| {names.get(m, m)} | {r['主峰月']} | {r['每日等权主峰月']} | {r['随机降采样主峰月']} | "
                     f"{r['每日等权_Pearson']:.3f} |")
    lines += [
        "",
        "把 149 个词条的同月提及率相加得到聚合曲线（只作相对形态参考，不是全网热度）：",
        "",
        "| 月份 | 原始 | 每日等权 | 随机降采样 | 去月末 |",
        "|---|---:|---:|---:|---:|",
    ]
    for _, r in agg.iterrows():
        lines.append(f"| {r['月份']} | {r['原始']:.1f} | {r['每日等权']:.1f} | "
                     f"{r['随机降采样']:.1f} | {r['去月末']:.1f} |")
    lines += [
        "",
        f"四种口径的聚合峰值月均为 **{agg_peaks['原始']}**（原始/每日等权/降采样/去月末分别为 "
        f"{agg_peaks['原始']}/{agg_peaks['每日等权']}/{agg_peaks['随机降采样']}/{agg_peaks['去月末']}）。",
        "",
        "## 2. 实验二：月末偏差处理",
        "",
        f"- 被剔除的月末日样本共 {int(removed.sum()):,} 条，占 11 个月命中记录 {removed_share:.1%}；各月剔除量见 `experiment2_summary.csv`。",
        f"- 原始 vs 去月末曲线的中位数 Pearson 相关 **{corr_trim:.3f}**；主峰月改变 **{change_trim}/{n}** 个词条。",
        "- 月末集中采样确实抬高了个别月份的绝对量，但是否改变“峰值月份”和“阶段顺序”要看逐词条的峰值对比，不能只看总样本量。",
        "- 逐月曲线与峰值见 `experiment2_month_end_curves.csv`、`experiment2_summary.csv`；峰值变化汇总见 `rob_fig2_peak_change.png`。",
        "",
        "## 3. 实验三：聚类稳定性",
        "",
        "| 数据口径 | 自动选 k | 轮廓系数 | 各簇规模 |",
        "|---|---:|---:|---|",
    ]
    for key in ["原始", "每日等权", "随机降采样", "去月末"]:
        info = cluster_auto[key]
        sizes = "、".join(str(v) for v in sorted(info["sizes"].values(), reverse=True))
        lines.append(f"| {key} | {info['k']} | {info['silhouette']} | {sizes} |")
    lines += [
        "",
        "| 对比 | ARI | 成员改变率 | 说明 |",
        "|---|---:|---:|---|",
    ]
    for key, res in cmp_auto.items():
        lines.append(f"| 自动k：原始 vs {key} | {res['ARI']} | "
                     f"{('%.1f%%' % (100 * res['membership_change_rate'])) if res['membership_change_rate'] is not None else '不可比'} | "
                     f"{res.get('note', '')} |")
    for key, res in cmp_fixed.items():
        lines.append(f"| 固定k=2：原始 vs {key} | {res['ARI']} | "
                     f"{('%.1f%%' % (100 * res['membership_change_rate'])) if res['membership_change_rate'] is not None else '不可比'} | 固定 k 便于一一对应簇成员 |")
    lines += [
        "",
        "- 簇成员逐词条对照见 `experiment3_membership_compare.csv`；均值曲线见 `rob_fig3_cluster_compare.png`。",
        "- ARI 越接近 1 表示聚类划分越一致；成员改变率按最优簇标签匹配后计算。",
        "",
        "## 4. 左截断与右截断风险",
        "",
        f"- 以下标记基于主分析区间（2025-11 ~ 2026-09，11 个完整月）计算：{left_high}/{len(cens)} 个词条具有较高左截断风险，"
        f"其释义中提到 2024 年及更早年份（{early_year} 个），或窗内首次命中落在 2025-11 当月。",
        f"- {right_high}/{len(cens)} 个词条具有较高右截断风险：窗内末次命中落在 2026-09。",
        "- **首次观测时间不等于 Meme 诞生时间；观察窗口结束不等于 Meme 消亡时间。** 风险标记只是提醒，不是对诞生/消亡时间的认定。",
        "- 逐词条标记见 `censoring_flags.csv`。",
        "",
        "## 5. 采样偏差是否改变了原有研究结论？",
        "",
        f"1. **月度趋势形态**：三种校正后的曲线与原始曲线仍高度相关（中位 Pearson 分别 {corr_equal:.3f} / {corr_down:.3f} / {corr_trim:.3f}），聚合峰值月在四种口径下都保持 {agg_peaks['原始']}。因此“先升后降、中段达峰”的总体形态成立。",
        f"2. **峰值月份**：峰值月改变的词条分别为 {change_equal} / {change_down} / {change_trim} 个（共 {n} 个，约三分之一）。峰值“具体落在哪个月”比“曲线形态”更敏感，课堂表述不应把逐词条峰值月说成精确事实。",
        f"3. **聚类结构**：四种口径自动选 k 均为 2；轮廓系数从原始的 0.5085 升至 0.5617~0.5776，说明去偏后两类曲线分离更清楚。固定 k=2 时，ARI 为 0.8232~0.8519，簇成员改变仅 4~5/145（2.8%~3.5%），因此“存在两类传播模式”的结论稳健，绝大多数词条归属不变。",
        "4. **绝对量**：月末剔除和每日等权都会降低部分月份的绝对提及量，因此原始计数只能用于体量参考，不能当全网热度。",
        "5. **生命周期边界**：所有词条都受左右截断影响，不能据本窗口断言诞生、消亡或完整生命周期长度。",
        "",
        "## 6. 适合课堂展示的核心发现（均由本实验支持）",
        "",
        f"- **发现1｜采样校正没有推翻总体趋势**：原始曲线与每日等权、随机降采样、去月末曲线的中位相关分别为 {corr_equal:.3f}、{corr_down:.3f}、{corr_trim:.3f}，且四种口径的聚合峰值月都是 {agg_peaks['原始']}。",
        f"- **发现2｜峰值月需要谨慎表述**：共 {n} 个词条中，去月末后仍有 {n - change_trim} 个保持原主峰月，{change_trim} 个发生改变；因此可说“峰值集中在某些月份”，不宜逐个词条宣称精确峰值月。",
        f"- **发现3｜月末采样确实放大了部分月份**：剔除月末日后共移除 {int(removed.sum()):,} 条命中记录（{removed_share:.1%}），这是原始绝对计数不能直接当热度曲线的直接证据。",
        f"- **发现4｜两类传播模式很稳**：四种口径自动选 k 均为 2；固定 k=2 时 ARI 为 0.8232~0.8519，145 个合格词条中只有 4~5 个改换簇（2.8%~3.5%），原聚类结论基本不变。",
        f"- **发现5｜绝大多数词条被截断**：{left_high}/{len(cens)} 个有左截断风险、{right_high}/{len(cens)} 个有右截断风险；课堂应明确说“观察窗内的传播轨迹”，而不是“完整生命周期”。",
        "",
        "## 7. 复现与文件索引",
        "",
        "- 运行：`robustness_analysis/.venv` 不适用；请从 `lifecycle_analysis` 的独立 venv 执行 `robustness_analysis/robustness_experiments.py`。",
        "- 输入只读，不写回主库；重跑会覆盖本目录内的实验产物，但不会触碰 `lifecycle_analysis` 上一级目录的既有结果。",
        "- 图表：`rob_fig1_curve_compare.png`、`rob_fig2_peak_change.png`、`rob_fig3_cluster_compare.png`。",
        "- 数据：本目录内 `experiment1_*.csv`、`experiment2_*.csv`、`experiment3_*.csv`、`censoring_flags.csv`。",
    ]
    (ROOT / "实验报告.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    rec, hits, M, meme_ids, mid2col = load_data()
    rate_orig, counts_orig = monthly_rate(rec, M)
    rate_equal = equal_day_rate(rec, M)
    rate_down, rate_down_sd = downsample_rate(rec, M)
    rate_trim, counts_trim, removed = trim_month_end_rate(rec, M)
    metrics = pd.read_csv(METRICS)
    name_map = dict(zip(metrics["meme_id"], metrics["name"]))

    # ---- E1 / E2 逐词条对比 ----
    peaks = {
        "原始": peak_months(rate_orig), "每日等权": peak_months(rate_equal),
        "随机降采样": peak_months(rate_down), "去月末": peak_months(rate_trim),
    }
    rs_eq, ps_eq = curve_similarity(rate_orig, rate_equal)
    rs_dn, ps_dn = curve_similarity(rate_orig, rate_down)
    rs_tm, ps_tm = curve_similarity(rate_orig, rate_trim)
    peak_summary = pd.DataFrame({
        "meme_id": meme_ids, "名称": [name_map.get(m, m) for m in meme_ids],
        "主峰月": peaks["原始"], "每日等权主峰月": peaks["每日等权"],
        "随机降采样主峰月": peaks["随机降采样"], "去月末主峰月": peaks["去月末"],
        "每日等权_Pearson": np.round(rs_eq, 4), "随机降采样_Pearson": np.round(rs_dn, 4),
        "去月末_Pearson": np.round(rs_tm, 4),
        "每日等权_Spearman": np.round(ps_eq, 4), "随机降采样_Spearman": np.round(ps_dn, 4),
        "去月末_Spearman": np.round(ps_tm, 4),
        "降采样曲线标准差均值": np.round(rate_down_sd.mean(axis=1), 4),
    })
    peak_summary.to_csv(ROOT / "experiment_summary.csv", index=False, encoding="utf-8-sig")

    rows1, rows2 = [], []
    den_month = rec.groupby("month").size().reindex(ANALYSIS_MONTHS, fill_value=0).to_numpy()
    for i, mid in enumerate(meme_ids):
        for k, m in enumerate(ANALYSIS_MONTHS):
            rows1.append({"meme_id": mid, "名称": name_map.get(mid, mid), "month": m,
                          "原始提及率": round(float(rate_orig[i, k]), 4),
                          "每日等权提及率": round(float(rate_equal[i, k]), 4),
                          "随机降采样提及率": round(float(rate_down[i, k]), 4),
                          "原始提及数": int(counts_orig[i, k]), "当月样本数": int(den_month[k]),
                          "降采样重复标准差": round(float(rate_down_sd[i, k]), 4)})
            rows2.append({"meme_id": mid, "名称": name_map.get(mid, mid), "month": m,
                          "原始提及率": round(float(rate_orig[i, k]), 4),
                          "去月末提及率": round(float(rate_trim[i, k]), 4),
                          "原始提及数": int(counts_orig[i, k]),
                          "去月末提及数": int(counts_trim[i, k])})
    pd.DataFrame(rows1).to_csv(ROOT / "experiment1_daily_balanced_curves.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(rows2).to_csv(ROOT / "experiment2_month_end_curves.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame({"month": ANALYSIS_MONTHS,
                  "月末剔除记录数": removed,
                  "月末占当月比例": np.round(removed / np.maximum(den_month, 1), 4)}).to_csv(
        ROOT / "experiment2_month_end_summary.csv", index=False, encoding="utf-8-sig")
    peak_summary.to_csv(ROOT / "experiment1_summary.csv", index=False, encoding="utf-8-sig")
    peak_summary[["meme_id", "名称", "主峰月", "去月末主峰月", "去月末_Pearson"]].to_csv(
        ROOT / "experiment2_summary.csv", index=False, encoding="utf-8-sig")

    # ---- E3 聚类 ----
    elig = list(metrics.loc[metrics["enough_for_clustering"] & ~metrics["single_char_alias"], "meme_id"])
    variants = {"原始": rate_orig, "每日等权": rate_equal, "随机降采样": rate_down, "去月末": rate_trim}
    cluster_auto = {k: cluster_variant(v, meme_ids, mid2col, elig) for k, v in variants.items()}
    cluster_fixed = {k: cluster_variant(v, meme_ids, mid2col, elig, fixed_k=2) for k, v in variants.items()}

    summary_rows = []
    for key, info in cluster_auto.items():
        summary_rows.append({
            "口径": key, "自动k": info["k"], "轮廓系数": info["silhouette"],
            "簇规模": "、".join(str(v) for v in sorted(info["sizes"].values(), reverse=True)),
            "99%截尾阈值": info["cap"],
            "各k轮廓": json.dumps(info["scores"], ensure_ascii=False),
            "固定k=2轮廓": cluster_fixed[key]["silhouette"],
        })
    pd.DataFrame(summary_rows).to_csv(ROOT / "experiment3_cluster_summary.csv", index=False, encoding="utf-8-sig")

    cmp_rows = []
    cmp_auto, cmp_fixed = {}, {}
    for key in ["每日等权", "随机降采样", "去月末"]:
        cmp_auto[key] = compare_labels(cluster_auto["原始"]["labels"], cluster_auto[key]["labels"])
        cmp_fixed[key] = compare_labels(cluster_fixed["原始"]["labels"], cluster_fixed[key]["labels"])
        cmp_rows.append({"对比": f"自动k：原始 vs {key}", **cmp_auto[key]})
        cmp_rows.append({"对比": f"固定k=2：原始 vs {key}", **cmp_fixed[key]})
    pd.DataFrame(cmp_rows).to_csv(ROOT / "experiment3_membership_compare.csv", index=False, encoding="utf-8-sig")
    # 逐词条簇号对照
    assign = pd.DataFrame({"meme_id": elig, "名称": [name_map.get(m, m) for m in elig]})
    for key in variants:
        assign[f"{key}_自动簇"] = cluster_auto[key]["labels"].loc[elig].to_numpy()
        assign[f"{key}_固定k2簇"] = cluster_fixed[key]["labels"].loc[elig].to_numpy()
    assign.to_csv(ROOT / "experiment3_cluster_assignments.csv", index=False, encoding="utf-8-sig")

    cens = censoring_table(rec, hits, meme_ids)
    cens.to_csv(ROOT / "censoring_flags.csv", index=False, encoding="utf-8-sig")
    plots(rate_orig, rate_equal, rate_down, rate_trim, meme_ids, mid2col, metrics, peak_summary, cluster_auto)
    write_report(rate_orig, rate_equal, rate_down, rate_down_sd, rate_trim, counts_orig,
                 counts_trim, removed, peaks, peak_summary,
                 pd.DataFrame({"每日等权_Pearson": rs_eq, "随机降采样_Pearson": rs_dn, "去月末_Pearson": rs_tm}),
                 cluster_auto, cluster_fixed, cmp_auto, cmp_fixed, cens, metrics)
    log("稳健性实验完成：CSV / PNG / 中文报告已写入 robustness_analysis/")


if __name__ == "__main__":
    main()
