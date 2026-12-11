"""Meme 共现网络可行性审查（只读）。

输入：lifecycle_analysis/input/memescope.sqlite3、data/catalog.json
输出：本目录下的 CSV / PNG / 中文报告。不修改任何原始数据或既有结果。
"""

from __future__ import annotations

import itertools
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE.parent))
from analyze_lifecycle import ANALYSIS_MONTHS, published_day  # noqa: E402

DB = HERE.parent / "input" / "memescope.sqlite3"
CATALOG = ROOT / "data" / "catalog.json"
OUT = HERE

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def load_data():
    import sqlite3

    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rec = pd.read_sql_query(
        """SELECT id, platform, kind, source_id, post_id, parent_id, text,
                  published_at, metadata, batch, data_mode
           FROM records WHERE data_mode='real'""",
        con,
    )
    hits = pd.read_sql_query(
        "SELECT record_id, meme_id, term, start, end FROM hits", con
    )
    con.close()
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    names = {e["id"]: e.get("name", e["id"]) for e in cat}
    single_memes = {
        e["id"]
        for e in cat
        if max((len(str(a)) for a in (e.get("aliases") or [])), default=0) <= 1
    }
    return rec, hits, names, single_memes


def identity_checks(rec: pd.DataFrame, hits: pd.DataFrame) -> dict:
    out = {}
    out["records"] = len(rec)
    out["unique_record_id"] = rec["id"].nunique()
    out["unique_source_id"] = rec["source_id"].nunique()
    out["duplicate_identity_groups"] = int(
        rec.groupby(["platform", "kind", "source_id"]).size().gt(1).sum()
    )
    out["source_id_in_multiple_batches"] = int(
        rec.groupby("source_id")["batch"].nunique().gt(1).sum()
    )
    txt = rec.groupby("text").agg(rows=("id", "size"), batches=("batch", "nunique"))
    dup = txt[txt["rows"] > 1]
    out["duplicate_text_groups"] = int(len(dup))
    out["duplicate_text_rows"] = int(dup["rows"].sum())
    out["duplicate_text_max_rows"] = int(dup["rows"].max()) if len(dup) else 0
    out["cross_batch_duplicate_text_groups"] = int((dup["batches"] > 1).sum())
    out["cross_batch_duplicate_text_rows"] = int(dup.loc[dup["batches"] > 1, "rows"].sum())
    out["batch_count"] = int(rec["batch"].nunique())

    post_ids = set(rec.loc[rec["kind"] == "post", "source_id"])
    com = rec[rec["kind"] == "comment"]
    out["comment_records"] = int(len(com))
    out["comments_linked_to_post_by_post_id"] = int(com["post_id"].isin(post_ids).sum())
    out["comments_linked_to_post_by_parent_id"] = int(com["parent_id"].isin(post_ids).sum())
    out["post_like_records"] = int((rec["kind"] == "post").sum())
    out["records_with_hits"] = int(hits["record_id"].nunique())
    return out


def add_month(rec: pd.DataFrame) -> pd.DataFrame:
    days = [published_day(r) for r in rec.to_dict("records")]
    rec = rec.copy()
    rec["month"] = [d.strftime("%Y-%m") if d else None for d in days]
    return rec


def distribution_table(rh: pd.DataFrame, label: str) -> tuple[pd.DataFrame, dict]:
    counts = rh.groupby("record_id")["meme_id"].nunique()
    raw = rh.groupby("record_id").size()
    stats = {
        "口径": label,
        "有命中记录数": int(len(counts)),
        "平均每帖不同词条数": round(float(counts.mean()), 3),
        "中位数": float(counts.median()),
        "90分位": float(counts.quantile(0.90)),
        "最大": int(counts.max()),
        ">=2词条记录数": int((counts >= 2).sum()),
        ">=2词条占比": round(float((counts >= 2).mean()), 4),
        ">=3词条记录数": int((counts >= 3).sum()),
        "命中行数": int(raw.sum()),
        "平均命中行数": round(float(raw.mean()), 3),
    }
    hist = counts.value_counts().sort_index().rename_axis("不同词条数").reset_index(name="记录数")
    hist["口径"] = label
    hist["占比"] = (hist["记录数"] / len(counts)).round(4)
    return hist, stats


