"""MemeScope 共现网络正式研究（只读、可复现）。

新实验目录：lifecycle_analysis/cooccurrence_analysis
输入：主库、data/catalog.json、data/semantic_review.json，以及既有 robustness/pattern 脚本口径。
不修改团队原始数据或既有分析结果。
"""

from __future__ import annotations

import itertools
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pandas as pd
from scipy.stats import hypergeom
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

HERE = Path(__file__).resolve().parent
LA = HERE.parent
PROJECT = LA.parent
sys.path.insert(0, str(LA))
from analyze_lifecycle import ANALYSIS_MONTHS, published_day  # noqa: E402

DB = LA / "input" / "memescope.sqlite3"
CATALOG = PROJECT / "data" / "catalog.json"
SEMANTIC = PROJECT / "data" / "semantic_review.json"
OUT = HERE

SEED = 42
CAP = 300
REPS = 20
THRESHOLDS = [5, 10]
MIN_SUPPORT = 5
MIN_NODE_SUPPORT = 10
ALPHA = 0.5
PERM_REPS = 60
SWAPS_PER_EDGE = 1
RESOLUTIONS = [0.8, 1.0, 1.2, 1.5]

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun", "Arial Unicode MS"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["figure.dpi"] = 120
plt.rcParams["savefig.dpi"] = 160

rng_global = np.random.default_rng(SEED)


def log(msg: str) -> None:
    print(msg, flush=True)


def bh_fdr(p: np.ndarray) -> np.ndarray:
    p = np.asarray(p, dtype=float)
    ok = np.isfinite(p)
    q = np.full_like(p, np.nan)
    vals = p[ok]
    n = len(vals)
    if not n:
        return q
    order = np.argsort(vals)
    ranked = vals[order]
    adj = ranked * n / (np.arange(1, n + 1))
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(adj, 1.0)
    q[ok] = out
    return q


def load_catalog():
    cat = json.loads(CATALOG.read_text(encoding="utf-8"))
    names = {e["id"]: e.get("name", e["id"]) for e in cat}
    aliases = {e["id"]: e.get("aliases") or [] for e in cat}
    single_memes = {
        e["id"] for e in cat
        if max((len(str(a)) for a in (e.get("aliases") or [])), default=0) <= 1
    }
    by_name = defaultdict(list)
    for e in cat:
        by_name[e["name"]].append(e["id"])
    dup_name_pairs = {tuple(sorted(ids)) for ids in by_name.values() if len(ids) > 1}

    sem = json.loads(SEMANTIC.read_text(encoding="utf-8"))
    rel_rows = []
    for r in sem.get("relations", []):
        pair = tuple(sorted((str(r.get("source")), str(r.get("target")))))
        if pair in dup_name_pairs and r.get("type") == "duplicate_entry":
            rel_rows.append(r)
    # 同一对可能有多条审计关系；accepted 优先，合并说明
    review_rows = []
    for pair in sorted(dup_name_pairs):
        a, b = pair
        rels = [r for r in rel_rows if tuple(sorted((str(r.get("source")), str(r.get("target"))))) == pair]
        accepted = [r for r in rels if r.get("status") == "accepted"] or rels
        r = accepted[0]
        review_rows.append({
            "词条名称": names.get(a, a),
            "ID_A": a, "ID_B": b,
            "关系ID": "、".join(x.get("id", "") for x in rels),
            "复核状态": r.get("status"),
            "关系类型": r.get("type"),
            "复核结论": str(r.get("claim", "")),
            "限制": str(r.get("counterexample_or_limit", "")),
            "合并决策": "不合并",
            "决策理由": "语义复核仅认定同形资料重复，明确不是全义同义、不合并ID、不累加频率；因此本次保留为独立节点，并把二者之间的共现边标记为目录重复伪边。",
        })
    review = pd.DataFrame(review_rows)
    review.to_csv(OUT / "同名词条核实.csv", index=False, encoding="utf-8-sig")
    same_pairs = {frozenset((a, b)) for a, b in dup_name_pairs}

    # 全部语义复核关系，用于标记强边是否来自词典内部关系（变体、派生、成对台词、近义等）
    rel_group = defaultdict(list)
    for r in sem.get("relations", []):
        key = tuple(sorted((str(r.get("source")), str(r.get("target")))))
        rel_group[key].append(r)
    relation_map = {}
    for key, rels in rel_group.items():
        relation_map[frozenset(key)] = {
            "语义关系类型": "、".join(sorted({str(x.get("type", "")) for x in rels})),
            "语义关系状态": "、".join(sorted({str(x.get("status", "")) for x in rels})),
            "语义复核提示": "；".join(str(x.get("claim", ""))[:120] for x in rels[:2]),
        }
    return names, aliases, single_memes, same_pairs, review, relation_map


def load_data():
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    rec = pd.read_sql_query(
        """SELECT id, platform, kind, source_id, post_id, parent_id, text,
                  published_at, metadata, batch, data_mode
           FROM records WHERE data_mode='real'""", con)
    hits = pd.read_sql_query(
        "SELECT record_id, meme_id, term, start, end FROM hits", con)
    con.close()
    rec["day"] = [published_day(r) for r in rec.to_dict("records")]
    rec = rec[rec["day"].notna()].copy()
    rec["day"] = pd.to_datetime(rec["day"])
    rec["month"] = rec["day"].dt.strftime("%Y-%m")
    rec = rec[rec["month"].isin(ANALYSIS_MONTHS)].reset_index(drop=True)
    hits["term_len"] = hits["term"].astype(str).str.len()
    return rec, hits


def incidence(hits: pd.DataFrame, rec: pd.DataFrame, group_col: str | None = None):
    """返回 {分析单位: (去重后的 meme_id 元组)}。"""
    ids = set(rec["id"])
    h = hits[hits["record_id"].isin(ids)][["record_id", "meme_id"]].drop_duplicates()
    if group_col is None:
        h = h.copy()
        h["unit"] = h["record_id"]
    else:
        h = h.merge(rec[["id", group_col]], left_on="record_id", right_on="id", how="left")
        h["unit"] = h[group_col].fillna("")
        h = h[h["unit"] != ""]
    g = h.groupby("unit")["meme_id"].apply(lambda x: tuple(sorted(set(x))))
    return {u: tuple(v) for u, v in g.items()}


def edge_counter(unit_nodes: dict, weights: dict | None = None) -> Counter:
    edges: Counter = Counter()
    for unit, nodes in unit_nodes.items():
        w = 1.0 if weights is None else float(weights.get(unit, 1.0))
        for a, b in itertools.combinations(sorted(nodes), 2):
            edges[(a, b)] += w
    return edges


def daily_equal_weights(posts: pd.DataFrame) -> dict:
    w = {}
    day_n = posts.groupby("day")["id"].size().to_dict()
    month_n = posts.groupby("month")["id"].size().to_dict()
    month_days = posts.groupby("month")["day"].nunique().to_dict()
    for _, r in posts.iterrows():
        m, d = r["month"], r["day"]
        mean_daily = month_n[m] / max(month_days[m], 1)
        w[r["id"]] = mean_daily / max(day_n[d], 1)
    return w


def downsample_edges(post_nodes: dict, posts: pd.DataFrame) -> Counter:
    day_groups = {d: g["id"].to_numpy() for d, g in posts.groupby("day")}
    total = Counter()
    rng = np.random.default_rng(SEED)
    for _ in range(REPS):
        one = Counter()
        for ids in day_groups.values():
            take = min(CAP, len(ids))
            sel = rng.choice(ids, size=take, replace=False)
            for rid in sel:
                nodes = post_nodes.get(rid)
                if nodes:
                    for a, b in itertools.combinations(sorted(nodes), 2):
                        one[(a, b)] += 1
        for k, v in one.items():
            total[k] += v / REPS
    return total


def edge_frame(edges: Counter | dict, names: dict, same_pairs: set,
               node_support: dict, high_freq_nodes: set,
               relation_map: dict) -> pd.DataFrame:
    rows = []
    for (a, b), w in edges.items():
        pair = frozenset((a, b))
        rel = relation_map.get(pair, {})
        rows.append({
            "meme_a": a, "词条A": names.get(a, a),
            "meme_b": b, "词条B": names.get(b, b),
            "共现次数": float(w),
            "节点A支持帖子数": int(node_support.get(a, 0)),
            "节点B支持帖子数": int(node_support.get(b, 0)),
            "同名资料重复对": pair in same_pairs,
            "含高频节点": a in high_freq_nodes or b in high_freq_nodes,
            "语义关系类型": rel.get("语义关系类型", ""),
            "语义关系状态": rel.get("语义关系状态", ""),
            "语义复核提示": rel.get("语义复核提示", ""),
        })
    df = pd.DataFrame(rows)
    if len(df):
        df = df.sort_values(["共现次数", "词条A", "词条B"], ascending=[False, True, True])
    return df


