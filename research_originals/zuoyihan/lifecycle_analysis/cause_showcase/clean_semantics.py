"""Cross-check harmful-use candidates and outside variants in the cleaned snapshot."""
import html
import json
from pathlib import Path
import re
import sqlite3
import math
import random

import pandas as pd
import networkx as nx
from build_graph import GAME
from web_relations import WEB_RELATIONS

ROOT = Path(__file__).resolve().parents[2]
CLEAN = ROOT / "complete_data"
OUT = ROOT / "result"
NEGATIVE = re.compile("贬低|贬损|辱骂|侮辱|污名|歧视|骂人|人身攻击|贬斥|攻击他人|贬评")
EXTERNAL = [
    ("m002", "你个双肩包", "同类疾病标签式攻击；独立表达",
     "https://www.xinhuanet.com/government/20251105/1e956cff71aa4995a4c27aa5c103a243/c.html"),
    ("m023", "绿茶婊", "贬损义完整形式",
     "https://www.hnwomen.org.cn/2022/05/25/245908.html"),
    ("m024", "绿茶婊", "性别化贬损近义；独立表达",
     "https://m.thepaper.cn/newsDetail_forward_5284242"),
    ("m025", "圣母婊", "词形扩展，针对道德姿态的贬损用法",
     "https://m.thepaper.cn/newsDetail_forward_5284242"),
    ("m020", "上头", "反义构词关联，作为语义对照",
     "https://bkso.baidu.com/item/%E4%B8%8B%E5%A4%B4/59141587"),
    ("m144", "傻逼", "原词对照；清洗义项只确认可能替代",
     "https://www.huxiu.com/article/4818890.html"),
    ("m012", "厨圣", "与「出生」并列的谐音变体；社群词条线索",
     "https://moegirl.uk/%E8%B0%90%E9%9F%B3%E6%A2%97"),
    ("m012", "畜生", "贬损义原词对照",
     "https://zh.wikiversity.org/wiki/%E4%B8%AD%E5%9B%BD%E5%A4%A7%E9%99%86%E7%BD%91%E7%BB%9C%E7%94%A8%E8%AF%AD%E5%88%97%E8%A1%A8"),
    ("m013", "废物", "贬损义原词对照；社群词条线索",
     "https://moegirl.uk/%E8%B0%90%E9%9F%B3%E6%A2%97"),
]


