# -*- coding: utf-8 -*-
"""
烂梗成因建模 Step 1：从仓库已有标注派生「可复现的弱标签」。

输入（全部只读）：
  - E:/MemeScope/150个梗.xlsx                  人工成因/原意/现意（描述性文本）
  - E:/MemeScope/data/semantic_review.json     AI 逐源语义研读（非人类真值）
  - lifecycle_analysis/annotation_calibration/逐梗指标_标注校准版.csv

输出（仅写入 lifecycle_analysis/label_modeling/）：
  - 弱标签词典与方法.csv
  - 逐梗弱标签.csv
  - 弱标签分布.csv

重要声明：这些标签是从文本规则派生的弱监督标签，不是人类专家鉴定，
不可称为「烂梗真值」或用于评判具体词条。
"""
import json
import os
import re
import pandas as pd

ROOT = r"E:\MemeScope"
HERE = os.path.join(ROOT, "lifecycle_analysis", "label_modeling")
XLSX = os.path.join(ROOT, "150个梗.xlsx")
SEM = os.path.join(ROOT, "data", "semantic_review.json")
CAL = os.path.join(ROOT, "lifecycle_analysis", "annotation_calibration", "逐梗指标_标注校准版.csv")

# ---------------------------------------------------------------- 词典
# 六类成因机制。词串来自 150 条成因/现意实际用词，规则可审计、可复现。
RULES = {
    "L1_贬损污名": [
        "侮辱", "辱骂", "骂人", "污名", "贬损", "贬低", "攻击他人", "群体羞辱", "群体贬损",
        "群体性羞辱", "疾病标签", "残障", "弱势群体", "智力", "外貌", "身材羞辱", "卑微",
        "无能", "愚蠢", "迟钝", "脑残", "疯癫", "粗口", "脏话", "恶毒", "粗俗", "骂评",
        "带侮辱性", "攻击性", "性别对立", "地域偏见", "阶层标签", "以疾病骂人", "以文字游戏骂人",
        "病名", "污名化", "歧视", "嘲讽女性", "嘲讽男性", "攻击女性", "攻击男性", "没爹没妈",
        "骂人用语", "骂战", "贬称", "粗鲁称呼", "丑化", "人身攻击",
        "负面标签", "批评", "讽刺", "反讽", "病理化", "虚伪", "心机", "自私", "双标",
        "索取无度", "特权意识", "娇气", "不成熟", "缺乏责任感", "缺乏自知", "过度自信",
        "极端思维", "非黑即白", "犬儒", "看热闹", "拱火", "冷漠", "嘲弄", "贬义",
        "等级评价", "低层次", "低端", "劣质", "标签化", "污名化军人", "低级",
    ],
    "L2_谐音避讳替代": [
        "谐音", "近音", "空耳", "避讳", "规避", "敏感词", "审核", "替代词", "缩写", "首字母",
        "拼音", "输入法", "谐音化", "文字游戏", "字形替换", "截短", "缩略", "音译", "倒装",
        "倒读", "通假字", "形近", "异化", "谐音变形", "谐音替代", "近音词", "误传",
    ],
    "L3_事件名场面二创": [
        "影视", "电影", "综艺", "电视剧", "动画", "游戏", "主播", "网红", "博主", "直播",
        "采访", "台词", "名场面", "鬼畜", "二创", "恶搞", "魔性", "口头禅", "走红", "出圈",
        "翻红", "考古", "脱口秀", "歌曲", "短视频", "表情包", "模仿", "爆火", "带爆", "扩散",
        "网友翻出", "衍生", "配套台词", "魔性台词", "空耳", "鬼畜剪辑", "剪ing", "剪辑",
    ],
    "L4_语义泛化滥用": [
        "泛化", "泛用", "滥用", "过度使用", "扩大化", "万能", "语义扩大", "被泛用", "被泛化",
        "一切", "代名词", "万能话术", "万能回复", "被滥用于", "过度营销", "语义模糊", "扩大到",
        "被广泛用于", "万能堵嘴", "被泛用来", "语义异化", "过度渲染", "过度夸张", "被视为烂梗",
        "因滥用", "因过度", "逐渐被视为烂梗", "矫揉造作", "语言贫瘠",
    ],
    "L5_身份自嘲处境": [
        "自嘲", "打工人", "劳苦", "压榨", "打工", "失业", "就业", "学生", "做题家", "社畜",
        "自我描述", "自我调侃", "内耗", "拒绝内耗", "处境", "劳动处境", "工作辛苦", "被收割",
        "被使唤", "高强度用工", "职场", "寒门", "出身", "焦虑",
    ],
    "L6_中性亲和延伸": [
        "亲昵", "称赞", "夸赞", "鼓励", "可爱", "有趣", "正常用法", "祝福", "友好", "称呼语",
        "亲切", "喜爱", "赞美", "加油", "正面含义", "亲昵称呼", "戏称", "爱称", "可表达宠爱",
        "礼貌", "自我宽慰", "宽慰", "欣赏", "亲昵代称",
    ],
}
# 修正上面词典里误写的带引号词串（保持规则文本来源忠实）
RULES["L3_事件名场面二创"] = [x for x in RULES["L3_事件名场面二创"] if x not in ("鬼畜剪辑", "剪ing")]
RULES["L3_事件名场面二创"] += ["鬼畜剪辑", "剪辑"]
RULES["L4_语义泛化滥用"] = [x for x in RULES["L4_语义泛化滥用"] if x != "过度使用"]
RULES["L4_语义泛化滥用"] += ["过度使用"]
RULES["L6_中性亲和延伸"] = [x for x in RULES["L6_中性亲和延伸"] if x != "正常用法"]
RULES["L6_中性亲和延伸"] += ["正常用法"]

