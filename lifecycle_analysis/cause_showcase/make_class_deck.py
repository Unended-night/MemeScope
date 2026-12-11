"""Build the classroom PowerPoint using native Office text and geometry."""
from pathlib import Path

import pandas as pd
from scipy.stats import fisher_exact
from win32com.client import DispatchEx

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "result"
WORK = Path(__file__).resolve().parent / "ppt_preview"
WORK.mkdir(exist_ok=True)
DATA = pd.read_csv(OUT / "烂梗分析逐梗明细.csv")
FONT = "Microsoft YaHei"
INK, MUTED, BG = "182F2C", "465F59", "F7F8F3"
GREEN, TEAL, GOLD, ROSE = "247362", "407D9D", "B4712F", "AD5364"
LINE, WHITE = "D8E3DA", "FFFFFF"
W, H = 960, 540


def rgb(value):
    return int(value[0:2], 16) + 256 * int(value[2:4], 16) + 65536 * int(value[4:6], 16)


def text(slide, msg, x, y, w, h, size=17, color=INK, bold=False, align=1):
    box = slide.Shapes.AddTextbox(1, x, y, w, h)
    frame = box.TextFrame
    frame.MarginLeft = frame.MarginRight = frame.MarginTop = frame.MarginBottom = 0
    frame.WordWrap = -1
    run = frame.TextRange
    run.Text = msg
    run.Font.Name = FONT
    run.Font.NameFarEast = FONT
    run.Font.Size = size
    run.Font.Bold = -1 if bold else 0
    run.Font.Color.RGB = rgb(color)
    run.ParagraphFormat.Alignment = align
    return box


def rect(slide, x, y, w, h, fill, kind=1):
    s = slide.Shapes.AddShape(kind, x, y, w, h)
    s.Fill.ForeColor.RGB = rgb(fill)
    s.Line.Visible = 0
    return s


def line(slide, x1, y1, x2, y2, color=LINE, weight=1):
    s = slide.Shapes.AddLine(x1, y1, x2, y2)
    s.Line.ForeColor.RGB = rgb(color)
    s.Line.Weight = weight


def slide(deck, title=None, subtitle=None, source=None):
    s = deck.Slides.Add(deck.Slides.Count + 1, 12)
    s.FollowMasterBackground = 0
    s.Background.Fill.ForeColor.RGB = rgb(BG)
    if title:
        text(s, title, 54, 36, 852, 53, 31, bold=True)
        text(s, subtitle, 55, 95, 850, 35, 14, MUTED)
        line(s, 54, 497, 906, 497)
        text(s, "MemeScope  ·  数据科学与工程", 54, 508, 450, 16, 9, MUTED)
        text(s, str(deck.Slides.Count).zfill(2), 862, 508, 44, 16, 9, MUTED, align=3)
    if source:
        s.NotesPage.Shapes.Placeholders(2).TextFrame.TextRange.Text = source
    return s


def group_bar(s, label, count, total, y, color):
    text(s, label, 58, y - 2, 166, 29, 16, bold=True)
    rect(s, 226, y + 2, 410, 14, "E3EBE4")
    if count:
        rect(s, 226, y + 2, 410 * (count / total) / .30, 14, color)
    text(s, f"{count}/{total}   {count/total:.1%}", 656, y - 2, 178, 27, 16, color, True)