def false_positive_checks(hits: pd.DataFrame, single_memes: set[str], names: dict) -> tuple[pd.DataFrame, dict]:
    h = hits.copy()
    h["词形长度"] = h["term"].astype(str).str.len()
    h["单字词形"] = h["词形长度"] <= 1
    h["单字词形词条"] = h["meme_id"].isin(single_memes)
    h["疑似误命中"] = h["单字词形"] | h["单字词形词条"]

    same = h.groupby(["record_id", "meme_id"]).size()
    multi = same[same > 1]
    stats = {
        "命中行总数": int(len(h)),
        "单字词形命中行": int(h["单字词形"].sum()),
        "单字词形占比": round(float(h["单字词形"].mean()), 4),
        "单字词形词条命中行": int(h["单字词形词条"].sum()),
        "疑似误命中行": int(h["疑似误命中"].sum()),
        "疑似误命中占比": round(float(h["疑似误命中"].mean()), 4),
        "同帖同词多次命中组合数": int(len(multi)),
        "同帖同词多余命中行": int((multi - 1).sum()),
    }
    top = (
        h.groupby(["term", "meme_id"])
        .agg(命中行=("record_id", "size"), 帖子数=("record_id", "nunique"))
        .reset_index()
        .sort_values("命中行", ascending=False)
        .head(40)
    )
    top["词条"] = top["meme_id"].map(names)
    top["疑似误命中"] = top.apply(
        lambda r: bool(r["meme_id"] in single_memes or len(str(r["term"])) <= 1), axis=1
    )
    return top[["term", "meme_id", "词条", "命中行", "帖子数", "疑似误命中"]], stats


def cooccurrence_edges(pairs: pd.DataFrame) -> tuple[Counter, dict]:
    edges: Counter = Counter()
    multi_records = 0
    for rid, g in pairs.groupby("record_id", sort=False):
        memes = sorted(g["meme_id"].unique())
        if len(memes) >= 2:
            multi_records += 1
            for a, b in itertools.combinations(memes, 2):
                edges[(a, b)] += 1
    total_w = sum(edges.values())
    weights = np.array(list(edges.values()), dtype=float)
    info = {
        "多词条记录数": multi_records,
        "边权重合计": int(total_w),
        "最大边权重": int(weights.max()) if len(weights) else 0,
        "最大边占比": round(float(weights.max() / total_w), 4) if total_w else 0.0,
        "Top10边占比": round(float(np.sort(weights)[-10:].sum() / total_w), 4) if total_w else 0.0,
    }
    return edges, info


def edge_frame(edges: Counter, names: dict) -> pd.DataFrame:
    rows = [
        {
            "meme_a": a,
            "词条A": names.get(a, a),
            "meme_b": b,
            "词条B": names.get(b, b),
            "共现帖子数": w,
        }
        for (a, b), w in edges.items()
    ]
    return pd.DataFrame(rows).sort_values("共现帖子数", ascending=False)


