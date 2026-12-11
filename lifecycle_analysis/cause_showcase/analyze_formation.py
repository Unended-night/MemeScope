"""Compare candidate evidence and archive propagation by category."""
import json
from pathlib import Path
import re
import sqlite3

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "result"
SNAPSHOTS = ROOT / "complete_data/artifacts/evidence-snapshots"
MONTHS = pd.period_range("2025-11", "2026-09", freq="M").astype(str)


def main():
    page = (OUT / "清洗数据语义关系图谱.html").read_text(encoding="utf-8")
    payload = json.loads(re.search(r'<script type="application/json" id="dataset">(.*?)</script>', page).group(1))
    semantic = pd.read_csv(OUT / "清洗语义候选证据.csv")
    labels = pd.read_csv(ROOT / "lifecycle_analysis/label_modeling/逐梗弱标签.csv")
    panel_names = {p["group"]: p["name"] for p in payload["panels"]}
    groups = {}
    for node in payload["nodes"]:
        if not node["external"]:
            for key in [node["id"], *(item["id"] for item in node.get("grouped", []))]:
                groups[key] = panel_names[node["community"]]
    data = labels[["meme_id", "名称", "弱标签_主导成因简", "显性烂梗标记"]].copy()
    data["展示分区"] = data.meme_id.map(groups).fillna("图外词条")
    data["AI负面义项候选"] = data.meme_id.isin(semantic["词条ID"])
    data["贬损污名弱标签"] = labels["弱标签_主导成因"].eq("L1_贬损污名")
    assert len(data) == 150 and data["贬损污名弱标签"].sum() == 49
    for field in ["展示分区", "弱标签_主导成因简"]:
        summary = data.groupby(field).agg(
            样本=("meme_id", "size"), AI负面义项候选=("AI负面义项候选", "sum"),
            贬损污名弱标签=("贬损污名弱标签", "sum"), 显性烂梗标记=("显性烂梗标记", "sum"),
        )
        print(field, summary.to_string(), sep="\n")

    current = json.loads((SNAPSHOTS / "CURRENT.json").read_text(encoding="utf-8"))
    path = SNAPSHOTS / current["snapshot_id"] / "evidence.sqlite3"
    with sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        posts = pd.read_sql_query("""SELECT month, COUNT(*) AS n FROM evidence_records
            WHERE role='post' AND month BETWEEN '2025-11' AND '2026-09' GROUP BY month""", conn)
        hits = pd.read_sql_query("""SELECT h.meme_id, r.month, COUNT(DISTINCT r.record_id) AS n
            FROM evidence_hits h JOIN evidence_records r ON h.record_id=r.record_id
            WHERE r.role='post' AND r.month BETWEEN '2025-11' AND '2026-09'
            GROUP BY h.meme_id,r.month""", conn)
    counts = hits.pivot(index="meme_id", columns="month", values="n").reindex(
        index=data.meme_id, columns=MONTHS).fillna(0).astype(int)
    rates = counts.div(posts.set_index("month").n.reindex(MONTHS), axis=1) * 1000
    timelines = []
    for key in counts.index:
        bins = counts.loc[key]
        curve = rates.loc[key]
        seen = [i for i, count in enumerate(bins) if count > 0]
        peak = int(curve.to_numpy().argmax()) if seen else None
        first = seen[0] if seen else None
        half = next((i - peak for i in range(peak + 1, len(MONTHS))
                     if curve.iloc[i] <= curve.iloc[peak] / 2), None) if peak is not None else None
        timelines.append({
            "meme_id": key, "总命中主帖": int(bins.sum()), "有命中月数": len(seen),
            "首个命中月": MONTHS[first] if first is not None else "",
            "峰值月": MONTHS[peak] if peak is not None else "",
            "首见至峰值月数": peak - first if peak is not None else None,
            "峰值每千帖命中": round(curve.max(), 3),
            "峰后首次半峰月数": half,
            "峰后可观测月数": len(MONTHS) - 1 - peak if peak is not None else None,
            **{f"{month}命中帖": int(bins[month]) for month in MONTHS},
            **{f"{month}每千帖": round(curve[month], 3) for month in MONTHS},
        })
    scored = data.merge(pd.DataFrame(timelines), on="meme_id", validate="one_to_one")
    scored.to_csv(OUT / "烂梗分析逐梗明细.csv", index=False, encoding="utf-8-sig")
    print("每月库内主帖", posts.to_dict("records"))
    for threshold in (20, 30, 50):
        for candidate in (True, False):
            part = scored[(scored["总命中主帖"] >= threshold) & (scored["AI负面义项候选"] == candidate)]
            half = part["峰后首次半峰月数"].dropna()
            eligible = part["峰后可观测月数"].gt(0).sum()
            print(threshold, candidate, len(part), "首峰中位", part["首见至峰值月数"].median(),
                  "首月已见", part["首个命中月"].eq(MONTHS[0]).sum(), "有后续", eligible,
                  "半峰事件", len(half), "半峰中位", half.median(), "峰在末月", len(part) - eligible)
    examples = ["鸡你太美", "巧乐兹（张雪峰的）", "我要验牌", "神金", "出生", "内卷", "绝绝子"]
    print(scored[scored["名称"].isin(examples)].iloc[:, :15].to_string(index=False))


if __name__ == "__main__":
    main()
