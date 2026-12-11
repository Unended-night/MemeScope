"""仿 Little & Xiao (2025, ERA 33(9):5323-5346) 的 Meme 峰后四类模式复现。

论文流程（已核对原文 PDF）：
  5 月滚动均值平滑 -> MinMax 归一化到 0-100 -> "Capture the Trend" 峰值对齐窗口
  (阈值 rank=25、窗口 T=43 个月) -> KMeans(k=4, 欧氏距离) -> 以簇标签为类别
  训练 RBF-SVC (70/30 划分 + 5 折分层 CV 重复 20 次) -> 四类：
  Smooth Decay / Oscillatory Decay / Plateau / Sustained Growth。

本数据的降尺度适配：
  11 个完整月无法取 43 点窗口，故按 5/43≈0.116 的比例把平滑窗口缩为 3 月，
  把对齐窗口缩为「峰值前 2 月 + 峰值 + 峰值后 6 月」共 9 点，边界用首尾值填充
  并记录填充点数；其余步骤与论文一致。所有适配与限制写入中文报告。

只读访问既有数据；所有产物写入本目录，不覆盖任何既有结果。
"""
from __future__ import annotations

import sys
import warnings
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.dummy import DummyClassifier
from sklearn.metrics import (accuracy_score, adjusted_rand_score,
                             calinski_harabasz_score, classification_report,
                             confusion_matrix, davies_bouldin_score, f1_score,
                             roc_auc_score, silhouette_score)
from sklearn.model_selection import (RepeatedStratifiedKFold, cross_val_score,
                                     train_test_split)
from sklearn.preprocessing import StandardScaler, label_binarize
from sklearn.svm import SVC

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parent
LA = ROOT.parent
ROB = LA / "robustness_analysis"
sys.path.insert(0, str(ROB))
from robustness_experiments import (  # noqa: E402
    ANALYSIS_MONTHS, SEED, load_data, monthly_rate, equal_day_rate,
    downsample_rate, trim_month_end_rate,
)

MONTHS = list(ANALYSIS_MONTHS)
N_MONTHS = len(MONTHS)
VARIANTS = ["原始", "每日等权", "随机降采样", "去月末"]
PATTERNS = ["Smooth Decay", "Oscillatory Decay", "Plateau", "Sustained Growth"]
PATTERN_CN = {
    "Smooth Decay": "平滑衰退",
    "Oscillatory Decay": "振荡衰退",
    "Plateau": "平台维持",
    "Sustained Growth": "持续增长",
}
PRE, POST, SMOOTH_WIN = 2, 6, 3

# 规则判定（既有 pattern_comparison 结果）到四类的映射
RULE_MAP = {
    "快速爆发衰退型": "平滑衰退",
    "振荡多峰型": "振荡衰退",
    "平台持续型": "平台维持",
    "持续增长型（窗内未见边界峰）": "持续增长",
}
RULE_KEEP = set(RULE_MAP.values())

# 论文 3.1 节对四簇的文字描述被转写为可计算的「形态原型」
PROTO = {
    "Smooth Decay":       {"end": 0.12, "decay": 0.88, "post_mean": 0.32, "reb": 0.0, "vol": 0.05, "late": -0.28},
    "Oscillatory Decay": {"end": 0.35, "decay": 0.65, "post_mean": 0.50, "reb": 2.0, "vol": 0.18, "late": -0.05},
    "Plateau":            {"end": 0.62, "decay": 0.38, "post_mean": 0.64, "reb": 0.2, "vol": 0.05, "late": -0.02},
    "Sustained Growth":   {"end": 0.92, "decay": 0.08, "post_mean": 0.86, "reb": 0.5, "vol": 0.08, "late": 0.14},
}
FEAT_KEYS = ["end", "decay", "post_mean", "reb", "vol", "late"]
FEAT_SCALE = {"end": 0.30, "decay": 0.30, "post_mean": 0.30, "reb": 1.0, "vol": 0.10, "late": 0.20}
FEAT_WEIGHT = {"end": 2.0, "decay": 1.0, "post_mean": 1.0, "reb": 0.35, "vol": 3.0, "late": 1.2}

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 150
plt.rcParams["figure.autolayout"] = True


def log(msg: str) -> None:
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


# ---------------------------- 论文式预处理 ----------------------------
def smooth_curve(c: np.ndarray, win: int) -> np.ndarray:
    return pd.Series(np.asarray(c, dtype=float)).rolling(
        win, center=True, min_periods=1).mean().to_numpy()


def minmax100(c: np.ndarray) -> np.ndarray:
    """论文 MinMaxScaler：把单词条曲线缩放至 0-100，峰值恒为 100。"""
    c = np.maximum(np.asarray(c, dtype=float), 0.0)
    lo, hi = float(c.min()), float(c.max())
    if hi - lo <= 1e-9:
        return np.zeros_like(c)
    return (c - lo) / (hi - lo) * 100.0


def align_window(curve: np.ndarray, pre: int = PRE, post: int = POST,
                 smooth_win: int = SMOOTH_WIN) -> tuple[np.ndarray, int, int, int, bool]:
    """Capture the Trend 的降尺度版：以峰值前 pre 个月为起点取等长窗口。"""
    s = minmax100(smooth_curve(curve, smooth_win))
    n = len(s)
    if s.max() <= 1e-9:
        return np.zeros(pre + 1 + post), -1, pre + 1 + post, 0, True
    p = int(np.argmax(s))
    idx = np.arange(p - pre, p + post + 1)
    vals, pad_l, pad_r = [], 0, 0
    for i in idx:
        if i < 0:
            vals.append(s[0]); pad_l += 1
        elif i >= n:
            vals.append(s[-1]); pad_r += 1
        else:
            vals.append(s[i])
    return np.asarray(vals, dtype=float), p, pad_l + pad_r, n - 1 - p, False


def build_windows(rate: np.ndarray, ids: list[str], mid2col: dict, *,
                  pre: int = PRE, post: int = POST, smooth_win: int = SMOOTH_WIN,
                  standardize: bool = False) -> tuple[pd.DataFrame, np.ndarray]:
    rows, X = [], []
    for mid in ids:
        w, p, pad, post_avail, zero = align_window(rate[mid2col[mid], :], pre, post, smooth_win)
        rows.append({
            "meme_id": mid,
            "峰值月": MONTHS[p] if p >= 0 else "无（全零曲线）",
            "峰值月序": p + 1,
            "峰后可用月数": post_avail,
            "边界峰值": bool(p == 0 or p == N_MONTHS - 1),
            "填充点数": pad,
            "全零曲线": zero,
            "对齐窗口": ",".join(f"{v:.1f}" for v in w),
        })
        X.append(w)
    X = np.asarray(X, dtype=float)
    if standardize:
        X = StandardScaler().fit_transform(X)
    return pd.DataFrame(rows), X


