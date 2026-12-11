"""Compare feature sets for predicting the existing derogation weak label."""
from pathlib import Path
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parent / "label_modeling"))
from model_bad_meme import FEATURES, load

ACTIVITY = FEATURES[:4]
OBSERVABLE = FEATURES[:12]
FEATURE_SETS = {
    "仅传播量与时序": ACTIVITY,
    "加重复与语境指标": OBSERVABLE,
    "17项（剔除恶意标记）": [name for name in FEATURES if not name.startswith("恶意标记")],
    "全部18项": FEATURES,
}


def fold_auc(features, target, seed):
    model = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler(),
        LogisticRegression(max_iter=2000, class_weight="balanced"),
    )
    split = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    return cross_val_score(model, features, target, cv=split, scoring="roc_auc")


def main():
    data = load()
    assert len(data) == data.meme_id.nunique() == 150
    features = data[FEATURES].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    target = data["弱标签_主导成因"].eq("L1_贬损污名").astype(int)
    seeds = range(42, 62)
    records = []
    for seed in seeds:
        for name, columns in FEATURE_SETS.items():
            for fold, auc in enumerate(fold_auc(features[columns], target, seed), 1):
                records.append((seed, fold, name, auc))
    scores = pd.DataFrame(records, columns=["seed", "fold", "特征组", "AUC"])
    scores.to_csv(OUT / "交叉验证逐折结果.csv", index=False, encoding="utf-8-sig")
    repeats = scores.groupby(["特征组", "seed"]).AUC.mean().unstack(0)[list(FEATURE_SETS)]
    summary = pd.DataFrame({
        "均值": repeats.mean(),
        "重复P10": repeats.quantile(.10),
        "重复P90": repeats.quantile(.90),
    })
    summary.to_csv(OUT / "消融结果.csv", encoding="utf-8-sig")
    print(summary)
    print("配对平均差（全量减17项）", (repeats.iloc[:, 3] - repeats.iloc[:, 2]).mean())

    # Repeat the same split-and-fit procedure on shuffled labels for the four-feature model.
    rng = np.random.default_rng(222)
    observed = fold_auc(features[ACTIVITY], target, 42).mean()
    null = np.array([
        fold_auc(features[ACTIVITY], rng.permutation(target), 42).mean()
        for _ in range(499)
    ])
    pd.DataFrame({"置换AUC": null}).to_csv(OUT / "标签置换.csv", index=False, encoding="utf-8-sig")
    print("仅传播，seed=42", observed, "置换p", (1 + (null >= observed).sum()) / (1 + len(null)))

    known = ~data["弱标签_主导成因"].str.contains("未归类", na=False)
    print("排除未归类", known.sum(), {
        name: np.mean([fold_auc(features.loc[known, cols], target[known], seed) for seed in seeds])
        for name, cols in FEATURE_SETS.items()
    })

    fig, ax = plt.subplots(figsize=(9, 4.2), layout="constrained")
    ax.axvline(.5, color="#64748b", linestyle="--", label="随机排序 AUC 0.50")
    for i, (name, row) in enumerate(summary.iterrows()):
        color = "#136f70" if i < 2 else "#805536"
        ax.hlines(i, row["重复P10"], row["重复P90"], color=color, linewidth=4)
        ax.scatter(row["均值"], i, color=color, s=100, zorder=3)
        ax.annotate(f'{row["均值"]:.3f}', (row["重复P90"], i), xytext=(10, 0),
                    textcoords="offset points", va="center", color=color)
    ax.set(yticks=range(len(summary)), yticklabels=summary.index, xlim=(.46, .81),
           xlabel="交叉验证 ROC AUC", title="去掉辅助标记后，还能识别贬损污名弱标签吗？")
    ax.invert_yaxis()
    ax.spines[["right", "top"]].set_visible(False)
    ax.grid(axis="x", alpha=.13)
    ax.legend(loc="lower right", frameon=False)
    fig.savefig(OUT / "传播与辅助指标对比.png", dpi=200)


if __name__ == "__main__":
    main()