def make():
    app = DispatchEx("PowerPoint.Application")
    deck = app.Presentations.Add(False)
    deck.PageSetup.SlideWidth = W
    deck.PageSetup.SlideHeight = H
    try:
        s = slide(deck)
        s.Background.Fill.ForeColor.RGB = rgb("15342F")
        for x, y, size, fill in [(658, 34, 240, "245045"), (739, 187, 157, "346556"),
                                 (618, 267, 126, "427363"), (808, 321, 78, "A36F41")]:
            rect(s, x, y, size, size, fill, 9)
        text(s, "MemeScope", 65, 63, 480, 40, 24, "C2DAD0", True)
        text(s, "烂梗从哪来，\r又怎样退潮？", 59, 132, 590, 198, 49, WHITE, True)
        text(s, "150 条词条  /  56,328 条清洗主帖", 64, 371, 600, 37, 20, "D8E8DF")
        text(s, "数据科学与工程小组展示  ·  2025.11—2026.09", 64, 464, 660, 24, 13, "AFCCC0")

        s = slide(deck, "怎样测量「烂梗」和传播", "词条级证据与帖子级时间序列分别统计",
                  "数据源：complete_data 清洗证据快照，逐梗弱标签.csv，result/清洗语义候选证据.csv。")
        for x, number, caption, description in [
            (54, "150", "目录词条", "按词条 ID 计数。\r另有 55 个补录节点用于解释关系。"),
            (351, "15", "AI 负面义项候选", "网络义研读支持负面用法。\r另有 49 条贬损污名弱标签。"),
            (648, "56,328", "清洗主帖", "按月对每词去重计数。\r换算为每千帖命中次数。"),
        ]:
            line(s, x, 161, x + 248, 161, GREEN, 2)
            text(s, number, x, 177, 253, 68, 48, GREEN, True)
            text(s, caption, x, 258, 263, 30, 19, INK, True)
            text(s, description, x, 300, 267, 97, 15, MUTED)
        text(s, "回落定义   峰值之后，月命中率首次降至峰值一半或以下。", 54, 425, 845, 38, 17, INK, True)

        s = slide(deck, "负面义项证据集中在贬损污名型", "纵向比较主导机制，条长表示各组候选比例",
                  "数据源：烂梗分析逐梗明细.csv。13/15 条 AI 定向负面候选来自贬损污名型。该标签与筛选条件有语义重合。")
        for i, (label, n, k, color) in enumerate([
            ("贬损污名",49,13,GREEN), ("事件二创",48,1,TEAL), ("谐音避讳",23,0,MUTED),
            ("泛化滥用",10,0,MUTED), ("身份自嘲",4,1,GOLD), ("中性与未归类",16,0,MUTED),
        ]):
            group_bar(s, label, k, n, 151 + 42 * i, color)
        text(s, "显性“烂梗”只有 6 条，其中贬损污名与泛化滥用各 3 条。", 58, 421, 845, 38, 16, INK, True)
        text(s, "影视、明星、网红属于素材来源，现有样本和标签覆盖不足以比较发生率。", 58, 458, 845, 24, 12, MUTED)

        s = slide(deck, "三条可观察的形成路径", "把词形变化、素材来源和反感的原因放在同一页比较",
                  "例证来自 complete_data 目录与语义研读，以及 result/清洗数据语义关系图谱.html。")
        rows = [
            ("谐音改写", "神金、出生", "原词被改写，进入人际评价。", "普通义与攻击用法需要逐帖区分。", GREEN),
            ("名场面二创", "我要验牌、鸡你太美", "台词、动作或配乐被剪成素材。", "网友可以换对象、改语气、混搭。", TEAL),
            ("跨场景套用", "内卷、秋天的第一杯奶茶", "同一说法扩展到更多场景。", "重复和营销可能引发疲劳。", GOLD),
        ]
        for index, (label, examples, step, result, color) in enumerate(rows):
            y = 155 + index * 103
            line(s, 54, y - 14, 906, y - 14)
            text(s, label, 55, y, 184, 34, 21, color, True)
            text(s, examples, 55, y + 40, 260, 30, 13, MUTED)
            text(s, step, 330, y + 13, 270, 41, 17)
            text(s, "→", 598, y + 10, 46, 35, 21, color, True)
            text(s, result, 645, y + 13, 259, 47, 17)

        s = slide(deck, "同样有峰值，回落轨迹差别很大", "2025.11—2026.09  ·  月度每千帖命中数",
                  "数据源：烂梗分析逐梗明细.csv。曲线按每月库内主帖数标准化。词形命中不等于实际使用梗义。")
        months = [f"2025-{m:02d}" for m in (11,12)] + [f"2026-{m:02d}" for m in range(1,10)]
        x0, y0, plot_width, plot_height = 80, 385, 588, 221
        for value in (0, 5, 10, 15, 20):
            py = y0 - value / 20 * plot_height
            line(s, x0, py, x0 + plot_width, py)
            text(s, str(value), 47, py - 9, 26, 18, 10, MUTED, align=3)
        for index, month in enumerate(months):
            px = x0 + index * plot_width / 10
            text(s, month[5:]+"月", px - 17, y0+10, 34, 23, 10, MUTED, align=2)
        for index, (key, label, color, result) in enumerate([
            ("m042", "神金", GREEN, "3 月达峰 · 1 个月到半峰"),
            ("m065", "巧乐兹（张雪峰的）", TEAL, "6 月达峰 · 2 个月到半峰"),
            ("m116", "我要验牌（m116）", GOLD, "2 月达峰 · 6 个月到半峰"),
            ("m133", "鸡你太美", ROSE, "6 月达峰 · 9 月前未到半峰"),
        ]):
            row = DATA.loc[DATA.meme_id.eq(key)].iloc[0]
            points = [(x0 + i * plot_width / 10, y0 - row[f"{month}每千帖"] / 20 * plot_height)
                      for i, month in enumerate(months)]
            for (a,b),(c,d) in zip(points,points[1:]):
                line(s,a,b,c,d,color,2.4)
            for x,y in points:
                rect(s,x-2.5,y-2.5,5,5,color,9)
            yy = 154 + index * 63
            rect(s, 706, yy + 5, 10, 10, color, 9)
            text(s,label,727,yy,197,28,14,INK,True)
            text(s,result,727,yy+27,197,25,11,MUTED)
        text(s, "曲线是归档主帖中的词形命中。峰值月可能混有普通义、转述和实际玩梗。", 56, 451, 855, 30, 13, MUTED)

        s = slide(deck, "「慢热快衰」在当前窗口里成立吗？", "负面义项候选中累计至少命中 30 帖的 14 条词条",
                  "数据源：烂梗分析逐梗明细.csv。首月即见14/14，峰后可观察13条，其中5条达到半峰。")
        text(s,"14 / 14",57,151,355,91,59,GREEN,True)
        text(s,"首月已有命中",59,241,375,41,25,INK,True)
        text(s,"首次采到它时，梗可能早就在流传。\r窗口首见到峰值中位 5 个月，\r真实发酵时间未知。",58,300,394,111,18,MUTED)
        line(s, 478, 153, 478, 430)
        text(s,"5 / 13",521,151,353,91,59,GOLD,True)
        text(s,"峰后观察到半峰",523,241,365,41,25,INK,True)
        text(s,"5 条已回落词条的中位时间是 1 个月。\r另外 8 条在窗口内未达半峰，\r还有 1 条在末月才达峰。",522,300,390,114,18,MUTED)
        text(s,"能看到部分案例快速回落。整组是否慢热快衰，证据仍不足。",55,450,849,29,16,INK,True)

        s = slide(deck, "贬损污名类没有显著退潮更慢", "统一观察峰后两个月 · 累计至少命中 30 帖 · 排除峰后观察不足两个月的词条",
                  "数据源：烂梗分析逐梗明细.csv。四格表 [[54,14],[28,9]]，双侧 Fisher 精确检验 p=0.805353。贬损污名仅为类别代理变量，无恶意强度金标。")
        sub = DATA[DATA["总命中主帖"].ge(30)&DATA["峰后可观测月数"].ge(2)].copy()
        sub["回落"] = sub["峰后首次半峰月数"].le(2)
        tab = pd.crosstab(sub["贬损污名弱标签"],sub["回落"])
        p = fisher_exact(tab).pvalue
        for i, (flag,name,color) in enumerate([(True,"贬损污名弱标签",GREEN),(False,"其他词条",TEAL)]):
            n = int(tab.loc[flag].sum())
            k = int(tab.loc[flag,True])
            group_bar(s,name,k,n,175+70*i,color)
        text(s, "指标   峰后两个月内达到半峰的比例", 57, 320, 820, 29, 15, MUTED)
        text(s, f"Fisher 双侧精确检验   p = {p:.3f}", 57, 359, 820, 33, 19, INK, True)
        text(s, "数据只有贬损类别标签。要检验「越恶意」，需要对使用语境独立评分。", 57, 422, 850, 41, 16, MUTED)

        destination = OUT / "MemeScope烂梗成因与发酵周期.pptx"
        deck.SaveAs(str(destination), 24)
        for index in range(1, deck.Slides.Count + 1):
            deck.Slides(index).Export(str(WORK/f"slide-{index}.png"),"PNG",1280,720)
        print(f"{deck.Slides.Count} slides · {destination}")
    finally:
        deck.Close()
        if app.Presentations.Count == 0:
            app.Quit()


if __name__ == "__main__":
    make()