# ---------------------------- 簇 -> 四类映射 ----------------------------
def post_features(w: np.ndarray, pre: int = PRE) -> dict:
    """峰后形态特征：末段水平、衰减幅度、峰后均值、回升次数、波动、后期相对中段。"""
    s = np.asarray(np.r_[w[pre], w[pre + 1:]], dtype=float)
    d = np.diff(s)
    return {
        "end": float(s[-1] / 100.0),
        "decay": float((s[0] - s[-1]) / 100.0),
        "post_mean": float(s[1:].mean() / 100.0),
        "reb": float(np.sum(d[1:] > 5.0)),
        "vol": float(np.std(d) / 100.0),
        "late": float((s[-2:].mean() - s[1:4].mean()) / 100.0),
    }


def cost_to_prototypes(f: dict, weight: dict = FEAT_WEIGHT) -> dict:
    return {p: float(sum(weight[k] * ((f[k] - PROTO[p][k]) / FEAT_SCALE[k]) ** 2
                         for k in FEAT_KEYS)) for p in PATTERNS}


def map_clusters(mean_windows: dict, pre: int = PRE,
                 weight: dict = FEAT_WEIGHT) -> tuple[dict, dict, pd.DataFrame, pd.DataFrame]:
    """一对一（匈牙利算法）把 4 个 KMeans 簇映射到论文四类，输出匹配成本。"""
    costs = np.zeros((4, 4))
    feat_rows = []
    for c in range(4):
        f = post_features(mean_windows[c], pre)
        feat_rows.append({"簇号": c, **{f"峰后_{k}": round(v, 4) for k, v in f.items()}})
        co = cost_to_prototypes(f, weight)
        for j, p in enumerate(PATTERNS):
            costs[c, j] = co[p]
    r, col = linear_sum_assignment(costs)
    mapping = {int(c): PATTERNS[int(col[i])] for i, c in enumerate(r)}
    match_cost = {int(c): float(costs[c, col[i]]) for i, c in enumerate(r)}
    free_min = {int(c): float(costs[c].min()) for c in range(4)}
    forced = {c: (match_cost[c] / free_min[c] if free_min[c] > 1e-9 else np.inf) for c in range(4)}

    def grade(v: float) -> str:
        return "自由对应" if v < 1.05 else ("轻度被迫" if v < 1.5 else "高度被迫（强制配对）")

    quality = {c: grade(forced[c]) for c in range(4)}
    cost_df = pd.DataFrame(np.round(costs, 3), columns=[PATTERN_CN[p] for p in PATTERNS])
    cost_df.insert(0, "簇号", range(4))
    cost_df["匹配类别"] = [PATTERN_CN[mapping[c]] for c in range(4)]
    cost_df["匹配成本"] = [round(match_cost[c], 3) for c in range(4)]
    cost_df["自由最优成本"] = [round(free_min[c], 3) for c in range(4)]
    cost_df["被迫倍数"] = [round(forced[c], 3) for c in range(4)]
    cost_df["映射质量"] = [quality[c] for c in range(4)]
    return mapping, match_cost, cost_df, pd.DataFrame(feat_rows), quality, forced


def cluster_scan(X: np.ndarray, ks=range(2, 11)) -> pd.DataFrame:
    rows = []
    for k in ks:
        km = KMeans(n_clusters=k, n_init=20, random_state=SEED).fit(X)
        sizes = np.bincount(km.labels_, minlength=k)
        rows.append({
            "k": k,
            "轮廓系数": round(float(silhouette_score(X, km.labels_)), 4),
            "Calinski-Harabasz": round(float(calinski_harabasz_score(X, km.labels_)), 4),
            "Davies-Bouldin": round(float(davies_bouldin_score(X, km.labels_)), 4),
            "最小簇规模": int(sizes.min()),
        })
    return pd.DataFrame(rows)


# ---------------------------- 一条完整流水线 ----------------------------
def run_pipeline(rate: np.ndarray, all_ids: list[str], mid2col: dict,
                 train_mask: np.ndarray, *, pre: int = PRE, post: int = POST,
                 smooth_win: int = SMOOTH_WIN, standardize: bool = False,
                 weight: dict = FEAT_WEIGHT) -> dict:
    info, X = build_windows(rate, all_ids, mid2col, pre=pre, post=post,
                            smooth_win=smooth_win, standardize=standardize)
    Xtr = X[train_mask]
    km = KMeans(n_clusters=4, n_init=20, random_state=SEED).fit(Xtr)
    lab_tr = km.labels_
    lab_all = km.predict(X)
    mean_windows = {c: Xtr[lab_tr == c].mean(axis=0) for c in range(4)}
    mapping, match_cost, cost_df, feat_df, quality, forced = map_clusters(mean_windows, pre, weight)
    y_tr = np.array([mapping[c] for c in lab_tr])
    y_all = np.array([mapping[c] for c in lab_all])
    return dict(info=info, X=X, Xtr=Xtr, km=km, lab_tr=lab_tr, lab_all=lab_all,
                mapping=mapping, match_cost=match_cost, cost_df=cost_df,
                feat_df=feat_df, y_tr=y_tr, y_all=y_all, mean_windows=mean_windows,
                quality=quality, forced=forced)


