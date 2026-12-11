# -*- coding: utf-8 -*-
"""
烂梗成因建模 Step 2：弱监督建模，检验「可计算指标能否区分成因机制」。

三层证据：
  A. 有监督：三分类（贬损污名 / 事件二创 / 其他-含谐音泛化等）交叉验证 vs 基线；
     二分类（贬损污名 vs 其余）AUC + 置换重要性。
  B. 无监督：指标空间 KMeans(k=2/3/4)，与弱标签做 ARI/NMI，看成因是否自然浮现。
  C. 可解释：决策树(depth=3)导出规则。

稳健性：仅在「标注证据等级 A/B」子集重跑二分类。

注意：标签为文本规则派生弱标签，指标本身含语义污染（单字误命中）；
所有结论仅作规律探索，不作为具体词条的烂梗判定。
"""
import os
import warnings
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.model_selection import StratifiedKFold, cross_val_predict, cross_val_score
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier, export_text, plot_tree
from sklearn.cluster import KMeans
from sklearn.metrics import (f1_score, accuracy_score, confusion_matrix, roc_auc_score,
                             adjusted_rand_score, normalized_mutual_info_score)
from sklearn.inspection import permutation_importance

warnings.filterwarnings("ignore")
plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
CAL = os.path.join(HERE, "..", "annotation_calibration", "逐梗指标_标注校准版.csv")
LAB = os.path.join(HERE, "逐梗弱标签.csv")

FEATURES = [
    "日均命中", "爆发集中度", "峰后回落比", "活跃天数",
    "疲劳信号指数", "精确重复率", "规范化重复率", "最高频模板占比", "文本相似度均值",
    "语境剥离率_评论", "主题贴合度中位数", "跨主题广度",
    "反感率_精筛", "反感率_强线索", "主帖反感率_强线索", "恶意标记占比_辅助非人工确认",
    "命中者网络义占比", "标注证据数",
]
FEAT_CN = {
    "日均命中": "日均命中量", "爆发集中度": "爆发集中度", "峰后回落比": "峰后回落比", "活跃天数": "活跃天数",
    "疲劳信号指数": "疲劳信号指数", "精确重复率": "精确重复率", "规范化重复率": "规范化重复率",
    "最高频模板占比": "最高频模板占比", "文本相似度均值": "文本相似度",
    "语境剥离率_评论": "语境剥离率", "主题贴合度中位数": "主题贴合度", "跨主题广度": "跨主题广度",
    "反感率_精筛": "反感率_精筛", "反感率_强线索": "反感率_强线索", "主帖反感率_强线索": "主帖反感率",
    "恶意标记占比_辅助非人工确认": "恶意标记占比", "命中者网络义占比": "命中者网络义占比", "标注证据数": "标注证据数",
}


def load():
    cal = pd.read_csv(CAL, encoding="utf-8-sig")
    lab = pd.read_csv(LAB, encoding="utf-8-sig")
    lab_cols = ["meme_id", "弱标签_主导成因", "弱标签_主导成因简", "弱标签_风险等级", "显性烂梗标记"]
    df = cal.merge(lab[lab_cols], on="meme_id", how="inner")
    return df


def prep(df, feats):
    X = df[feats].copy()
    for c in feats:
        X[c] = pd.to_numeric(X[c], errors="coerce")
    # 中位数填补 + 对数偏态压缩在管道外做简单处理
    X = X.fillna(X.median(numeric_only=True))
    X = X.replace([np.inf, -np.inf], np.nan).fillna(X.median(numeric_only=True))
    return X


def three_class_label(dom):
    if dom == "L1_贬损污名":
        return "贬损污名"
    if dom == "L3_事件名场面二创":
        return "事件二创"
    return "其他机制"


