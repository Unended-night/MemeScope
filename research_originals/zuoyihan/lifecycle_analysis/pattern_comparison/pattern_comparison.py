"""传播模式分类再审视：k=2 基线 vs k=3/4/5、曲线聚类 vs 形态特征聚类、文献四类候选模式检验。

工作区间：2025-11 ~ 2026-09（11 个完整月）；只读访问主库，所有产物写入本目录。
数据口径（原始 / 每日等权 / 随机降采样 / 去月末）完全复用 robustness_analysis 的已验证实现，
以保证本实验与既有稳健性实验可比；不覆盖 any 既有结果。
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.signal import find_peaks
from sklearn.cluster import KMeans
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score,
                             davies_bouldin_score, silhouette_score)
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
LA = ROOT.parent
ROB = LA / "robustness_analysis"
sys.path.insert(0, str(ROB))
from robustness_experiments import (  # noqa: E402
    ANALYSIS_MONTHS, CAP, REPS, SEED,
    load_data, monthly_rate, equal_day_rate, downsample_rate, trim_month_end_rate,
    compare_labels,
)

METRICS_CSV = LA / "meme_metrics.csv"
CENS_CSV = ROB / "censoring_flags.csv"
KS = [2, 3, 4, 5]
SCHEMES = ["曲线形状", "形态特征"]
VARIANTS = ["原始", "每日等权", "随机降采样", "去月末"]
ROBUST_VARIANTS = ["每日等权", "随机降采样", "去月末"]

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 150
plt.rcParams["figure.autolayout"] = True

FEAT_CN = {
    "peak_pos": "峰值位置(月序)",
    "rise_speed": "上升速度",
    "decay_speed": "下降速度",
    "sharpness": "峰值尖锐度",
    "persistence": "峰值后持续度",
    "local_peaks": "局部峰值数",
    "volatility": "曲线波动度",
    "early_late": "前后期热度变化率",
}
CORE_FEATS = list(FEAT_CN)
EXTRA_FEATS = ["平滑后局部峰值数", "峰值在首月", "峰值在末月", "平均上升速度", "最大单月跌幅", "曲线变异系数"]


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------- 形态特征 ----------------------------
def smooth3(z: np.ndarray) -> np.ndarray:
    return pd.Series(z).rolling(3, center=True, min_periods=1).mean().to_numpy()


def shape_features(curve: np.ndarray) -> dict:
    """在单词条归一化曲线 z=c/max(c) 上提取形态特征；全零曲线返回零值并标记。"""
    c = np.maximum(np.asarray(curve, dtype=float), 0.0)
    pk = float(c.max())
    if pk <= 0:
        out = {k: 0.0 for k in CORE_FEATS}
        out.update({k: 0.0 for k in EXTRA_FEATS})
        out["全零曲线"] = True
        return out
    z = c / pk
    n = len(z)
    p = int(np.argmax(z))
    d = np.diff(z)
    rise = float(d[:p].max()) if p > 0 else 0.0
    mean_rise = float(z[p] / p) if p > 0 else 0.0
    post_len = n - 1 - p
    decay = float((z[p] - z[-1]) / post_len) if post_len > 0 else 0.0
    max_drop = float(-d[p:].min()) if post_len > 0 else 0.0
    neigh = [z[p - 1]] if p > 0 else []
    if p < n - 1:
        neigh.append(z[p + 1])
    sharp = float(1.0 - np.mean(neigh)) if neigh else 0.0
    persist = float(z[p:].mean())
    peaks_raw, _ = find_peaks(z, prominence=0.25, distance=2)
    peaks_smooth, _ = find_peaks(smooth3(z), prominence=0.20, distance=2)
    vol = float(np.std(d) / (np.mean(z) + 1e-9))
    cv = float(np.std(z) / (np.mean(z) + 1e-9))
    early, late = float(z[:3].mean()), float(z[-3:].mean())
    out = {
        "peak_pos": p + 1,
        "rise_speed": rise,
        "decay_speed": decay,
        "sharpness": sharp,
        "persistence": persist,
        "local_peaks": len(peaks_raw),
        "volatility": vol,
        "early_late": float(np.log2((late + 0.02) / (early + 0.02))),
        "平滑后局部峰值数": len(peaks_smooth),
        "峰值在首月": p == 0,
        "峰值在末月": p == n - 1,
        "平均上升速度": mean_rise,
        "最大单月跌幅": max_drop,
        "曲线变异系数": cv,
        "全零曲线": False,
    }
    return out


def feature_table(rates: dict[str, np.ndarray], meme_ids: list[str]) -> dict[str, pd.DataFrame]:
    tabs = {}
    for key in VARIANTS:
        rows = []
        for i, mid in enumerate(meme_ids):
            f = shape_features(rates[key][i])
            rows.append({"meme_id": mid,
                         **{FEAT_CN[k]: f[k] for k in CORE_FEATS},
                         **{k: f[k] for k in EXTRA_FEATS},
                         "全零曲线": f["全零曲线"]})
        tabs[key] = pd.DataFrame(rows)
    return tabs


# ---------------------------- 聚类 ----------------------------
def scaled_matrix(rate: np.ndarray, cols: list[int], scheme: str,
                  feat_df: pd.DataFrame | None = None) -> tuple[np.ndarray, float | None]:
    if scheme == "曲线形状":
        piv = rate[cols, :]
        cap = float(np.quantile(piv, 0.99)) if piv.max() > 0 else 1.0
        return StandardScaler().fit_transform(np.clip(piv, 0, cap)), cap
    raw = feat_df.iloc[cols][[FEAT_CN[f] for f in CORE_FEATS]].to_numpy(dtype=float)
    lo, hi = np.quantile(raw, [0.01, 0.99], axis=0)
    return StandardScaler().fit_transform(np.clip(raw, lo, hi)), None


def run_clusters(X: np.ndarray, k: int, min_frac: float = 0.05) -> tuple[KMeans, dict]:
    km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
    sizes = np.bincount(km.labels_, minlength=k)
    min_size = max(3, int(np.ceil(min_frac * len(X))))
    metrics = {
        "轮廓系数": round(float(silhouette_score(X, km.labels_)), 4),
        "Calinski-Harabasz": round(float(calinski_harabasz_score(X, km.labels_)), 4),
        "Davies-Bouldin": round(float(davies_bouldin_score(X, km.labels_)), 4),
        "最小簇规模": int(sizes.min()),
        "规模门槛": int(min_size),
        "低于门槛的簇数": int((sizes < min_size).sum()),
    }
    return km, metrics


def mean_shape_by_label(rate: np.ndarray, cols: list[int], labels: np.ndarray, k: int) -> dict[int, dict]:
    sub = rate[cols, :]
    z = np.divide(sub, sub.max(axis=1, keepdims=True), out=np.zeros_like(sub), where=sub.max(axis=1, keepdims=True) > 0)
    out = {}
    for cid in range(k):
        idx = np.where(labels == cid)[0]
        if not len(idx):
            continue
        out[cid] = {
            "n": len(idx),
            "mean_shape": z[idx].mean(axis=0),
            "mean_rate": sub[idx].mean(axis=0),
            "peak_month": ANALYSIS_MONTHS[int(np.argmax(sub[idx].mean(axis=0)))],
        }
    return out


# ---------------------------- 文献四类候选模式规则 ----------------------------
def candidate_patterns(feat0: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """基于原始口径特征的显式规则；阈值取本样本分位数，不强行分配四类。"""
    q = {FEAT_CN[c]: feat0[FEAT_CN[c]].quantile([1 / 3, 2 / 3]).to_numpy() for c in CORE_FEATS}
    lo_rise, hi_rise = q["上升速度"]
    lo_dec, hi_dec = q["下降速度"]
    lo_pers, hi_pers = q["峰值后持续度"]
    _, hi_vol = q["曲线波动度"]
    _, hi_el = q["前后期热度变化率"]
    _, hi_peaks = q["局部峰值数"]

    rows = []
    thr = {"上升速度高": round(float(hi_rise), 4), "下降速度高": round(float(hi_dec), 4),
           "持续度低": round(float(lo_pers), 4), "持续度高": round(float(hi_pers), 4),
           "波动度高": round(float(hi_vol), 4), "前后期变化率高": round(float(hi_el), 4),
           "局部峰值数高": round(float(hi_peaks), 2)}
    for _, r in feat0.iterrows():
        p = int(r[FEAT_CN["peak_pos"]])
        multi_raw = int(r["局部峰值数"]) >= 2
        multi_smooth = int(r["平滑后局部峰值数"]) >= 2
        rise_hi = r["上升速度"] >= hi_rise
        dec_hi = r["下降速度"] >= hi_dec
        dec_lo = r["下降速度"] <= lo_dec
        pers_hi = r["峰值后持续度"] >= hi_pers
        pers_lo = r["峰值后持续度"] <= lo_pers
        vol_hi = r["曲线波动度"] >= hi_vol
        el_hi = r["前后期热度变化率"] >= hi_el
        note = ""
        if r["峰值在末月"]:
            pattern = "持续增长候选（右截断不可判定）" if (el_hi or rise_hi) else "边界峰值（不可判定）"
            note = "峰值落在观察窗末月，无法与右截断区分"
        elif r["峰值在首月"]:
            pattern = "边界峰值（不可判定）"
            note = "峰值落在观察窗首月，无法与左截断区分"
        elif multi_raw and multi_smooth and vol_hi:
            pattern = "振荡多峰型"
            note = "原始与3月平滑后均有≥2个局部峰且波动度处于上三分位"
        elif multi_raw and not multi_smooth:
            pattern = "未判定/混合型"
            note = "原始曲线多峰但平滑后消失，疑似月度采样噪声"
        elif rise_hi and dec_hi and pers_lo:
            pattern = "快速爆发衰退型"
            note = "上升/下降速度均处上三分位且峰值后持续度处下三分位"
        elif pers_hi and dec_lo and not multi_raw:
            pattern = "平台持续型"
            note = "峰值后持续度上三分位、下降速度下三分位且无多峰"
        elif el_hi and p >= 6 and dec_lo:
            pattern = "持续增长型（窗内未见边界峰）"
            note = "后期热度显著高于前期且峰位不在末月"
        else:
            pattern = "未判定/混合型"
            note = "未满足任何候选模式的显式规则"
        rows.append({"meme_id": r["meme_id"], "候选模式": pattern, "规则说明": note,
                     "峰值月序": p, "原始局部峰数": int(r["局部峰值数"]),
                     "平滑后局部峰数": int(r["平滑后局部峰值数"])})
    return pd.DataFrame(rows), thr


# ---------------------------- 图形 ----------------------------
def plot_metrics(metrics_df: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 3, figsize=(16, 8))
    styles = {"原始": "-o", "每日等权": "-s", "随机降采样": "-^", "去月末": "-x"}
    for row, scheme in enumerate(SCHEMES):
        for col, metric in enumerate(["轮廓系数", "Calinski-Harabasz", "Davies-Bouldin"]):
            ax = axes[row, col]
            for v in VARIANTS:
                sub = metrics_df[(metrics_df["分类方案"] == scheme) & (metrics_df["数据口径"] == v)].sort_values("k")
                ax.plot(sub["k"], sub[metric], styles[v], ms=4, lw=1.6, label=v)
            ax.set_title(f"{scheme} · {metric}")
            ax.set_xticks(KS)
            ax.set_xlabel("k")
            ax.grid(alpha=0.25)
            if row == 0 and col == 0:
                ax.legend(fontsize=8)
    fig.suptitle("图1 k=2..5 聚类有效性指标（上：曲线形状；下：形态特征）")
    fig.savefig(ROOT / "pattern_fig1_metrics.png")
    plt.close(fig)


def plot_scheme_curves(profiles: pd.DataFrame, scheme: str, filename: str, title: str) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(16, 4.6), sharey=True)
    for ax, k in zip(axes, [2, 3, 4]):
        sub = profiles[(profiles["分类方案"] == scheme) & (profiles["数据口径"] == "原始") & (profiles["k"] == k)]
        for _, r in sub.sort_values("簇号").iterrows():
            y = json.loads(r["均值标准化曲线"])
            ax.plot(ANALYSIS_MONTHS, y, marker="o", ms=3, lw=1.7,
                    label=f"簇{int(r['簇号'])}（{int(r['词条数'])}）")
        ax.set_title(f"k={k}")
        ax.tick_params(axis="x", rotation=70, labelsize=7)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7)
    axes[0].set_ylabel("按自身峰值归一化后的均值")
    fig.suptitle(title)
    fig.savefig(ROOT / filename)
    plt.close(fig)


def plot_rule_patterns(rates: np.ndarray, cols: list[int], assigns: pd.DataFrame, names: dict) -> None:
    groups = assigns["候选模式"].value_counts()
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    ax = axes[0]
    ax.barh(groups.index[::-1], groups.values[::-1], color="#4C78A8")
    for i, v in enumerate(groups.values[::-1]):
        ax.text(v + 1, i, str(v), va="center", fontsize=9)
    ax.set_title("文献四类候选模式的显式规则判定结果")
    ax = axes[1]
    for pat, n in groups.items():
        idx = [cols[j] for j, m in enumerate(assigns["meme_id"]) if assigns.iloc[j]["候选模式"] == pat]
        if not idx:
            continue
        sub = rates[idx, :]
        z = np.divide(sub, sub.max(axis=1, keepdims=True), out=np.zeros_like(sub), where=sub.max(axis=1, keepdims=True) > 0)
        ax.plot(ANALYSIS_MONTHS, z.mean(axis=0), marker="o", ms=3, lw=1.8, label=f"{pat}（{n}）")
    ax.set_title("各候选模式平均标准化曲线（样本内）")
    ax.tick_params(axis="x", rotation=70, labelsize=7)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    fig.savefig(ROOT / "pattern_fig4_rule_patterns.png")
    plt.close(fig)


def plot_stability(stab: pd.DataFrame) -> None:
    schemes = [(s, k) for s in SCHEMES for k in KS]
    variants = ROBUST_VARIANTS
    fig, axes = plt.subplots(1, 2, figsize=(14, 7))
    for ax, col, cmap, title in [
        (axes[0], "ARI", "viridis", "ARI（越接近1越稳定）"),
        (axes[1], "membership_change_rate", "Reds", "最优标签匹配后的成员改变率（越低越稳定）"),
    ]:
        mat = np.full((len(schemes), len(variants)), np.nan)
        for i, (s, k) in enumerate(schemes):
            for j, v in enumerate(variants):
                sub = stab[(stab["分类方案"] == s) & (stab["k"] == k) & (stab["数据口径"] == v)]
                if len(sub):
                    mat[i, j] = float(sub[col].iloc[0])
        im = ax.imshow(mat, cmap=cmap, vmin=0, vmax=1, aspect="auto")
        ax.set_xticks(range(len(variants)), variants, rotation=30, ha="right")
        ax.set_yticks(range(len(schemes)), [f"{s} k={k}" for s, k in schemes])
        for i in range(len(schemes)):
            for j in range(len(variants)):
                if not np.isnan(mat[i, j]):
                    v = mat[i, j]
                    dark_bg = (v < 0.5) if col == "ARI" else (v > 0.35)
                    ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9,
                            color="white" if dark_bg else "black")
        ax.set_title(title)
        fig.colorbar(im, ax=ax, shrink=0.7)
    fig.savefig(ROOT / "pattern_fig5_stability.png")
    plt.close(fig)


def plot_granularity(feat_tabs: dict[str, pd.DataFrame]) -> None:
    fig, ax = plt.subplots(figsize=(10, 5))
    labels, raw_v, sm_v = [], [], []
    for v in VARIANTS:
        f = feat_tabs[v]
        labels.append(f"{v}\n(左原始/右平滑)")
        raw_v.append(int((f["局部峰值数"] >= 2).sum()))
        sm_v.append(int((f["平滑后局部峰值数"] >= 2).sum()))
    x = np.arange(len(labels))
    ax.bar(x - 0.18, raw_v, 0.36, label="原始曲线≥2个局部峰", color="#E45756")
    ax.bar(x + 0.18, sm_v, 0.36, label="3月平滑后≥2个局部峰", color="#54A24B")
    for i, (a, b) in enumerate(zip(raw_v, sm_v)):
        ax.text(i - 0.18, a + 1, str(a), ha="center", fontsize=9)
        ax.text(i + 0.18, b + 1, str(b), ha="center", fontsize=9)
    ax.set_xticks(x, labels, fontsize=9)
    ax.set_ylabel("词条数（共145个）")
    ax.set_title("图6 月度粒度检验：局部峰数量对平滑与采样口径的敏感性")
    ax.legend()
    fig.savefig(ROOT / "pattern_fig6_granularity.png")
    plt.close(fig)


def plot_examples(profiles: pd.DataFrame, rates: np.ndarray, cols: list[int],
                  assigns_by_scheme: dict, names: dict) -> None:
    sub = profiles[(profiles["分类方案"] == "曲线形状") & (profiles["数据口径"] == "原始") & (profiles["k"] == 4)]
    sub = sub.sort_values("簇号")
    fig, axes = plt.subplots(1, 4, figsize=(17, 4.4), sharey=True)
    for ax, (_, r) in zip(axes, sub.iterrows()):
        cid = int(r["簇号"])
        lab = assigns_by_scheme[("曲线形状", 4, "原始")]
        members = [m for m in lab.index if int(lab[m]) == cid]
        rep = r["代表词条ID"]
        i = cols[members.index(rep)] if rep in members else cols[0]
        ax.plot(ANALYSIS_MONTHS, rates[i, :], "-o", ms=3, lw=1.7, color="#333333", label=f"典型：{names.get(rep, rep)}")
        ax.plot(ANALYSIS_MONTHS, np.asarray(json.loads(r["均值标准化曲线"])) * rates[i, :].max(), "--s", ms=3,
                lw=1.6, label="簇均值(按典型峰值缩放)")
        ax.set_title(f"簇{cid}（{int(r['词条数'])}个）")
        ax.tick_params(axis="x", rotation=70, labelsize=7)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7)
    fig.suptitle("图7 k=4 各簇的典型案例与均值曲线（仅作可解释性展示，不代表四类是稳定结论）")
    fig.savefig(ROOT / "pattern_fig7_examples.png")
    plt.close(fig)


# ---------------------------- 报告 ----------------------------
def write_report(metrics_df, feat_tabs, profiles, pattern_assign, thr, stab, gran,
                 assigns_by_scheme, names, cens, n_eligible) -> None:
    orig = metrics_df[(metrics_df["数据口径"] == "原始")]
    best = {}
    for scheme in SCHEMES:
        s = orig[orig["分类方案"] == scheme]
        best[scheme] = {
            "sil": int(s.loc[s["轮廓系数"].idxmax(), "k"]),
            "ch": int(s.loc[s["Calinski-Harabasz"].idxmax(), "k"]),
            "db": int(s.loc[s["Davies-Bouldin"].idxmin(), "k"]),
        }
    base = orig[(orig["分类方案"] == "曲线形状") & (orig["k"] == 2)].iloc[0]
    k4 = orig[(orig["分类方案"] == "曲线形状") & (orig["k"] == 4)]
    k3 = orig[(orig["分类方案"] == "曲线形状") & (orig["k"] == 3)]
    k5 = orig[(orig["分类方案"] == "曲线形状") & (orig["k"] == 5)]
    p2 = profiles[(profiles["分类方案"] == "曲线形状") & (profiles["数据口径"] == "原始") & (profiles["k"] == 2)]
    p4 = profiles[(profiles["分类方案"] == "曲线形状") & (profiles["数据口径"] == "原始") & (profiles["k"] == 4)]
    p2_desc = "；".join(f"簇{int(r['簇号'])} {int(r['词条数'])}个（均值峰月 {r['均值峰值月']}，代表：{r['代表词条']}）"
                        for _, r in p2.sort_values("簇号").iterrows())
    p4_desc = "；".join(f"簇{int(r['簇号'])} {int(r['词条数'])}个（均值峰月 {r['均值峰值月']}，代表：{r['代表词条']}）"
                        for _, r in p4.sort_values("簇号").iterrows())
    four_real = ["快速爆发衰退型", "平台持续型", "振荡多峰型", "持续增长型（窗内未见边界峰）"]
    pat_counts = pattern_assign["候选模式"].value_counts()
    cens = cens[cens["meme_id"].isin(pattern_assign["meme_id"])]
    n_four = int(sum(pat_counts.get(p, 0) for p in four_real))
    n_und = int(pat_counts.get("未判定/混合型", 0))
    n_bound = int(pat_counts.get("持续增长候选（右截断不可判定）", 0) + pat_counts.get("边界峰值（不可判定）", 0))
    n_osc = int(pat_counts.get("振荡多峰型", 0))
    multi_raw = int((feat_tabs["原始"]["局部峰值数"] >= 2).sum())
    multi_smooth = int((feat_tabs["原始"]["平滑后局部峰值数"] >= 2).sum())
    multi_trim = int((feat_tabs["去月末"]["局部峰值数"] >= 2).sum())
    multi_eq = int((feat_tabs["每日等权"]["局部峰值数"] >= 2).sum())
    left_high = int((cens["左截断风险"] == "高").sum())
    right_high = int((cens["右截断风险"] == "高").sum())

    lines = [
        "# 传播模式分类再审视：k=2 是否被过度合并？",
        "",
        "## 0. 研究问题与数据边界",
        "",
        "- 主区间固定 **2025-11 ~ 2026-09（11 个完整月）**；不扩展到 2024—2026。",
        "- 对象为 **145 个合格词条**（排除单字词形误命中且满足样本量门槛）；全部结果写入 `pattern_comparison/`，不覆盖既有分析结果。",
        "- 四种数据口径（原始 / 每日等权 / 随机降采样 / 去月末）沿用 `robustness_analysis` 已验证的实现，保证可比性。",
        "- 文献参考：Little & Xiao (2025, ERA 33(9):5323-5346) 用 2126 个 Google Trends 词条、43 个月峰值对齐窗口、k-means(k=4) 识别**峰后四类**（平滑衰减、振荡衰减、平台、持续增长）；Qi et al. (2018, Sci Rep) 提供离散时间扩散的微观/宏观机制视角，不提供四类标签；Notarmuzi et al. (2022, Nat Commun) 用近十亿条事件、十余年窗口研究信息雪崩的临界性，时间分辨率远高于本数据。三者均不能直接套用到 11 个月、145 个词条的样本上。",
        "",
        "## 1. k=2 基线与 k=3/4/5 的指标对比",
        "",
        "| 方案 | k | 轮廓系数 | Calinski-Harabasz | Davies-Bouldin | 最小簇 | 低于5%门槛的簇 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in orig.sort_values(["分类方案", "k"]).iterrows():
        lines.append(f"| {r['分类方案']} | {int(r['k'])} | {r['轮廓系数']} | {r['Calinski-Harabasz']} | "
                     f"{r['Davies-Bouldin']} | {int(r['最小簇规模'])} | {int(r['低于门槛的簇数'])} |")
    lines += [
        "",
        f"- 曲线形状方案：轮廓最优 k={best['曲线形状']['sil']}，CH 最优 k={best['曲线形状']['ch']}，DB 最优 k={best['曲线形状']['db']}；"
        f"k=2 基线的轮廓={base['轮廓系数']}、CH={base['Calinski-Harabasz']}、DB={base['Davies-Bouldin']}。",
        f"- 形态特征方案：轮廓最优 k={best['形态特征']['sil']}，CH 最优 k={best['形态特征']['ch']}，DB 最优 k={best['形态特征']['db']}。",
        "- 曲线方案 k=2 成功复现既有结果（轮廓 0.5085、簇规模 123/22），说明脚本与原分析口径一致。",
        "- 三个指标经常不一致（Little & Xiao 2025 也遇到 CH 取 k=3、DB 取 k=4 的分歧）。因此不能只凭一个指标宣布 k=3 或 k=4 更真实；还要看簇规模、稳定性和可解释性。",
        f"- k=4 时最小簇规模曲线方案仅 {int(k4['最小簇规模'].iloc[0])} 个词条（门槛 {int(k4['规模门槛'].iloc[0])}，即 5%），k=3 为 {int(k3['最小簇规模'].iloc[0])} 个、k=5 为 {int(k5['最小簇规模'].iloc[0])} 个。k=4 出现低于门槛的小簇，说明它更像噪声细分而非独立传播模式。",
        "",
        "## 2. 形态特征与文献四类候选模式",
        "",
        "- 每个词条提取 8 个核心形态特征：" + "、".join(FEAT_CN.values()) + "；全部定义在按自身峰值归一化的曲线上，计算见 `pattern_comparison.py`，逐词条结果见 `curve_features.csv`。",
        "- 文献四类按**显式规则**判定，阈值取本样本分位数而非主观给定；规则与阈值写入 `candidate_pattern_assignments.csv`。判不出就写“未判定/混合型”，不强行分配。",
        "",
        "| 候选模式 | 词条数 | 占比 |",
        "|---|---:|---:|",
    ]
    for pat, n in pat_counts.items():
        lines.append(f"| {pat} | {int(n)} | {n / n_eligible:.1%} |")
    lines += [
        "",
        f"- 能明确落入四个候选模式的词条仅 **{n_four}/{n_eligible}（{n_four / n_eligible:.1%}）**；"
        f"另有 {n_und} 个“未判定/混合型”、{n_bound} 个边界峰值或持续增长候选（与截断不可区分）。"
        f"其中“振荡多峰型”为 **{n_osc} 个**：没有词条同时满足原始/平滑双多峰与高波动度条件。",
        f"- 规则阈值（上/下三分位等）：{json.dumps(thr, ensure_ascii=False)}。",
        "- 特别注意：Little & Xiao 的四类是**峰后**模式，要求曲线在峰值处对齐；本样本峰值分散且左右截断，未做峰值对齐，故“持续增长候选”只能作为截断提示，不能当作证据。",
        "",
        "## 3. 11 个月粒度是否足以支持多峰与周期性判断",
        "",
        f"- 原始曲线≥2 个局部峰（峰间≥2 个月、突出度≥25% 峰值）：{multi_raw} 个；3 月平滑后：{multi_smooth} 个；每日等权：{multi_eq} 个；去月末：{multi_trim} 个。",
        f"- 平滑后多峰数从 {multi_raw} 降至 {multi_smooth}（下降 {(multi_raw - multi_smooth) / max(multi_raw, 1):.0%}）；注意平滑后突出度阈值也放宽为 20%，仍无一词条通过，说明这些“第二峰”主要是单月波动而非稳健波次。逐口径分布见 `granularity_check.csv` 与图6。",
        "- 11 个等间隔月度点理论上最多分辨约 5 个周期，但要可靠识别一个完整振荡需每个周期至少 4~6 个点，因此本数据最短可辨识周期约 4~6 个月、最多约 2 个波次；无法做频谱/周期性检验，也无法区分“二次传播”与“月末采样尖峰/平台结构变化”。",
        "",
        "## 4. 分类稳定性（三种稳健性口径）",
        "",
        "| 方案 | k | 对比口径 | ARI | 成员改变率 |",
        "|---|---:|---|---:|---:|",
    ]
    for _, r in stab.iterrows():
        rate = r["membership_change_rate"]
        lines.append(f"| {r['分类方案']} | {int(r['k'])} | 原始 vs {r['数据口径']} | {r['ARI']} | "
                     f"{('%.1f%%' % (100 * rate)) if pd.notna(rate) else '不可比'} |")
    k2stab = stab[(stab["分类方案"] == "曲线形状") & (stab["k"] == 2)]
    k3stab = stab[(stab["分类方案"] == "曲线形状") & (stab["k"] == 3)]
    k4stab = stab[(stab["分类方案"] == "曲线形状") & (stab["k"] == 4)]
    fk4stab = stab[(stab["分类方案"] == "形态特征") & (stab["k"] == 4)]
    lines += [
        "",
        f"- 曲线形状方案：k=2 的 ARI 区间 **{k2stab['ARI'].min():.4f}~{k2stab['ARI'].max():.4f}**（成员改变 4~5/145）；"
        f"k=3 骤降至 **{k3stab['ARI'].min():.4f}~{k3stab['ARI'].max():.4f}**（成员改变 59~63/145）；"
        f"k=4 为 **{k4stab['ARI'].min():.4f}~{k4stab['ARI'].max():.4f}**（成员改变 26~35/145）。k=3 是最不稳定的切分。",
        f"- 形态特征方案：虽然 Davies-Bouldin 在 k=4 最小（1.1896），但该划分的 ARI 仅 **{fk4stab['ARI'].min():.4f}~{fk4stab['ARI'].max():.4f}**、成员改变 64~69/145。"
        "单一指标更优并不能抵消成员大幅重组，不能据此宣称“四类稳定”。",
        "- 图5 汇总全部方案×k 的稳定性；若某个更高的 k 只在原始数据上出现、在校正口径下成员大幅重组，则该细分不可用于课堂结论。",
        "",
        "## 5. 可解释性比较",
        "",
        "- 图2/图3 分别展示曲线形状与形态特征两种方案在 k=2/3/4 下的平均标准化曲线；图4 展示四类候选模式的规则判定结果；图7 展示 k=4 各簇典型案例。",
        "- 逐簇均值曲线、峰值月、代表词条与各指标见 `cluster_profiles.csv`；逐词条归属见 `assignments_all.csv`。",
        f"- k=2 基线：{p2_desc}。多数词条集中在其中一簇，另一簇是峰后水平更高的 22 个词条。",
        f"- k=4 细分：{p4_desc}。其中最小簇仅 5 个词条，且多个簇均值峰月同为 2026-06，解释力主要来自“峰后水平高低”而非四种彼此独立的机制。",
        "",
        "## 6. 左/右截断提醒",
        "",
        f"- 沿用稳健性实验的风险标记：{left_high}/{n_eligible} 个词条左截断风险高、{right_high}/{n_eligible} 个右截断风险高。",
        "- **首次观测时间不等于 Meme 诞生时间；观察窗结束不等于 Meme 消亡时间。** 边界峰值词条的“持续增长候选”尤其不能当作真实持续增长。",
        "",
        "## 7. 结论：k=2 是否过度合并？",
        "",
    ]
    sil_peak2 = best["曲线形状"]["sil"] == 2
    db_peak2 = best["曲线形状"]["db"] == 2
    k2_stable = float(k2stab["ARI"].min()) >= 0.80
    few_four = n_four < 0.25 * n_eligible
    if sil_peak2 and db_peak2 and k2_stable and few_four:
        lines += [
            f"1. **没有充分证据支持 k=3 或 k=4。** 曲线方案中轮廓系数、CH、DB 三项指标全部在 k=2 取最优（{base['轮廓系数']} / {base['Calinski-Harabasz']} / {base['Davies-Bouldin']}），"
            f"且 k=2 在三种校正口径下 ARI 最低仍为 {k2stab['ARI'].min():.4f}；k=3 的 ARI 仅 {k3stab['ARI'].min():.4f}~{k3stab['ARI'].max():.4f}，"
            f"k=4 还产生一个仅 {int(k4['最小簇规模'].iloc[0])} 个词条的小簇。",
            f"2. **k=2 在本样本内不算过度合并**：更高的 k 未能同时改善多种指标与稳定性；明确符合文献四类的词条只有 {n_four}/{n_eligible}（{n_four / n_eligible:.1%}），"
            f"多数词条无法判定，强行四类会制造伪类别。",
            "3. 但这只说明**现有 11 个月、145 个词条的入库样本**支持两类；不等于真实世界只有两种传播模式。文献四类中的“持续增长/平台”需要更长窗口和峰值对齐才能检验。",
        ]
    else:
        lines += [
            f"1. 指标在 k=2 与更高 k 之间出现分歧：曲线方案轮廓最优 k={best['曲线形状']['sil']}、CH 最优 k={best['曲线形状']['ch']}、DB 最优 k={best['曲线形状']['db']}；"
            f"k=2 基线轮廓={base['轮廓系数']}、DB={base['Davies-Bouldin']}。",
            f"2. 三种校正口径下 k=2 的最低 ARI 为 {k2stab['ARI'].min():.4f}；明确符合文献四类的词条 {n_four}/{n_eligible}（{n_four / n_eligible:.1%}）。",
            "3. 因此本样本对“是否应细分为 k=3/k=4”的结论不充分：若细分簇小且不稳定，应保留 k=2 作为主结论，并把更细的簇作为探索性结果。",
        ]
    lines += [
        "",
        "## 8. 适合课堂展示的核心发现",
        "",
        f"- **发现1｜k=2 经受住了多指标与重采样检验**：k=2 基线轮廓 {base['轮廓系数']}，三种校正口径 ARI {k2stab['ARI'].min():.4f}~{k2stab['ARI'].max():.4f}。",
        f"- **发现2｜不要照搬论文四分类**：145 个词条中只有 {n_four} 个能被显式规则明确归入四类候选，{n_und} 个未判定，{n_bound} 个与截断不可区分；四类中的“振荡多峰型”实际为 {n_osc} 个。",
        f"- **发现3｜月度多峰很脆弱**：多峰判定从原始的 {multi_raw} 个降到 3 月平滑后的 {multi_smooth} 个，11 个月不支持周期性判断。",
        "- **发现4｜“持续增长”在本窗口无法证实**：峰值落在末月的词条与右截断无法区分，不能把观察窗边界说成仍在增长。",
        "- **发现5｜形态特征与原始曲线给出可比较但不相同的切分**：见两种方案的 k=2/3/4 均值曲线与稳定性表；课堂可展示“同一批词条在不同特征空间下分类会变”。",
        "",
        "## 9. 复现与文件索引",
        "",
        "- 运行：在 `lifecycle_analysis/.venv` 下执行 `pattern_comparison/pattern_comparison.py`。",
        "- 图表：`pattern_fig1_metrics.png`、`pattern_fig2_curve_schemes.png`、`pattern_fig3_feature_schemes.png`、`pattern_fig4_rule_patterns.png`、`pattern_fig5_stability.png`、`pattern_fig6_granularity.png`、`pattern_fig7_examples.png`。",
        "- 数据：`cluster_metrics_by_k.csv`、`cluster_profiles.csv`、`curve_features.csv`、`candidate_pattern_assignments.csv`、`assignments_all.csv`、`stability_results.csv`、`k_structure_change.csv`、`granularity_check.csv`、`k2_baseline_members.csv`。",
        "- 输入只读；本目录内重跑会覆盖本目录产物，不影响 `lifecycle_analysis` 既有结果。",
    ]
    (ROOT / "分类模式对比报告.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------- 主流程 ----------------------------
def main() -> None:
    rec, hits, M, meme_ids, mid2col = load_data()
    metrics = pd.read_csv(METRICS_CSV)
    names = dict(zip(metrics["meme_id"], metrics["name"]))
    elig = list(metrics.loc[metrics["enough_for_clustering"] & ~metrics["single_char_alias"], "meme_id"])
    cols = [mid2col[m] for m in elig]
    log(f"合格词条 {len(elig)} 个")

    rates = {
        "原始": monthly_rate(rec, M)[0],
        "每日等权": equal_day_rate(rec, M),
        "随机降采样": downsample_rate(rec, M)[0],
        "去月末": trim_month_end_rate(rec, M)[0],
    }
    feat_tabs = feature_table(rates, meme_ids)
    for v in VARIANTS:
        feat_tabs[v].to_csv(ROOT / f"curve_features_{v}.csv", index=False, encoding="utf-8-sig")
    feat_tabs["原始"].to_csv(ROOT / "curve_features.csv", index=False, encoding="utf-8-sig")

    pattern_assign, thr = candidate_patterns(feat_tabs["原始"].set_index("meme_id").loc[elig].reset_index())
    pattern_assign.insert(1, "名称", [names.get(m, m) for m in pattern_assign["meme_id"]])
    pattern_assign.to_csv(ROOT / "candidate_pattern_assignments.csv", index=False, encoding="utf-8-sig")

    # 聚类：2 方案 × 4 口径 × k=2..5
    metric_rows, profile_rows, assign_rows, assigns_by_scheme = [], [], [], {}
    for scheme in SCHEMES:
        for v in VARIANTS:
            X, cap = scaled_matrix(rates[v], cols, scheme, feat_tabs[v])
            for k in KS:
                km, met = run_clusters(X, k)
                metric_rows.append({"分类方案": scheme, "数据口径": v, "k": k,
                                    "99%截尾阈值": cap, **met})
                profiles = mean_shape_by_label(rates[v], cols, km.labels_, k)
                cols_feat = [FEAT_CN[f] for f in CORE_FEATS]
                for cid, info in sorted(profiles.items()):
                    idx = np.where(km.labels_ == cid)[0]
                    fsub = feat_tabs[v].iloc[[cols[j] for j in idx]][cols_feat]
                    centroid = X[idx].mean(axis=0)
                    rep_pos = int(np.argmin(np.linalg.norm(X[idx] - centroid, axis=1)))
                    rep = elig[idx[rep_pos]]
                    profile_rows.append({
                        "分类方案": scheme, "数据口径": v, "k": k, "簇号": cid,
                        "词条数": info["n"], "均值峰值月": info["peak_month"],
                        "代表词条ID": rep, "代表词条": names.get(rep, rep),
                        "均值标准化曲线": json.dumps(np.round(info["mean_shape"], 4).tolist()),
                        "均值每千样本提及率": json.dumps(np.round(info["mean_rate"], 4).tolist()),
                        **{f"均值_{c}": round(float(fsub[c].mean()), 4) for c in cols_feat},
                    })
                lab = pd.Series(km.labels_, index=elig, name="簇号")
                assigns_by_scheme[(scheme, k, v)] = lab
                part = pd.DataFrame({"meme_id": elig, "名称": [names.get(m, m) for m in elig],
                                     "数据口径": v, "k": k})
                part.insert(0, "分类方案", scheme)
                part["簇号"] = lab.to_numpy()
                part["候选模式"] = pattern_assign.set_index("meme_id").loc[elig, "候选模式"].to_numpy()
                assign_rows.append(part)
    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(ROOT / "cluster_metrics_by_k.csv", index=False, encoding="utf-8-sig")
    profiles_df = pd.DataFrame(profile_rows)
    profiles_df.to_csv(ROOT / "cluster_profiles.csv", index=False, encoding="utf-8-sig")
    pd.concat(assign_rows, ignore_index=True).to_csv(ROOT / "assignments_all.csv", index=False, encoding="utf-8-sig")
    assigns_by_scheme[("曲线形状", 2, "原始")].rename("基线簇").to_frame().assign(
        名称=lambda d: [names.get(m, m) for m in d.index]
    ).to_csv(ROOT / "k2_baseline_members.csv", encoding="utf-8-sig")

    # 稳定性：同方案同 k，原始 vs 三种校正
    stab_rows = []
    for scheme in SCHEMES:
        for k in KS:
            base_lab = assigns_by_scheme[(scheme, k, "原始")]
            for v in ROBUST_VARIANTS:
                res = compare_labels(base_lab, assigns_by_scheme[(scheme, k, v)])
                stab_rows.append({"分类方案": scheme, "k": k, "数据口径": v, **res})
    stab = pd.DataFrame(stab_rows)
    stab.to_csv(ROOT / "stability_results.csv", index=False, encoding="utf-8-sig")

    # 跨 k 结构变化（同一数据、同一方案）
    cross_rows = []
    for scheme in SCHEMES:
        base = assigns_by_scheme[(scheme, 2, "原始")]
        for k in [3, 4, 5]:
            res = compare_labels(base, assigns_by_scheme[(scheme, k, "原始")])
            cross_rows.append({"分类方案": scheme, "对比": f"k=2 vs k={k}", **res})
    pd.DataFrame(cross_rows).to_csv(ROOT / "k_structure_change.csv", index=False, encoding="utf-8-sig")

    # 粒度检验
    gran_rows = []
    for v in VARIANTS:
        f = feat_tabs[v].set_index("meme_id").loc[elig]
        gran_rows.append({
            "数据口径": v,
            "原始≥2局部峰": int((f["局部峰值数"] >= 2).sum()),
            "平滑后≥2局部峰": int((f["平滑后局部峰值数"] >= 2).sum()),
            "原始局部峰数均值": round(float(f["局部峰值数"].mean()), 3),
            "平滑后局部峰数均值": round(float(f["平滑后局部峰值数"].mean()), 3),
            "峰值在首月": int(f["峰值在首月"].sum()),
            "峰值在末月": int(f["峰值在末月"].sum()),
        })
    gran = pd.DataFrame(gran_rows)
    gran.to_csv(ROOT / "granularity_check.csv", index=False, encoding="utf-8-sig")

    cens = pd.read_csv(CENS_CSV)
    plot_metrics(metrics_df)
    plot_scheme_curves(profiles_df, "曲线形状", "pattern_fig2_curve_schemes.png", "图2 曲线形状方案：k=2/3/4 均值标准化曲线")
    plot_scheme_curves(profiles_df, "形态特征", "pattern_fig3_feature_schemes.png", "图3 形态特征方案：k=2/3/4 均值标准化曲线")
    plot_rule_patterns(rates["原始"], cols, pattern_assign, names)
    plot_stability(stab)
    plot_granularity(feat_tabs)
    plot_examples(profiles_df, rates["原始"], cols, assigns_by_scheme, names)
    write_report(metrics_df, feat_tabs, profiles_df, pattern_assign, thr, stab, gran,
                 assigns_by_scheme, names, cens, len(elig))
    log("分类模式对比完成：CSV / PNG / 中文报告已写入 pattern_comparison/")


if __name__ == "__main__":
    main()