# ---------------------------- SVC 评估 ----------------------------
def evaluate_svc(X: np.ndarray, y: np.ndarray) -> dict:
    counts = pd.Series(y).value_counts()
    min_cls = int(counts.min())
    can_stratify = min_cls >= 2
    kw = dict(test_size=0.30, random_state=SEED)
    if can_stratify:
        kw["stratify"] = y
    Xtr, Xte, ytr, yte = train_test_split(X, y, **kw)
    svc = SVC(kernel="rbf", C=1.0, gamma="scale", probability=True, random_state=SEED)
    svc.fit(Xtr, ytr)
    pred = svc.predict(Xte)
    proba = svc.predict_proba(Xte)
    ybin = label_binarize(yte, classes=svc.classes_)
    if ybin.shape[1] == 1:
        ybin = np.hstack([1 - ybin, ybin])
    auc = roc_auc_score(ybin, proba, multi_class="ovr", average="macro")

    n_splits = max(2, min(5, min_cls))
    rkf = RepeatedStratifiedKFold(n_splits=n_splits, n_repeats=5, random_state=SEED)
    cv_acc = cross_val_score(svc, X, y, cv=rkf, scoring="accuracy")
    cv_f1 = cross_val_score(svc, X, y, cv=rkf, scoring="f1_macro")

    rows = [
        {"指标": "测试集准确率", "数值": round(float(accuracy_score(yte, pred)), 4), "说明": "30% 留出集"},
        {"指标": "测试集 Macro-F1", "数值": round(float(f1_score(yte, pred, average="macro")), 4), "说明": "四类宏平均"},
        {"指标": "测试集 ROC-AUC(macro,ovr)", "数值": round(float(auc), 4), "说明": "多分类 macro"},
        {"指标": "交叉验证准确率均值", "数值": round(float(cv_acc.mean()), 4), "说明": f"{n_splits}折×5次重复"},
        {"指标": "交叉验证准确率标准差", "数值": round(float(cv_acc.std()), 4), "说明": f"{n_splits}折×5次重复"},
        {"指标": "交叉验证 Macro-F1 均值", "数值": round(float(cv_f1.mean()), 4), "说明": f"{n_splits}折×5次重复"},
        {"指标": "训练样本数", "数值": int(len(Xtr)), "说明": "70% 划分"},
        {"指标": "测试样本数", "数值": int(len(Xte)), "说明": "30% 划分"},
        {"指标": "最小类样本数", "数值": min_cls, "说明": "四类中最少的一类"},
    ]
    for st in ["most_frequent", "stratified", "uniform"]:
        d = DummyClassifier(strategy=st, random_state=SEED).fit(Xtr, ytr)
        rows.append({"指标": f"Dummy({st}) 准确率", "数值": round(float(accuracy_score(yte, d.predict(Xte))), 4),
                     "说明": "性能下限基线"})
    rep = classification_report(yte, pred, output_dict=True, zero_division=0)
    rep_df = pd.DataFrame(rep).T.reset_index().rename(columns={"index": "类别"})
    cm = confusion_matrix(yte, pred, labels=svc.classes_)
    cm_df = pd.DataFrame(cm, index=[PATTERN_CN.get(c, c) for c in svc.classes_],
                         columns=[PATTERN_CN.get(c, c) for c in svc.classes_])
    cm_df.insert(0, "真实\\预测", cm_df.index)

    svc_full = SVC(kernel="rbf", C=1.0, gamma="scale", probability=True, random_state=SEED).fit(X, y)
    return dict(metrics=pd.DataFrame(rows), report=rep_df, confusion=cm_df,
                svc_full=svc_full, classes=list(svc.classes_), acc=float(accuracy_score(yte, pred)),
                cv_acc_mean=float(cv_acc.mean()), auc=float(auc), test_size=len(Xte))


# ---------------------------- 图 ----------------------------
def plot_clusters(base: dict, X_all: np.ndarray, train_mask: np.ndarray) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharey=True)
    x = np.arange(PRE + 1 + POST)
    for c, ax in zip(range(4), axes.ravel()):
        idx = np.where((base["lab_all"] == c) & train_mask)[0]
        for i in idx:
            ax.plot(x, X_all[i], color="#B9C4D4", lw=0.8, alpha=0.55)
        ax.plot(x, base["mean_windows"][c], color="#D62728", lw=2.6, label="簇均值")
        ax.axvline(PRE, color="#1E4FA8", ls="--", lw=1.2, alpha=0.7)
        ax.set_title(f"簇{c} → {PATTERN_CN[base['mapping'][c]]}（n={len(idx)}）")
        ax.set_xticks(x, [f"峰{i - PRE:+d}" if i != PRE else "峰" for i in x], fontsize=8)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("图1 论文式 KMeans(k=4) 四簇：峰值对齐的归一化曲线（红线为簇均值）")
    fig.supylabel("MinMax 归一化热度（0-100）")
    fig.savefig(ROOT / "图1_四簇对齐曲线.png")
    plt.close(fig)


def plot_metrics(metrics: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    for ax, col, title in zip(axes, ["轮廓系数", "Calinski-Harabasz", "Davies-Bouldin"],
                              ["轮廓系数（越大越好）", "CH（越大越好）", "DB（越小越好）"]):
        ax.plot(metrics["k"], metrics[col], "-o", color="#1E4FA8", lw=1.8, ms=5)
        best_k = int(metrics.loc[metrics[col].idxmax() if col != "Davies-Bouldin" else metrics[col].idxmin(), "k"])
        ax.axvline(best_k, color="#D9534F", ls="--", lw=1.3)
        ax.annotate(f"最优 k={best_k}", xy=(best_k, metrics[col].min()), xytext=(6, 12),
                    textcoords="offset points", fontsize=9, color="#D9534F")
        ax.set_xticks(metrics["k"])
        ax.set_title(title)
        ax.grid(alpha=0.25)
    fig.suptitle("图2 簇数选择：k=2..10（仿论文 Figure 8/9，本数据为 9 点对齐窗口）")
    fig.savefig(ROOT / "图2_簇数选择指标.png")
    plt.close(fig)


def plot_distribution(main: pd.DataFrame, base: dict) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.8))
    cnt = main["四类标签中文"].value_counts().reindex([PATTERN_CN[p] for p in PATTERNS]).fillna(0)
    axes[0].bar(cnt.index, cnt.values, color=["#4C78A8", "#E45756", "#54A24B", "#F58518"])
    for i, v in enumerate(cnt.values):
        axes[0].text(i, v + 1, str(int(v)), ha="center", fontsize=10)
    axes[0].set_title("四类强制归类词条数（全部 149 个词条）")
    axes[0].set_ylabel("词条数")
    axes[0].grid(alpha=0.25, axis="y")
    x = np.arange(PRE + 1 + POST)
    for p in PATTERNS:
        sub = main[(main["四类标签"] == p) & (main["是否参与训练"])]
        if not len(sub):
            continue
        mat = np.array([[float(v) for v in s.split(",")] for s in sub["对齐窗口"]])
        axes[1].plot(x, mat.mean(axis=0), "-o", ms=4, lw=2.0, label=f"{PATTERN_CN[p]}（{len(sub)}）")
    axes[1].axvline(PRE, color="#888888", ls="--", lw=1)
    axes[1].set_xticks(x, [f"{i - PRE:+d}" for i in x])
    axes[1].set_xlabel("相对峰值月（0=峰值）")
    axes[1].set_title("各类平均峰后形态")
    axes[1].grid(alpha=0.25)
    axes[1].legend(fontsize=9)
    fig.suptitle("图3 四类归类分布与平均形态")
    fig.savefig(ROOT / "图3_四类分布与形态.png")
    plt.close(fig)