def main():
    df = load()
    X = prep(df, FEATURES)
    y3 = df["弱标签_主导成因"].map(three_class_label)
    ybin = (df["弱标签_主导成因"] == "L1_贬损污名").astype(int)

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
    results = []

    # ---------- A1 三分类 ----------
    models = {
        "逻辑回归": Pipeline([("s", StandardScaler()), ("m", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced"))]),
        "随机森林": RandomForestClassifier(n_estimators=300, min_samples_leaf=3, class_weight="balanced", random_state=42),
    }
    for name, mdl in models.items():
        acc = cross_val_score(mdl, X, y3, cv=cv, scoring="accuracy")
        f1m = cross_val_score(mdl, X, y3, cv=cv, scoring="f1_macro")
        results.append({"任务": "三分类", "模型": name, "指标": "准确率", "均值": round(acc.mean(), 3), "标准差": round(acc.std(), 3)})
        results.append({"任务": "三分类", "模型": name, "指标": "宏F1", "均值": round(f1m.mean(), 3), "标准差": round(f1m.std(), 3)})
    # 多数类基线
    base_acc = y3.value_counts(normalize=True).max()
    results.append({"任务": "三分类", "模型": "多数类基线", "指标": "准确率", "均值": round(base_acc, 3), "标准差": 0.0})

    # ---------- A2 二分类 ----------
    mdl2 = Pipeline([("s", StandardScaler()), ("m", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced"))])
    auc = cross_val_score(mdl2, X, ybin, cv=cv, scoring="roc_auc")
    f1b = cross_val_score(mdl2, X, ybin, cv=cv, scoring="f1")
    results.append({"任务": "二分类(贬损vs其余)", "模型": "逻辑回归", "指标": "AUC", "均值": round(auc.mean(), 3), "标准差": round(auc.std(), 3)})
    results.append({"任务": "二分类(贬损vs其余)", "模型": "逻辑回归", "指标": "F1(贬损类)", "均值": round(f1b.mean(), 3), "标准差": round(f1b.std(), 3)})
    # 基线 AUC = 0.5
    results.append({"任务": "二分类(贬损vs其余)", "模型": "随机基线", "指标": "AUC", "均值": 0.5, "标准差": 0.0})

    # 交叉验证预测 -> 混淆矩阵
    ypred = cross_val_predict(mdl2, X, ybin, cv=cv)
    cm = confusion_matrix(ybin, ypred)

    # ---------- 置换重要性（在全数据拟合上，仅作解释） ----------
    mdl2.fit(X, ybin)
    perm = permutation_importance(mdl2, X, ybin, n_repeats=30, random_state=42, scoring="roc_auc")
    imp = pd.DataFrame({"特征": FEATURES, "特征中文": [FEAT_CN[f] for f in FEATURES],
                        "AUC下降均值": perm.importances_mean, "AUC下降标准差": perm.importances_std})
    imp = imp.sort_values("AUC下降均值", ascending=False).reset_index(drop=True)

    # ---------- B 无监督聚类 ----------
    Xs = StandardScaler().fit_transform(X)
    cluster_rows = []
    for k in [2, 3, 4]:
        km = KMeans(n_clusters=k, n_init=20, random_state=42).fit(Xs)
        cluster_rows.append({"k": k, "ARI_对三分类": round(adjusted_rand_score(y3, km.labels_), 3),
                             "NMI_对三分类": round(normalized_mutual_info_score(y3, km.labels_), 3),
                             "ARI_对二分类": round(adjusted_rand_score(ybin, km.labels_), 3),
                             "NMI_对二分类": round(normalized_mutual_info_score(ybin, km.labels_), 3)})
    cl = pd.DataFrame(cluster_rows)

    # ---------- C 决策树规则 ----------
    dt = DecisionTreeClassifier(max_depth=3, min_samples_leaf=8, class_weight="balanced", random_state=42)
    dt.fit(X, ybin)
    rules_text = export_text(dt, feature_names=[FEAT_CN[f] for f in FEATURES], max_depth=3)

    # ---------- 稳健性：仅 A/B 证据 ----------
    rob = []
    if "标注证据等级" in df.columns:
        mask = df["标注证据等级"].astype(str).str.startswith(("A", "B"))
        sub = df[mask]
        ysub = (sub["弱标签_主导成因"] == "L1_贬损污名").astype(int)
        # 二分类稳健性只需两类各有足够样本，不要求所有成因子类都≥5
        if ysub.nunique() == 2 and ysub.sum() >= 5 and (len(ysub) - ysub.sum()) >= 5:
            a = cross_val_score(mdl2, X[mask], ysub, cv=StratifiedKFold(5, shuffle=True, random_state=42), scoring="roc_auc")
            rob.append({"子集": "证据等级A/B", "样本数": len(sub), "贬损数": int(ysub.sum()), "AUC均值": round(a.mean(), 3), "AUC标准差": round(a.std(), 3)})
    rob_df = pd.DataFrame(rob) if rob else pd.DataFrame([{"子集": "证据等级A/B", "样本数": 0, "贬损数": 0, "AUC均值": None, "AUC标准差": None}])

    # ---------- 敏感性：剔除「恶意标记占比」（is_malicious 非人工确认标签，避免循环论证） ----------
    feats_no_mal = [f for f in FEATURES if f != "恶意标记占比_辅助非人工确认"]
    Xnm = prep(df, feats_no_mal)
    mdl_nm = Pipeline([("s", StandardScaler()), ("m", LogisticRegression(max_iter=2000, C=1.0, class_weight="balanced"))])
    auc_nm = cross_val_score(mdl_nm, Xnm, ybin, cv=cv, scoring="roc_auc")
    perm_nm = permutation_importance(mdl_nm.fit(Xnm, ybin), Xnm, ybin, n_repeats=30, random_state=42, scoring="roc_auc")
    imp_nm = pd.DataFrame({"特征": feats_no_mal, "特征中文": [FEAT_CN[f] for f in feats_no_mal],
                           "AUC下降均值": perm_nm.importances_mean, "AUC下降标准差": perm_nm.importances_std})
    imp_nm = imp_nm.sort_values("AUC下降均值", ascending=False).reset_index(drop=True)
    imp_nm.to_csv(os.path.join(HERE, "置换重要性_剔除恶意标记.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame([{"特征集": "剔除恶意标记", "AUC均值": round(auc_nm.mean(), 3), "AUC标准差": round(auc_nm.std(), 3)},
                  {"特征集": "全部特征", "AUC均值": round(auc.mean(), 3), "AUC标准差": round(auc.std(), 3)}]).to_csv(
        os.path.join(HERE, "敏感性_剔除恶意标记.csv"), index=False, encoding="utf-8-sig")

    # ---------- 输出表 ----------
    pd.DataFrame(results).to_csv(os.path.join(HERE, "模型评估结果.csv"), index=False, encoding="utf-8-sig")
    imp.to_csv(os.path.join(HERE, "置换重要性.csv"), index=False, encoding="utf-8-sig")
    cl.to_csv(os.path.join(HERE, "聚类与弱标签一致性.csv"), index=False, encoding="utf-8-sig")
    rob_df.to_csv(os.path.join(HERE, "稳健性_A_B证据.csv"), index=False, encoding="utf-8-sig")
    with open(os.path.join(HERE, "决策树规则.txt"), "w", encoding="utf-8") as f:
        f.write(rules_text)

    # 逐梗预测概率
    proba = mdl2.predict_proba(X)[:, 1]
    pred_df = df[["meme_id", "名称", "弱标签_主导成因简", "弱标签_风险等级", "显性烂梗标记",
                  "标注证据等级"] if "标注证据等级" in df.columns else
                 ["meme_id", "名称", "弱标签_主导成因简", "弱标签_风险等级", "显性烂梗标记"]].copy()
    pred_df["模型_贬损概率"] = np.round(proba, 3)
    pred_df["模型_预测类别"] = np.where(proba >= 0.5, "贬损污名", "非贬损")
    pred_df.to_csv(os.path.join(HERE, "逐梗弱标签预测.csv"), index=False, encoding="utf-8-sig")

    # ---------- 图 ----------
    # 图1 三分类/二分类性能
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    r = pd.DataFrame(results)
    sub = r[r["任务"] == "三分类"]
    x = np.arange(len(sub))
    labels = [f"{row['模型']}\n{row['指标']}" for _, row in sub.iterrows()]
    ax[0].bar(x, sub["均值"], yerr=sub["标准差"], capsize=3, color=["#4C78A8", "#4C78A8", "#F58518", "#F58518", "#999999"])
    ax[0].set_xticks(x); ax[0].set_xticklabels(labels, fontsize=8)
    ax[0].set_ylim(0, 1); ax[0].set_title("三分类交叉验证表现")
    ax[0].set_ylabel("分数")
    sub2 = r[r["任务"] == "二分类(贬损vs其余)"]
    x2 = np.arange(len(sub2))
    ax[1].bar(x2, sub2["均值"], yerr=sub2["标准差"], capsize=3, color=["#4C78A8", "#4C78A8", "#999999"])
    ax[1].set_xticks(x2); ax[1].set_xticklabels([f"{row['模型']}\n{row['指标']}" for _, row in sub2.iterrows()], fontsize=9)
    ax[1].set_ylim(0, 1); ax[1].set_title("二分类交叉验证表现")
    fig.suptitle("弱监督预测弱标签的表现（对照基线）", fontsize=13)
    fig.text(0.5, 0.01, "注：标签为文本规则派生的弱标签，非人类真值；指标含字面误命中噪音。", ha="center", fontsize=9, color="#666")
    fig.tight_layout(rect=[0, 0.04, 1, 0.94])
    fig.savefig(os.path.join(HERE, "图1_模型表现.png"), dpi=150)
    plt.close(fig)

    # 图2 混淆矩阵
    fig, ax = plt.subplots(figsize=(5, 4.2))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
    ax.set_xticklabels(["预测非贬损", "预测贬损"]); ax.set_yticklabels(["真实非贬损", "真实贬损"])
    for i in range(2):
        for j in range(2):
            ax.text(j, i, str(cm[i, j]), ha="center", va="center", fontsize=14,
                    color="white" if cm[i, j] > cm.max() / 2 else "black")
    ax.set_title("二分类交叉验证混淆矩阵")
    fig.text(0.5, 0.02, "弱标签=文本规则派生；非真值。", ha="center", fontsize=9, color="#666")
    fig.tight_layout(rect=[0, 0.06, 1, 1])
    fig.savefig(os.path.join(HERE, "图2_混淆矩阵.png"), dpi=150)
    plt.close(fig)

    # 图3 置换重要性
    fig, ax = plt.subplots(figsize=(8, 6))
    top = imp.head(12).iloc[::-1]
    ax.barh(top["特征中文"], top["AUC下降均值"], xerr=top["AUC下降标准差"], capsize=3, color="#E45756")
    ax.axvline(0, color="#888", lw=0.8)
    ax.set_title("特征对贬损判别的置换重要性（AUC下降）")
    ax.set_xlabel("AUC 下降均值")
    fig.text(0.5, 0.01, "重要性为相关性证据，不等于因果；弱标签含噪音。", ha="center", fontsize=9, color="#666")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(os.path.join(HERE, "图3_置换重要性.png"), dpi=150)
    plt.close(fig)

    # 图4 决策树
    fig, ax = plt.subplots(figsize=(14, 7))
    plot_tree(dt, feature_names=[FEAT_CN[f] for f in FEATURES], class_names=["非贬损", "贬损"],
              filled=True, rounded=True, fontsize=9, ax=ax, impurity=False)
    ax.set_title("二分类决策树（深度3，可解释规则）")
    fig.text(0.5, 0.01, "树规则描述弱标签的判别方向，非烂梗判定规则。", ha="center", fontsize=9, color="#666")
    fig.savefig(os.path.join(HERE, "图4_决策树规则.png"), dpi=140, bbox_inches="tight")
    plt.close(fig)

    # 图5 聚类一致性
    fig, ax = plt.subplots(figsize=(7, 4.5))
    x = np.arange(len(cl)); w = 0.35
    ax.bar(x - w/2, cl["ARI_对三分类"], w, label="ARI(对三分类)", color="#4C78A8")
    ax.bar(x + w/2, cl["NMI_对三分类"], w, label="NMI(对三分类)", color="#F58518")
    ax.set_xticks(x); ax.set_xticklabels([f"k={k}" for k in cl["k"]])
    ax.set_ylim(-0.1, 1); ax.set_title("无监督聚类与弱标签的一致性")
    ax.legend()
    fig.text(0.5, 0.01, "ARI/NMI 接近 0 表示指标空间不能自然分出成因机制。", ha="center", fontsize=9, color="#666")
    fig.tight_layout(rect=[0, 0.05, 1, 1])
    fig.savefig(os.path.join(HERE, "图5_聚类一致性.png"), dpi=150)
    plt.close(fig)

    # ---------- 控制台摘要 ----------
    print("=== 三分类/二分类结果 ===")
    print(pd.DataFrame(results).to_string(index=False))
    print("\n=== 置换重要性 Top8 ===")
    print(imp.head(8).to_string(index=False))
    print("\n=== 聚类一致性 ===")
    print(cl.to_string(index=False))
    print("\n=== 稳健性 A/B ===")
    print(rob_df.to_string(index=False))
    print("\n=== 敏感性：剔除恶意标记 ===")
    print("AUC 均值 {:.3f} ± {:.3f}（全部特征 {:.3f} ± {:.3f}）".format(auc_nm.mean(), auc_nm.std(), auc.mean(), auc.std()))
    print(imp_nm.head(6).to_string(index=False))
    print("\n=== 决策树规则 ===")
    print(rules_text)


if __name__ == "__main__":
    main()