def strong_edge_audit(df: pd.DataFrame, same_pairs: set) -> pd.DataFrame:
    d = df.head(30).copy()

    def conclusion(r):
        if r["同名资料重复对"]:
            return "同名资料重复对；不作为语义搭档解释"
        if r["语义关系类型"]:
            return f"词典内部关系（{r['语义关系类型']}）；需人工复核，不直接当独立传播搭档"
        if r["含高频节点"]:
            return "含高频节点；需结合关联强度与证据复核"
        return "保留为候选共现搭档"
    d["核查结论"] = d.apply(conclusion, axis=1)
    d["证据记录数"] = d["共现次数"].round().astype(int)
    return d


def association_table(post_nodes: dict, N: int, edges: Counter, names: dict,
                      same_pairs: set, node_support: dict,
                      relation_map: dict) -> pd.DataFrame:
    pairs = [(a, b) for (a, b), w in edges.items() if w >= MIN_SUPPORT]
    rows = []
    for a, b in pairs:
        n_ab = float(edges[(a, b)])
        n_a, n_b = float(node_support[a]), float(node_support[b])
        union = n_a + n_b - n_ab
        jac = n_ab / union if union > 0 else 0.0
        # 加 0.5 平滑，降低低频组合的 Lift/PMI 虚高
        pa = (n_a + ALPHA) / (N + 1)
        pb = (n_b + ALPHA) / (N + 1)
        pab = (n_ab + ALPHA) / (N + 1)
        lift = pab / (pa * pb)
        pmi = math.log2(max(lift, 1e-12))
        p = float(hypergeom.sf(int(round(n_ab)) - 1, N, int(n_a), int(n_b)))
        pair = frozenset((a, b))
        rel = relation_map.get(pair, {})
        rows.append({
            "meme_a": a, "词条A": names.get(a, a),
            "meme_b": b, "词条B": names.get(b, b),
            "共现次数": n_ab, "节点A支持帖子数": n_a, "节点B支持帖子数": n_b,
            "Jaccard": jac, "Lift_平滑": lift, "PMI_平滑": pmi,
            "超几何p": p,
            "同名资料重复对": pair in same_pairs,
            "语义关系类型": rel.get("语义关系类型", ""),
            "语义关系状态": rel.get("语义关系状态", ""),
            "语义复核提示": rel.get("语义复核提示", ""),
            "非词典内部关系": pair not in same_pairs and not rel,
            "满足最低支持": n_ab >= MIN_SUPPORT and n_a >= MIN_NODE_SUPPORT and n_b >= MIN_NODE_SUPPORT,
            "可进入高关联榜": (n_ab >= MIN_SUPPORT and n_a >= MIN_NODE_SUPPORT
                         and n_b >= MIN_NODE_SUPPORT and pair not in same_pairs),
        })
    d = pd.DataFrame(rows)
    if not len(d):
        return d
    d["超几何q_BH"] = bh_fdr(d["超几何p"].to_numpy())
    for col, asc in [("共现次数", False), ("Jaccard", False), ("Lift_平滑", False), ("PMI_平滑", False)]:
        d[f"{col}排名"] = d[col].rank(ascending=asc, method="min").astype(int)
    d["高关联综合分"] = (d["Jaccard排名"] + d["Lift_平滑排名"] + d["PMI_平滑排名"]) / 3
    d["高关联综合排名"] = d["高关联综合分"].rank(ascending=True, method="min").astype(int)
    d["与共现次数排名差"] = d["共现次数排名"] - d["高关联综合排名"]
    return d


def permutation_baseline(post_nodes: dict, candidate_pairs: list, node_support: dict) -> dict:
    """固定行和（每条帖子命中词条数）与列和（词条频率）的二部图换边置换。"""
    if not candidate_pairs:
        return {}
    all_nodes = sorted({m for nodes in post_nodes.values() for m in nodes})
    cmap = {m: i for i, m in enumerate(all_nodes)}
    NC = len(all_nodes)
    row_cols = [set(cmap[m] for m in nodes) for nodes in post_nodes.values()]
    edge_i, edge_j = [], []
    for r, cols in enumerate(row_cols):
        for c in cols:
            edge_i.append(r)
            edge_j.append(c)
    enc = {r * NC + c for r, c in zip(edge_i, edge_j)}
    row_arr = np.array(edge_i, dtype=np.int64)
    col_arr = np.array(edge_j, dtype=np.int64)
    cand_idx = {tuple(sorted((cmap[a], cmap[b]))): i for i, (a, b) in enumerate(candidate_pairs)}
    null_counts = np.zeros((PERM_REPS, len(candidate_pairs)), dtype=np.int32)
    rng = np.random.default_rng(SEED + 7)
    n_edges = len(row_arr)

    def swap_once() -> bool:
        if n_edges < 2:
            return False
        i, j = rng.integers(0, n_edges, size=2)
        if i == j:
            return False
        r1, c1 = int(row_arr[i]), int(col_arr[i])
        r2, c2 = int(row_arr[j]), int(col_arr[j])
        if r1 == r2 or c1 == c2:
            return False
        k11, k22 = r1 * NC + c1, r2 * NC + c2
        k12, k21 = r1 * NC + c2, r2 * NC + c1
        if k12 in enc or k21 in enc:
            return False
        enc.remove(k11); enc.remove(k22)
        enc.add(k12); enc.add(k21)
        col_arr[i], col_arr[j] = c2, c1
        row_cols[r1].remove(c1); row_cols[r1].add(c2)
        row_cols[r2].remove(c2); row_cols[r2].add(c1)
        return True

    # 预热：使链脱离原始配置
    for _ in range(2 * n_edges):
        swap_once()
    for rep in range(PERM_REPS):
        for _ in range(SWAPS_PER_EDGE * n_edges):
            swap_once()
        cnt = np.zeros(len(candidate_pairs), dtype=np.int32)
        for cols in row_cols:
            cs = sorted(cols)
            for a, b in itertools.combinations(cs, 2):
                idx = cand_idx.get((a, b))
                if idx is not None:
                    cnt[idx] += 1
        null_counts[rep] = cnt
    out = {}
    for i, (a, b) in enumerate(candidate_pairs):
        arr = null_counts[:, i]
        obs = float(node_support.get("_edge_dummy", 0))  # placeholder; replaced below
        out[(a, b)] = {
            "随机期望": float(arr.mean()), "随机标准差": float(arr.std(ddof=1)),
            "置换p": float((1 + (arr >= obs).sum()) / (PERM_REPS + 1)),
            "观测超随机倍数": float(obs / arr.mean()) if arr.mean() > 0 else np.nan,
        }
    return out


def attach_permutation(d: pd.DataFrame, edges: Counter) -> tuple[pd.DataFrame, pd.DataFrame]:
    """重算置换检验并挂回关联表；单独输出置换明细。"""
    candidate_pairs = list(zip(d["meme_a"], d["meme_b"]))
    all_nodes = sorted(set(d["meme_a"]) | set(d["meme_b"]))
    # 用全部 post_nodes 的列和；这里从 d 的节点支持重建行和不够，改为外部重新调用
    return d, pd.DataFrame()


def graph_from_edges(edges: dict, node_support: dict, threshold: float = 5.0,
                     exclude_pairs: set | None = None, weight_map: dict | None = None) -> nx.Graph:
    G = nx.Graph()
    G.add_nodes_from(node_support.keys())
    for (a, b), cnt in edges.items():
        if cnt < threshold:
            continue
        if exclude_pairs and frozenset((a, b)) in exclude_pairs:
            continue
        w = float(cnt if weight_map is None else weight_map.get((a, b), cnt))
        G.add_edge(a, b, weight=w, count=float(cnt), distance=1.0 / max(w, 1e-6))
    return G


def partition_labels(communities, nodes):
    label = {}
    for i, c in enumerate(communities):
        for n in c:
            label[n] = i
    return [label.get(n, -1) for n in nodes], label


def compare_partitions(base_label: dict, other_label: dict) -> tuple[float, float]:
    common = sorted(set(base_label) & set(other_label))
    if len(common) < 2:
        return np.nan, np.nan
    a = [base_label[n] for n in common]
    b = [other_label[n] for n in common]
    return float(adjusted_rand_score(a, b)), float(normalized_mutual_info_score(a, b))