def plot_svc(svc_res: dict, main: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(14, 4.8))
    cm = svc_res["confusion"].set_index("真实\\预测")
    im = axes[0].imshow(cm.values, cmap="Blues")
    axes[0].set_xticks(range(len(cm)), cm.columns, rotation=25, ha="right", fontsize=8)
    axes[0].set_yticks(range(len(cm)), cm.index, fontsize=8)
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            axes[0].text(j, i, int(cm.values[i, j]), ha="center", va="center", fontsize=10,
                         color="white" if cm.values[i, j] > cm.values.max() * 0.55 else "black")
    axes[0].set_title("SVC 测试集混淆矩阵（真实四类=KMeans 伪标签）")
    fig.colorbar(im, ax=axes[0], shrink=0.75)
    met = svc_res["metrics"]
    show = met[met["指标"].str.contains("准确率|F1|Dummy|ROC")].copy()
    labels = [s.replace("测试集 ", "").replace("交叉验证 ", "CV ") for s in show["指标"]]
    axes[1].barh(range(len(show)), show["数值"], color="#4C78A8")
    axes[1].set_yticks(range(len(show)), labels, fontsize=8)
    axes[1].set_xlim(0, 1.05)
    axes[1].axvline(1 / 4, color="#D9534F", ls="--", lw=1.2)
    for i, v in enumerate(show["数值"]):
        axes[1].text(v + 0.01, i, f"{v:.3f}", va="center", fontsize=8)
    axes[1].set_title("SVC 与 Dummy 基线（红线=随机四分类 0.25）")
    axes[1].grid(alpha=0.25, axis="x")
    fig.suptitle("图4 SVC 性能：高准确率来自复现 KMeans 决策边界，不等于四类真实存在")
    fig.savefig(ROOT / "图4_SVC性能.png")
    plt.close(fig)


def plot_reliability(main: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2))
    axes[0].hist(main["峰后可用月数"], bins=np.arange(-0.5, 11.5, 1), color="#4C78A8", edgecolor="white")
    axes[0].axvline(3, color="#D9534F", ls="--", lw=1.3)
    axes[0].set_title("峰后可观测月数（<3 月标为低可信）")
    axes[0].set_xlabel("月数")
    rel = main["可靠性"].value_counts().reindex(["高", "中", "低"]).fillna(0)
    axes[1].bar(rel.index, rel.values, color=["#54A24B", "#F58518", "#E45756"])
    for i, v in enumerate(rel.values):
        axes[1].text(i, v + 1, str(int(v)), ha="center")
    axes[1].set_title("归类可靠性分级")
    g = main.groupby("四类标签中文")["可靠性"].apply(lambda s: (s == "低").mean())
    g = g.reindex([PATTERN_CN[p] for p in PATTERNS]).fillna(0)
    axes[2].bar(g.index, g.values, color="#E45756")
    axes[2].set_ylim(0, 1)
    axes[2].set_title("各类中「低可信」占比")
    for ax in axes:
        ax.grid(alpha=0.25, axis="y")
    fig.suptitle("图5 归类可靠性：11 个月窗口、边界峰值与截断是主要限制")
    fig.savefig(ROOT / "图5_可靠性.png")
    plt.close(fig)


def plot_examples(main: pd.DataFrame, rates: np.ndarray, mid2col: dict) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(14, 7.6), sharey=True)
    for ax, p in zip(axes.ravel(), PATTERNS):
        sub = main[(main["四类标签"] == p) & (main["可靠性"] == "高")]
        if len(sub) < 3:
            sub = main[(main["四类标签"] == p) & (main["是否参与训练"])]
        sub = sub.sort_values("SVC最大概率", ascending=False).head(3)
        for _, r in sub.iterrows():
            y = rates[mid2col[r["meme_id"]], :]
            ax.plot(MONTHS, y, "-o", ms=3, lw=1.7, label=f"{r['名称']}（峰{r['峰值月']}）")
        ax.set_title(f"{PATTERN_CN[p]} · 代表词条")
        ax.tick_params(axis="x", rotation=60, labelsize=7)
        ax.grid(alpha=0.25)
        ax.legend(fontsize=8)
    fig.suptitle("图6 各类代表词条的原始月度每千样本提及率（未归一化）")
    fig.supylabel("每千样本提及率")
    fig.savefig(ROOT / "图6_各类代表词条.png")
    plt.close(fig)