def main():
    reviews = json.loads((CLEAN / "data/semantic_review.json").read_text(encoding="utf-8"))
    catalog = {row["id"]: row for row in json.loads((CLEAN / "data/catalog.json").read_text(encoding="utf-8"))}
    aliases = {alias.casefold() for row in catalog.values() for alias in [row["name"], *row["aliases"]]}
    contexts = {row["id"]: row for row in reviews["evidence"]}
    candidates = []
    for item in reviews["definition_reviews"]:
        senses = {sense["key"]: sense for sense in item["senses"]}
        matches = {}
        for evidence in item["evidence_reviews"]:
            if evidence["reading"] != "网络义":
                continue
            for key in evidence["supports_sense_keys"]:
                sense = senses.get(key)
                if sense and NEGATIVE.search(sense["usage_function"]):
                    matches[evidence["evidence_id"]] = (key, evidence["reason"])
        for evidence_id, (key, reason) in matches.items():
            candidates.append({
                "词条ID": item["id"], "词条": catalog[item["id"]]["name"], "义项": key,
                "义项功能": senses[key]["usage_function"], "AI研读理由": reason,
                "语义证据ID": evidence_id, "证据链接": contexts.get(evidence_id, {}).get("url", ""),
            })
    semantic = pd.DataFrame(candidates)
    semantic.to_csv(OUT / "清洗语义候选证据.csv", index=False, encoding="utf-8-sig")
    snapshot = CLEAN / "artifacts/evidence-snapshots"
    current = json.loads((snapshot / "CURRENT.json").read_text(encoding="utf-8"))
    database = snapshot / current["snapshot_id"] / "evidence.sqlite3"
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        posts = pd.read_sql_query("""SELECT r.record_id,r.platform,r.url,c.text
            FROM evidence_records r JOIN contents c ON c.sha256=r.text_sha
            WHERE r.role='post' AND r.month BETWEEN '2025-11' AND '2026-09'""", conn)
        hits = pd.read_sql_query("SELECT DISTINCT record_id,meme_id FROM evidence_hits", conn)
        cube = pd.read_sql_query("""SELECT left_id,right_id,shared_records,same_form_overlap
            FROM pair_cube WHERE platform_filter='all' AND role_filter='post' AND month_filter='all'""", conn)
        support = dict(conn.execute("""SELECT h.meme_id, COUNT(DISTINCT h.record_id)
            FROM evidence_hits h JOIN evidence_records r ON h.record_id=r.record_id
            WHERE r.role='post' GROUP BY h.meme_id"""))
    expansions, sample_parts = [], []
    candidate_ids = set(semantic["词条ID"])
    supplemental = [(key, term, relation, url, "补录", relation)
                    for key, term, relation, url in EXTERNAL]
    supplemental += [(a, b, relation, url, "出处", note)
                     for a, b, relation, note, url in WEB_RELATIONS]
    for key, target, relation, url, source_type, note in supplemental:
        assert key in catalog
        term = catalog[target]["name"] if target in catalog else target
        needles = catalog[target]["aliases"] if target in catalog else [term]
        regex = "|".join(re.escape(needle) for needle in needles)
        found = posts[posts.text.str.contains(regex, case=False, na=False)]
        original = hits.loc[hits.meme_id.eq(key), "record_id"]
        paired = found.record_id.isin(original)
        expansions.append({"原梗": catalog[key]["name"], "原梗ID": key, "关联词": term,
                           "目标目录ID": target if target in catalog else "",
                           "类别": source_type, "关系": relation, "关系说明": note,
                           "目录已收录": term.casefold() in aliases,
                           "原梗入选语义证据组": key in candidate_ids,
                           "关联词主帖数": len(found), "双命中主帖数": int(paired.sum()), "公开来源": url})
        if not found.empty:
            sample = found.assign(关联词=term, 原梗ID=key, 同帖命中=paired)
            sample_parts.append(sample.drop(columns="text"))
    expansion = pd.DataFrame(expansions)
    expansion.to_csv(OUT / "清洗库关联梗统计.csv", index=False, encoding="utf-8-sig")
    pd.concat(sample_parts, ignore_index=True).to_csv(OUT / "清洗库关联梗可复核记录.csv", index=False, encoding="utf-8-sig")
    counts = semantic.groupby(["词条", "词条ID"]).size().sort_values(ascending=False)
    pair_counts = {frozenset((r.left_id, r.right_id)): (r.shared_records, r.same_form_overlap)
                   for r in cube.itertuples(index=False)}
    accepted = [
        (catalog[r["source"]]["name"], catalog[r["target"]]["name"], r["claim"],
         *pair_counts.get(frozenset((r["source"], r["target"])), (0, 0)))
        for r in reviews["relations"] if r["status"] == "accepted"
        and (r["source"] in candidate_ids or r["target"] in candidate_ids
             or r["source"] in expansion["原梗ID"].values or r["target"] in expansion["原梗ID"].values)
    ]
    print("主帖", len(posts), "候选", len(counts), "定向证据", len(semantic))
    print(counts.to_string())
    print(expansion.drop(columns="公开来源").to_string(index=False))
    print(accepted)
    render(semantic, expansion, accepted, len(posts))
    build_network(catalog, reviews, candidate_ids, cube, expansion, support)