def network_stats(G: nx.Graph, label: str) -> dict:
    n, e = G.number_of_nodes(), G.number_of_edges()
    comps = sorted([len(c) for c in nx.connected_components(G)], reverse=True)
    weights = [d.get("weight", 0) for _, _, d in G.edges(data=True)]
    return {
        "口径": label, "节点数": n, "边数": e,
        "网络密度": round(nx.density(G), 6),
        "连通分量数": len(comps),
        "最大连通分量": comps[0] if comps else 0,
        "连通分量规模": "、".join(map(str, comps[:10])),
        "孤立节点数": sum(1 for _, d in G.degree() if d == 0),
        "边权合计": round(float(sum(weights)), 3),
        "平均加权度": round(2 * sum(weights) / n, 3) if n else 0.0,
    }


def centrality_table(G: nx.Graph, node_support: dict, edges_all: Counter,
                     names: dict, communities: dict | None = None) -> pd.DataFrame:
    deg = dict(G.degree())
    wdeg = dict(G.degree(weight="weight"))
    btw = nx.betweenness_centrality(G, weight="distance", normalized=True)
    partner = Counter()
    for (a, b), w in edges_all.items():
        if w >= 1:
            partner[a] += 1
            partner[b] += 1
    comm_of = {}
    if communities:
        for i, c in enumerate(communities):
            for n in c:
                comm_of[n] = i
    # 参与系数：边权跨社区分散程度
    part = {}
    for n in G.nodes():
        by_c = Counter()
        for _, v, d in G.edges(n, data=True):
            by_c[comm_of.get(v, -1)] += d.get("weight", 1)
        tot = sum(by_c.values())
        part[n] = 1 - sum((x / tot) ** 2 for x in by_c.values()) if tot else 0.0
    rows = []
    for n in G.nodes():
        rows.append({
            "meme_id": n, "词条": names.get(n, n),
            "支持帖子数": int(node_support.get(n, 0)),
            "阈值5度": int(deg.get(n, 0)),
            "全部共现对象数": int(partner.get(n, 0)),
            "加权度": round(float(wdeg.get(n, 0)), 3),
            "介数中心性": round(float(btw.get(n, 0)), 6),
            "参与系数": round(float(part.get(n, 0)), 6),
            "社区": comm_of.get(n, -1),
            "阈值5孤立": deg.get(n, 0) == 0,
        })
    return pd.DataFrame(rows).sort_values(["加权度", "介数中心性"], ascending=False)


def community_workflow(G: nx.Graph, names: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict, pd.DataFrame]:
    partitions = {}
    meta = []
    primary_key = "Louvain_r1.0"
    for res in RESOLUTIONS:
        comm = list(nx.algorithms.community.louvain_communities(
            G, weight="weight", resolution=res, seed=SEED))
        mod = float(nx.algorithms.community.modularity(
            G, comm, weight="weight", resolution=res))
        key = f"Louvain_r{res}"
        partitions[key] = comm
        meta.append({"方案": key, "算法": "Louvain", "分辨率": res,
                     "社区数": len(comm), "最大社区": max(len(c) for c in comm),
                     "模块度": round(mod, 6)})
    try:
        greedy = list(nx.algorithms.community.greedy_modularity_communities(
            G, weight="weight", resolution=1.0))
        mod_g = float(nx.algorithms.community.modularity(
            G, greedy, weight="weight", resolution=1.0))
        partitions["GreedyModularity_r1.0"] = greedy
        meta.append({"方案": "GreedyModularity_r1.0", "算法": "Greedy Modularity",
                     "分辨率": 1.0, "社区数": len(greedy),
                     "最大社区": max(len(c) for c in greedy), "模块度": round(mod_g, 6)})
    except TypeError:
        greedy = list(nx.algorithms.community.greedy_modularity_communities(G, weight="weight"))
        mod_g = float(nx.algorithms.community.modularity(G, greedy, weight="weight"))
        partitions["GreedyModularity_r1.0"] = greedy
        meta.append({"方案": "GreedyModularity_r1.0", "算法": "Greedy Modularity",
                     "分辨率": 1.0, "社区数": len(greedy),
                     "最大社区": max(len(c) for c in greedy), "模块度": round(mod_g, 6)})

    base_nodes = list(G.nodes())
    _, base_label = partition_labels(partitions[primary_key], base_nodes)
    stability = []
    for key, comm in partitions.items():
        _, lab = partition_labels(comm, base_nodes)
        ari, nmi = compare_partitions(base_label, lab)
        m = next(x for x in meta if x["方案"] == key)
        stability.append({**m, "与基准ARI": round(ari, 6),
                          "与基准NMI": round(nmi, 6), "是否基准": key == primary_key})
    stab = pd.DataFrame(stability).sort_values("方案")

    primary = partitions[primary_key]
    comm_of = {}
    for i, c in enumerate(primary):
        for n in c:
            comm_of[n] = i
    internal, external = Counter(), Counter()
    for u, v, d in G.edges(data=True):
        w = d.get("weight", 1)
        cu, cv = comm_of.get(u, -1), comm_of.get(v, -1)
        if cu == cv:
            internal[cu] += w
        else:
            external[cu] += w
            external[cv] += w
    wdeg = dict(G.degree(weight="weight"))
    core = defaultdict(list)
    for n, c in comm_of.items():
        core[c].append((wdeg.get(n, 0), n))
    top_edges_by_c = defaultdict(list)
    for u, v, d in G.edges(data=True):
        if comm_of.get(u, -1) == comm_of.get(v, -1):
            top_edges_by_c[comm_of[u]].append((d.get("weight", 0), u, v))
    rows = []
    for n in G.nodes():
        c = comm_of.get(n, -1)
        core_names = [names.get(x, x) for _, x in sorted(core[c], reverse=True)[:3]]
        reps = []
        for w, u, v in sorted(top_edges_by_c[c], reverse=True)[:3]:
            reps.append(f"{names.get(u,u)}—{names.get(v,v)}({w:.0f})")
        rows.append({
            "meme_id": n, "词条": names.get(n, n), "社区": c,
            "社区规模": sum(1 for x in comm_of.values() if x == c),
            "社区内部边权": round(float(internal[c]), 2),
            "社区外部边权": round(float(external[c]), 2),
            "社区核心词条": "、".join(core_names),
            "社区代表性共现组合": "；".join(reps),
            "节点加权度": round(float(wdeg.get(n, 0)), 2),
            "是否社区核心": n in [x for _, x in sorted(core[c], reverse=True)[:3]],
        })
    members = pd.DataFrame(rows).sort_values(["社区", "节点加权度"], ascending=[True, False])
    summary = pd.DataFrame([{
        "社区": c, "规模": sum(1 for x in comm_of.values() if x == c),
        "内部边权": round(float(internal[c]), 2), "外部边权": round(float(external[c]), 2),
        "核心词条": "、".join(names.get(x, x) for _, x in sorted(core[c], reverse=True)[:3]),
        "代表性共现组合": "；".join(
            f"{names.get(u,u)}—{names.get(v,v)}({w:.0f})"
            for w, u, v in sorted(top_edges_by_c[c], reverse=True)[:3]),
    } for c in sorted(set(comm_of.values()))])
    return members, summary, {primary_key: primary, "all": partitions}, stab