# ---------------------------- 报告 ----------------------------
def write_report(main, base, scan, svc_res, cost_df, feat_df, rob, names_all,
                 n_all, n_train, agree_counts, rule_counts) -> None:
    sil_k = int(scan.loc[scan["轮廓系数"].idxmax(), "k"])
    sil4 = float(scan.loc[scan["k"] == 4, "轮廓系数"].iloc[0])
    sil2 = float(scan.loc[scan["k"] == 2, "轮廓系数"].iloc[0])
    ch_k = int(scan.loc[scan["Calinski-Harabasz"].idxmax(), "k"])
    db_k = int(scan.loc[scan["Davies-Bouldin"].idxmin(), "k"])
    cnt = main["四类标签中文"].value_counts()
    rel = main["可靠性"].value_counts()
    rule_agree = int((main["规则四类候选"] == main["四类标签中文"]).sum())
    n_rule_ok = int((main["规则四类候选"] != "不可判定").sum())
    n_bound = int(main["边界峰值"].sum())
    n_short = int((main["峰后可用月数"] < 3).sum())
    n_pad = int((main["填充点数"] >= 3).sum())
    agree_mean = float(agree_counts.mean())
    n_agree4 = int((agree_counts == 4).sum())

    lines = [
        "# 仿 Little & Xiao (2025) 的 Meme 峰后四类模式复现与全量归类",
        "",
        "> 文献：William Little, Pengcheng Xiao, *Temporal pattern classification of internet meme propagation: "
        "A hybrid machine learning approach*, Electronic Research Archive, 2025, 33(9): 5323–5346, "
        "DOI: 10.3934/era.2025238。方法细节取自 AIMS Press 官方 PDF 全文。",
        "> 数据：`E:\\MemeScope` 私有 Release `v2026.12.07` 只读主库；主区间 2025-11 ~ 2026-09（11 个完整月）；"
        "全部 149 个有命中词条均给出归类，其中 145 个合格词条参与训练。",
        "",
        "## 0. 论文方法核对（读原文后的准确转述）",
        "",
        "| 环节 | 论文做法 | 关键数字 / 原文依据 |",
        "|---|---|---|",
        "| 数据 | KnowYourMeme 5 类、Google Trends 月度序列 | 2126 个 meme，10 年跨度（2.1.3） |",
        "| 平滑 | 中心滚动均值，窗口 5 | 「rolling mean with a window of 5」（2.2） |",
        "| 归一化 | MinMaxScaler 到 0–100 | 峰值恒为 100，式(2.1) |",
        "| 对齐窗口 | Capture the Trend：从峰值回溯到阈值 rank=25（1/4 峰值），取等长 43 个月 | Algorithm 1 中 `T ← 43`；正文 2.2 首句写 48 months，与算法及图注不一致，本复现按 43 个月 |",
        "| 聚类 | KMeans，欧氏距离，k=4 | silhouette 最高 0.27（k=4）、DBI 局部最小 k=4、CH 峰在 k=3（3.3 / Figure 8、9） |",
        "| 四类 | cluster 0 平滑衰退；1 长期增长（噪声最大）；2 平台/趋平；3 尖峰带反弹衰减（对应振荡衰退） | 3.1 与 3.1.1，作者称 cluster 1 的判定「may be within dispute」 |",
        "| 分类 | 以 **KMeans 簇标签作为类别标签** 训练 RBF-SVC（one-vs-one 多分类） | 70% 训练 / 30% 测试（638 样本），5 折分层 CV 重复 20 次，DummyClassifier 基线（2.4、2.5、3.4） |",
        "| 结果 | 测试集准确率 0.98、macro-F1 0.98 | Table 1；作者明确说明高准确率是「学习 k-means 产生的决策边界」的预期结果，不是真实标签 |",
        "",
        "## 1. 本数据的复现设计（降尺度适配，非等价复现）",
        "",
        "| 环节 | 本复现 | 与论文的差别 |",
        "|---|---|---|",
        "| 数据 | 149 个词条 × 11 个完整月的「每千样本提及率」 | 不是 Google Trends 搜索量；量纲不同，但 MinMax 后可比 |",
        "| 口径 | 原始 / 每日等权 / 随机降采样 / 去月末 | 沿用 `robustness_analysis` 已验证实现，用于稳健性 |",
        "| 平滑 | 3 月中心滚动均值 | 按 5/43≈0.116 的比例缩放到 11 个月取奇数 3；另做窗口 5 敏感性 |",
        "| 归一化 | MinMax 到 0–100 | 与论文一致 |",
        "| 对齐窗口 | 峰值前 2 月 + 峰值 + 峰后 6 月 = 9 点 | 论文 43 点；本数据只有 11 点，做不了 43 点窗口 |",
        "| 边界处理 | 窗口越界部分用首尾值填充并记录填充点数 | 论文可向前平移起点（曲线足够长）；本数据左右截断，只能填充并降级可信度 |",
        "| 聚类 | KMeans(k=4, n_init=20, seed=42)，145 个合格词条训练，4 个排除词条用模型外推预测 | 论文在全部 2126 个样本上聚类 |",
        "| 簇→四类 | 把论文 3.1 的四类文字描述转成 6 个峰后形态原型，用匈牙利算法做一对一最小成本匹配 | 论文靠人工视觉判读；本复现自动化并输出匹配成本 |",
        "| 分类 | RBF-SVC，70/30 分层划分 + 5 折分层 CV（重复 5 次）+ 3 个 Dummy 基线 | 与论文一致，只是 CV 重复次数减少（样本量小） |",
        "",
        "## 2. 结果一：k 的选择（本数据不支持 k=4）",
        "",
        "| k | 轮廓系数 | CH | DB | 最小簇 |",
        "|---:|---:|---:|---:|---:|",
    ]
    for _, r in scan.iterrows():
        lines.append(f"| {int(r['k'])} | {r['轮廓系数']} | {r['Calinski-Harabasz']} | {r['Davies-Bouldin']} | {int(r['最小簇规模'])} |")
    lines += [
        "",
        f"- 本数据轮廓系数最高在 **k={sil_k}**（{scan['轮廓系数'].max()}），k=4 仅 {sil4}；论文 43 月窗口上 k=4 最优且 silhouette=0.27。"
        f" CH 峰在 k={ch_k}、DB 最小在 k={db_k}。",
        "- 注意：silhouette 绝对值不能跨数据集比较（本数据 k=4 的 0.316 反而高于论文的 0.27）；"
        "有意义的是同一数据内 k=2 明显高于 k=4，故 k=4 在本样本上不是数据驱动的选择。",
        f"- 也就是说：**照搬论文的 k=4 在本数据上不是由聚类有效性指标支持的**，它是为了满足「四类」这一先验而强制指定的。"
        f" 这与既有 `pattern_comparison` 的结论一致（曲线方案 k=2 轮廓 0.5085、ARI 0.8232~0.8519）。",
        "",
        "## 3. 结果二：四簇形态与四类映射",
        "",
        "四簇的峰后形态特征（0-1 标量；reb 为峰后回升次数）：",
        "",
        "| 簇 | 末段水平 | 衰减幅度 | 峰后均值 | 回升次数 | 波动 | 后期-中段 | 映射类别（中文） | 匹配成本 |",
        "|---:|---:|---:|---:|---:|---:|---:|---|---:|",
    ]
    for _, r in feat_df.iterrows():
        c = int(r["簇号"])
        lines.append(f"| {c} | {r['峰后_end']} | {r['峰后_decay']} | {r['峰后_post_mean']} | {r['峰后_reb']} | "
                     f"{r['峰后_vol']} | {r['峰后_late']} | {PATTERN_CN[base['mapping'][c]]} | "
                     f"{base['match_cost'][c]:.2f} |")
    lines += [
        "",
        "簇 × 四类匹配成本矩阵见 `簇_四类匹配成本.csv`（越小越像）。一对一匹配由匈牙利算法给出，"
        "因此**四个簇必定各占一类**——这是按论文流程做的强制配对，不是四类在本数据中自然浮现的证据。",
        "",
        "**映射质量诊断（关键）**：`被迫倍数` = 实际匹配成本 ÷ 该簇自由选择最优类别的成本，越大说明越是被一对一约束逼出来的。",
        f"- 簇0→平滑衰退、簇1→平台维持：被迫倍数 {base['forced'][0]:.2f} / {base['forced'][1]:.2f}，属自由对应；",
        f"- 簇3→持续增长：被迫倍数 {base['forced'][3]:.2f}（若自由选择会更像「平台维持」，成本 1.729 < 持续增长 1.906），两类边界模糊；",
        f"- 簇2→振荡衰退：被迫倍数 {base['forced'][2]:.2f}，是**高度被迫的强制配对**。该簇末段水平 0.060、衰减幅度 0.940、"
        "峰后回升次数为 0、波动 0.139；若自由选择，它最像「平滑衰退」（成本 2.778）。"
        "换句话说，这一类本质是「带月度噪声的快速衰退」，**不是论文定义的振荡衰退**（论文要求衰减过程中出现反弹/尖峰回升）。",
        "- 因此四类名称只能理解为「本数据四个簇里相对最像论文哪一类」的配对标签，不能按论文定义逐字套用。",
        "",
        "",
        "## 4. 结果三：全量归类分布（149 个词条）",
        "",
        "| 四类（论文式强制归类） | 词条数 | 占比 | 其中训练样本 |",
        "|---|---:|---:|---:|",
    ]
    for p in PATTERNS:
        n = int(cnt.get(PATTERN_CN[p], 0))
        ntr = int(((main["四类标签"] == p) & (main["是否参与训练"])).sum())
        lines.append(f"| {PATTERN_CN[p]}（{p}） | {n} | {n / n_all:.1%} | {ntr} |")
    lines += [
        "",
        f"- 显式规则（既有 `pattern_comparison` 的候选模式）中能明确归入四类的只有 **{n_rule_ok}/{n_all}** 个；"
        f"其中与本次强制归类一致的为 **{rule_agree}/{n_all}**。其余为「未判定/混合型」「边界峰值」「持续增长候选（与右截断不可区分）」。",
        f"- 「振荡衰退」在显式规则下为 **0 个**（3 月平滑后局部峰从 37 降到 0），但本次强制配对仍分出 {int(cnt.get('振荡衰退', 0))} 个，"
        "是四类里最多的一类。结合第 3 节的映射质量诊断，这完全是簇2 被一对一约束逼出来的结果："
        "该类成员本质是「波动略大的快速衰退」，不应按字面解读为真实振荡或二次传播。",
        f"- 两套标签口径不同，一致率 {rule_agree}/{n_all} 不宜当作「谁对谁错」：显式规则只对形态明确的 {n_rule_ok} 个词条给标签，"
        "而论文式流程会把全部词条强制分入四类。",
        "- 完整逐词条名单见本报告第 8 节与 `四类词条名单.md`；逐词条数值见 `全量四类归类.csv`。",
        "",
        "## 5. 结果四：SVC 分类（复现论文的第二步）",
        "",
        "| 指标 | 数值 |",
        "|---|---:|",
    ]
    for _, r in svc_res["metrics"].iterrows():
        lines.append(f"| {r['指标']} | {r['数值']} |")
    lines += [
        "",
        f"- 测试集 {svc_res['test_size']} 个样本、准确率 {svc_res['acc']:.3f}、ROC-AUC(macro) {svc_res['auc']:.3f}、"
        f"CV 准确率均值 {svc_res['cv_acc_mean']:.3f}，均显著高于 Dummy 基线。",
        "- **必须强调**：SVC 的训练标签就是 KMeans 簇标签（伪标签），高准确率只说明「SVC 学会了 KMeans 的划分边界」，"
        "与论文作者自己在 3.4.1 的说明一样，**不能作为四类真实存在或可预测传播模式的证据**。",
        f"- 全量 149 个词条上，SVC 预测与 KMeans 标签一致 {int(main['KMeans与SVC一致'].sum())}/{len(main)}；"
        "样本量只有 145、特征 9 维，比论文的 2126×43 更容易完全记住划分边界，因此 1.000 的测试准确率更应视为自证而非泛化能力。",
        "- 逐词条的 SVC 预测类别与四类概率已写入 `全量四类归类.csv`（`P_*` 列），可与 KMeans 归类对照。",
        "",
        "## 6. 结果五：稳健性",
        "",
        "| 口径 / 设置 | 簇标签 ARI(vs 基准) | 四类标签一致率 | 四类分布 |",
        "|---|---:|---:|---|",
    ]
    for _, r in rob.iterrows():
        lines.append(f"| {r['设置']} | {r['簇标签ARI']} | {r['四类标签一致率']} | {r['四类分布']} |")
    lines += [
        "",
        f"- 四种采样校正口径下，最终四类标签完全一致（4/4 口径一致）的词条为 **{n_agree4}/{n_all}**，平均一致口径数 {agree_mean:.2f}/4。",
        "- 校正口径、平滑窗口、对齐窗口长度或是否标准化都会改变部分词条的类别；这是「逐词条精确归类」脆弱的直接证据。",
        "",
        "## 7. 可靠性分级与不能做的推断",
        "",
        f"- 可靠性：高 {int(rel.get('高', 0))} 个 / 中 {int(rel.get('中', 0))} 个 / 低 {int(rel.get('低', 0))} 个。",
        f"- 映射质量：{int((main['映射质量'] == '自由对应').sum())} 个词条来自自由对应的簇，"
        f"{int((main['映射质量'] == '轻度被迫').sum())} 个为轻度被迫，"
        f"{int((main['映射质量'] == '高度被迫（强制配对）').sum())} 个属于高度被迫的强制配对（即被标为「振荡衰退」的那一簇）。",
        f"- 主要限制：{n_bound} 个词条峰值落在窗口边界（与左/右截断不可区分）；{n_short} 个峰后可观测月数 <3；"
        f"{n_pad} 个对齐窗口填充 ≥3 点；149/149 词条在既有审查中都有右截断风险。",
        "- 因此：",
        "  1. 峰值落在末月的「持续增长」几乎都与右截断不可区分，不能说该梗仍在增长；",
        "  2. 峰值落在首月的「平滑/振荡衰退」可能与左截断不可区分，看不到完整上升段；",
        "  3. 11 个月无法复现论文 43 个月窗口，「平台维持」与「缓慢衰退」在本窗口内难以分辨；",
        "  4. 共现或归类都不等于因果机制；四类标签是本数据上的**方法演示性标签**，不是稳定传播模式。",
        "  5. 图6 右下可见：被标为「持续增长」的代表词条峰值几乎都落在 2026-09（窗口末月），末月之前长期接近 0，"
        "这正是右截断的典型形态，不能解读为「仍在增长」。",
        "- 若需要可信的四类结论，至少需要：更长的观测窗口（≥24~43 个月）、峰值前后完整曲线、"
        "以及按平台/来源分层的采样校正。",
        "",
        "## 8. 全量归类名单（149 个词条，按四类分组）",
        "",
        "**如何使用这份归类表**：只想查「某个梗被分到哪一类」看 `四类归类简表.csv`；"
        "要引用结论请同时看 `映射质量` 与 `可靠性` 两列——高可靠 11 个可作课堂示例，"
        "低可靠 103 个只应视为方法演示；`高度被迫（强制配对）` 的 63 个「振荡衰退」尤其不能按字面解读。",
        "",
    ]
    for p in PATTERNS:
        sub = main[main["四类标签"] == p].sort_values(["可靠性", "SVC最大概率"], ascending=[True, False])
        lines += [f"### {PATTERN_CN[p]}（{p}） · {len(sub)} 个", ""]
        for _, r in sub.iterrows():
            lines.append(f"- {r['名称']}（`{r['meme_id']}`）· 可靠性 {r['可靠性']} · 峰月 {r['峰值月']} · "
                         f"峰后 {int(r['峰后可用月数'])} 月 · SVC {r['SVC最大概率']:.2f} · 口径一致 {int(r['四类口径一致数'])}/4"
                         + (f" · {r['排除原因']}" if not r["是否参与训练"] else ""))
        lines.append("")
    lines += [
        "## 9. 文件索引与复现",
        "",
        "- 运行：在 `lifecycle_analysis/.venv` 下执行 `pattern_replication/replicate_four_patterns.py`。",
        "- 输入只读：`meme_metrics.csv`、`robustness_analysis/*.csv`、`pattern_comparison/candidate_pattern_assignments.csv`；"
        "原始库通过 `robustness_experiments.load_data()` 以 `mode=ro` 访问。",
        "- 主交付：`全量四类归类.csv`（149 行，含 KMeans 簇、四类标签、SVC 预测与概率、规则对照、可靠性）、`四类词条名单.md`。",
        "- 方法明细：`聚类指标_k2-10.csv`、`簇画像与四类映射.csv`、`簇_四类匹配成本.csv`、`SVC评估指标.csv`、"
        "`SVC分类报告.csv`、`SVC混淆矩阵.csv`、`稳健性.csv`。",
        "- 图表：`图1_四簇对齐曲线.png`、`图2_簇数选择指标.png`、`图3_四类分布与形态.png`、`图4_SVC性能.png`、"
        "`图5_可靠性.png`、`图6_各类代表词条.png`。",
        "- 文献原文副本：`paper.pdf`、`paper.txt`（仅供方法核对，不作为数据来源）。",
        "- 本目录为独立新增，未改动团队原始数据、既有分析产物或课堂展示 PPT。",
    ]
    (ROOT / "仿论文四分类研究报告.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------------------------- 主流程 ----------------------------
def main() -> None:
    rec, hits, M, meme_ids, mid2col = load_data()
    metrics = pd.read_csv(LA / "meme_metrics.csv")
    names = dict(zip(metrics["meme_id"], metrics["name"]))
    all_ids = list(metrics["meme_id"])
    elig = list(metrics.loc[metrics["enough_for_clustering"] & ~metrics["single_char_alias"], "meme_id"])
    elig_set = set(elig)
    train_mask = np.array([m in elig_set for m in all_ids])
    excl_reason = {}
    for _, r in metrics.iterrows():
        if r["meme_id"] not in elig_set:
            excl_reason[r["meme_id"]] = "单字词形误命中" if bool(r["single_char_alias"]) else "样本量不足"
    log(f"全部词条 {len(all_ids)} 个，参与训练 {int(train_mask.sum())} 个")

    rates = {
        "原始": monthly_rate(rec, M)[0],
        "每日等权": equal_day_rate(rec, M),
        "随机降采样": downsample_rate(rec, M)[0],
        "去月末": trim_month_end_rate(rec, M)[0],
    }
    log("四种口径的月度提及率计算完成")

    base = run_pipeline(rates["原始"], all_ids, mid2col, train_mask)
    log(f"KMeans(k=4) 完成，簇规模 {np.bincount(base['lab_tr'], minlength=4).tolist()}")

    scan = cluster_scan(base["Xtr"])
    scan.to_csv(ROOT / "聚类指标_k2-10.csv", index=False, encoding="utf-8-sig")
    base["cost_df"].to_csv(ROOT / "簇_四类匹配成本.csv", index=False, encoding="utf-8-sig")
    prof = base["feat_df"].copy()
    prof["映射类别"] = [PATTERN_CN[base["mapping"][c]] for c in range(4)]
    prof["匹配成本"] = [round(base["match_cost"][c], 3) for c in range(4)]
    prof["自由最优成本"] = [round(float(base["cost_df"].loc[c, "自由最优成本"]), 3) for c in range(4)]
    prof["被迫倍数"] = [round(base["forced"][c], 3) for c in range(4)]
    prof["映射质量"] = [base["quality"][c] for c in range(4)]
    prof.to_csv(ROOT / "簇画像与四类映射.csv", index=False, encoding="utf-8-sig")

    # 稳健性：4 口径 + 平滑窗口 / 对齐窗口 / 标准化 / 原型权重
    rob_rows, variant_labels = [], {}
    configs = [(v, dict()) for v in VARIANTS] + [
        ("原始·平滑窗口5", dict(smooth_win=5)),
        ("原始·对齐前1后7", dict(pre=1, post=7)),
        ("原始·对齐前3后5", dict(pre=3, post=5)),
        ("原始·标准化输入", dict(standardize=True)),
        ("原始·原型权重减半", dict(weight={k: v * 0.5 for k, v in FEAT_WEIGHT.items()})),
    ]
    for label, cfg in configs:
        src = label.split("·")[0]
        res = run_pipeline(rates[src if src in VARIANTS else "原始"], all_ids, mid2col,
                           train_mask, **cfg)
        if label in VARIANTS:
            variant_labels[label] = res["y_all"]
        ari = adjusted_rand_score(base["lab_tr"], res["lab_tr"])
        agree = float((res["y_tr"] == base["y_tr"]).mean())
        dist = "/".join(str(int((res["y_all"] == p).sum())) for p in PATTERNS)
        rob_rows.append({"设置": label, "簇标签ARI": round(float(ari), 4),
                         "四类标签一致率": round(agree, 4), "四类分布": dist})
    rob = pd.DataFrame(rob_rows)
    rob.to_csv(ROOT / "稳健性.csv", index=False, encoding="utf-8-sig")
    agree_df = pd.DataFrame(variant_labels)
    agree_counts = agree_df.eq(pd.Series(base["y_all"]), axis=0).sum(axis=1)
    log("稳健性实验完成")

    svc_res = evaluate_svc(base["Xtr"], base["y_tr"])
    svc_res["metrics"].to_csv(ROOT / "SVC评估指标.csv", index=False, encoding="utf-8-sig")
    svc_res["report"].to_csv(ROOT / "SVC分类报告.csv", index=False, encoding="utf-8-sig")
    svc_res["confusion"].to_csv(ROOT / "SVC混淆矩阵.csv", index=False, encoding="utf-8-sig")
    log(f"SVC 完成：测试准确率 {svc_res['acc']:.3f}，CV 均值 {svc_res['cv_acc_mean']:.3f}")

    all_proba = svc_res["svc_full"].predict_proba(base["X"])
    all_pred = svc_res["svc_full"].predict(base["X"])

    rule = pd.read_csv(LA / "pattern_comparison" / "candidate_pattern_assignments.csv")
    rule["规则四类候选"] = rule["候选模式"].map(RULE_MAP).fillna("不可判定")
    cens = pd.read_csv(ROB / "censoring_flags.csv")

    main = base["info"].copy()
    main.insert(1, "名称", [names.get(m, m) for m in main["meme_id"]])
    main["是否参与训练"] = train_mask
    main["排除原因"] = [excl_reason.get(m, "") for m in main["meme_id"]]
    main = main.merge(cens[["meme_id", "左截断风险", "右截断风险"]], on="meme_id", how="left")
    main = main.merge(rule[["meme_id", "候选模式", "规则说明", "规则四类候选"]], on="meme_id", how="left")
    main["规则四类候选"] = main["规则四类候选"].fillna("不可判定")
    main["候选模式"] = main["候选模式"].fillna("未判定/混合型")
    main["KMeans簇号"] = base["lab_all"]
    main["四类标签"] = base["y_all"]
    main["四类标签中文"] = [PATTERN_CN[p] for p in base["y_all"]]
    main["簇匹配成本"] = [round(base["match_cost"][c], 3) for c in base["lab_all"]]
    main["映射质量"] = [base["quality"][c] for c in base["lab_all"]]
    main["被迫倍数"] = [round(base["forced"][c], 3) for c in base["lab_all"]]
    main["SVC预测四类"] = [PATTERN_CN.get(p, p) for p in all_pred]
    for j, cls in enumerate(svc_res["classes"]):
        main[f"P_{PATTERN_CN.get(cls, cls)}"] = np.round(all_proba[:, j], 4)
    main["SVC最大概率"] = np.round(all_proba.max(axis=1), 4)
    main["四类口径一致数"] = agree_counts.to_numpy()
    main["KMeans与SVC一致"] = main["四类标签中文"] == main["SVC预测四类"]

    def reliability(r) -> tuple[str, str]:
        hard, soft = [], []
        if not r["是否参与训练"]:
            hard.append("未参与训练（模型外推）")
        if r["全零曲线"]:
            hard.append("全零曲线")
        if r["边界峰值"]:
            hard.append("峰值落在观察窗边界")
        if r["峰后可用月数"] < 3:
            hard.append("峰后可观测月数<3")
        if r["填充点数"] >= 3:
            hard.append("对齐窗口填充≥3点")
        if r["四类标签"] == "Sustained Growth" and r["右截断风险"] == "高":
            hard.append("持续增长与右截断不可区分")
        if r["SVC最大概率"] < 0.70:
            soft.append("SVC置信度<0.70")
        if r["四类口径一致数"] < 3:
            soft.append("采样口径标签不一致")
        if r["规则四类候选"] == "不可判定":
            soft.append("显式规则未判定")
        if not r["KMeans与SVC一致"]:
            soft.append("KMeans与SVC预测不一致")
        reasons = hard + soft
        level = "低" if (hard or len(soft) >= 2) else ("中" if len(soft) == 1 else "高")
        return level, "；".join(reasons) if reasons else "各项检查均通过"

    rel = main.apply(reliability, axis=1)
    main["可靠性"] = [x[0] for x in rel]
    main["可靠性说明"] = [x[1] for x in rel]
    main.to_csv(ROOT / "全量四类归类.csv", index=False, encoding="utf-8-sig")
    simple_cols = ["meme_id", "名称", "四类标签", "四类标签中文", "SVC预测四类", "SVC最大概率",
                   "映射质量", "可靠性", "峰值月", "峰后可用月数", "是否参与训练", "排除原因"]
    main[simple_cols].to_csv(ROOT / "四类归类简表.csv", index=False, encoding="utf-8-sig")

    # 按类分组的名单
    roster = ["# 全量四类归类名单（149 个词条）", ""]
    for p in PATTERNS:
        sub = main[main["四类标签"] == p].sort_values(["可靠性", "SVC最大概率"], ascending=[True, False])
        roster += [f"## {PATTERN_CN[p]}（{p}） · {len(sub)} 个", ""]
        for _, r in sub.iterrows():
            roster.append(f"- {r['名称']}（`{r['meme_id']}`）· {r['可靠性']} · 峰月 {r['峰值月']} · "
                          f"峰后 {int(r['峰后可用月数'])} 月 · SVC {r['SVC最大概率']:.2f}")
        roster.append("")
    (ROOT / "四类词条名单.md").write_text("\n".join(roster) + "\n", encoding="utf-8")

    plot_clusters(base, base["X"], train_mask)
    plot_metrics(scan)
    plot_distribution(main, base)
    plot_svc(svc_res, main)
    plot_reliability(main)
    plot_examples(main, rates["原始"], mid2col)
    log("6 张图已生成")

    rule_counts = main["规则四类候选"].value_counts().to_dict()
    write_report(main, base, scan, svc_res, base["cost_df"], base["feat_df"], rob,
                 names, len(all_ids), int(train_mask.sum()), agree_counts, rule_counts)
    log("全部产物写入 pattern_replication/ 完成")


if __name__ == "__main__":
    main()