# 主导成因优先级：贬损 > 谐音避讳 > 泛化滥用 > 事件二创 > 身份自嘲 > 中性亲和
PRIORITY = ["L1_贬损污名", "L2_谐音避讳替代", "L4_语义泛化滥用",
            "L3_事件名场面二创", "L5_身份自嘲处境", "L6_中性亲和延伸"]

SHORT = {
    "L1_贬损污名": "贬损污名型",
    "L2_谐音避讳替代": "谐音避讳型",
    "L3_事件名场面二创": "事件二创型",
    "L4_语义泛化滥用": "泛化滥用型",
    "L5_身份自嘲处境": "身份自嘲型",
    "L6_中性亲和延伸": "中性亲和型",
}


def read_xlsx_rows():
    df = pd.read_excel(XLSX)
    # 第 0 行是表头（'网络梗汇总表', 'Unnamed: 1'...），数据 1..150 对应 m001..m150
    data = df.iloc[1:151].copy()
    out = []
    for j, (_, row) in enumerate(data.iterrows(), start=1):
        out.append({
            "meme_id": "m{:03d}".format(j),
            "名称": str(row.iloc[1]),
            "成因": str(row.iloc[2]),
            "原意": str(row.iloc[3]),
            "现意": str(row.iloc[4]),
        })
    return out


def read_semantic():
    d = json.load(open(SEM, encoding="utf-8"))
    out = {}
    for dr in d.get("definition_reviews", []):
        rid = dr.get("id")
        keys = [s.get("key", "") for s in dr.get("senses", [])]
        funcs = " | ".join(str(s.get("usage_function", "")) for s in dr.get("senses", []))
        summary = str(dr.get("reading_summary", ""))
        notes = " | ".join(str(x) for x in dr.get("boundary_notes", []))
        out[rid] = {
            "义项key": ",".join(keys),
            "义项功能文本": funcs,
            "研读摘要": summary,
            "边界说明": notes,
        }
    return out


def hits(text, words):
    return [w for w in words if w in text]


