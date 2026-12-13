"""Build the offline classroom graph from existing local evidence."""
import json
from pathlib import Path

import networkx as nx
import pandas as pd

BASE = Path(__file__).resolve().parents[1]
RESULT = BASE.parent / "result"
NETWORK = BASE / "cooccurrence_analysis"
OUT_ARCHIVE = Path(__file__).resolve().parent / "第一版归档"
GAME = {
    "m001": ("游戏术语转入日常", "将电脑角色的固定行为类比到真人。"),
    "m007": ("游戏术语转入日常", "用游戏过热状态形容人的情绪失控。"),
    "m016": ("游戏术语转入日常", "游戏玩家称呼经直播泛化，具体起源有争议。"),
    "m049": ("游戏设定映射现实", "将游戏中的劳工生物映射到职场用工。"),
    "m071": ("游戏关联，出圈证据较简略", "源表仅注明游戏／直播用语。"),
    "m098": ("游戏关联，出圈证据较简略", "源表仅注明游戏／抽象短视频台词二创。"),
    "m104": ("游戏主播表达经二创扩散", "火影手游主播口头禅经抽象内容传播。"),
    "m111": ("游戏角色经二创扩散", "王者荣耀英雄台词被用于鬼畜二创。"),
    "m113": ("游戏台词经主播演绎", "火影手游技能台词的空耳经主播演绎。"),
    "m115": ("游戏术语经二创扩散", "无畏契约术语经动画二创出圈。"),
    "m116": ("圈外素材经游戏圈再传播", "电影台词经三国杀玩家翻红。"),
    "m123": ("圈外素材经游戏圈再传播", "电影台词被翻拍，游戏场景强化其核验含义。"),
    "m134": ("游戏术语转入日常", "FPS 玩家称呼经主播口头禅进入日常网络语言。"),
    "m135": ("游戏主播表达经二创扩散", "和平精英解说片段被剪成通用 BGM。"),
    "m136": ("游戏术语转入日常", "游戏圈称赞操作的说法扩散到直播和短视频。"),
}


def main():
    labels = pd.read_csv(BASE / "label_modeling/逐梗弱标签.csv").fillna("")
    groups = pd.read_csv(NETWORK / "社区成员与画像.csv")
    summary = pd.read_csv(NETWORK / "社区汇总.csv").set_index("社区")
    edges = pd.read_csv(NETWORK / "所有共现边.csv").fillna("")
    links = edges[(edges["共现次数"] >= 5) & ~edges["同名资料重复对"]]
    data = labels.merge(groups[["meme_id", "社区"]], on="meme_id", how="left", validate="one_to_one")
    data["社区"] = data["社区"].fillna(-1).astype(int)
    graph = nx.Graph()
    graph.add_nodes_from(data.meme_id)
    graph.add_weighted_edges_from(links[["meme_a", "meme_b", "共现次数"]].itertuples(index=False, name=None))
    assert len(graph) == len(data) == 150 and graph.number_of_edges() == len(links)
    nodes = []
    stats = []
    for slot, (community, block) in enumerate(data.groupby("社区", sort=True)):
        xy = nx.spring_layout(graph.subgraph(block.meme_id), seed=128)
        stats.append({
            "community": int(community),
            "core": summary.loc[community, "核心词条"] if community >= 0 else "无",
            "n": len(block),
            "explicit": int(block["显性烂梗标记"].eq(1).sum()),
            "harm": int(block["弱标签_主导成因"].eq("L1_贬损污名").sum()),
            "game": int(block.meme_id.isin(GAME).sum()),
        })
        for _, row in block.iterrows():
            key = row.meme_id
            x, y = xy[key]
            nodes.append(dict(id=key, name=row["名称"], group=int(community),
                              cause=row["弱标签_主导成因简"], evidence=row["人工成因"],
                              candidate=row["弱标签_主导成因"] in {
                                  "L1_贬损污名", "L4_语义泛化滥用"},
                              explicit=bool(row["显性烂梗标记"] == 1), game=GAME.get(key),
                              x=slot % 3 * 310 + 155 + 118 * x,
                              y=slot // 3 * 220 + 110 + 82 * y))
    pairs = [list(row) for row in links[["meme_a", "meme_b", "共现次数", "语义关系类型",
                                         "语义关系状态", "语义复核提示"]].itertuples(index=False, name=None)]
    payload = json.dumps({"nodes": nodes, "edges": pairs, "stats": stats}, ensure_ascii=False).replace("<", "\\u003c")
    template = Path(__file__).with_name("graph_template.html").read_text(encoding="utf-8")
    (RESULT / "烂梗关系图谱_第二版.html").write_text(template.replace("__GRAPH_DATA__", payload), encoding="utf-8")
    game = data[data.meme_id.isin(GAME)]
    report = OUT_ARCHIVE / "网络梗成因分类名单.md"
    marker = "## 补充分类｜游戏出圈型"
    original = report.read_text(encoding="utf-8-sig").split(marker)[0].rstrip()
    lines = [
        original, "", marker, "",
        "游戏出圈记录的是传播来路，可以与二创、谐音或泛化同时成立。"
        "从人工成因中梳理出 15 条游戏传播相关记录，其中 11 条有游戏表达向外扩散的线索，"
        "2 条属于圈外素材由游戏圈再传播，另 2 条记载较简略。"
        "“孤儿”的材料只描述骂战中的使用场景，因此未计入。",
        "", "| 词条 | 传播路径 | 词表证据摘要 |",
        "|---|---|---|",
    ]
    for _, row in game.iterrows():
        key = row.meme_id
        route, evidence = GAME[key]
        lines.append(f"| {row['名称']}（{key}） | {route} | {evidence} |")
    lines += [
        "", "## 共现图谱中的集中区域", "",
        "在至少 10 条词条的共现社区中，“破防／哈基米／真香”和“内卷／老登／牛马”"
        "各有 2 条显性“烂梗”记录，分别为 2/27（7.4%）和 2/24（8.3%）。"
        "单词条社区“拉爆了”有 1/1 条，样本过少。", "",
        "如果观察贬损污名弱标签，“出生／下头／公主”所在的社区最集中，为 25/43（58.1%）。"
        "这里的比例适用于至少 10 条词条的社区比较。", "",
        "15 条游戏传播相关记录中，显性“烂梗”标记为 0 条，贬损污名弱标签为 0 条。"
        "其中“666”的成因原文提到过度使用和“厌6症”，说明显性字样口径会漏掉部分疲劳线索。"
        "这些计数受归档词条和标注范围限制，反映的是现有横截面记录。", "",
        "打开同目录的 [梗关系知识图谱](梗关系知识图谱.html) 可按社区、词名和游戏传播来源查看关系。",
    ]
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(pd.DataFrame(stats).to_string(index=False))
    print("游戏", len(game), game["显性烂梗标记"].eq(1).sum(),
          game["弱标签_主导成因"].value_counts().to_dict(), "edges", len(links))
    return stats


if __name__ == "__main__":
    main()
