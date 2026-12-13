# -*- coding: utf-8 -*-
"""把标注校准结果并入逐梗交付物（不覆盖既有文件）。"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "annotation_calibration"
IND_DIR = ROOT / "meme_indicators"

ind = pd.read_csv(IND_DIR / "逐梗指标总表.csv", encoding="utf-8-sig")
cal = pd.read_csv(OUT / "标注校准总表.csv", encoding="utf-8-sig")
focus = pd.read_csv(OUT / "重点歧义词条核查.csv", encoding="utf-8-sig")

# 1) 标注校准版主表：原 7 类指标原样保留，追加标注列
add_cols = [
    "支持状态", "xlsx成因", "xlsx原意", "xlsx现意", "xlsx整理人",
    "判读摘要", "义项", "边界说明", "标注证据数", "在主库证据数", "在主区间证据数",
    "我方命中且被标注", "标注_网络义", "标注_本义", "标注_不足以判断", "标注_引用讨论",
    "命中且网络义", "命中且本义", "命中且不足以判断", "命中且引用讨论",
    "命中者网络义占比",
]
extra = cal[["meme_id"] + add_cols].copy()
extra = extra.rename(columns={
    "支持状态": "标注支持状态",
    "xlsx成因": "人工整理成因",
    "xlsx原意": "人工整理原意",
    "xlsx现意": "人工整理现意",
    "xlsx整理人": "人工整理人",
    "判读摘要": "标注判读摘要",
    "义项": "标注义项",
    "边界说明": "标注边界说明",
})
merged = ind.merge(extra, on="meme_id", how="left", validate="one_to_one")


def grade(r):
    s = str(r.get("标注支持状态") or "").strip()
    if s in ("catalog_only", "unresolved", "", "nan"):
        return "C-网络义未坐实"
    net = r.get("命中者网络义占比")
    if pd.isna(net):
        return "B-有标注证据但无可比命中"
    return "A-有语境支持且命中网络义过半" if net >= 0.5 else "B-命中网络义不足半"


merged["标注证据等级"] = merged.apply(grade, axis=1)


def hint(r):
    s = str(r.get("标注支持状态") or "").strip()
    if s in ("catalog_only", "unresolved", "", "nan"):
        return "标注未坐实网络义；我方逐梗指标不可单独作烂梗判定。"
    net = r.get("命中者网络义占比", r.get("命中者网络义占比"))
    if pd.isna(net):
        return "有人工研读证据，但无可与命中直接对照的样本，保持待复核。"
    if net < 0.5:
        return "命中样本中网络义不足一半，先做词义消歧再解读指标。"
    return "有冻结语境支持且命中样本网络义过半，可保留为候选；仍需人工复核。"


merged["标注复核提示"] = merged.apply(hint, axis=1)
merged.to_csv(OUT / "逐梗指标_标注校准版.csv", index=False, encoding="utf-8-sig")

# 2) 150 条逐梗补充卡（只放标注侧信息，不重复原 7 类指标全文）
L = []
A = L.append
A("# 逐梗标注补充卡（150 条）")
A("")
A("配合 `meme_indicators/逐梗指标卡.md` 使用。本文件只补标注侧证据边界；等级 A/B/C 是**本脚本按支持状态和命中样本网络义占比做的操作性分层**，不是标注方给出的官方分级。")
A("")
A("| 等级 | 含义 |")
A("|---|---|")
A("| A | 有冻结语境支持，且可对照命中样本中网络义过半 |")
A("| B | 有支持但未坐实（命中网络义不足半 / 无可比命中） |")
A("| C | 标注为 catalog_only / unresolved / 空，网络义尚未坐实 |")
A("")
for _, r in merged.iterrows():
    net = r.get("命中者网络义占比")
    net_s = "n/a" if pd.isna(net) else f"{float(net):.3f}"
    A(f"## {r['meme_id']} · {r['名称']} · {r['标注证据等级']}")
    A("")
    A(f"- **人工整理成因**：{r['人工整理成因'] or '（空）'}")
    A(f"- **原意 → 现意**：{r['人工整理原意'] or '（空）'} → {r['人工整理现意'] or '（空）'}")
    A(f"- **标注支持状态**：{r['标注支持状态'] or '（空）'}　|　标注证据 {int(r['标注证据数'])} 条，主库可对齐 {int(r['在主库证据数'])} 条，主区间 {int(r['在主区间证据数'])} 条")
    A(f"- **判读摘要**：{r['标注判读摘要'] or '（空）'}")
    A(f"- **义项**：{r['标注义项'] or '（空）'}")
    A(f"- **边界说明**：{r['标注边界说明'] or '（空）'}")
    A(f"- **命中样本**：我方命中且被标注 {int(r['我方命中且被标注'])} 条；网络义 {int(r['命中且网络义'])} / 本义 {int(r['命中且本义'])} / 不足以判断 {int(r['命中且不足以判断'])} / 引用讨论 {int(r['命中且引用讨论'])}；网络义占比 {net_s}")
    A(f"- **复核提示**：{r['标注复核提示']}")
    A("")
(OUT / "逐梗标注补充卡.md").write_text("\n".join(L), encoding="utf-8")

# 3) 疲劳 Top15 / 重点歧义词：成因对照
top = merged.nlargest(15, "疲劳信号指数")
keys = set(top["meme_id"]) | set(focus["meme_id"])
sub = merged[merged.meme_id.isin(keys)].copy()
rank = {m: i + 1 for i, m in enumerate(top["meme_id"])}
sub["疲劳排名"] = sub["meme_id"].map(rank).astype("Int64")
sub = sub.sort_values(["疲劳排名", "meme_id"], na_position="last")
L2 = []
A = L2.append
A("# 烂梗成因：规则推断 vs 人工整理成因 vs 语义标注")
A("")
A("三列来自不同层级，不能互相替代：")
A("")
A("- **我方规则成因**：由语境剥离率/重复率/反感线索/爆发集中度的百分位排名与阈值推出，属于可解释的操作性指标，不是价值判断。")
A("- **人工整理成因**：`150个梗.xlsx` 整理者写的形成机制（来源事件、语义延伸、传播场景），不是「是否烂梗」标签。")
A("- **语义标注**：`semantic_review.json` 的 AI 逐源判读与支持状态，明确 `semantic_accuracy_measured=false`、非人类专家鉴定。")
A("")
A("| 疲劳排名 | ID | 梗 | 我方规则成因 | 主导信号 | 疲劳指数 | 标注等级 | 支持状态 | 人工整理成因（节选） | 命中样本网络义 | 复核提示 |")
A("|---:|---|---|---|---|---:|---|---|---|---:|---|")
for _, r in sub.iterrows():
    net = r.get("命中者网络义占比")
    net_s = "n/a" if pd.isna(net) else f"{float(net):.1%}"
    fat = r.get("疲劳信号指数")
    fat_s = "n/a" if pd.isna(fat) else f"{float(fat):.1f}"
    A(f"| {'' if pd.isna(r['疲劳排名']) else r['疲劳排名']} | {r['meme_id']} | {r['名称']} | "
      f"{r.get('成因类型', '')} | {r.get('主导负向信号', '')} | {fat_s} | {r['标注证据等级']} | "
      f"{r['标注支持状态'] or '空'} | {str(r['人工整理成因'] or '（空）')[:70]} | {net_s} | {r['标注复核提示']} |")
A("")
A("## 对照后能说什么")
A("")
A(f"- 本表 {len(sub)} 个梗中，标注等级 C（网络义未坐实）有 {int((sub['标注证据等级'].str.startswith('C')).sum())} 个；"
  f"B 有 {int((sub['标注证据等级'].str.startswith('B')).sum())} 个；"
  f"A 有 {int((sub['标注证据等级'].str.startswith('A')).sum())} 个。")
A("- 等级 A 只表示「有冻结语境支持 + 可对照命中样本网络义过半」，**不等于确认是烂梗**；等级 C 的梗我方指标基本不能解释成负面传播机制。")
A("- 人工成因栏若写的是游戏术语、数字、称呼语、食物或普通词义（如 mj、颗秒、666、老铁、酸黄瓜、给、米），与我方规则判出的高疲劳相冲突时，优先按「字面污染」处理，需先消歧。")
A("- 本表不推翻上一轮的逐梗指标，只给出**哪些指标在标注视角下可用、哪些必须降级**。")
(OUT / "成因归纳_标注对照.md").write_text("\n".join(L2), encoding="utf-8")

# 4) 更新主报告中的两处数字与交付清单
rep = OUT / "标注校准报告.md"
text = rep.read_text(encoding="utf-8")
text = text.replace("17 条 catalog_only / 10 条 unresolved", "17 条 catalog_only / 9 条 unresolved")
text = text.replace(
    "- `150个梗.xlsx`：150 行人工整理的词表，含**成因 / 时间 / 原意 / 现意 / 整理人**。按序号与 definitions 的 m001–m150 逐条对齐，名称不一致 **0** 条。",
    "- `150个梗.xlsx`：150 行人工整理的词表，含**成因 / 时间 / 原意 / 现意 / 整理人**。原表序号每 30 行从 1 重新开始，因此按**行序**（而非序号列）与 definitions 的 m001–m150 对齐，名称不一致 **0** 条。",
)
text = text.replace(
    "- `calibrate_with_annotations.py`：可复现脚本；输入全部只读",
    "- `逐梗指标_标注校准版.csv`：在原 7 类指标后追加标注支持状态、人工成因、义项、边界说明、命中样本判读与证据等级，并保持原指标列不变\n"
    "- `逐梗标注补充卡.md`：150 条标注补充卡（A/B/C 分层）\n"
    "- `成因归纳_标注对照.md`：疲劳 Top15 + 重点歧义词的规则成因 / 人工成因 / 语义标注三列对照\n"
    "- `calibrate_with_annotations.py`、`build_labeled_deliverables.py`：可复现脚本；输入全部只读",
)
rep.write_text(text, encoding="utf-8")

print("merged", merged.shape, "| grades", merged["标注证据等级"].value_counts().to_dict())
print("focus/compare rows", len(sub))
print("outputs ->", OUT)
