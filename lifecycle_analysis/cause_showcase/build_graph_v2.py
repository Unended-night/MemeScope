"""Build the focused bad-meme graph and count candidate mentions in archived posts."""
from html import escape
from itertools import combinations
from pathlib import Path
import sys

import pandas as pd

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(BASE / "cooccurrence_analysis"))
from cooccurrence_analysis import load_data

PAIRS = {
    "m124": ("唐人", "同一贬损用法的扩展词形，目录已有 m002", "新华视点",
             "https://www.xinhuanet.com/government/20251105/1e956cff71aa4995a4c27aa5c103a243/c.html"),
    "m127": ("秋天的第一桶奶茶", "保留句式，替换量词的模仿变体", "澎湃新闻转载材料",
             "https://www.thepaper.cn/newsDetail_forward_9333068"),
    "m132": ("躺平", "对竞争压力的对应话语", "中国大学生在线",
             "https://dxs.moe.gov.cn/zx/a/fdy_zt_dljytx_wlwz/230505/1829521.shtml"),
    "m143": ("夯拉体系", "同一评价框架，依据项目词表", "项目人工成因", ""),
    "m144": ("傻逼", "原词与谐音替代，依据项目词表", "项目人工成因", ""),
    "m147": ("绝了", "表达程度的近义短语", "日中語彙研究",
             "https://leo.aichi-u.ac.jp/~jiten/pdf/word-vol11/08.pdf#page=8"),
}


def main():
    labels = pd.read_csv(BASE / "label_modeling/逐梗弱标签.csv")
    core = labels[labels["显性烂梗标记"].eq(1)].set_index("meme_id")
    assert set(core.index) == set(PAIRS)
    records, hits = load_data()
    posts = records.loc[records.kind.eq("post")].drop_duplicates("id").set_index("id")
    edges = pd.read_csv(BASE / "cooccurrence_analysis/所有共现边.csv")
    edge_counts = {frozenset((row.meme_a, row.meme_b)): row.共现次数
                   for row in edges.itertuples(index=False)}
    rows, cards, evidence = [], [], []
    for key, (term, relation, source, url) in PAIRS.items():
        row = core.loc[key]
        existing = hits.loc[hits.meme_id.eq(key), "record_id"]
        matching = posts[posts.text.str.contains(term, case=False, regex=False, na=False)]
        together = int(matching.index.isin(existing).sum())
        rows.append((row["名称"], term, len(matching), together))
        source_link = f'<a href="{escape(url)}">{escape(source)}</a>' if url else escape(source)
        cards.append(f"""<article><div class="pair"><strong>{escape(row["名称"])}</strong>
          <span>── {escape(relation)} ──</span><b>{escape(term)}</b></div>
          <p>{len(matching)} 条主帖命中关联词 · 其中 {together} 条同时命中原词的既有 ID</p>
          <details><summary>成因与关系依据</summary><p>{escape(row["人工成因"])}</p>
          <p>{source_link}</p></details></article>""")
        for platform, group in matching.groupby("platform"):
            evidence.append({
                "核心梗": row["名称"], "首选相关词": term, "平台": platform,
                "相关词命中主帖": len(group), "同时命中核心词条ID": int(group.index.isin(existing).sum()),
            })
        if matching.empty:
            evidence.append({"核心梗": row["名称"], "首选相关词": term, "平台": "全库",
                             "相关词命中主帖": 0, "同时命中核心词条ID": 0})
    core_edges = sorted(
        [(core.loc[a, "名称"], core.loc[b, "名称"], int(count))
         for a, b in combinations(core.index, 2)
         if (count := edge_counts.get(frozenset((a, b)), 0)) > 0],
        key=lambda edge: -edge[2],
    )
    edge_list = "".join(f"<li>{escape(a)} ── {escape(b)} · {count} 帖</li>" for a,b,count in core_edges)
    output = BASE.parent / "result"
    (HERE / "显性案例关系记录.html").write_text(f"""<!doctype html><html lang="zh-CN">
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>烂梗关系图谱 · 第二版</title><style>
body{{max-width:1020px;margin:35px auto;padding:0 20px;background:#f0f5f3;color:#17332b;font:16px system-ui;line-height:1.55}}
article,section{{background:#fff;padding:16px 20px;margin:12px 0;border-radius:12px}}
.pair{{display:flex;gap:10px;align-items:center;flex-wrap:wrap}}
.pair strong,.pair b{{border-radius:7px;padding:5px 10px;background:#215d50;color:#fff}}
.pair b{{background:#ebe3cf;color:#372b16}}summary{{cursor:pointer}}a{{color:#175f79}}
</style>
<h1>烂梗关系图谱 · 第二版</h1>
<p>核心节点为整理文本明确写过“烂梗”的 6 条。每条只连一项首选关联词，按有据可查的词形、语用或传播关系筛选。浅色节点用于解释关系，其烂梗身份未作标注。</p>
<h2>每条梗的首选关联词</h2>{''.join(cards)}
<section><h2>核心烂梗之间的同帖共现</h2>
<ul>{edge_list}</ul><p>以上枚举原有共现表里 6 个核心节点之间所有有记录的边。</p></section>
<section><h2>数据口径</h2>
<p>扫描主库 {len(posts):,} 条真实主帖，按记录 ID 去重，沿用 2025-11 至 2026-09 的项目窗口。关联词使用字面检索，已有核心梗使用归档命中 ID。命中数表示项目采样覆盖，可能含普通用法或报道引用。媒体与论文用于核实关系，未并入帖子计数。</p>
<p>“首选”依据关系的直接程度与证据可核验性。「唐人」本身包含「唐」，两者同时命中主要供词形复核，不能当作两个表达独立使用的证据。</p>
<p>样本量评估：可优先复核「内卷—躺平」的 189 条双命中主帖，先按平台抽 100 条判断是否在讨论竞争压力及其回应。双命中只有 14 条和 13 条的两组适合全量人工复核，做课堂案例。零命中组仅展示关系依据，当前没有归档帖可估计比例。</p>
<p><a href="../../result/烂梗关联词数据_第二版.csv">下载按平台统计的关联词数据</a></p>
</section></html>""", encoding="utf-8")
    pd.DataFrame(evidence).to_csv(output / "烂梗关联词数据_第二版.csv", index=False, encoding="utf-8-sig")
    print("扫描", len(posts), "条主帖")
    print(rows)
    print(core_edges)


if __name__ == "__main__":
    main()