def build_network(catalog, reviews, candidate_ids, cube, expansion, support):
    """Export catalog, relation and archive-only nodes to a standalone interactive canvas."""
    graph = nx.Graph()
    nodes = {key: {"id": key, "name": row["name"], "candidate": key in candidate_ids,
                   "external": False, "description": row["current_meaning"]}
             for key, row in catalog.items()}
    graph.add_nodes_from(nodes)
    edges = []
    seen_pairs = set()
    # These short/ordinary forms need sense-level matches before they can support an edge.
    ambiguous_tokens = {"m073", "m074", "m100", "m101", "m110"}
    for row in cube.itertuples(index=False):
        pair = tuple(sorted((row.left_id, row.right_id)))
        if row.shared_records < 5 or row.same_form_overlap or pair in seen_pairs or ambiguous_tokens.intersection(pair):
            continue
        seen_pairs.add(pair)
        graph.add_edge(*pair, weight=row.shared_records)
        score = row.shared_records / math.sqrt(support[pair[0]] * support[pair[1]])
        edges.append([*pair, "共现", row.shared_records, "清洗快照全期同帖命中", "", round(score, 5)])
    nodes["m100"]["description"] += " 本图停用单字「给」的字面共现边，尚无足够语境证据把它连接到独立的梗义。"
    mechanisms = pd.read_csv(ROOT / "lifecycle_analysis/label_modeling/逐梗弱标签.csv")
    group_names = ["贬损污名型", "事件二创型", "谐音避讳型", "游戏出圈型",
                   "语义泛化滥用型", "身份自嘲型", "中性亲和型", "未归类", "目录外补录",
                   "影视／电影梗", "明星梗", "网红梗"]
    group_ids = {"L1": 0, "L3": 1, "L2": 2, "L4": 4, "L5": 5, "L6": 6, "L0": 7}
    source_groups = {
        9: {"m059", "m116", "m117", "m123", "m148"},
        10: {"m047", "m061", "m110", "m122", "m133", "m139", "m150"},
        11: {"m048", "m052", "m054", "m065", "m093", "m105", "m131", "m137", "m138", "m141", "m146"},
    }
    source_by_id = {key: group for group, keys in source_groups.items() for key in keys}
    for row in mechanisms.to_dict("records"):
        key = row["meme_id"]
        if key not in nodes:
            continue
        group = group_ids[row["弱标签_主导成因"].split("_")[0]]
        node = nodes[key]
        node["originalGroup"] = group_names[group]
        node["game"] = GAME[key][0] if key in GAME else ""
        if key in GAME and not GAME[key][0].startswith(("圈外", "游戏关联")):
            group = 3
        node["community"] = source_by_id.get(key, group)
    for row in reviews["relations"]:
        if row["status"] == "accepted":
            edges.append([row["source"], row["target"], "语义", 0, row["claim"]])
    for row in expansion.to_dict("records"):
        term = row["关联词"]
        key = row["原梗ID"]
        ext_id = row["目标目录ID"] or "ext-" + term
        if ext_id not in nodes:
            nodes[ext_id] = {"id": ext_id, "name": term, "candidate": False, "external": True,
                             "community": nodes[key]["community"], "description": row["关系说明"]}
            graph.add_node(ext_id)
        graph.add_edge(key, ext_id, weight=12)
        edges.append([key, ext_id, row["类别"], row["关联词主帖数"],
                      row["关系"] + "。 " + row["关系说明"], row["公开来源"]])
    order = {"出处": 0, "语义": 1, "补录": 2, "共现": 3}
    canonical = {key: key for key in nodes}
    for relation in reviews["relations"]:
        if relation["status"] == "accepted" and relation["type"] == "duplicate_entry":
            a, b = sorted((canonical[relation["source"]], canonical[relation["target"]]))
            canonical = {key: a if value == b else value for key, value in canonical.items()}
    for key, target in canonical.items():
        if key == target:
            continue
        node = nodes[target]
        node.setdefault("grouped", []).append({"id": key, "name": nodes[key]["name"],
                                               "description": nodes[key]["description"]})
        node["candidate"] = node["candidate"] or nodes[key]["candidate"]
    unique = {}
    for edge in edges:
        a, b = sorted((canonical[edge[0]], canonical[edge[1]]))
        if a == b:
            continue
        previous = unique.get((a, b))
        if previous is None or (order[edge[2]], -edge[3]) < (order[previous[2]], -previous[3]):
            unique[a, b] = [a, b, *edge[2:]]
    edges = list(unique.values())
    nearest = []
    for key in catalog:
        anchor = canonical[key]
        incident = [edge for edge in edges if anchor in edge[:2]]
        incident.sort(key=lambda edge: (order[edge[2]], -edge[6] if edge[2] == "共现" else 0))
        if incident:
            edge = incident[0]
            target = edge[1] if edge[0] == anchor else edge[0]
            edges_found = {"首选近邻": nodes[target]["name"], "近邻ID": target, "关系类型": edge[2],
                           "依据": edge[4], "来源": edge[5] if len(edge) > 5 else "",
                           "同帖近邻分数": edge[6] if edge[2] == "共现" else ""}
            nodes[anchor]["nearest"] = target
        else:
            edges_found = {"首选近邻": "", "近邻ID": "", "关系类型": "暂无可用关系",
                           "依据": "证据不足或词形歧义过大", "来源": "", "同帖近邻分数": ""}
        nearest.append({"词条ID": key, "词条": nodes[key]["name"], **edges_found})
    pd.DataFrame(nearest).to_csv(OUT / "逐梗首选近邻.csv", index=False, encoding="utf-8-sig")
    connected = {key for edge in edges for key in edge[:2]}
    nodes = {key: node for key, node in nodes.items() if key in connected}
    graph = nx.Graph()
    graph.add_edges_from((edge[0], edge[1]) for edge in edges)
    panels = []
    circles = [(274, 273, 244), (807, 248, 219), (1280, 228, 177),
               (1105, 607, 142), (532, 648, 112), (801, 615, 80),
               (1490, 500, 77), (184, 700, 139), (1420, 839, 197),
               (482, 915, 119), (802, 891, 158), (1412, 843, 200)]
    rng = random.Random(31)
    for group, title in enumerate(group_names):
        members = [node for node in nodes.values() if node["community"] == group]
        if not members:
            continue
        members.sort(key=lambda node: (not node["candidate"], -graph.degree(node["id"]), node["id"]))
        x, y, radius = circles[group]
        panels.append({"group": group, "name": title, "x": x, "y": y,
                       "radius": radius, "count": len(members)})
        phase = rng.uniform(0, math.tau)
        for i, node in enumerate(members):
            distance = (radius - 43) * math.sqrt((i + .4) / len(members))
            angle = phase + i * math.pi * (3 - math.sqrt(5)) + rng.uniform(-.14, .14)
            node["x"] = round(x + (distance + rng.uniform(-5, 5)) * math.cos(angle), 2)
            node["y"] = round(y + 11 + (distance + rng.uniform(-5, 5)) * math.sin(angle), 2)
    payload = json.dumps({"nodes": list(nodes.values()), "edges": edges, "panels": panels}, ensure_ascii=False)
    template = Path(__file__).with_name("large_graph.html").read_text(encoding="utf-8")
    (OUT / "清洗数据语义关系图谱.html").write_text(
        template.replace("__DATA__", payload.replace("<", "\\u003c")), encoding="utf-8")


