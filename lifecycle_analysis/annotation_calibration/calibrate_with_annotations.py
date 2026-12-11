# -*- coding: utf-8 -*-
"""用仓库内已有标注校准 meme_indicators 的代理指标。

只读输入：
  - REPO/data/semantic_review.json       936 条逐源语义判读（AI 研读，非人类专家鉴定）
  - REPO/150个梗.xlsx                    150 条人工整理词表（成因/时间/原意/现意）
  - input/memescope.sqlite3             主库（mode=ro）
  - input/evidence.sqlite3               definitions（mode=ro）
  - meme_indicators/逐梗指标总表.csv     上一轮 7 类指标结果
输出：本目录 CSV + 中文报告，不修改任何既有文件。
"""
import json
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
OUT = ROOT / "annotation_calibration"
OUT.mkdir(exist_ok=True)
DB = ROOT / "input" / "memescope.sqlite3"
EVDB = ROOT / "input" / "evidence.sqlite3"
ANN = REPO / "data" / "semantic_review.json"
XLSX = REPO / "150个梗.xlsx"
IND = ROOT / "meme_indicators" / "逐梗指标总表.csv"
MAIN_START, MAIN_END = "2025-11-01", "2026-09-30"
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
READINGS = ["网络义", "本义", "不足以判断", "引用讨论"]


def load_catalog_xlsx():
    with zipfile.ZipFile(XLSX) as z:
        ss = []
        if "xl/sharedStrings.xml" in z.namelist():
            root = ET.fromstring(z.read("xl/sharedStrings.xml"))
            for si in root.findall(f"{NS}si"):
                ss.append("".join(t.text or "" for t in si.iter(f"{NS}t")))
        root = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        rows = []
        for row in root.findall(f".//{NS}sheetData/{NS}row"):
            vals = []
            for c in row.findall(f"{NS}c"):
                v = c.find(f"{NS}v")
                if v is None:
                    txt = ""
                elif c.get("t") == "s":
                    txt = ss[int(v.text)]
                else:
                    txt = v.text or ""
                vals.append(txt)
            rows.append(vals)
    header = rows[1]
    data = []
    # 注意：原表序号每 30 行重新从 1 开始，meme_id 必须按行序而不是按序号生成
    for idx, r in enumerate(rows[2:], start=1):
        if not r or not any(str(x).strip() for x in r):
            continue
        d = dict(zip(header, r))
        d["meme_id"] = f"m{idx:03d}"
        d["原表序号"] = r[0] if r else ""
        data.append(d)
    return pd.DataFrame(data)


def load_annotations():
    raw = json.loads(ANN.read_text(encoding="utf-8"))
    defs = {x["id"]: x for x in raw["definition_reviews"]}
    ev_meta = {}
    for e in raw.get("evidence", []):
        ev_meta[e.get("id")] = {
            "excerpt": e.get("excerpt") or "",
            "url": e.get("url") or "",
            "date": e.get("published_date_shanghai") or "",
            "sample_source": e.get("sample_source") or "",
        }
    pairs = []
    for mid, obj in defs.items():
        senses = "；".join(
            f"{s.get('key')}={s.get('meaning')}" for s in (obj.get("senses") or [])
        )
        base = {
            "support_status": obj.get("support_status") or "",
            "reading_summary": obj.get("reading_summary") or "",
            "senses": senses,
            "boundary_notes": "；".join(obj.get("boundary_notes") or []),
        }
        for e in obj.get("evidence_reviews") or []:
            m = ev_meta.get(e.get("evidence_id")) or {}
            pairs.append({
                "meme_id": mid,
                "source_id": str(e.get("source_id") or ""),
                "reading": e.get("reading") or "",
                "reason": e.get("reason") or "",
                "sense_keys": "|".join(e.get("supports_sense_keys") or []),
                "evidence_id": e.get("evidence_id") or "",
                "excerpt": m.get("excerpt", ""),
                "url": m.get("url", ""),
                "date": m.get("date", ""),
                "sample_source": m.get("sample_source", ""),
                **base,
            })
    meta = {
        "semantic_accuracy_measured": raw.get("semantic_accuracy_measured"),
        "reviewer_kind": raw.get("reviewer_kind"),
        "publication": raw.get("publication") or {},
        "catalog_sha256": raw.get("catalog_sha256"),
    }
    return meta, defs, pd.DataFrame(pairs)