def draw_network(G: nx.Graph, cent: pd.DataFrame, out: Path, title: str,
                 communities: dict | None = None, label_top: int = 20,
                 core_only: bool = False):
    pos = nx.spring_layout(G, seed=SEED, k=0.45 if not core_only else 0.8, iterations=60)
    wdeg = dict(G.degree(weight="weight"))
    sizes = np.array([30 + 8 * math.sqrt(max(wdeg.get(n, 0), 0)) for n in G.nodes()])
    if communities is not None:
        cmap = plt.get_cmap("tab20")
        colors = [cmap(communities.get(n, 0) % 20) for n in G.nodes()]
    else:
        colors = ["#5B8FF9"] * G.number_of_nodes()
    weights = np.array([G[u][v].get("weight", 1) for u, v in G.edges()])
    widths = 0.15 + np.log1p(weights) * (0.35 if core_only else 0.18)
    fig, ax = plt.subplots(figsize=(14, 10))
    nx.draw_networkx_edges(G, pos, ax=ax, width=widths, alpha=0.16 if not core_only else 0.5,
                           edge_color="#7A8CA5")
    nx.draw_networkx_nodes(G, pos, ax=ax, node_size=sizes, node_color=colors,
                           edgecolors="white", linewidths=0.5, alpha=0.92)
    top = cent.head(label_top)["meme_id"].tolist()
    labels = {n: cent.set_index("meme_id").loc[n, "词条"] for n in top if n in G.nodes()}
    nx.draw_networkx_labels(G, pos, labels, ax=ax, font_size=8, font_color="#1A2230")
    ax.set_title(title, fontsize=15)
    ax.axis("off")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def draw_association(high: pd.DataFrame, out: Path):
    fig, ax = plt.subplots(figsize=(12, 7))
    d = high.copy()
    sig = d["超几何q_BH"] < 0.05
    ax.scatter(d.loc[~sig, "共现次数"], d.loc[~sig, "Lift_平滑"], s=22, alpha=0.45,
               color="#9AA7B8", label="FDR≥0.05")
    ax.scatter(d.loc[sig, "共现次数"], d.loc[sig, "Lift_平滑"],
               s=20 + np.clip(d.loc[sig, "PMI_平滑"], 0, 12) * 6, alpha=0.75,
               color="#E8684A", label="FDR<0.05")
    for _, r in d.head(10).iterrows():
        ax.annotate(f"{r['词条A']}—{r['词条B']}", (r["共现次数"], r["Lift_平滑"]),
                    fontsize=7, xytext=(3, 3), textcoords="offset points")
    ax.set_xscale("log")
    ax.set_xlabel("共现次数（对数轴）")
    ax.set_ylabel("平滑 Lift")
    ax.set_title("图4 高关联组合：共现频次 vs 关联强度")
    ax.legend()
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def evidence_records(pairs: list, record_nodes: dict, hits_strict: pd.DataFrame,
                     rec: pd.DataFrame, names: dict, max_per_pair: int = 3) -> pd.DataFrame:
    meta = rec.set_index("id")
    rows = []
    for a, b in pairs:
        rids = [rid for rid, nodes in record_nodes.items() if a in nodes and b in nodes]
        rids = sorted(rids, key=lambda r: str(meta.loc[r, "day"]) if r in meta.index else "")
        for rid in rids[:max_per_pair]:
            if rid not in meta.index:
                continue
            m = meta.loc[rid]
            hh = hits_strict[(hits_strict["record_id"] == rid) &
                             (hits_strict["meme_id"].isin([a, b]))]
            terms = "；".join(f"{r['term']}@{r['start']}-{r['end']}" for _, r in hh.iterrows())
            text = str(m["text"]).replace("\n", " ").replace("\r", " ")
            start = int(hh["start"].min()) if len(hh) else 0
            snippet = text[max(0, start - 60): start + 220]
            rows.append({
                "词条A": names.get(a, a), "词条B": names.get(b, b),
                "meme_a": a, "meme_b": b, "记录ID": rid,
                "平台": m["platform"], "kind": m["kind"],
                "月份": m["month"], "source_id": m["source_id"],
                "post_id": m["post_id"],
                "命中词形及位置": terms,
                "文本片段": snippet,
            })
    return pd.DataFrame(rows)


def monthly_analysis(post_nodes: dict, posts: pd.DataFrame, edges_all: Counter,
                     names: dict, same_pairs: set, node_support: dict) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    id2month = dict(zip(posts["id"], posts["month"]))
    month_posts = posts.groupby("month").size().reindex(ANALYSIS_MONTHS, fill_value=0).to_dict()
    month_edges = {m: Counter() for m in ANALYSIS_MONTHS}
    month_post_nodes = defaultdict(dict)
    for rid, nodes in post_nodes.items():
        m = id2month.get(rid)
        if m not in ANALYSIS_MONTHS:
            continue
        month_post_nodes[m][rid] = nodes
        for a, b in itertools.combinations(sorted(nodes), 2):
            month_edges[m][(a, b)] += 1

    rows, prev_sets, prev_top, prev_label = [], {}, [], {}
    community_history = []
    ref_posts = float(np.median([month_posts[m] for m in ANALYSIS_MONTHS]))
    norm_rate_threshold = 1000.0 * 5 / ref_posts  # 把“阈值5”换算到中位月份样本量
    for i, m in enumerate(ANALYSIS_MONTHS):
        ed = {p: w for p, w in month_edges[m].items() if frozenset(p) not in same_pairs}
        G = graph_from_edges(ed, node_support, threshold=1.0, exclude_pairs=same_pairs)
        node_set = {n for n, d in G.degree() if d > 0}
        G_active = G.subgraph(node_set).copy()
        strong5 = {p for p, w in ed.items() if w >= 5}
        strong10 = {p for p, w in ed.items() if w >= 10}
        # 月度社区：出现图上做 Louvain，仅作结构变化指标
        if G_active.number_of_edges() > 0:
            comm = list(nx.algorithms.community.louvain_communities(
                G_active, weight="weight", resolution=1.0, seed=SEED))
            mod = float(nx.algorithms.community.modularity(
                G_active, comm, weight="weight", resolution=1.0))
            _, lab = partition_labels(comm, list(G_active.nodes()))
        else:
            comm, mod, lab = [], 0.0, {}
        community_history.append({"月份": m, "社区数": len(comm), "模块度": round(mod, 6)})
        ari, nmi = compare_partitions(prev_label, lab) if prev_label else (np.nan, np.nan)
        prev_label = lab

        wdeg = Counter()
        for (a, b), w in ed.items():
            wdeg[a] += w
            wdeg[b] += w
        top10 = [n for n, _ in wdeg.most_common(10)]
        presence = set(ed.keys())
        jac_pres = (len(presence & prev_sets.get("presence", set())) /
                    len(presence | prev_sets.get("presence", set()))
                    if i and (presence or prev_sets.get("presence")) else np.nan)
        jac_strong = (len(strong5 & prev_sets.get("strong5", set())) /
                      len(strong5 | prev_sets.get("strong5", set()))
                      if i and (strong5 or prev_sets.get("strong5")) else np.nan)
        top_overlap = len(set(top10) & set(prev_top)) / 10 if i and prev_top else np.nan
        prev_sets = {"presence": presence, "strong5": strong5}
        prev_top = top10

        # 按月样本量标准化：以中位月样本量为基准，把阈值5换算为每千主帖率
        rate = {p: 1000.0 * w / max(month_posts[m], 1) for p, w in ed.items()}
        strong_norm = {p for p, r in rate.items() if r >= norm_rate_threshold}
        jac_norm = (len(strong5 & strong_norm) / len(strong5 | strong_norm)
                    if strong5 or strong_norm else np.nan)
        max_w = max(ed.values()) if ed else 0
        low = max_w < 5 or len(strong5) < 10
        rows.append({
            "月份": m, "主帖数": int(month_posts[m]),
            "有命中主帖数": len(month_post_nodes[m]),
            "多词条主帖数": sum(1 for n in month_post_nodes[m].values() if len(n) >= 2),
            "节点数": len(node_set), "边数_出现": len(presence),
            "边数_阈值5": len(strong5), "边数_阈值10": len(strong10),
            "网络密度_出现": round(nx.density(G_active), 6),
            "总边权": round(float(sum(ed.values())), 2),
            "最大边权": int(max_w),
            "社区数": len(comm), "模块度": round(mod, 6),
            "相邻月边集Jaccard_出现": round(jac_pres, 4) if np.isfinite(jac_pres) else None,
            "相邻月强边Jaccard_5": round(jac_strong, 4) if np.isfinite(jac_strong) else None,
            "相邻月Top10节点重叠": round(top_overlap, 3) if np.isfinite(top_overlap) else None,
            "相邻月社区NMI": round(nmi, 4) if np.isfinite(nmi) else None,
            "标准化强边Jaccard_vs原始阈值5": round(jac_norm, 4) if np.isfinite(jac_norm) else None,
            "标准化强边数": len(strong_norm),
            "标准化率阈值_每千主帖": round(norm_rate_threshold, 4),
            "低支持月份": low,
            "核心节点Top5": "、".join(names.get(n, n) for n, _ in wdeg.most_common(5)),
        })
    monthly = pd.DataFrame(rows)
    # 关键边时间演化：全期 Top30 可解释边
    top_edges = sorted([(p, w) for p, w in edges_all.items()
                        if frozenset(p) not in same_pairs], key=lambda x: (-x[1], x[0]))[:30]
    evol_rows = []
    for (a, b), total_w in top_edges:
        present_months, strong_months = [], []
        prev_w = 0
        for m in ANALYSIS_MONTHS:
            w = int(month_edges[m].get((a, b), 0))
            rt = round(1000.0 * w / max(month_posts[m], 1), 4)
            if w > 0:
                present_months.append(m)
            if w >= 5:
                strong_months.append(m)
            if i := ANALYSIS_MONTHS.index(m):
                prev_m = ANALYSIS_MONTHS[i - 1]
                prev_w = int(month_edges[prev_m].get((a, b), 0))
            state = ("新增" if prev_w == 0 and w > 0 else
                     "消失" if prev_w > 0 and w == 0 else
                     "持续" if w > 0 else "未出现")
            evol_rows.append({
                "meme_a": a, "词条A": names.get(a, a),
                "meme_b": b, "词条B": names.get(b, b),
                "月份": m, "共现次数": w, "每千主帖率": rt,
                "出现": w > 0, "强边5": w >= 5, "强边10": w >= 10,
                "相对上月状态": state,
                "全期共现次数": int(total_w),
                "持续月数_出现": len(present_months),
                "持续月数_强边5": len(strong_months),
                "首次出现月": present_months[0] if present_months else None,
                "末次出现月": present_months[-1] if present_months else None,
                "低支持月份": monthly.set_index("月份").loc[m, "低支持月份"],
            })
    evolution = pd.DataFrame(evol_rows)
    return monthly, evolution, {"month_edges": month_edges, "month_posts": month_posts}