def render(semantic, expansion, accepted, posts):
    def e(value):
        return html.escape(str(value), quote=True)

    cards = []
    for row in expansion.to_dict("records"):
        cards.append(f"""<article><h3>{e(row['原梗'])} → {e(row['关联词'])}</h3>
<p>{e(row['关系'])} · {row['关联词主帖数']} 条字面命中 · {row['双命中主帖数']} 条同帖命中</p>
<a href="{e(row['公开来源'])}">公开关系来源</a></article>""")
    options = "".join(f"<li><b>{e(a)} ↔ {e(b)}</b> · {n} 条全期共现（同形重合 {overlap}）<br>{e(claim)}</li>"
                      for a, b, claim, n, overlap in accepted)
    terms = []
    for (key, name), group in semantic.groupby(["词条ID", "词条"], sort=True):
        reasons = "".join(
            f'<li>{e(row["义项功能"])} · {e(row["AI研读理由"])} '
            f'<a href="{e(row["证据链接"])}">证据</a></li>'
            for row in group.to_dict("records"))
        terms.append(f"<details><summary>{e(name)} · {e(key)} · {len(group)} 条定向证据</summary><ul>{reasons}</ul></details>")
    (OUT / "清洗数据语义证据说明.html").write_text(f"""<!doctype html><html lang="zh-CN">
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>清洗数据语义关系图谱</title>
<style>body{{max-width:950px;margin:30px auto;padding:0 16px;background:#edf4f1;color:#18392f;font:16px system-ui;line-height:1.55}}
article,section,details{{background:white;border-radius:9px;margin:8px 0;padding:12px 16px}}h2,h3{{margin:.1em 0}}summary{{cursor:pointer}}a{{color:#166182}}li{{margin:.5em 0}}</style>
<h1>清洗数据语义关系图谱</h1>
<p>依据同学的目录、语义研读与证据库。{semantic['词条ID'].nunique()} 条候选有 {len(semantic)} 条定向网络义证据，义项功能里含贬低、辱骂、污名等词。筛选可能遗漏未显式使用这些词的义项，也可能纳入混合用法。语义研读由 AI 生成，人工金标数为 0。</p>
<section><h2>展示首选</h2><p><b>绿茶 ↔ 白莲花</b>适合讲目录内最有现成证据的局部语义关系。清洗包接受两词在“表面无害、实则有心机”的贬义分支重合，快照全期支持 28 条同帖记录，适合全部复核。<b>飞舞 → 废物</b>适合讲目录外补录。原词对应直接，库中有 74 条字面命中和 2 条双命中，可先复核两个双命中，再核查其余记录中到底多少用于贬低人。<b>绿茶 → 绿茶婊</b>是直接词形扩展，六条字面命中适合逐条检查。</p></section>
<h2>目录外关联词</h2><p>在清洗快照 2025-11 至 2026-09 的 {posts:,} 条主帖中按字面检索。子串扩展的双命中可能由同一个词形触发。正文可能是转述、本义或批评该表达。</p>
{''.join(cards)}
<section><h2>清洗包中已接受的关系</h2><p>以下只展示与本次语义候选相连的既有关系。关系的方向与限定义项见记录摘要。同形重合不能作为独立语义关联的频率证据。</p><ul>{options}</ul></section>
<h2>语义候选与研读证据</h2>
<label>查找词条 <input id="query" placeholder="输入词名或 ID"></label>
<div id="terms">{''.join(terms)}</div>
<p><a href="清洗语义候选证据.csv">候选证据表</a> · <a href="清洗库关联梗统计.csv">关联梗统计</a> · <a href="清洗库关联梗可复核记录.csv">字面命中记录索引</a></p>
<script>document.querySelector("#query").oninput=(event)=>{{for(const row of document.querySelectorAll("#terms details")) row.hidden=!row.querySelector("summary").textContent.includes(event.target.value.trim());}};</script>
</html>""", encoding="utf-8")


if __name__ == "__main__":
    main()