def main():
    xrows = read_xlsx_rows()
    sem = read_semantic()
    cal = pd.read_csv(CAL, encoding="utf-8-sig")
    cal_ids = set(cal["meme_id"])

    # 名称一致性核对
    cal_name = dict(zip(cal["meme_id"], cal["名称"]))
    mismatch = [r for r in xrows if str(cal_name.get(r["meme_id"], "")).strip() != r["名称"].strip()]
    print("名称不一致条数:", len(mismatch))
    for r in mismatch[:10]:
        print("  ", r["meme_id"], r["名称"], cal_name.get(r["meme_id"]))

    rows = []
    dict_rows = []
    for lab, words in RULES.items():
        for w in words:
            dict_rows.append({"成因机制": lab, "触发词": w})
    for r in xrows:
        mid = r["meme_id"]
        if mid not in cal_ids:
            continue
        # 文本源：人工成因 + 现意（原意多为中性来源，不纳入成因判定，避免误伤）
        txt = r["成因"] + "||" + r["现意"]
        s = sem.get(mid, {})
        # AI 义项文本只作为「辅助证据」列，不参与弱标签计算（避免同源循环）
        flags = {}
        matched = {}
        for lab, words in RULES.items():
            m = hits(txt, words)
            flags[lab] = 1 if m else 0
            matched[lab] = "、".join(m)
        # 主导成因：按优先级取第一个命中
        dom = ""
        for lab in PRIORITY:
            if flags[lab]:
                dom = lab
                break
        if not dom:
            dom = "L0_未归类"
        # 负面风险弱标签：以「是否指向对人的贬损/污名」为核心，而非是否出现过"烂梗"字样。
        # 显性"烂梗"字样单独记录为「显性烂梗标记」，不直接等同于贬损污名。
        explicit = "烂梗" in txt
        if flags["L1_贬损污名"]:
            risk = "高"
        elif flags["L4_语义泛化滥用"]:
            risk = "中"
        elif flags["L6_中性亲和延伸"] and not flags["L1_贬损污名"]:
            risk = "低"
        else:
            risk = "未判定"
        rows.append({
            "meme_id": mid, "名称": r["名称"],
            "弱标签_主导成因": dom,
            "弱标签_主导成因简": SHORT.get(dom, "未归类"),
            "弱标签_风险等级": risk,
            "显性烂梗标记": int(explicit),
            "机制标志_L1_贬损污名": flags["L1_贬损污名"],
            "机制标志_L2_谐音避讳替代": flags["L2_谐音避讳替代"],
            "机制标志_L3_事件名场面二创": flags["L3_事件名场面二创"],
            "机制标志_L4_语义泛化滥用": flags["L4_语义泛化滥用"],
            "机制标志_L5_身份自嘲处境": flags["L5_身份自嘲处境"],
            "机制标志_L6_中性亲和延伸": flags["L6_中性亲和延伸"],
            "命中词_L1": matched["L1_贬损污名"],
            "命中词_L2": matched["L2_谐音避讳替代"],
            "命中词_L3": matched["L3_事件名场面二创"],
            "命中词_L4": matched["L4_语义泛化滥用"],
            "命中词_L5": matched["L5_身份自嘲处境"],
            "命中词_L6": matched["L6_中性亲和延伸"],
            "AI义项key": s.get("义项key", ""),
            "AI义项功能文本": s.get("义项功能文本", ""),
            "AI研读摘要": s.get("研读摘要", ""),
            "人工成因": r["成因"], "人工现意": r["现意"],
            "标签来源声明": "文本规则派生弱标签;非人类专家真值;semantic_accuracy_measured=false",
        })

    lab = pd.DataFrame(rows)
    dict_df = pd.DataFrame(dict_rows)
    dist = lab.groupby(["弱标签_主导成因", "弱标签_风险等级"]).size().reset_index(name="条数")
    dist2 = lab["弱标签_主导成因"].value_counts().rename_axis("弱标签_主导成因").reset_index(name="条数")
    dist2["占比"] = (dist2["条数"] / len(lab)).round(4)
    dist3 = lab["弱标签_风险等级"].value_counts().rename_axis("弱标签_风险等级").reset_index(name="条数")
    dist3["占比"] = (dist3["条数"] / len(lab)).round(4)
    comb = pd.concat([
        dist2.assign(维度="主导成因", 取值=dist2["弱标签_主导成因"])[["维度", "取值", "条数", "占比"]],
        dist3.assign(维度="风险等级", 取值=dist3["弱标签_风险等级"])[["维度", "取值", "条数", "占比"]],
    ], ignore_index=True)

    dict_df.to_csv(os.path.join(HERE, "弱标签词典与方法.csv"), index=False, encoding="utf-8-sig")
    lab.to_csv(os.path.join(HERE, "逐梗弱标签.csv"), index=False, encoding="utf-8-sig")
    comb.to_csv(os.path.join(HERE, "弱标签分布.csv"), index=False, encoding="utf-8-sig")

    print("=== 主导成因分布 ===")
    print(dist2.to_string(index=False))
    print("=== 风险等级分布 ===")
    print(dist3.to_string(index=False))
    print("=== 多标签命中数（机制标志合计）===")
    cnt = lab[[c for c in lab.columns if c.startswith("机制标志_")]].sum(axis=1)
    print(cnt.value_counts().sort_index().to_string())
    print("已写出:", "逐梗弱标签.csv / 弱标签词典与方法.csv / 弱标签分布.csv")


if __name__ == "__main__":
    main()