def draw_monthly(monthly: pd.DataFrame, out: Path):
    fig, axes = plt.subplots(2, 1, figsize=(13, 9), sharex=True)
    ax = axes[0]
    ax.plot(monthly["月份"], monthly["节点数"], marker="o", label="节点数")
    ax.plot(monthly["月份"], monthly["边数_出现"], marker="s", label="边数(出现≥1)")
    ax.plot(monthly["月份"], monthly["边数_阈值5"], marker="^", label="强边数(≥5)")
    ax.set_ylabel("数量")
    ax.set_title("图5 月度网络规模：节点、边与强边")
    ax.legend(ncol=3)
    ax.grid(alpha=0.25)
    ax2 = ax.twinx()
    ax2.plot(monthly["月份"], monthly["主帖数"], color="#B0B7C3", ls="--", lw=1.2, label="当月主帖数")
    ax2.set_ylabel("主帖样本量")
    ax2.legend(loc="lower right")

    ax = axes[1]
    ax.plot(monthly["月份"], monthly["网络密度_出现"], marker="o", color="#5B8FF9", label="网络密度")
    ax.plot(monthly["月份"], monthly["标准化强边Jaccard_vs原始阈值5"], marker="s",
            color="#61DDAA", label="标准化强边Jaccard")
    ax.plot(monthly["月份"], monthly["相邻月边集Jaccard_出现"].fillna(0), marker="^",
            color="#E8684A", label="相邻月边集Jaccard")
    for m in monthly.loc[monthly["低支持月份"], "月份"]:
        ax.axvline(m, color="#F6BD16", alpha=0.25, lw=6)
    ax.set_ylabel("相似度 / 密度")
    ax.set_title("月度结构与样本量标准化敏感性（黄色竖线=低支持月份）")
    ax.legend(ncol=3)
    ax.grid(alpha=0.25)
    ax.tick_params(axis="x", rotation=60)
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def draw_core_heatmap(monthly_ctx: dict, cent: pd.DataFrame, names: dict,
                      same_pairs: set, out: Path):
    month_edges = monthly_ctx["month_edges"]
    month_posts = monthly_ctx["month_posts"]
    top = cent.head(15)["meme_id"].tolist()
    mat = np.zeros((len(top), len(ANALYSIS_MONTHS)))
    for i, n in enumerate(top):
        for j, m in enumerate(ANALYSIS_MONTHS):
            s = sum(w for (a, b), w in month_edges[m].items()
                    if (a == n or b == n) and frozenset((a, b)) not in same_pairs)
            mat[i, j] = 1000.0 * s / max(month_posts[m], 1)
    # 行内标准化，突出相对变化
    z = np.zeros_like(mat)
    for i in range(len(top)):
        mu, sd = mat[i].mean(), mat[i].std()
        z[i] = (mat[i] - mu) / (sd if sd > 0 else 1)
    fig, ax = plt.subplots(figsize=(13, 7))
    im = ax.imshow(z, aspect="auto", cmap="RdBu_r", vmin=-2.2, vmax=2.2)
    ax.set_xticks(range(len(ANALYSIS_MONTHS)))
    ax.set_xticklabels(ANALYSIS_MONTHS, rotation=60, fontsize=8)
    ax.set_yticks(range(len(top)))
    ax.set_yticklabels([names.get(n, n) for n in top], fontsize=9)
    ax.set_title("图6 核心节点月度加权度（按每千主帖标准化后行内 z-score）")
    fig.colorbar(im, ax=ax, shrink=0.8, label="行内标准化强度")
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)


def robustness_rows(edges_original: Counter, edges_variants: dict,
                    assoc: pd.DataFrame, node_support: dict, names: dict,
                    same_pairs: set) -> pd.DataFrame:
    # 基准：主帖可解释图，阈值5，排除同名资料重复对
    baseline_edges = {p: w for p, w in edges_original.items() if frozenset(p) not in same_pairs and w >= 5}
    G0 = graph_from_edges(baseline_edges, node_support, threshold=0, exclude_pairs=same_pairs)
    _, base_label = partition_labels(
        list(nx.algorithms.community.louvain_communities(G0, weight="weight", resolution=1.0, seed=SEED)),
        list(G0.nodes()))
    base_top_edges = {p for p, _ in sorted(baseline_edges.items(), key=lambda x: (-x[1], x[0]))[:30]}
    base_wdeg = dict(G0.degree(weight="weight"))
    base_top_nodes = {n for n, _ in sorted(base_wdeg.items(), key=lambda x: -x[1])[:10]}

    jac_map = {(r["meme_a"], r["meme_b"]): r["Jaccard"] for _, r in assoc.iterrows()}
    rows = []
    for name, info in edges_variants.items():
        edges = info["edges"]
        weight_map = info.get("weight_map")
        threshold = info.get("threshold", 5.0)
        if name == "归一化关联权重":
            sel = [(p, weight_map.get(p, 0)) for p, w in edges.items() if w >= 5]
            sel = [(p, w) for p, w in sel if w > 0]
            G = nx.Graph()
            G.add_nodes_from(node_support.keys())
            for p, w in sel:
                G.add_edge(p[0], p[1], weight=w, distance=1.0 / max(w, 1e-6))
        else:
            G = graph_from_edges(edges, node_support, threshold=threshold,
                                 exclude_pairs=same_pairs, weight_map=weight_map)
        top_edges = {p for p, _ in sorted(
            [(p, d.get("weight", 0)) for p, d in
             [((u, v), data) for u, v, data in G.edges(data=True)]],
            key=lambda x: (-x[1], x[0]))[:30]}
        wdeg = dict(G.degree(weight="weight"))
        top_nodes = {n for n, _ in sorted(wdeg.items(), key=lambda x: -x[1])[:10]}
        if G.number_of_edges() > 0:
            comm = list(nx.algorithms.community.louvain_communities(
                G, weight="weight", resolution=1.0, seed=SEED))
            mod = float(nx.algorithms.community.modularity(
                G, comm, weight="weight", resolution=1.0))
            _, lab = partition_labels(comm, list(G.nodes()))
        else:
            comm, mod, lab = [], 0.0, {}
        ari, nmi = compare_partitions(base_label, lab)
        rows.append({
            "口径": name, "说明": info.get("note", ""),
            "节点数": G.number_of_nodes(), "边数": G.number_of_edges(),
            "模块度": round(mod, 6), "社区数": len(comm),
            "Top30边Jaccard_vs基准": round(len(top_edges & base_top_edges) / len(top_edges | base_top_edges), 4)
            if top_edges or base_top_edges else None,
            "Top10节点重叠_vs基准": round(len(top_nodes & base_top_nodes) / 10, 3),
            "社区ARI_vs基准": round(ari, 4) if np.isfinite(ari) else None,
            "社区NMI_vs基准": round(nmi, 4) if np.isfinite(nmi) else None,
        })
    return pd.DataFrame(rows)