def network_summary(rh: pd.DataFrame, hits: pd.DataFrame, names: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame, dict]:
    h = hits.merge(
        rh[["id", "month", "kind"]], left_on="record_id", right_on="id", how="inner"
    )
    h["词形长度"] = h["term"].astype(str).str.len()
    # 与生命周期分析口径一致：最长别名不超过 1 的词条为单字词形词条
    single_memes = {
        e["id"] for e in json.loads(CATALOG.read_text(encoding="utf-8"))
        if max((len(str(a)) for a in (e.get("aliases") or [])), default=0) <= 1
    }
    h["严格"] = ~(h["词形长度"].le(1) | h["meme_id"].isin(single_memes))

    rows = []
    all_edges = {}
    all_pairs = {}
    variants = ["原始", "严格", "同名合并"]
    for variant in variants:
        if variant == "原始":
            hh = h.copy()
            hh["node"] = hh["meme_id"]
        elif variant == "严格":
            hh = h[h["严格"]].copy()
            hh["node"] = hh["meme_id"]
        else:
            # 合并同名词条：catalog 中 11 组同名词条会产生高权重伪边
            hh = h[h["严格"]].copy()
            hh["node"] = hh["meme_id"].map(names).fillna(hh["meme_id"])
        for month in ANALYSIS_MONTHS:
            gm = hh[hh["month"] == month]
            pairs = gm[["record_id", "node"]].drop_duplicates().rename(columns={"node": "meme_id"})
            edges, info = cooccurrence_edges(pairs)
            nodes = int(pairs["meme_id"].nunique())
            edge_n = len(edges)
            rows.append({
                "口径": variant,
                "月份": month,
                "有命中记录数": int(pairs["record_id"].nunique()),
                "多词条记录数": info["多词条记录数"],
                "节点数": nodes,
                "边数": edge_n,
                "边权重合计": info["边权重合计"],
                "平均度": round(2 * edge_n / nodes, 3) if nodes else 0.0,
                "网络密度": round(2 * edge_n / (nodes * (nodes - 1)), 5) if nodes > 1 else 0.0,
                "最大边权重": info["最大边权重"],
                "最大边占比": info["最大边占比"],
                "Top10边占比": info["Top10边占比"],
            })
            all_edges[(variant, month)] = edges
            all_pairs[(variant, month)] = pairs

    summary = pd.DataFrame(rows)

    # 11 个月合并网络
    overall = []
    top_edges = []
    node_rows = []
    edge_dist_rows = []
    for variant in variants:
        pairs_all = pd.concat(
            [all_pairs[(variant, m)] for m in ANALYSIS_MONTHS], ignore_index=True
        )
        edges, info = cooccurrence_edges(pairs_all)
        nodes = int(pairs_all["meme_id"].nunique())
        weights_all = np.array(list(edges.values()), dtype=int)
        for th in [1, 2, 3, 5, 10, 20]:
            edge_dist_rows.append({
                "口径": variant,
                "范围": "11个月合并",
                "权重阈值": th,
                "边数": int((weights_all >= th).sum()),
            })
        overall.append({
            "口径": variant,
            "节点数": nodes,
            "边数": len(edges),
            "边权重合计": info["边权重合计"],
            "平均度": round(2 * len(edges) / nodes, 3) if nodes else 0.0,
            "网络密度": round(2 * len(edges) / (nodes * (nodes - 1)), 5) if nodes > 1 else 0.0,
            "最大边权重": info["最大边权重"],
            "最大边占比": info["最大边占比"],
            "Top10边占比": info["Top10边占比"],
        })
        ef = edge_frame(edges, names)
        ef.insert(0, "口径", variant)
        top_edges.append(ef.head(60))
        degree = Counter()
        weight = Counter()
        months = defaultdict(set)
        records = Counter()
        for (a, b), w in edges.items():
            degree[a] += 1
            degree[b] += 1
            weight[a] += w
            weight[b] += w
        for month in ANALYSIS_MONTHS:
            for mid in all_pairs[(variant, month)]["meme_id"].unique():
                months[mid].add(month)
        for mid in pairs_all["meme_id"].unique():
            node_rows.append({
                "口径": variant,
                "meme_id": mid,
                "词条": names.get(mid, mid),
                "活跃月数": len(months[mid]),
                "命中记录数": int((pairs_all["meme_id"] == mid).sum()),
                "度": degree[mid],
                "加权度": weight[mid],
            })

    return (summary, pd.DataFrame(overall), pd.concat(top_edges, ignore_index=True),
            pd.DataFrame(node_rows), pd.DataFrame(edge_dist_rows))


def make_charts(hist: pd.DataFrame, summary: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(10, 5))
    for label, sub in hist.groupby("口径"):
        sub = sub[sub["不同词条数"] <= 8]
        ax.plot(sub["不同词条数"], sub["占比"] * 100, marker="o", label=label)
    ax.set_title("图1 单条记录命中的不同 Meme 数分布")
    ax.set_xlabel("不同 Meme 词条数")
    ax.set_ylabel("记录占比（%）")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(OUT / "net_fig1_meme_count_dist.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for ax, col, title in zip(axes, ["节点数", "边数"], ["节点数", "边数"]):
        for variant, sub in summary.groupby("口径"):
            ax.plot(range(len(ANALYSIS_MONTHS)), sub[col].to_numpy(), marker="o", label=variant)
        ax.set_xticks(range(len(ANALYSIS_MONTHS)))
        ax.set_xticklabels(ANALYSIS_MONTHS, rotation=60, fontsize=8)
        ax.set_title(f"月度网络{title}（11 个完整月）")
        ax.grid(alpha=0.25)
        ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "net_fig2_monthly_scale.png", dpi=160)
    plt.close(fig)