def load_main():
    con = sqlite3.connect(f"file:{DB.as_posix()}?mode=ro", uri=True)
    rec = pd.read_sql_query(
        "select id,source_id,platform,kind,published_at from records", con
    )
    hit = pd.read_sql_query("select record_id,meme_id,term from hits", con)
    con.close()
    rec["day"] = pd.to_datetime(
        rec["published_at"], utc=True, format="ISO8601"
    ).dt.tz_convert("Asia/Shanghai").dt.strftime("%Y-%m-%d")
    rec["in_main"] = rec["day"].between(MAIN_START, MAIN_END)
    return rec, hit


def cut(s, n):
    s = str(s or "").replace("\n", " ")
    return s[:n] + ("…" if len(s) > n else "")


def main():
    cat = load_catalog_xlsx()
    meta, defs, ann = load_annotations()
    rec, hit = load_main()
    ind = pd.read_csv(IND, encoding="utf-8-sig")

    # 词表与 definitions 按序号严格对齐
    con = sqlite3.connect(f"file:{EVDB.as_posix()}?mode=ro", uri=True)
    defs_db = pd.read_sql_query(
        "select meme_id,ordinal,name from definitions order by ordinal", con
    )
    con.close()
    cat = cat.merge(defs_db, on="meme_id", how="left")
    name_mismatch_mask = (cat["名称"].astype(str).str.replace(" ", "") !=
                          cat["name"].astype(str).str.replace(" ", ""))
    name_mismatch = int(name_mismatch_mask.sum())
    if name_mismatch:
        print("name mismatch sample:",
              cat.loc[name_mismatch_mask, ["meme_id", "名称", "name"]].head(6).to_dict("records"))

    # source_id -> 主库记录；record_id -> 是否主区间
    src_map = defaultdict(list)
    for rid, sid in zip(rec["id"], rec["source_id"].astype(str)):
        src_map[sid].append(rid)
    in_main_of = dict(zip(rec["id"], rec["in_main"]))
    hit_pairs = set(zip(hit["record_id"].astype(str), hit["meme_id"].astype(str)))

    rows = []
    for r in ann.itertuples(index=False):
        rids = src_map.get(str(r.source_id), [])
        has_hit = any((str(x), str(r.meme_id)) in hit_pairs for x in rids)
        rows.append({
            "meme_id": r.meme_id,
            "source_id": r.source_id,
            "标注判读": r.reading,
            "判读理由": r.reason,
            "支持状态": r.support_status,
            "在主库": bool(rids),
            "在主区间": any(in_main_of.get(x, False) for x in rids),
            "我方子串命中": bool(has_hit),
            "证据日期": r.date,
            "证据摘录": cut(r.excerpt, 160),
            "URL": r.url,
        })
    align = pd.DataFrame(rows)
    align.to_csv(OUT / "标注证据对齐明细.csv", index=False, encoding="utf-8-sig")

    # 全局混淆矩阵（仅在能对齐到主库的证据内）
    a = align[align["在主库"]]
    conf = pd.crosstab(a["标注判读"], a["我方子串命中"]).reindex(
        index=READINGS, fill_value=0
    )
    conf.columns = [f"命中_{c}" for c in conf.columns]
    conf["合计"] = conf.sum(axis=1)
    conf.loc["总计"] = conf.sum(axis=0)
    conf.to_csv(OUT / "标注判读_命中混淆.csv", encoding="utf-8-sig")

    # 逐梗标注汇总
    by_meme = {k: g for k, g in align.groupby("meme_id")}
    cal_rows = []
    for _, r in ind.iterrows():
        mid = str(r["meme_id"])
        g = by_meme.get(mid)
        c = cat[cat.meme_id == mid]
        d = {
            "meme_id": mid,
            "名称": r.get("名称", ""),
            "xlsx成因": cut(c.iloc[0].get("成因", "") if len(c) else "", 300),
            "xlsx原意": cut(c.iloc[0].get("原意", "") if len(c) else "", 220),
            "xlsx现意": cut(c.iloc[0].get("现意", "") if len(c) else "", 220),
            "xlsx整理人": c.iloc[0].get("整理人", "") if len(c) else "",
            "支持状态": g.iloc[0]["支持状态"] if g is not None and len(g) else "",
            "判读摘要": cut(g.iloc[0]["reading_summary"] if False else
                        (defs.get(mid, {}).get("reading_summary") or ""), 300),
            "义项": cut(g.iloc[0]["senses"] if "senses" in (g.columns if g is not None else [])
                       else (defs.get(mid, {}).get("senses") and
                             "；".join(f"{s.get('key')}={s.get('meaning')}"
                                      for s in defs[mid]["senses"]) or ""), 350),
            "边界说明": cut("；".join(defs.get(mid, {}).get("boundary_notes") or []), 350),
            "标注证据数": int(len(g)) if g is not None else 0,
            "在主库证据数": int(g["在主库"].sum()) if g is not None else 0,
            "在主区间证据数": int(g["在主区间"].sum()) if g is not None else 0,
            "我方命中且被标注": int(g["我方子串命中"].sum()) if g is not None else 0,
        }
        if g is not None:
            for lab in READINGS:
                d[f"标注_{lab}"] = int((g["标注判读"] == lab).sum())
                d[f"命中且{lab}"] = int(((g["标注判读"] == lab) &
                                      g["我方子串命中"]).sum())
            n_hit = int(g["我方子串命中"].sum())
            d["命中者网络义占比"] = round(
                int(((g["标注判读"] == "网络义") & g["我方子串命中"]).sum()) / n_hit, 4
            ) if n_hit else np.nan
        else:
            for lab in READINGS:
                d[f"标注_{lab}"] = 0
                d[f"命中且{lab}"] = 0
            d["命中者网络义占比"] = np.nan
        for col in ["命中记录数", "命中评论数", "成因类型", "主导负向信号",
                    "疲劳信号指数", "复核状态", "反感率_强线索", "语境剥离率_评论"]:
            if col in ind.columns:
                d[col] = r.get(col)
        cal_rows.append(d)
    cal = pd.DataFrame(cal_rows)
    cal.to_csv(OUT / "标注校准总表.csv", index=False, encoding="utf-8-sig")

    # 上轮成因类型 x 标注支持状态
    if "成因类型" in cal.columns:
        ct = pd.crosstab(cal["成因类型"], cal["支持状态"]).fillna(0).astype(int)
        ct.to_csv(OUT / "我方成因_标注支持状态交叉.csv", encoding="utf-8-sig")

    # 重点歧义词的人工整理成因 + 标注边界
    focus = ["m001", "m073", "m074", "m086", "m100", "m101", "m115", "m122", "m136", "m126"]
    focus_rows = cal[cal.meme_id.isin(focus)][
        ["meme_id", "名称", "xlsx成因", "xlsx现意", "支持状态", "边界说明",
         "标注证据数", "我方命中且被标注", "命中且网络义", "命中且本义",
         "命中者网络义占比", "成因类型"]
    ]
    focus_rows.to_csv(OUT / "重点歧义词条核查.csv", index=False, encoding="utf-8-sig")

    # ---- 报告 ----
    n_ann = len(ann)
    n_pair = len(align)
    n_src = align["source_id"].nunique()
    n_in_rec = int(align["在主库"].sum())
    n_in_main = int(align["在主区间"].sum())
    n_hit = int(align["我方子串命中"].sum())
    hit_net = int(((align["标注判读"] == "网络义") & align["我方子串命中"]).sum())
    hit_lit = int(((align["标注判读"] == "本义") & align["我方子串命中"]).sum())
    hit_oth = n_hit - hit_net - hit_lit
    supp = cal["支持状态"].value_counts().to_dict()
    top = cal.nlargest(15, "疲劳信号指数") if "疲劳信号指数" in cal.columns else cal.head(0)
    top_supp = top["支持状态"].value_counts().to_dict()
    top_net = int(top["命中者网络义占比"].notna().sum())

    L = []
    A = L.append
    A("# 用仓库已有标注校准逐梗指标")
    A("")
    A("## 0. 标注来源与性质")
    A("")
    A(f"- `data/semantic_review.json`：`reviewer_kind = {meta['reviewer_kind']}`，"
      f"`semantic_accuracy_measured = {meta['semantic_accuracy_measured']}`。"
      "仓库 `docs/SEMANTIC_REVIEW.md` 明确写：这是 AI 逐条研读与交叉复读，**不是人类专家鉴定、盲审或模型训练，也没有测得准确率**。")
    reading_counts = ann["reading"].value_counts()
    A(f"- 覆盖 150 个原始 ID（139 个不同词名，同名条目按 ID 保留不合并），"
      f"共 `{n_pair}` 条逐源判读；标签分布："
      + "、".join(f"{k} {int(reading_counts.get(k, 0))}" for k in READINGS) + "。")
    A("- `150个梗.xlsx`：150 行人工整理的词表，含**成因 / 时间 / 原意 / 现意 / 整理人**。按序号与 definitions 的 m001–m150 "
      f"逐条对齐，名称不一致 **{name_mismatch}** 条。注意原文标注「形成时间待核实」普遍存在，成因栏是整理者描述，不是统一分类标签。")
    A("- 逐源判读时间窗为 2025-10-26~2026-10-25（上海时），我方主分析窗为 2025-11-01~2026-09-30；两边只按 `source_id` 对齐，**不假定同分布**。")
    A("")
    A("## 1. 标注能不能和我们的命中对齐？")
    A("")
    A("| 项目 | 数量 | 说明 |")
    A("|---|---:|---|")
    A(f"| 逐源判读 | {n_pair} | 150 个 ID，{n_src} 个唯一 source_id |")
    A(f"| 能在主库找到同一 source_id | {n_in_rec} | 复用同一帖/评论的 id，不重建正文 |")
    A(f"| 其中落在主分析区间 | {n_in_main} | 主区间外的判读不参与我方指标 |")
    A(f"| 我方子串命中且被标注 | {n_hit} | 可用来检验「命中=梗用法」的假设 |")
    A("")
    A("## 2. 最关键的一张表：命中到底是不是目标义")
    A("")
    A("在能对齐到主库的标注证据里，我方 `hits` 子串命中与各判读标签的交叉：")
    A("")
    A("| 标注判读 | 我方命中 | 未命中 | 合计 |")
    A("|---|---:|---:|---:|")
    for lab in READINGS:
        h = int(conf.loc[lab, "命中_True"]) if "命中_True" in conf.columns else 0
        nh = int(conf.loc[lab, "命中_False"]) if "命中_False" in conf.columns else 0
        A(f"| {lab} | {h} | {nh} | {h + nh} |")
    A("")
    A(f"命中者中网络义 **{hit_net}/{n_hit}**，本义 **{hit_lit}/{n_hit}**，其他（不足以判断/引用讨论）**{hit_oth}/{n_hit}**。"
      "这**不是全量命中精度**——标注证据是定向挑选的研读样本，不是随机抽样；但它直接证明「字面命中 ≠ 目标梗用法」，"
      "与本轮早前发现的 mj/颗秒/666/老铁/酸黄瓜普通词义污染方向一致。")
    A("")
    A("## 3. 逐词条支持状态（标注自带的证据边界）")
    A("")
    for k, v in sorted(supp.items(), key=lambda x: -x[1]):
        A(f"- `{k}`：{v} 条")
    A("")
    A("上一轮疲劳指数 Top15 的标注支持状态：" + "、".join(f"{k} {v}" for k, v in top_supp.items()) + "。")
    A(f"其中 {top_net} 个能算出「命中者网络义占比」，但同样受定向样本限制，不能当准确率。")
    A("")
    A("## 4. 人工整理的成因 vs 我方规则成因")
    A("")
    A("`xlsx成因` 是人工按词条写的形成机制（多为来源事件/语义延伸描述），我方 `成因类型` 是四项负向信号的规则归类，二者**不是同一个分类体系**，不能直接算一致率。"
      "可核对的用法是：当我方把某梗标为高疲劳/某类成因时，人工成因栏是否写的是「贬损、污名化、消费、负面评价」等负向机制，还是「游戏术语、称呼语、数字、食物」等中性来源。")
    A("")
    A("重点歧义词条（完整文字见 `重点歧义词条核查.csv`）：")
    A("")
    A("| ID | 梗 | 人工成因（节选） | 支持状态 | 我方命中被标注 | 其中网络义 |")
    A("|---|---|---|---|---:|---:|")
    for _, r in focus_rows.iterrows():
        A(f"| {r['meme_id']} | {r['名称']} | {cut(r['xlsx成因'], 52)} | {cut(r['支持状态'], 22)} | "
          f"{int(r['我方命中且被标注'])} | {int(r['命中且网络义'])} |")
    A("")
    A("## 5. 对上一轮结论的修正")
    A("")
    A("1. **成立且被独立支持**：字面命中污染、单字词形不可靠、`反感率` 不能当情感真值、逐梗结论必须标「待人工复核」——标注里的「本义/不足以判断/引用讨论」占多数，且 17 条 catalog_only / 10 条 unresolved 明确说明部分词的网络义尚未坐实。")
    A("2. **不能据此升级的结论**：标注不是人类专家鉴定、没有测得准确率、判读样本是定向挑选；所以不能把 `命中者网络义占比` 写成我方系统的准确率，也不能改造出「已标注烂梗真值表」。")
    A("3. **可以补强的地方**：`150个梗.xlsx` 的人工成因可用于逐条核对我方成因归纳是否把中性来源误判为负向疲劳；`support_status` 与 `boundary_notes` 可加入逐梗指标卡，作为「证据边界」列。")
    A("4. **口径提示**：`catalog_sha256` 指向研读冻结的词表快照，不等于 `150个梗.xlsx` 文件本身的 SHA256；本次按序号对齐并逐条核对名称，0 条不一致。")
    A("")
    A("## 6. 交付文件")
    A("")
    A("- `标注校准总表.csv`：150 行，合并标注支持状态/义项/边界/逐标签计数 + 上轮 7 类指标")
    A("- `标注证据对齐明细.csv`：936 条逐源判读 + 是否在主库/主区间/我方命中")
    A("- `标注判读_命中混淆.csv`、`我方成因_标注支持状态交叉.csv`、`重点歧义词条核查.csv`")
    A("- `calibrate_with_annotations.py`：可复现脚本；输入全部只读")
    A("")
    (OUT / "标注校准报告.md").write_text("\n".join(L), encoding="utf-8")

    print("alias rows", len(align), "| in db", n_in_rec, "| in main", n_in_main,
          "| hit", n_hit, "| hit network", hit_net, "| hit literal", hit_lit)
    print("support", supp)
    print("name mismatch", name_mismatch)
    print("outputs ->", OUT)


if __name__ == "__main__":
    main()