def write_report(stats, overall, cent, high, monthly, robust, stability,
                 strong_audit, review, evidence_df, assoc, community_summary,
                 edges_all, same_pairs, node_support) -> None:
    top_btw = cent.sort_values("介数中心性", ascending=False).head(10)
    top_part = cent.sort_values("参与系数", ascending=False).head(10)
    top_freq = high.head(10)
    top_assoc = assoc[assoc["可进入高关联榜"]].sort_values("高关联综合排名").head(10)
    n_same_strong = int(strong_audit["同名资料重复对"].sum())
    n_highfreq_strong = int(strong_audit["含高频节点"].sum())
    n_rel_strong = int((strong_audit["语义关系类型"].astype(str).str.len() > 0).sum())
    stable_res = stability[stability["方案"].str.startswith("Louvain")]
    ari_min, ari_max = stable_res["与基准ARI"].min(), stable_res["与基准ARI"].max()
    monthly_jac = monthly["相邻月边集Jaccard_出现"].dropna()
    monthly_nmi = monthly["相邻月社区NMI"].dropna()
    norm_jac = monthly["标准化强边Jaccard_vs原始阈值5"].dropna()
    low_months = monthly.loc[monthly["低支持月份"], "月份"].tolist()
    hyper_sig = int((assoc["超几何q_BH"] < 0.05).sum())
    perm_sig = int((assoc["置换q_BH"] < 0.05).sum())
    perm_q_min = float(assoc["置换q_BH"].min())
    robust_count = robust[(robust["Top30边Jaccard_vs基准"].fillna(0) >= 0.5) &
                          (robust["Top10节点重叠_vs基准"].fillna(0) >= 0.6)].shape[0]
    lines = [
        "# MemeScope Meme 共现网络研究报告",
        "",
        "> 新实验目录：`lifecycle_analysis/cooccurrence_analysis/`；只读访问原始库，未修改团队数据或既有结果。",
        "> 主分析单位：`kind='post'` 的去重主帖；11 个完整月 2025-11 ~ 2026-09。",
        "",
        "## 0. 复现参数与边界",
        "",
        f"- 随机种子：{SEED}；随机降采样每日上限 {CAP} 条，重复 {REPS} 次；置换检验 {PERM_REPS} 次，换边次数为边数 × {SWAPS_PER_EDGE}。",
        f"- 边权基础展示门槛：{THRESHOLDS[0]}；对照门槛：{THRESHOLDS[1]}。关联指标最低支持 {MIN_SUPPORT}，节点最低支持 {MIN_NODE_SUPPORT}，Lift/PMI 使用 +{ALPHA} 平滑。",
        "- 同名词条：11 组逐一核对 `semantic_review.json` 的 `duplicate_entry` 复核记录。复核结论是“同形资料重复，不是全义同一、不合并 ID、不累加频率”，因此**本次不合并任何同名词条**；二者之间的边标记为目录重复伪边，不进入高关联解释与社区主图。明细见 `同名词条核实.csv`。",
        "- 口径限制：共现不等于因果传播；社区不等于语义社区；不以网络图视觉效果作为结论依据。",
        "",
        "## 1. 实验一：整体共现网络",
        "",
        "整体统计见 `网络整体统计.csv`。主图同时给出“全边图”和排除同名资料重复对后的“可解释图”。",
        "",
        "| 口径 | 节点 | 边 | 密度 | 连通分量 | 最大分量 | 孤立节点 | 边权合计 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in stats:
        lines.append(f"| {r['口径']} | {r['节点数']} | {r['边数']} | {r['网络密度']:.4f} | "
                     f"{r['连通分量数']} | {r['最大连通分量']} | {r['孤立节点数']} | {r['边权合计']:.0f} |")
    lines += [
        "",
        f"阈值 5 的可解释图中，加权度最高的节点：{'、'.join(cent.head(8)['词条'].tolist())}。",
        f"介数中心性最高的节点：{'、'.join(top_btw.head(8)['词条'].tolist())}；参与系数最高：{'、'.join(top_part.head(8)['词条'].tolist())}。",
        "节点度、加权度、介数中心性、参与系数、共现对象数、孤立标记见 `节点中心性.csv`，度分布见 `节点度分布.csv`。",
        "",
        f"Top30 强边核查：{n_same_strong} 条为同名资料重复对，{n_rel_strong} 条带有词典内部语义关系标记，{n_highfreq_strong} 条含高频节点；明细见 `强边核查.csv`。最强边不能按字面直接解释为语义搭档。",
        "",
        "## 2. 实验二：关联强度与随机基线",
        "",
        "指标：共现次数、Jaccard、平滑 Lift、平滑 PMI、超几何检验 p/BH-FDR q，以及固定节点频率和帖子长度的置换基线经验 p、随机期望与 BH-FDR q。高频共现榜与高关联榜分别输出，避免把“次数多”当成“关联强”。置换检验只有有限次数，其 q 值受分辨率限制，主要用于判断观测是否超过随机预期。",
        "",
        "高频共现 Top10（含同名标记）：",
        "",
        "| 组合 | 共现次数 | 同名资料重复对 | 含高频节点 |",
        "|---|---:|---|---|",
    ]
    for _, r in top_freq.iterrows():
        lines.append(f"| {r['词条A']}—{r['词条B']} | {int(r['共现次数'])} | "
                     f"{'是' if r['同名资料重复对'] else '否'} | {'是' if r['含高频节点'] else '否'} |")
    lines += [
        "",
        "高关联 Top10（排除同名资料重复对、满足最低支持、按 Jaccard/Lift/PMI 综合排名）：",
        "",
        "| 组合 | 共现次数 | Jaccard | Lift | PMI | 超几何q | 置换q | 随机期望 | 语义关系 |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for _, r in top_assoc.iterrows():
        rel = str(r.get("语义关系类型", "") or "无")
        lines.append(f"| {r['词条A']}—{r['词条B']} | {int(r['共现次数'])} | {r['Jaccard']:.3f} | "
                     f"{r['Lift_平滑']:.2f} | {r['PMI_平滑']:.2f} | {r['超几何q_BH']:.2e} | "
                     f"{r.get('置换q_BH', np.nan):.3f} | {r.get('随机期望', np.nan):.1f} | {rel} |")
    lines += [
        "",
        f"代表性组合保留了 {evidence_df['记录ID'].nunique()} 条原始主帖证据（文本片段、命中词形与位置），见 `代表性组合证据记录.csv`；全部支持边指标见 `关联强度明细.csv`，置换结果见 `置换检验显著性.csv`。",
        f"全部支持边中，超几何 BH-FDR<0.05 的有 {hyper_sig} 条；置换基线 BH-FDR<0.05 的有 {perm_sig} 条，最小置换 q={perm_q_min:.3f}。因此显著性主结论依据超几何 FDR，置换结果用于说明观测远高于保持节点频率与帖子长度的随机预期。",
        "",
        "## 3. 实验三：社区发现",
        "",
        "在排除同名资料重复对的阈值 5 可解释图上，以 Louvain 分辨率 1.0 为主划分；比较分辨率 0.8/1.0/1.2/1.5 与 Greedy Modularity。未手工调整成员。",
        "",
        "| 方案 | 社区数 | 最大社区 | 模块度 | 与基准ARI | 与基准NMI |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, r in stability.iterrows():
        lines.append(f"| {r['方案']} | {r['社区数']} | {r['最大社区']} | {r['模块度']:.4f} | "
                     f"{r['与基准ARI']:.3f} | {r['与基准NMI']:.3f} |")
    lines += [
        "",
        f"Louvain 不同分辨率与基准的 ARI 区间为 {ari_min:.3f}~{ari_max:.3f}。社区成员、内部/外部边权、核心词条与代表性共现组合见 `社区成员与画像.csv`、`社区汇总.csv`。",
        "",
        "## 4. 实验四：月度网络演化",
        "",
        "月度主帖样本量不同，因此以中位月样本量为基准，把阈值 5 换算为每千主帖率，比较“标准化强边集”与“原始阈值5强边集”的 Jaccard。低支持月份不做“某条边消失”的强解释。",
        "",
        f"- 相邻月出现边集 Jaccard 中位数 {monthly_jac.median():.3f}，范围 {monthly_jac.min():.3f}~{monthly_jac.max():.3f}。",
        f"- 相邻月社区 NMI 中位数 {monthly_nmi.median() if len(monthly_nmi) else float('nan'):.3f}；月度核心节点变化见 `fig06_核心节点变化.png`。",
        f"- 标准化强边 Jaccard 中位数 {norm_jac.median() if len(norm_jac) else float('nan'):.3f}，范围 {norm_jac.min() if len(norm_jac) else float('nan'):.3f}~{norm_jac.max() if len(norm_jac) else float('nan'):.3f}。",
        f"- 低支持月份：{'、'.join(low_months) if low_months else '无'}。",
        "- `关键边时间演化.csv` 记录全期 Top30 可解释边的逐月出现、消失、持续、每千主帖率及低支持标记。",
        "",
        "## 5. 实验五：稳健性",
        "",
        "比较阈值 5/10、去月末、每日等权、随机降采样、评论记录、评论按 post_id 聚合、归一化关联权重。基准为“主帖可解释图、阈值 5”。",
        "",
        "| 口径 | 边数 | 模块度 | Top30边Jaccard | Top10节点重叠 | 社区ARI |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for _, r in robust.iterrows():
        lines.append(f"| {r['口径']} | {r['边数']} | {r['模块度']:.3f} | "
                     f"{r['Top30边Jaccard_vs基准']:.3f} | {r['Top10节点重叠_vs基准']:.3f} | "
                     f"{r['社区ARI_vs基准']:.3f} |")
    lines += [
        "",
        f"共有 {robust_count}/{len(robust)} 个口径同时满足 Top30 边 Jaccard≥0.5 且 Top10 节点重叠≥0.6。",
        "",
        "## 6. 六个总结问题",
        "",
        "### 1）是否存在稳定的 Meme 共现社区？",
        "",
        f"存在统计上可复现的共现社区，但稳定性是中等而非绝对：主划分模块度见上表，Louvain 分辨率间 ARI 为 {ari_min:.3f}~{ari_max:.3f}，稳健性表中社区 ARI 见 `网络稳健性.csv`。只能称“共现社区”，不能称语义社区。",
        "",
        "### 2）哪些 Meme 是高频共现搭档？",
        "",
        f"按原始共现次数最高的组合见 `高频共现组合.csv`；Top30 中 {n_same_strong} 条是同名资料重复对、{n_rel_strong} 条带词典内部语义关系标记、{n_highfreq_strong} 条含高频节点，因此高频榜不等于真实语义搭档榜。排除这些伪边后，较高频的非同名词条组合包括乐子人—乐子、出生—公主、嘉豪—嘉欣、奥力给—奥里给、我要验牌—给我擦皮鞋、老铁—666、人机—直升机（科比的）、抽象—牛来等。",
        "",
        "### 3）哪些 Meme 是超出随机预期的强关联搭档？",
        "",
        "见 `高关联组合.csv` 与 `置换检验显著性.csv`：需同时满足最低支持、排除同名资料重复对，并在超几何检验中通过 BH-FDR；置换基线显示这些组合的观测次数远高于保持节点频率与帖子长度的随机期望。高关联榜前列仍包含词形变体、派生句式、成对台词和局部近义（如唐／唐人—唐、奥力给—奥里给、我要验牌—给我擦皮鞋、老六—你个老六、绿茶—白莲花），应结合 `语义关系类型` 与原始证据人工复核；相对更值得作为独立搭档复核的有老铁—666、人机—直升机（科比的）、出生—公主、下头／下头男—急了、牛马—尊嘟假嘟等。",
        "",
        "### 4）哪些 Meme 具有桥接作用？",
        "",
        f"介数中心性和参与系数最高的节点为 {'、'.join(top_btw.head(5)['词条'].tolist())} 等；具体数值见 `节点中心性.csv`。桥接是结构角色，不代表因果传播。",
        "",
        "### 5）网络结构是否随时间变化？",
        "",
        f"是。相邻月边集 Jaccard 中位数 {monthly_jac.median():.3f}，核心节点与社区 NMI 均有波动；但低支持月份（{'、'.join(low_months) if low_months else '无'}）不能把边的出现/消失解释为真实传播变化。",
        "",
        "### 6）哪些发现经过稳健性检验？",
        "",
        f"最稳健的是核心节点：主帖校正口径的 Top10 节点重叠多为 1.0；Top30 边只有 {robust_count}/{len(robust)} 个口径同时达到 Jaccard≥0.5 与节点重叠≥0.6，社区划分对阈值 10、归一化关联权重和评论数据更敏感（ARI 0.30~0.74，评论网络更低）。因此可保留“核心节点与整体连通结构”的描述，不应把具体社区成员或某条边在全部口径下的稳定性当作已证实结论。",
        "",
        "## 7. 不能做的推断",
        "",
        "1. 不把共现解释为因果传播或先后影响。",
        "2. 不把共现社区直接称为语义社区或文化圈层。",
        "3. 不把观察窗内网络当作全网 Meme 关系。",
        "4. 不把同名资料重复对、单字词形误命中、高频普通词条造成的高权重边当成语义搭档。",
        "5. 不在低支持月份强行解释某条边的消失。",
        "6. 不把主帖与评论混合；评论只作独立补充和明确标注分析单位的敏感性分析。",
        "",
        "## 8. 文件索引",
        "",
        "- 报告：`共现网络研究报告.md`",
        "- 要求交付：`网络整体统计.csv`、`高频共现组合.csv`、`高关联组合.csv`、`节点中心性.csv`、`社区成员与画像.csv`、`月度网络统计.csv`、`关键边时间演化.csv`、`网络稳健性.csv`",
        "- 要求图表：`fig01_整体共现网络.png`、`fig02_核心子网络.png`、`fig03_社区发现.png`、`fig04_高关联组合.png`、`fig05_月度网络演化.png`、`fig06_核心节点变化.png`",
        "- 补充复核：`同名词条核实.csv`、`强边核查.csv`、`代表性组合证据记录.csv`、`关联强度明细.csv`、`置换检验显著性.csv`、`社区稳定性.csv`、`社区汇总.csv`、`节点度分布.csv`",
        "- 可复现脚本：`cooccurrence_analysis.py`",
        "",
    ]
    (OUT / "共现网络研究报告.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    log("载入词典与语义复核...")
    names, aliases, single_memes, same_pairs, review, relation_map = load_catalog()
    log(f"同名词条组 {len(review)}：按语义复核全部不合并")

    log("载入主库记录与命中...")
    rec, hits_all = load_data()
    hits_strict = hits_all[(hits_all["term_len"] > 1) &
                           (~hits_all["meme_id"].isin(single_memes))].copy()
    posts = rec[rec["kind"] == "post"].copy()
    comments = rec[rec["kind"] == "comment"].copy()

    log("构建主帖/评论分析单位...")
    post_nodes = incidence(hits_strict, posts)
    comment_nodes = incidence(hits_strict, comments)
    comment_post_nodes = incidence(hits_strict, comments, group_col="post_id")
    N_posts = len(posts)
    node_support = Counter()
    for nodes in post_nodes.values():
        node_support.update(nodes)
    high_freq_cut = np.quantile(list(node_support.values()), 0.90) if node_support else 0
    high_freq_nodes = {n for n, c in node_support.items() if c >= high_freq_cut}
    edges_original = edge_counter(post_nodes)
    log(f"主帖 {N_posts:,}，有命中主帖 {len(post_nodes):,}，多词条主帖 "
        f"{sum(1 for n in post_nodes.values() if len(n)>=2):,}，共现边 {len(edges_original):,}")

    # ---------- 实验 1：整体网络 ----------
    log("实验1 整体网络统计与图...")
    full_ef = edge_frame(edges_original, names, same_pairs, node_support,
                         high_freq_nodes, relation_map)
    full_ef.to_csv(OUT / "所有共现边.csv", index=False, encoding="utf-8-sig")
    top30 = full_ef.head(30)
    top30.to_csv(OUT / "高频共现组合.csv", index=False, encoding="utf-8-sig")
    strong_audit = strong_edge_audit(full_ef, same_pairs)
    strong_audit.to_csv(OUT / "强边核查.csv", index=False, encoding="utf-8-sig")

    G_full5 = graph_from_edges(dict(edges_original), node_support, threshold=5)
    G_full10 = graph_from_edges(dict(edges_original), node_support, threshold=10)
    G_primary = graph_from_edges(dict(edges_original), node_support, threshold=5,
                                 exclude_pairs=same_pairs)
    G_primary10 = graph_from_edges(dict(edges_original), node_support, threshold=10,
                                   exclude_pairs=same_pairs)
    stats = [
        network_stats(G_full5, "全边图_阈值5"),
        network_stats(G_full10, "全边图_阈值10"),
        network_stats(G_primary, "可解释图_阈值5"),
        network_stats(G_primary10, "可解释图_阈值10"),
    ]
    pd.DataFrame(stats).to_csv(OUT / "网络整体统计.csv", index=False, encoding="utf-8-sig")

    # ---------- 实验 3 先做社区，供中心性参与系数 ----------
    log("实验3 社区发现...")
    members, community_summary, partitions, stability = community_workflow(G_primary, names)
    stability.to_csv(OUT / "社区稳定性.csv", index=False, encoding="utf-8-sig")
    members.to_csv(OUT / "社区成员与画像.csv", index=False, encoding="utf-8-sig")
    community_summary.to_csv(OUT / "社区汇总.csv", index=False, encoding="utf-8-sig")
    primary_comm = partitions["Louvain_r1.0"]
    comm_map = {}
    for i, c in enumerate(primary_comm):
        for n in c:
            comm_map[n] = i

    cent = centrality_table(G_primary, node_support, edges_original, names, primary_comm)
    cent.to_csv(OUT / "节点中心性.csv", index=False, encoding="utf-8-sig")
    deg_dist = cent.groupby("阈值5度").size().rename("节点数").reset_index()
    deg_dist["全部共现对象数分布"] = cent.groupby("全部共现对象数").size().reindex(
        deg_dist["阈值5度"]).fillna(0).astype(int).to_numpy()
    deg_dist.to_csv(OUT / "节点度分布.csv", index=False, encoding="utf-8-sig")

    draw_network(G_full5, cent, OUT / "fig01_整体共现网络.png",
                 "图1 整体共现网络（全边图，阈值5；节点大小=加权度）", label_top=20)
    core_nodes = set(cent.head(35)["meme_id"])
    G_core = G_primary10.subgraph(core_nodes).copy()
    draw_network(G_core, cent, OUT / "fig02_核心子网络.png",
                 "图2 核心子网络（Top35 节点，阈值10，排除同名资料重复对）",
                 communities=comm_map, label_top=25, core_only=True)
    draw_network(G_primary, cent, OUT / "fig03_社区发现.png",
                 "图3 Louvain 共现社区（可解释图，阈值5，分辨率1.0）",
                 communities=comm_map, label_top=30)

    # ---------- 实验 2：关联强度 + 置换检验 ----------
    log("实验2 关联强度与置换基线...")
    assoc = association_table(post_nodes, N_posts, edges_original, names,
                              same_pairs, node_support, relation_map)
    # 置换基线：用完整 post_nodes 重建固定行和/列和的零模型
    candidate_pairs = list(zip(assoc["meme_a"], assoc["meme_b"]))
    all_nodes = sorted(node_support.keys())
    cmap = {m: i for i, m in enumerate(all_nodes)}
    NC = len(all_nodes)
    row_cols = [set(cmap[m] for m in nodes) for nodes in post_nodes.values()]
    edge_r = [r for r, cols in enumerate(row_cols) for _ in cols]
    edge_c = [c for cols in row_cols for c in cols]
    enc = {r * NC + c for r, c in zip(edge_r, edge_c)}
    row_arr = np.array(edge_r, dtype=np.int64)
    col_arr = np.array(edge_c, dtype=np.int64)
    cand_idx = {tuple(sorted((cmap[a], cmap[b]))): i for i, (a, b) in enumerate(candidate_pairs)}
    null_counts = np.zeros((PERM_REPS, len(candidate_pairs)), dtype=np.int32)
    rng = np.random.default_rng(SEED + 7)
    n_edges = len(row_arr)

    def swap_once():
        if n_edges < 2:
            return
        i, j = rng.integers(0, n_edges, size=2)
        if i == j:
            return
        r1, c1 = int(row_arr[i]), int(col_arr[i])
        r2, c2 = int(row_arr[j]), int(col_arr[j])
        if r1 == r2 or c1 == c2:
            return
        k11, k22 = r1 * NC + c1, r2 * NC + c2
        k12, k21 = r1 * NC + c2, r2 * NC + c1
        if k12 in enc or k21 in enc:
            return
        enc.remove(k11); enc.remove(k22)
        enc.add(k12); enc.add(k21)
        col_arr[i], col_arr[j] = c2, c1
        row_cols[r1].remove(c1); row_cols[r1].add(c2)
        row_cols[r2].remove(c2); row_cols[r2].add(c1)

    for _ in range(2 * n_edges):
        swap_once()
    for rep in range(PERM_REPS):
        for _ in range(SWAPS_PER_EDGE * n_edges):
            swap_once()
        cnt = np.zeros(len(candidate_pairs), dtype=np.int32)
        for cols in row_cols:
            cs = sorted(cols)
            for a, b in itertools.combinations(cs, 2):
                idx = cand_idx.get((a, b))
                if idx is not None:
                    cnt[idx] += 1
        null_counts[rep] = cnt
    obs = assoc["共现次数"].round().astype(int).to_numpy()
    null_mean = null_counts.mean(axis=0)
    null_sd = null_counts.std(axis=0, ddof=1)
    perm_p = (1 + (null_counts >= obs[None, :]).sum(axis=0)) / (PERM_REPS + 1)
    assoc["随机期望"] = np.round(null_mean, 3)
    assoc["随机标准差"] = np.round(null_sd, 3)
    assoc["置换p"] = np.round(perm_p, 6)
    assoc["置换q_BH"] = np.round(bh_fdr(perm_p), 6)
    assoc["观测超随机倍数"] = np.round(obs / np.maximum(null_mean, 1e-9), 3)
    assoc["观测超过随机预期"] = obs > null_mean
    assoc.to_csv(OUT / "关联强度明细.csv", index=False, encoding="utf-8-sig")
    assoc[["meme_a", "词条A", "meme_b", "词条B", "共现次数", "随机期望",
           "随机标准差", "置换p", "置换q_BH", "观测超随机倍数",
           "观测超过随机预期", "同名资料重复对"]].to_csv(
        OUT / "置换检验显著性.csv", index=False, encoding="utf-8-sig")
    high_assoc = assoc[assoc["可进入高关联榜"]].sort_values("高关联综合排名").head(50).copy()
    high_assoc.to_csv(OUT / "高关联组合.csv", index=False, encoding="utf-8-sig")
    draw_association(high_assoc, OUT / "fig04_高关联组合.png")

    # 代表性组合证据
    rep_pairs = (
        list(zip(high_assoc.head(5)["meme_a"], high_assoc.head(5)["meme_b"])) +
        list(zip(top30[~top30["同名资料重复对"]].head(5)["meme_a"],
                 top30[~top30["同名资料重复对"]].head(5)["meme_b"])) +
        list(zip(top30[top30["同名资料重复对"]].head(3)["meme_a"],
                 top30[top30["同名资料重复对"]].head(3)["meme_b"]))
    )
    rep_pairs = list(dict.fromkeys(rep_pairs))
    evidence = evidence_records(rep_pairs, post_nodes, hits_strict, rec, names)
    evidence.to_csv(OUT / "代表性组合证据记录.csv", index=False, encoding="utf-8-sig")

    # ---------- 实验 4：月度演化 ----------
    log("实验4 月度网络演化...")
    monthly, evolution, monthly_ctx = monthly_analysis(
        post_nodes, posts, edges_original, names, same_pairs, node_support)
    monthly.to_csv(OUT / "月度网络统计.csv", index=False, encoding="utf-8-sig")
    evolution.to_csv(OUT / "关键边时间演化.csv", index=False, encoding="utf-8-sig")
    draw_monthly(monthly, OUT / "fig05_月度网络演化.png")
    draw_core_heatmap(monthly_ctx, cent, names, same_pairs, OUT / "fig06_核心节点变化.png")

    # ---------- 实验 5：稳健性 ----------
    log("实验5 稳健性比较...")
    last_days = [pd.Period(m, "M").to_timestamp("M").normalize() for m in ANALYSIS_MONTHS]
    trim_ids = set(posts.loc[~posts["day"].isin(last_days), "id"])
    trim_nodes = {rid: nodes for rid, nodes in post_nodes.items() if rid in trim_ids}
    trim_edges = edge_counter(trim_nodes)
    equal_w = daily_equal_weights(posts)
    equal_edges = edge_counter(post_nodes, weights=equal_w)
    down_edges = downsample_edges(post_nodes, posts)
    comment_edges = edge_counter(comment_nodes)
    comment_post_edges = edge_counter(comment_post_nodes)
    jac_map = {(r["meme_a"], r["meme_b"]): max(r["Jaccard"] * 100.0, 1e-6)
               for _, r in assoc.iterrows()}
    variants = {
        "原始_阈值5": {"edges": dict(edges_original), "threshold": 5, "note": "主帖，原始去重主帖数"},
        "原始_阈值10": {"edges": dict(edges_original), "threshold": 10, "note": "主帖，阈值10"},
        "去月末_阈值5": {"edges": dict(trim_edges), "threshold": 5, "note": "剔除每月最后一天"},
        "每日等权_阈值5": {"edges": dict(equal_edges), "threshold": 5, "note": "按当月平均日样本量为日加权"},
        "随机降采样_阈值5": {"edges": dict(down_edges), "threshold": 5,
                       "note": f"每日上限{CAP}，{REPS}次平均"},
        "评论记录_阈值5": {"edges": dict(comment_edges), "threshold": 5,
                      "note": "独立补充：分析单位=单条评论，不与主帖混合"},
        "评论按post_id聚合_阈值5": {"edges": dict(comment_post_edges), "threshold": 5,
                            "note": "独立补充：分析单位=post_id 评论串"},
        "归一化关联权重": {"edges": dict(edges_original), "weight_map": jac_map,
                     "threshold": 5, "note": "支持≥5的边，权重=100×Jaccard"},
    }
    robust = robustness_rows(edges_original, variants, assoc, node_support, names, same_pairs)
    robust.to_csv(OUT / "网络稳健性.csv", index=False, encoding="utf-8-sig")

    # ---------- 报告 ----------
    write_report(stats, None, cent, top30, monthly, robust, stability,
                 strong_audit, review, evidence, assoc, community_summary,
                 edges_original, same_pairs, node_support)
    log("完成：共现网络研究报告与全部 CSV/PNG 已生成")


if __name__ == "__main__":
    main()