def write_report(ident, dist_stats, fp_stats, summary, overall, top_edges, edge_dist, eligible_months):
    s_strict = summary[summary["口径"] == "严格"]
    o_raw = overall.iloc[0]
    o_strict = overall.iloc[1]
    o_canon = overall.iloc[2]
    lines = [
        "# Meme 共现网络可行性审查",
        "",
        "> 只读检查主库 `memescope.sqlite3`；结果写入 `lifecycle_analysis/cooccurrence_network/`，未修改原始数据或既有结果。",
        "",
        "## 1. 一句话结论",
        "",
        "**可以构建月度共现网络，但必须先做记录去重口径确认与词形误命中过滤。** 每条记录有唯一 ID，且一条记录可命中多个 Meme；不过库里的“记录”包含主帖和评论，若研究问题要求“一条帖子”，应区分记录级网络与帖子级网络。单字词形会显著虚增边，严格口径下需剔除。",
        "",
        "## 2. 原始记录能否唯一标识一条帖子",
        "",
        f"- `records.id` 是 `mode:platform:kind:source_id` 的 SHA256，`source_id` 在本次数据中 **{ident['unique_source_id']:,} / {ident['records']:,}** 唯一。",
        f"- 按 `(platform, kind, source_id)` 检查，重复身份组为 **{ident['duplicate_identity_groups']}**；跨批次同一 `source_id` 为 **{ident['source_id_in_multiple_batches']}**。项目导入时已按源 ID 跳过重复记录。",
        f"- 但存在完全相同的文本：{ident['duplicate_text_groups']:,} 组重复文本，涉及 {ident['duplicate_text_rows']:,} 条记录，最多一组 {ident['duplicate_text_max_rows']:,} 条；其中跨批次重复文本组 {ident['cross_batch_duplicate_text_groups']:,} 组。项目代码明确“不同源 ID 的相同文本不去重”。",
        f"- 记录类型：主帖 {ident['post_like_records']:,} 条，评论 {ident['comment_records']:,} 条。评论中 {ident['comments_linked_to_post_by_post_id']:,} 条可用 `post_id` 关联到库内主帖，{ident['comments_linked_to_post_by_parent_id']:,} 条可用 `parent_id` 关联到库内主帖。",
        "",
        "**建议**：记录级共现可直接用 `record_id`；若要做“同一帖子”网络，主帖用 `kind='post'`，评论需按 `post_id` / `parent_id` 汇总到主帖后再建边。",
        "",
        "## 3. 同一帖子能否关联多个 Meme、平均命中数",
        "",
        "| 口径 | 有命中记录数 | 平均不同词条数 | 中位数 | 90分位 | 最大 | ≥2词条 | ≥2占比 | ≥3词条 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in dist_stats:
        lines.append(
            f"| {r['口径']} | {r['有命中记录数']:,} | {r['平均每帖不同词条数']} | {r['中位数']} | "
            f"{r['90分位']} | {r['最大']} | {r['>=2词条记录数']:,} | {r['>=2词条占比']:.1%} | {r['>=3词条记录数']:,} |"
        )
    lines += [
        "",
        "说明：同一 Meme 可能被多个别名、多个位置重复命中，因此“命中行数”高于“不同词条数”；网络边应基于**不同 meme_id**去重后计算。",
        "图1 仅展示命中 1~8 个词条的分布，长尾最大到 34 个词条。",
        "",
        "## 4. 重复记录、批次重复与词形误命中",
        "",
        f"- **身份重复**：没有重复源 ID；无需按批次再去重。",
        f"- **文本重复**：{ident['duplicate_text_groups']:,} 组相同文本，其中 {ident['cross_batch_duplicate_text_groups']:,} 组跨批次；这些可能是转发、模板评论或重复采集文本，但不是同一数据库 ID。",
        f"- **别名重复命中**：同一记录内同一 meme_id 被多次命中的组合 {fp_stats['同帖同词多次命中组合数']:,} 个，多余命中行 {fp_stats['同帖同词多余命中行']:,} 行；建边前必须按 `(record_id, meme_id)` 去重。",
        f"- **单字词形**：单字词形命中 {fp_stats['单字词形命中行']:,} 行，占全部命中 {fp_stats['单字词形占比']:.1%}；若加上最长别名仅 1 字的词条，疑似误命中同为 {fp_stats['疑似误命中行']:,} 行（{fp_stats['疑似误命中占比']:.1%}）。最常见误命中词形见 `false_positive_terms.csv`。",
        "- **同名词条**：catalog 中有 11 组同名不同 ID（抽象、牛马、嘉豪、韭菜、巨婴、傻福、绿茶、老六、白莲花、伞兵、我要验牌）。严格口径的最强边几乎全是这些同名词条对，属于定义重复造成的伪边，需再按名称合并。",
        "",
        "## 5. 按月共现网络的规模估算",
        "",
        "网络定义：节点=Meme 词条；边=同一记录中共同出现的两个词条；边权=共同出现的记录数。主分析月份为 11 个完整月。严格口径剔除单字词形命中及单字词形词条；“同名合并”口径在严格口径基础上再把 11 组同名词条合并为同一节点。",
        "",
        f"- 11 个月合并后，原始口径约 **{int(o_raw['节点数'])} 个节点、{int(o_raw['边数'])} 条边、{int(o_raw['边权重合计'])} 次共现**；严格口径约 **{int(o_strict['节点数'])} 个节点、{int(o_strict['边数'])} 条边、{int(o_strict['边权重合计'])} 次共现**；同名合并后约 **{int(o_canon['节点数'])} 个节点、{int(o_canon['边数'])} 条边、{int(o_canon['边权重合计'])} 次共现**。",
        f"- 严格口径下，逐月节点数中位数 {s_strict['节点数'].median():.0f}，边数中位数 {s_strict['边数'].median():.0f}，月度网络密度中位数 {s_strict['网络密度'].median():.3f}；合并 11 个月后的高密度是累积效应，不能解释为每月都高度连通。",
        f"- 严格口径 11 个月合计边中，共现 ≥2 次的有 {int(edge_dist[(edge_dist['口径']=='严格') & (edge_dist['权重阈值']==2)]['边数'].iloc[0]):,} 条，≥5 次 {int(edge_dist[(edge_dist['口径']=='严格') & (edge_dist['权重阈值']==5)]['边数'].iloc[0]):,} 条，≥10 次 {int(edge_dist[(edge_dist['口径']=='严格') & (edge_dist['权重阈值']==10)]['边数'].iloc[0]):,} 条；弱边占比高，正式分析应设最小共现阈值。",
        f"- 若以“节点≥20 且边≥20”为可分析门槛，严格口径有 **{eligible_months}/11** 个月达标。逐月规模见 `monthly_network_summary.csv`。",
        "",
        "| 月份 | 原始节点 | 原始边 | 严格节点 | 严格边 | 同名合并节点 | 同名合并边 | 严格最大边占比 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    raw = summary[summary["口径"] == "原始"].set_index("月份")
    canon = summary[summary["口径"] == "同名合并"].set_index("月份")
    for m in ANALYSIS_MONTHS:
        rr, ss, cc = raw.loc[m], s_strict[s_strict["月份"] == m].iloc[0], canon.loc[m]
        lines.append(
            f"| {m} | {int(rr['节点数'])} | {int(rr['边数'])} | {int(ss['节点数'])} | "
            f"{int(ss['边数'])} | {int(cc['节点数'])} | {int(cc['边数'])} | {ss['最大边占比']:.1%} |"
        )
    lines += [
        "",
        "最强共现边见 `top_cooccurrence_edges.csv`；严格口径的前若干名多为同名词条对，正式解释前应先按“同名合并”口径过滤。共现只表示“同条记录出现”，不等于语义相似或因果传播。",
        "",
        "## 6. 可行性与限制",
        "",
        "1. **可行**：源 ID 唯一、命中表以 `record_id` 关联、每条记录可对应多个 Meme，具备建网的数据结构。",
        "2. **记录不等于帖子**：库中混合主帖与评论；直接建网得到的是“记录共现网络”，若要“帖子共现网络”必须按 `post_id` / `parent_id` 聚合。",
        "3. **误命中必须处理**：单字词形会制造高权重伪边，尤其“给/米/寄/唐”等字面用法；同名词条（如两组“抽象”）还会制造定义重复伪边。",
        "4. **采样偏差仍在**：月度记录量相差约 3.4 倍、月末集中采样，边权会受采样结构影响；应使用每千样本率或按天均衡重采样做稳健性检查。",
        "5. **时间边界**：观察窗左截断，早期共现关系可能缺失；不能把窗内网络当作完整传播网络。",
        "",
        "## 7. 文件索引",
        "",
        "- `feasibility_check.py`：可复现脚本（只读）",
        "- `record_identity_check.csv`：唯一标识、重复文本、评论-主帖关联汇总",
        "- `post_meme_distribution.csv`、`meme_count_histogram.csv`：命中词条数统计与分布",
        "- `false_positive_check.csv`、`false_positive_terms.csv`：误命中汇总与高频词形",
        "- `monthly_network_summary.csv`、`overall_network_summary.csv`、`edge_weight_distribution.csv`：网络规模与边权分布",
        "- `top_cooccurrence_edges.csv`、`meme_node_list.csv`：边与节点清单",
        "- `net_fig1_meme_count_dist.png`、`net_fig2_monthly_scale.png`：分布与规模图",
        "",
    ]
    (OUT / "共现网络可行性报告.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    rec, hits, names, single_memes = load_data()
    rec = add_month(rec)

    ident = identity_checks(rec, hits)
    pd.DataFrame([{"指标": k, "数值": v} for k, v in ident.items()]).to_csv(
        OUT / "record_identity_check.csv", index=False, encoding="utf-8-sig"
    )

    rh = hits.merge(
        rec[["id", "kind", "platform", "month", "batch"]],
        left_on="record_id", right_on="id", how="left"
    )
    hist_all, stat_all = distribution_table(rh, "全部记录（主帖+评论）")
    hist_post, stat_post = distribution_table(rh[rh["kind"] == "post"], "仅主帖")
    pd.concat([hist_all, hist_post], ignore_index=True).to_csv(
        OUT / "meme_count_histogram.csv", index=False, encoding="utf-8-sig"
    )
    dist_stats = [stat_all, stat_post]
    pd.DataFrame(dist_stats).to_csv(
        OUT / "post_meme_distribution.csv", index=False, encoding="utf-8-sig"
    )

    fp_terms, fp_stats = false_positive_checks(hits, single_memes, names)
    pd.DataFrame([{"指标": k, "数值": v} for k, v in fp_stats.items()]).to_csv(
        OUT / "false_positive_check.csv", index=False, encoding="utf-8-sig"
    )
    fp_terms.to_csv(OUT / "false_positive_terms.csv", index=False, encoding="utf-8-sig")

    summary, overall, top_edges, node_list, edge_dist = network_summary(rec, hits, names)
    summary.to_csv(OUT / "monthly_network_summary.csv", index=False, encoding="utf-8-sig")
    overall.to_csv(OUT / "overall_network_summary.csv", index=False, encoding="utf-8-sig")
    top_edges.to_csv(OUT / "top_cooccurrence_edges.csv", index=False, encoding="utf-8-sig")
    node_list.to_csv(OUT / "meme_node_list.csv", index=False, encoding="utf-8-sig")
    edge_dist.to_csv(OUT / "edge_weight_distribution.csv", index=False, encoding="utf-8-sig")

    strict = summary[summary["口径"] == "严格"]
    eligible_months = int(((strict["节点数"] >= 20) & (strict["边数"] >= 20)).sum())
    make_charts(pd.concat([hist_all, hist_post], ignore_index=True), summary)
    write_report(ident, dist_stats, fp_stats, summary, overall, top_edges, edge_dist, eligible_months)

    print("共现网络可行性审查完成")
    print(f"记录 {ident['records']:,}，有命中 {ident['records_with_hits']:,}")
    print(f"平均不同词条数 {stat_all['平均每帖不同词条数']}，>=2 词条 {stat_all['>=2词条记录数']:,}")
    print(overall.to_string(index=False))
    print(f"严格口径可分析月份 {eligible_months}/11")


if __name__ == "__main__":
    main()
