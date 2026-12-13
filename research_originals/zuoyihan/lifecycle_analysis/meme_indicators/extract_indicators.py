# -*- coding: utf-8 -*-
"""
逐梗提取 7 类指标（MemeScope 主库，只读）。
输出：逐梗指标总表/每日序列/突变点/转折事件/反感线索样本/人工复核清单/
      中文报告与逐梗指标卡、5 张图。

复现：.venv/Scripts/python.exe meme_indicators/extract_indicators.py
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from sklearn.feature_extraction.text import TfidfVectorizer

ROOT = Path(__file__).resolve().parent
BASE = ROOT.parent
DB = BASE / "input" / "memescope.sqlite3"
EVID = BASE / "input" / "evidence.sqlite3"
EXT = Path("E:/MediaCrawler/MediaCrawler-main/results/月度梗频率总表.csv")

MAIN_START, MAIN_END = "2025-11-01", "2026-09-30"
MONTH_LIST = [f"2025-{m:02d}" for m in (11, 12)] + [f"2026-{m:02d}" for m in range(1, 10)]
DAYS = pd.date_range(MAIN_START, MAIN_END, freq="D").strftime("%Y-%m-%d").tolist()
DAY_IDX = {d: i for i, d in enumerate(DAYS)}

# ----------------------------- 字体 -----------------------------
_avail = {f.name for f in font_manager.fontManager.ttflist}
_font = next((x for x in ["Microsoft YaHei", "SimHei", "DengXian", "SimSun",
                          "Noto Sans CJK SC", "PingFang SC"] if x in _avail), "DejaVu Sans")
plt.rcParams["font.sans-serif"] = [_font, "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

# ----------------------------- 文本工具 -----------------------------
CLEAN_RE = re.compile(r"[^\u4e00-\u9fff0-9A-Za-z]")
CJK_RE = re.compile(r"[\u4e00-\u9fff]+")

STRONG_CUES = [
    "烂梗", "玩烂", "用烂", "烂大街", "玩坏", "别玩", "别刷", "别再玩", "求别",
    "看吐", "审美疲劳", "看腻", "听腻", "玩腻", "烂活", "过气梗", "老梗",
    "退环境", "别整了", "刷屏", "够了", "烂到", "这梗真", "这梗烂", "已经烂",
    "别再刷", "别用了", "能不能别", "求求别", "又来这套", "还在刷", "怎么还在",
]
WEAK_CUES = ["尬", "恶心", "反感", "讨厌", "烦死", "无语", "吐了", "过时",
             "没意思", "幼稚", "弱智", "脑残", "受不了", "腻了", "土"]
STRONG_RE = re.compile("|".join(re.escape(x) for x in STRONG_CUES))
ANY_RE = re.compile("|".join(re.escape(x) for x in STRONG_CUES + WEAK_CUES))
STOP_GRAMS = {"我们", "你们", "他们", "什么", "怎么", "这个", "那个", "可以", "自己",
              "就是", "不是", "没有", "一个", "还是", "因为", "所以", "但是", "如果",
              "已经", "真的", "感觉", "觉得", "知道", "现在", "时候", "东西", "这种",
              "一样", "其实", "而且", "不会", "这样", "那些", "一下", "出来", "起来"}

# 反感线索样本：模型逐条阅读后的判定（1-indexed，对应 random_state=42 的确定性抽样顺序）
# 详见 反感线索复核.md；这不是多人独立人工标注。
REVIEW_TRUE = {3, 9, 19, 21, 31, 33, 37, 40, 52, 56, 59, 83, 86, 105, 108, 118, 119, 120}
REVIEW_BORDER = {1, 5, 44, 48, 85, 109, 114, 122}
FP_REASON = {
    "够了": "「够了」此处为「足够」义，非反感",
    "别玩": "「别玩」指向游戏/活动，非针对梗",
    "别刷": "「别刷」指向游戏/活动，非针对梗",
    "别再玩": "「别再玩」指向游戏/活动，非针对梗",
    "能不能别": "「能不能别」指向其他行为，非针对梗",
    "求别": "「求别」指向其他行为，非针对梗",
    "求求别": "「求求别」指向其他行为，非针对梗",
    "别整了": "「别整了」指向其他行为，非针对梗",
    "别用了": "「别用了」指向其他对象，非针对梗",
    "别再刷": "「别再刷」指向其他行为，非针对梗",
    "烂到": "「烂到」用于评价电影/漫画/剧情，非针对梗",
    "烂大街": "「烂大街」用于评价物品/设定，非针对梗",
    "烂活": "「烂活」用于评价厂商/作品，非针对梗",
    "已经烂": "「已经烂」用于评价角色/作品，非针对梗",
    "刷屏": "「刷屏」描述他人行为，非评价梗",
    "用烂": "「用烂」为普通字面用法",
    "看吐": "「看吐」指向内容而非梗本身",
    "审美疲劳": "「审美疲劳」指向观影/游戏体验，非针对梗",
    "玩腻": "「玩腻」指向游戏，非针对梗",
    "看腻": "「看腻」指向话术/内容，非针对梗",
    "听腻": "「听腻」指向话术/内容，非针对梗",
    "又来这套": "「又来这套」指向对方话术，非针对梗",
    "还在刷": "「还在刷」指向其他行为，非针对梗",
    "怎么还在": "「怎么还在」指向其他行为，非针对梗",
    "退环境": "「退环境」为游戏用语，非针对梗",
}


def model_verdict(i, text):
    cue = next((c for c in STRONG_CUES if c in text), "")
    if i in REVIEW_TRUE:
        return "明确反感", f"命中「{cue}」；评论明确针对该梗或刷梗行为表达负面评价"
    if i in REVIEW_BORDER:
        return "间接/元讨论", f"命中「{cue}」；属元讨论/引用他人观点/针对相关现象"
    return "误命中", FP_REASON.get(cue, f"命中「{cue}」；语义与反感无关")


def own_text(t: str) -> str:
    """贴吧评论的 '回复 \n :' 前缀后面才是本人表达。"""
    if t.startswith("回复"):
        pos = [p for p in (t.find(":"), t.find("：")) if p >= 0]
        if pos:
            return t[min(pos) + 1:]
    return t


def clean(s: str) -> str:
    return CLEAN_RE.sub("", s or "").lower()


def grams(s: str, n: int = 2) -> set:
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


@lru_cache(maxsize=50000)
def grams_cached(s: str):
    """长主帖主题会被同一线程下上千条评论重复比对，缓存可避免重复构造集合。"""
    return frozenset(grams(s))


# 文本截断：超长正文/主题只取前若干字符参与下游指标，避免 O(10^5) 的 gram 构造。
# 命中词形的剔除仍在完整原文上按 offset 做，保证「残余表达」口径正确。
RES_CAP, TOPIC_CAP, NORM_CAP = 300, 300, 200


def remove_spans(t: str, spans) -> str:
    merged = []
    for s, e in sorted(spans):
        if merged and s <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], e))
        else:
            merged.append((s, e))
    out, last = [], 0
    L = len(t)
    for s, e in merged:
        s = max(0, min(int(s), L)); e = max(s, min(int(e), L))
        out.append(t[last:s]); last = e
    out.append(t[last:])
    return "".join(out)


def cjk_grams(doc: str, lo=2, hi=4) -> set:
    out = set()
    for run in CJK_RE.findall(doc or ""):
        for n in range(lo, hi + 1):
            out.update(run[i:i + n] for i in range(max(0, len(run) - n + 1)))
    return {g for g in out if len(g) >= 2 and g not in STOP_GRAMS}


def mean_pairwise_cos(texts, cap=200):
    ts = list(dict.fromkeys([t for t in texts if len(t) >= 4]))[:cap]
    if len(ts) < 2:
        return np.nan
    try:
        v = TfidfVectorizer(analyzer="char", ngram_range=(2, 3), min_df=1,
                            sublinear_tf=True)
        X = v.fit_transform(ts)
        S = (X @ X.T).toarray()
        n = len(ts)
        iu = np.triu_indices(n, 1)
        return float(np.mean(S[iu]))
    except Exception:
        return np.nan


def top_distinctive_grams(before, after, aliases, topk=10):
    """字符 n-gram TF-IDF 前后差异，返回 (前段特征字组, 后段特征字组)。"""
    before = list(dict.fromkeys(before))[:300]
    after = list(dict.fromkeys(after))[:300]
    if len(before) < 3 or len(after) < 3:
        return [], []
    docs = before + after
    try:
        v = TfidfVectorizer(analyzer="char", ngram_range=(2, 4), min_df=3,
                            max_features=3000, sublinear_tf=True)
        X = v.fit_transform(docs)
    except Exception:
        return [], []
    names = np.array(v.get_feature_names_out())
    nb = len(before)
    mb = np.asarray(X[:nb].mean(axis=0)).ravel()
    ma = np.asarray(X[nb:].mean(axis=0)).ravel()
    ban = set()
    for a in aliases:
        ban.update(cjk_grams(a, 2, len(a)))
    keep = np.array([bool(re.fullmatch(r"[\u4e00-\u9fff]{2,4}", g)) and g not in ban
                     and g not in STOP_GRAMS for g in names])
    if keep.sum() < 4:
        return [], []
    db, da = (mb - ma)[keep], (ma - mb)[keep]
    gn = names[keep]
    ib = np.argsort(-db)[:topk]
    ia = np.argsort(-da)[:topk]
    gb = [(str(gn[i]), round(float(db[i]), 4)) for i in ib if db[i] > 0]
    ga = [(str(gn[i]), round(float(da[i]), 4)) for i in ia if da[i] > 0]
    return gb, ga


# ----------------------------- 突变点检测 -----------------------------
def binary_seg(x, min_size=21, max_cps=3, pen_factor=1.0):
    x = np.asarray(x, dtype=float)
    n = len(x)
    if np.isnan(x).any():
        return []
    var = float(np.var(x))
    if not np.isfinite(var) or var <= 1e-12:
        return []
    penalty = pen_factor * var * np.log(n)
    segs = [(0, n)]
    cps = []
    for _ in range(max_cps):
        best = None
        for (a, b) in segs:
            if b - a < 2 * min_size:
                continue
            seg = x[a:b]
            c0 = float(((seg - seg.mean()) ** 2).sum())
            for t in range(a + min_size, b - min_size + 1):
                l, r = x[a:t], x[t:b]
                gain = c0 - float(((l - l.mean()) ** 2).sum()) - float(((r - r.mean()) ** 2).sum())
                if best is None or gain > best[0]:
                    best = (gain, t, a, b)
        if best is None or best[0] <= penalty:
            break
        gain, t, a, b = best
        cps.append((t, gain))
        segs.remove((a, b))
        segs += [(a, t), (t, b)]
        segs.sort()
    return sorted(cps)


def smooth7(x):
    return pd.Series(x).rolling(7, center=True, min_periods=1).mean().to_numpy()


# ----------------------------- 载入 -----------------------------
def load():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    rec = pd.read_sql_query(
        "select id,platform,kind,post_id,parent_id,text,context,url,published_at,"
        "likes,comments,shares,views,is_meme,is_malicious from records", con)
    hits = pd.read_sql_query("select record_id,meme_id,term,start,end from hits", con)
    con.close()
    ev = sqlite3.connect(f"file:{EVID}?mode=ro", uri=True)
    defs = pd.read_sql_query("select meme_id,ordinal,name,aliases_json from definitions", ev)
    ev.close()

    dt = pd.to_datetime(rec["published_at"], utc=True, format="ISO8601").dt.tz_convert("Asia/Shanghai")
    rec["day"] = dt.dt.strftime("%Y-%m-%d")
    rec["in_main"] = rec["day"].between(MAIN_START, MAIN_END)
    for c in ["likes", "comments", "shares", "views"]:
        rec[c] = pd.to_numeric(rec[c], errors="coerce").fillna(0)

    REC = {}
    for r in rec.itertuples(index=False):
        REC[r.id] = (r.platform, r.kind, r.day, r.post_id, r.text, r.context,
                     r.url, float(r.likes), float(r.comments), float(r.shares),
                     r.is_malicious)

    den = rec[rec.in_main].groupby(["day", "platform"]).size().unstack(fill_value=0)
    den = den.reindex(DAYS).fillna(0)
    den_total = rec[rec.in_main].groupby("day").size().reindex(DAYS).fillna(0)
    plats = list(den.columns)
    w = rec[rec.in_main]["platform"].value_counts(normalize=True).reindex(plats).fillna(0).to_dict()

    spans = defaultdict(list)
    for rid, mid, s, e in hits[["record_id", "meme_id", "start", "end"]].itertuples(index=False, name=None):
        spans[(rid, mid)].append((int(s), int(e)))

    return rec, REC, hits, defs, spans, den, den_total, plats, w


# ----------------------------- 构建 记录-梗 对 -----------------------------
def build_pairs(REC, spans):
    """按 record_id 缓存文本级结果，避免 170k 次大正则与重复哈希。"""
    rows = []
    cache = {}
    for (rid, mid), sp in spans.items():
        c = cache.get(rid)
        if c is None:
            r = REC.get(rid)
            if r is None:
                continue
            text, context = r[4], r[5]
            own = own_text(text)
            avs = any(x in own for x in STRONG_CUES)
            ava = avs or any(x in own for x in WEAK_CUES)
            c = (r, own, clean(own)[:NORM_CAP],
                 hashlib.md5(text.encode("utf-8")).hexdigest()[:16],
                 avs, ava,
                 clean(context)[:TOPIC_CAP] if context else "")
            cache[rid] = c
        r, own, norm, rh, avs, ava, ctx_clean = c
        platform, kind, day, post_id, text, context, url, likes, comments, shares, ismal = r
        in_main = MAIN_START <= day <= MAIN_END
        residual = own_text(remove_spans(text, sp))
        res_clean = clean(residual)[:RES_CAP]
        # 主题只对「评论」与其所属主帖 context 比对；主帖自身的主题就是它自己，
        # 若拿主帖文本当主题会得到恒等于 1 的退化结果。
        has_topic = (kind == "comment" and bool(context))
        topic_clean = ctx_clean if has_topic else ""
        overlap = np.nan
        if has_topic and len(res_clean) >= 6 and len(topic_clean) >= 6:
            A, B = grams_cached(res_clean), grams_cached(topic_clean)
            U = A | B
            if U:
                overlap = len(A & B) / len(U)  # Jaccard
        rows.append(dict(
            meme_id=mid, record_id=rid, day=day, month=day[:7], in_main=in_main,
            platform=platform, kind=kind, post_id=post_id, url=url,
            likes=likes, comments=comments, shares=shares,
            raw_hash=rh, norm=norm, residual_len=len(res_clean),
            topic_overlap=overlap, topic_ok=bool(has_topic and topic_clean),
            aversion_strong=avs, aversion_any=ava,
            aversion_refined=bool(avs and "梗" in own),
            malicious=(None if ismal is None or pd.isna(ismal) else int(ismal)),
            n_spans=len(sp),
        ))
    return pd.DataFrame(rows)


# ----------------------------- 主计算 -----------------------------
def main():
    rec, REC, hits, defs, spans, den, den_total, plats, w = load()
    pairs = build_pairs(REC, spans)
    print(f"[1/6] pairs={len(pairs)}  memes={pairs.meme_id.nunique()}  "
          f"main={int(pairs.in_main.sum())}", flush=True)

    pm = pairs[pairs.in_main].copy()
    pm_by = {k: v for k, v in pm.groupby("meme_id", sort=False)}
    pairs_by = {k: v for k, v in pairs.groupby("meme_id", sort=False)}
    EMPTY_PM = pm.iloc[0:0]
    name_of = dict(zip(defs.meme_id, defs.name))
    alias_map = {}
    for r in defs.itertuples(index=False):
        try:
            import json
            alias_map[r.meme_id] = json.loads(r.aliases_json)
        except Exception:
            alias_map[r.meme_id] = [r.name]
    min_alias_len = {k: min(len(a) for a in v) if v else 99 for k, v in alias_map.items()}

    # 外部 B 站弹幕（月度汇总，仅作静态补充）
    danmaku = {}
    if EXT.exists():
        ex = pd.read_csv(EXT, encoding="utf-8-sig")
        terms = [c for c in ex.columns if c not in ("月份", "弹幕总量")]
        ex11 = ex[ex["月份"].isin(MONTH_LIST)]
        tot = ex11[terms].sum()
        by_name = {n: mid for mid, n in name_of.items()}
        for t in terms:
            if t in by_name:
                danmaku[by_name[t]] = float(tot[t])
        print(f"[2/6] 外部弹幕可对齐 {len(danmaku)}/{len(terms)} 个词形", flush=True)

    # 每日命中（分平台）
    hcount = pm.groupby(["meme_id", "day", "platform"]).size()
    hit_total = pm.groupby(["meme_id", "day"]).size()
    post_daily = pm[pm.kind == "post"].groupby(["meme_id", "day"]).size()
    den_arr = den.to_numpy(float)
    den_tot = den_total.to_numpy(float)
    plat_pos = {p: i for i, p in enumerate(plats)}
    wvec = np.array([w[p] for p in plats], float)

    change_rows, daily_rows, event_gram_rows, event_rec_rows = [], [], [], []

    LIMIT = int(os.environ.get("MEME_LIMIT", "0"))
    all_ids = defs.meme_id.tolist()
    ids = all_ids[:LIMIT] if LIMIT else all_ids
    print(f"[loop] 处理 {len(ids)}/{len(all_ids)} 个梗", flush=True)
    T0 = time.time()
    results = []
    for _idx, mid in enumerate(ids, 1):
        sub = pm_by.get(mid, EMPTY_PM)
        n = len(sub)
        name = name_of.get(mid, mid)
        aliases = alias_map.get(mid, [name])
        d = dict(meme_id=mid, 名称=name, 别名="|".join(aliases),
                 含单字别名=int(min_alias_len.get(mid, 99) <= 1))

        # --- 1 传播热度 ---
        posts = sub[sub.kind == "post"]
        cmts = sub[sub.kind == "comment"]
        d["命中记录数"] = n
        d["主帖数"] = len(posts)
        d["评论数"] = len(cmts)
        d["活跃天数"] = int(sub.day.nunique())
        d["日均命中"] = round(n / len(DAYS), 2)
        d["点赞合计"] = float(posts.likes.sum())
        d["主帖评论数合计"] = float(posts.comments.sum())
        d["转发合计"] = float(posts.shares.sum())
        d["B站弹幕合计_外部月度"] = danmaku.get(mid, np.nan)
        d["每日弹幕数"] = None  # 不可计算，见报告

        # --- 2 反感程度（代理） ---
        nc = len(cmts)
        d["命中评论数"] = nc
        d["反感强线索数"] = int(cmts.aversion_strong.sum())
        d["反感率_强线索"] = round(float(cmts.aversion_strong.mean()), 5) if nc else np.nan
        d["反感率_精筛"] = round(float(cmts.aversion_refined.mean()), 5) if nc else np.nan
        d["反感率_含弱线索上界"] = round(float(cmts.aversion_any.mean()), 5) if nc else np.nan
        d["反感率可信度"] = "可算" if nc >= 30 else "低可信(命中评论<30)"
        d["主帖反感率_强线索"] = round(float(posts.aversion_strong.mean()), 5) if len(posts) else np.nan
        mv = sub.malicious.dropna()
        d["恶意标记占比_辅助非人工确认"] = round(float(mv.mean()), 5) if len(mv) else np.nan
        d["恶意标记覆盖率"] = round(len(mv) / n, 4) if n else np.nan

        # --- 3 内容重复程度 ---
        if n:
            d["精确重复率"] = round(1 - sub.raw_hash.nunique() / n, 5)
            d["规范化重复率"] = round(1 - sub.norm.nunique() / n, 5)
            vc = sub.norm.value_counts()
            d["最高频模板占比"] = round(float(vc.iloc[0] / n), 5) if len(vc) else np.nan
            d["最高频模板"] = str(vc.index[0])[:24] if len(vc) else ""
            _cos = mean_pairwise_cos(sub.norm.tolist())
            d["文本相似度均值"] = round(_cos, 5) if np.isfinite(_cos) else np.nan
        else:
            for k in ["精确重复率", "规范化重复率", "最高频模板占比", "文本相似度均值"]:
                d[k] = np.nan
            d["最高频模板"] = ""

        # --- 4 语境滥用（代理） ---
        d["语境剥离率_全部"] = round(float((sub.residual_len <= 2).mean()), 5) if n else np.nan
        d["语境剥离率_评论"] = round(float((cmts.residual_len <= 2).mean()), 5) if nc else np.nan
        ov = sub.topic_overlap.dropna()
        d["主题贴合度中位数"] = round(float(ov.median()), 5) if len(ov) else np.nan
        d["主题贴合度可用率"] = round(len(ov) / n, 4) if n else np.nan
        d["主题可用率"] = round(float(sub.topic_ok.mean()), 4) if n else np.nan
        d["跨主题广度"] = round(cmts.post_id.nunique() / nc, 5) if nc else np.nan

        # --- 5 关键转折时间 ---
        arr_p = np.zeros((len(DAYS), len(plats)), float)
        if mid in hcount.index.get_level_values(0):
            s = hcount.loc[mid]
            for (day, p), c in s.items():
                if day in DAY_IDX and p in plat_pos:
                    arr_p[DAY_IDX[day], plat_pos[p]] = c
        rate_p = np.divide(arr_p * 1000.0, den_arr, out=np.zeros_like(arr_p), where=den_arr > 0)
        wsum = (den_arr > 0) @ wvec
        adj = np.divide(rate_p @ wvec, wsum, out=np.zeros(len(DAYS), float), where=wsum > 0)
        total_hits = np.array([hit_total.get((mid, day), 0) for day in DAYS], float)
        overall = np.divide(total_hits * 1000.0, den_tot, out=np.zeros(len(DAYS), float), where=den_tot > 0)
        sm_adj, sm_ovr, sm_raw = smooth7(adj), smooth7(overall), smooth7(total_hits)
        # 去月末口径：把每月最后一天的尖峰置空后插值，再平滑
        nomend = np.array([not _is_month_end(day) for day in DAYS], bool)
        ser_ne = pd.Series(adj).where(pd.Series(nomend), np.nan).interpolate(
            limit_direction="both").fillna(0.0)
        sm_adj_ne = smooth7(ser_ne.to_numpy())

        judged = n >= 100
        cps = binary_seg(sm_adj) if judged else []
        cps_ovr = binary_seg(sm_ovr) if judged else []
        cps_raw = binary_seg(sm_raw) if judged else []
        cps_ne = binary_seg(sm_adj_ne) if judged else []
        d["突变点可判定"] = "是" if judged else "否(命中<100)"
        d["突变点个数"] = len(cps)
        d["峰值日"] = DAYS[int(np.nanargmax(sm_adj))] if judged else ""
        d["峰后回落比"] = np.nan
        d["爆发集中度"] = np.nan
        if judged:
            pk = float(np.nanmax(sm_adj))
            tail = float(np.nanmean(sm_adj[-45:]))
            base = float(np.nanmean(sm_adj))  # 用均值而非中位数：稀疏梗中位为 0 会放大成天文数字
            d["峰后回落比"] = round(max(0.0, (pk - tail) / (pk + 1e-6)), 4)
            d["爆发集中度"] = round(pk / (base + 1e-6), 3)
        for i, (t, g) in enumerate(cps[:3], 1):
            a, b = max(0, t - 21), min(len(DAYS), t + 21)
            before, after = float(np.nanmean(sm_adj[a:t])), float(np.nanmean(sm_adj[t:b]))
            d[f"转折{i}_日期"] = DAYS[t]
            d[f"转折{i}_方向"] = "上升" if after > before else "下降"
            d[f"转折{i}_强度"] = round(abs(after - before) / (float(np.nanstd(sm_adj)) + 1e-6), 3)
            d[f"转折{i}_前均值"] = round(before, 3)
            d[f"转折{i}_后均值"] = round(after, 3)
            change_rows.append(dict(meme_id=mid, 名称=name, 序号=i, 日期=DAYS[t],
                                    方向="上升" if after > before else "下降",
                                    强度=round(abs(after - before) / (float(np.nanstd(sm_adj)) + 1e-6), 3),
                                    前21日均值=round(before, 3), 后21日均值=round(after, 3),
                                    分割增益=round(float(g), 3)))
        for i in range(len(cps) + 1, 4):
            for k in ["日期", "方向", "强度", "前均值", "后均值"]:
                d[f"转折{i}_{k}"] = "" if k in ("日期", "方向") else np.nan

        # 稳健性：主突变点是否在其他口径 ±7 天内复现
        if cps:
            t0 = cps[0][0]
            alt = []
            for other in (cps_ovr, cps_raw, cps_ne):
                alt.append(min([abs(t - t0) for t, _ in other], default=999))
            d["突变点稳健性"] = f"{sum(1 for x in alt if x <= 7)}/3 口径 ±7 天内复现"
        else:
            d["突变点稳健性"] = "无突变点或不可判定"

        # 每日序列输出
        for i, day in enumerate(DAYS):
            daily_rows.append(dict(meme_id=mid, 名称=name, 日期=day,
                                   主帖数=int(post_daily.get((mid, day), 0)),
                                   命中记录数=int(total_hits[i]),
                                   每千样本提及率=round(float(overall[i]), 4),
                                   分平台校正率=round(float(adj[i]), 4),
                                   校正率7日均=round(float(sm_adj[i]), 4),
                                   整体率7日均=round(float(sm_ovr[i]), 4),
                                   当日样本量=int(den_tot[i]),
                                   是否月末=int(_is_month_end(day))))

        # --- 6 关键转折事件 ---
        if judged and cps:
            t0 = cps[0][0]
            lo, hi = max(0, t0 - 14), min(len(DAYS), t0 + 14)
            win_days = set(DAYS[lo:hi])
            ev = pairs_by.get(mid, EMPTY_PM)
            ev = ev[ev.day.isin(win_days)]
            pre = ev[ev.day.isin(set(DAYS[max(0, t0 - 14):t0]))]
            post = ev[ev.day.isin(set(DAYS[t0:min(len(DAYS), t0 + 14)]))]
            tb = [own_text(REC[x][4]) for x in pre.record_id if x in REC]
            ta = [own_text(REC[x][4]) for x in post.record_id if x in REC]
            gb, ga = top_distinctive_grams(tb, ta, aliases)
            for lbl, gs in [("突变前", gb), ("突变后", ga)]:
                for rank, (g, sc) in enumerate(gs, 1):
                    event_gram_rows.append(dict(meme_id=mid, 名称=name, 转折日期=DAYS[t0],
                                                窗口=lbl, 排名=rank, 高频字组=g, 区分度=sc,
                                                说明="字符2-4gram TF-IDF 差异；需人工解读，非现实事件"))
            # 代表记录：前/后各取点赞最高 3 条 + 最长评论 2 条
            for lbl, part in [("突变前", pre), ("突变后", post)]:
                hot = part.sort_values(["likes", "comments"], ascending=False).head(3)
                longc = part[part.kind == "comment"].assign(
                    L=part[part.kind == "comment"].record_id.map(
                        lambda x: len(REC[x][4]) if x in REC else 0)).sort_values("L", ascending=False).head(2)
                for tag, part2 in [("热门", hot), ("长评论", longc)]:
                    for r in part2.itertuples(index=False):
                        x = REC.get(r.record_id)
                        if not x:
                            continue
                        event_rec_rows.append(dict(
                            meme_id=mid, 名称=name, 转折日期=DAYS[t0], 窗口=lbl, 类型=tag,
                            record_id=r.record_id, 日期=r.day, 平台=r.platform, 角色=r.kind,
                            点赞=r.likes, 评论数=r.comments,
                            正文=x[4][:160].replace("\n", " "),
                            主帖主题=x[5][:100].replace("\n", " ") if x[5] else "",
                            URL=x[6] or ""))
        results.append(d)
        if _idx % 25 == 0:
            print(f"  [{_idx}/150] elapsed {time.time()-T0:.1f}s", flush=True)

    df = pd.DataFrame(results)

    # --- 7 疲劳信号指数与成因 ---
    def pct(s):
        return pd.to_numeric(s, errors="coerce").rank(pct=True)
    sig = pd.DataFrame({
        "语境剥离型": pct(df["语境剥离率_评论"]),
        "模板复读型": pct(df["规范化重复率"]),
        "反感累积型": pct(df["反感率_强线索"]),
        "过热衰减型": pct(df["爆发集中度"]),
    })
    df["疲劳信号指数"] = (sig.mean(axis=1, skipna=True) * 100).round(1)
    # 命中评论 <30 时反感率低可信，整体指数也不出数，避免「证据不足」却排在疲劳榜首
    low = (df["命中记录数"] < 100) | (df["命中评论数"] < 30)
    df.loc[low, "疲劳信号指数"] = np.nan

    reasons, reason_types, review_status, dominant = [], [], [], []
    reviewed, reviewed_status = set(), "已逐条阅读证据（模型单次判读）"
    rj = ROOT / "reviewed_memes.json"
    if rj.exists():
        try:
            _r = json.loads(rj.read_text(encoding="utf-8"))
            reviewed = set(_r.get("meme_ids", []))
            reviewed_status = _r.get("status", reviewed_status)
        except Exception:
            pass

    def fmt(v):
        return "n/a" if v is None or (isinstance(v, float) and pd.isna(v)) else (
            f"{v:.3f}" if isinstance(v, (float, np.floating)) else str(v))

    for i, (_, row) in enumerate(df.iterrows()):
        g = row.get
        n, nc = g("命中记录数"), g("命中评论数")
        cf, dup, av = (g("语境剥离率_评论"), g("规范化重复率"), g("反感率_强线索"))
        burst, dec = g("爆发集中度"), g("峰后回落比")
        num = lambda v: isinstance(v, (int, float, np.number)) and not pd.isna(v)
        ranks = sig.iloc[i]
        best = str(ranks.idxmax()) if ranks.notna().any() else ""
        best_r = float(ranks.max()) if ranks.notna().any() else np.nan
        dominant.append(best if num(best_r) and best_r >= 0.75 else "无主导信号")
        if not num(n) or n == 0:
            typ, txt = "无观测", "主库无任何命中记录，全部指标不可计算。"
        elif not num(n) or n < 100 or (num(nc) and nc < 30):
            typ, txt = "证据不足", (f"仅 {n} 条命中记录 / {nc} 条命中评论，反感率与突变点均标记低可信，"
                                     "不作成因判断，须补充语料后复核。")
        elif not (num(best_r) and best_r >= 0.75):
            typ = "混合/弱信号型"
            txt = (f"四项负向信号的百分位排名均未进入前 25%（最高 {best} {fmt(best_r)}）："
                   f"语境剥离 {fmt(cf)}、重复 {fmt(dup)}、反感 {fmt(av)}、爆发集中度 {fmt(burst)}；"
                   "信号弱或彼此抵消，不宜判定为烂梗。")
        elif best == "语境剥离型":
            typ = best
            txt = (f"主导信号为语境剥离（百分位 {fmt(best_r)}）：评论语境剥离率 {fmt(cf)}，"
                   f"规范化重复率 {fmt(dup)}，主题贴合度(Jaccard)中位 {fmt(g('主题贴合度中位数'))}；"
                   "大量回帖剔除梗词形后几乎无实质表达，属空转刷梗而非语义传播。")
        elif best == "模板复读型":
            typ = best
            txt = (f"主导信号为规范化重复率（百分位 {fmt(best_r)}）：{fmt(dup)}，"
                   f"最高频模板占比 {fmt(g('最高频模板占比'))}、文本相似度均值 {fmt(g('文本相似度均值'))}；"
                   "固定话术被反复复制，表达多样性低是主要疲劳来源。")
        elif best == "反感累积型":
            typ = best
            txt = (f"主导信号为反感强线索率（百分位 {fmt(best_r)}）：命中 {g('反感强线索数')}/{nc} 条评论"
                   f"（{fmt(av)}，含弱线索上界 {fmt(g('反感率_含弱线索上界'))}）；"
                   "语料中出现针对梗本身的负面元评论，但规则命中含反讽/引用，须逐条复核。")
        else:
            typ = "过热衰减型"
            txt = (f"主导信号为爆发集中度（百分位 {fmt(best_r)}）：峰值 {fmt(burst)} 倍于全序列中位水平，"
                   f"峰值日 {g('峰值日')}，活跃 {g('活跃天数')} 天；"
                   "短期集中爆发后回落。注意 `峰后回落比`（" + fmt(dec) + "）以峰值为分母、按定义普遍偏高，"
                   "此处只作相对排序，不等于公众评价转负。")
        fat = g("疲劳信号指数")
        fat_txt = "n/a" if not num(fat) else f"{float(fat):.1f}"
        reason_types.append(typ)
        reasons.append(f"命中 {n} 条（主帖 {g('主帖数')} / 评论 {nc}），疲劳信号指数 "
                       f"{fat_txt}，突变点 {g('突变点个数')} 个（{g('突变点稳健性')}）。" + txt
                       + (" 〔单字/含单字别名，字面误命中风险高，指标仅供参考〕" if g("含单字别名") else ""))
        review_status.append(reviewed_status if g("meme_id") in reviewed
                             else "待人工复核（仅指标推断）")
    df["成因类型"] = reason_types
    df["成因归纳"] = reasons
    df["复核状态"] = review_status
    df["主导负向信号"] = dominant

    # 字段顺序
    lead = ["meme_id", "名称", "别名", "含单字别名", "命中记录数", "主帖数", "评论数",
            "活跃天数", "日均命中", "点赞合计", "主帖评论数合计", "转发合计",
            "B站弹幕合计_外部月度", "每日弹幕数",
            "命中评论数", "反感强线索数", "反感率_强线索", "反感率_精筛",
            "反感率_含弱线索上界", "反感率可信度", "主帖反感率_强线索",
            "恶意标记占比_辅助非人工确认", "恶意标记覆盖率",
            "精确重复率", "规范化重复率", "最高频模板占比", "最高频模板", "文本相似度均值",
            "语境剥离率_全部", "语境剥离率_评论", "主题贴合度中位数", "主题贴合度可用率",
            "主题可用率", "跨主题广度", "突变点可判定", "突变点个数", "峰值日", "峰后回落比",
            "爆发集中度", "转折1_日期", "转折1_方向", "转折1_强度", "转折2_日期", "转折2_方向",
            "转折2_强度", "转折3_日期", "转折3_方向", "转折3_强度", "突变点稳健性",
            "疲劳信号指数", "主导负向信号", "成因类型", "成因归纳", "复核状态"]
    df = df[[c for c in lead if c in df.columns] +
            [c for c in df.columns if c not in lead]]
    df.to_csv(ROOT / "逐梗指标总表.csv", index=False, encoding="utf-8-sig")

    pd.DataFrame(daily_rows, columns=["meme_id", "名称", "日期", "主帖数", "命中记录数",
                                      "每千样本提及率", "分平台校正率", "校正率7日均",
                                      "整体率7日均", "当日样本量", "是否月末"]).to_csv(
        ROOT / "每日热度序列.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(change_rows, columns=["meme_id", "名称", "序号", "日期", "方向", "强度",
                                       "前21日均值", "后21日均值", "分割增益"]).to_csv(
        ROOT / "关键转折点.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(event_gram_rows, columns=["meme_id", "名称", "转折日期", "窗口", "排名",
                                           "高频字组", "区分度", "说明"]).to_csv(
        ROOT / "关键转折事件_主题字组.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(event_rec_rows, columns=["meme_id", "名称", "转折日期", "窗口", "类型",
                                          "record_id", "日期", "平台", "角色", "点赞",
                                          "评论数", "正文", "主帖主题", "URL"]).to_csv(
        ROOT / "关键转折事件_代表记录.csv", index=False, encoding="utf-8-sig")
    print(f"[3/6] 指标表 {len(df)} 行 / 每日序列 {len(daily_rows)} 行 / "
          f"突变点 {len(change_rows)} / 事件记录 {len(event_rec_rows)}", flush=True)

    # 反感线索命中样本 + 人工复核清单
    flagged = pm[(pm.aversion_strong) & (pm.kind == "comment")].copy()
    if len(flagged):
        flagged["名称"] = flagged.meme_id.map(name_of)
        samp = (flagged.sample(frac=1.0, random_state=42)
                .groupby("meme_id", group_keys=False).head(3).head(160))
        out = []
        for i, r in enumerate(samp.itertuples(index=False), 1):
            x = REC.get(r.record_id)
            body = x[4][:220].replace("\n", " ") if x else ""
            verdict, basis = model_verdict(i, body)
            out.append(dict(meme_id=r.meme_id, 名称=r.名称, record_id=r.record_id,
                            日期=r.day, 平台=r.platform, 正文=body,
                            主帖主题=x[5][:120].replace("\n", " ") if x else "",
                            URL=x[6] if x else "", 命中线索="强线索词表",
                            模型判定=verdict, 模型判定依据=basis,
                            人工判定="", 复核备注=""))
        pd.DataFrame(out, columns=["meme_id", "名称", "record_id", "日期", "平台", "正文",
                                   "主帖主题", "URL", "命中线索", "模型判定", "模型判定依据",
                                   "人工判定", "复核备注"]).to_csv(
            ROOT / "反感线索命中样本.csv", index=False, encoding="utf-8-sig")

    # 人工复核清单：疲劳指数 Top15 × 5 条证据
    top15 = df[df["疲劳信号指数"].notna()].nlargest(15, "疲劳信号指数")
    audit = []
    for _, r in top15.iterrows():
        mid = r["meme_id"]
        one = pm_by.get(mid, EMPTY_PM)
        s = one.sort_values(["likes", "comments"], ascending=False).head(3)
        s2 = one[one.kind == "comment"].head(2)
        for tag, part in [("高互动", s), ("评论", s2)]:
            for q in part.itertuples(index=False):
                x = REC.get(q.record_id)
                if x:
                    audit.append(dict(meme_id=mid, 名称=r["名称"], 成因类型=r["成因类型"],
                                      疲劳信号指数=r["疲劳信号指数"], 证据类型=tag,
                                      record_id=q.record_id, 日期=q.day, 平台=q.platform,
                                      角色=q.kind, 正文=x[4][:200].replace("\n", " "),
                                      主帖主题=x[5][:120].replace("\n", " ") if x[5] else "",
                                      URL=x[6] or "", 人工判定="", 复核备注=""))
    pd.DataFrame(audit).to_csv(ROOT / "人工复核清单.csv", index=False, encoding="utf-8-sig")
    print(f"[4/6] 反感样本 {len(flagged)} 命中 / 复核清单 {len(audit)} 行", flush=True)

    # ----------------------------- 图表 -----------------------------
    plot_all(df, pd.DataFrame(daily_rows), name_of)
    print("[5/6] 图表完成", flush=True)

    # ----------------------------- 文档 -----------------------------
    write_docs(df, pd.DataFrame(daily_rows), pd.DataFrame(change_rows),
               pd.DataFrame(event_gram_rows), pd.DataFrame(event_rec_rows),
               defs, name_of, len(flagged), len(danmaku), len(plats))
    print("[6/6] 文档完成", flush=True)
    return df


def _is_month_end(day):
    return day in ("2025-11-30", "2025-12-31", "2026-01-31", "2026-02-28",
                   "2026-03-31", "2026-04-30", "2026-05-31", "2026-06-30",
                   "2026-07-31", "2026-08-31", "2026-09-30")


# ----------------------------- 图 -----------------------------
def plot_all(df, daily, name_of):
    valid = df[df["命中记录数"] >= 100].copy()
    metrics = [("反感率_强线索", "反感线索占比（代理）"),
               ("规范化重复率", "规范化重复率"),
               ("语境剥离率_评论", "语境剥离率（评论）"),
               ("文本相似度均值", "文本相似度均值"),
               ("主题贴合度中位数", "主题贴合度（代理）"),
               ("疲劳信号指数", "疲劳信号指数")]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8))
    for ax, (c, t) in zip(axes.ravel(), metrics):
        v = pd.to_numeric(valid[c], errors="coerce").dropna()
        ax.hist(v, bins=22, color="#4C7BB5", edgecolor="white", linewidth=0.6)
        if len(v):
            ax.axvline(v.median(), color="#D1495B", lw=1.8, ls="--",
                       label=f"中位 {v.median():.3f}")
        ax.set_title(t, fontsize=11, fontweight="bold")
        ax.set_xlabel("取值"); ax.set_ylabel("梗数")
        ax.legend(fontsize=8); ax.grid(alpha=0.25)
    fig.suptitle("MemeScope 六项指标分布（149 个有观测梗中命中≥100 条的 141 个）",
                 fontsize=15, fontweight="bold")
    fig.text(0.5, 0.012, "反感率/语境/贴合度均为代理指标；虚线为中位数。单字词形误命中梗未单独剔除，见报告限制。",
             ha="center", fontsize=9, color="#6B7280")
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(ROOT / "图1_指标分布.png", dpi=150, facecolor="white"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.2, 6.6))
    x = pd.to_numeric(df["命中记录数"], errors="coerce")
    y = pd.to_numeric(df["疲劳信号指数"], errors="coerce")
    ax.scatter(x, y, s=26, c="#4C7BB5", alpha=0.72, edgecolors="white", linewidths=0.5)
    ax.set_xscale("log")
    top = df[y.notna()].nlargest(8, "疲劳信号指数")
    for _, r in top.iterrows():
        ax.annotate(str(r["名称"]), (r["命中记录数"], r["疲劳信号指数"]), fontsize=8.5,
                    xytext=(5, 4), textcoords="offset points", color="#B03030")
    ax.set_xlabel("命中记录数（对数轴）"); ax.set_ylabel("疲劳信号指数")
    ax.set_title("传播热度 vs 疲劳信号（无显著线性关系即说明「火」不等于「烂」）",
                 fontsize=12, fontweight="bold")
    ax.grid(alpha=0.3)
    fig.text(0.5, 0.012, "疲劳信号指数＝语境剥离/重复/反感/爆发集中度四项百分位排名的均值×100，仅为可解释的操作性指标。",
             ha="center", fontsize=8.6, color="#6B7280")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(ROOT / "图2_热度与疲劳散点.png", dpi=150, facecolor="white"); plt.close(fig)

    # 图3：4 个代表梗的日序列与突变点
    picks = df[(df["突变点个数"] >= 1) & (df["命中记录数"] >= 500) &
               (df["含单字别名"] == 0)].nlargest(4, "命中记录数")
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.6))
    for ax, (_, r) in zip(axes.ravel(), picks.iterrows()):
        mid = r["meme_id"]
        s = daily[daily.meme_id == mid]
        ax.plot(range(len(s)), s["校正率7日均"], color="#2F6FB5", lw=1.8, label="分平台校正率(7日均)")
        ax.fill_between(range(len(s)), 0, s["校正率7日均"], color="#2F6FB5", alpha=0.12)
        for i in (1, 2, 3):
            dt = r.get(f"转折{i}_日期", "")
            if isinstance(dt, str) and dt:
                idx = DAYS.index(dt) if dt in DAYS else None
                if idx is not None:
                    ax.axvline(idx, color="#D1495B", ls="--", lw=1.4)
                    ax.text(idx, ax.get_ylim()[1] * 0.88, f"转折{i}", rotation=90,
                            fontsize=7.5, color="#D1495B", va="top")
        ax.set_title(f"{r['名称']} · 命中 {r['命中记录数']} · {r['突变点稳健性']}",
                     fontsize=10, fontweight="bold")
        step = 60
        ax.set_xticks(range(0, len(DAYS), step))
        ax.set_xticklabels([DAYS[i][2:] for i in range(0, len(DAYS), step)], fontsize=7.5)
        ax.set_ylabel("每千样本提及率"); ax.grid(alpha=0.25); ax.legend(fontsize=7.5, loc="upper left")
    fig.suptitle("代表梗的分平台校正日序列与检测到的关键转折点", fontsize=14, fontweight="bold")
    fig.text(0.5, 0.012, "红线为二分分割突变点；月末采集尖峰与 2026-08/09 贴吧突增可能造成伪突变，务必结合稳健性列判读。",
             ha="center", fontsize=9, color="#6B7280")
    fig.tight_layout(rect=[0, 0.03, 1, 0.95])
    fig.savefig(ROOT / "图3_代表梗突变点.png", dpi=150, facecolor="white"); plt.close(fig)

    # 图4：150×6 标准化热力图
    cols = ["命中记录数", "反感率_强线索", "规范化重复率", "语境剥离率_评论",
            "文本相似度均值", "疲劳信号指数"]
    Z = df[cols].apply(pd.to_numeric, errors="coerce").copy()
    Z["命中记录数"] = np.log10(Z["命中记录数"] + 1)
    Z = (Z - Z.mean()) / (Z.std() + 1e-9)
    Z = Z.fillna(0.0)
    fig, ax = plt.subplots(figsize=(8.6, 15))
    im = ax.imshow(Z.values, aspect="auto", cmap="RdBu_r", vmin=-2.2, vmax=2.2)
    ax.set_xticks(range(len(cols)))
    ax.set_xticklabels(["热度(log)", "反感", "重复", "语境剥离", "相似度", "疲劳指数"], fontsize=9)
    ax.set_yticks(range(0, len(df), 5))
    ax.set_yticklabels([f"{i+1} {df['名称'].iloc[i]}" for i in range(0, len(df), 5)], fontsize=6.4)
    ax.set_title("150 个梗 × 6 项指标（按列标准化）", fontsize=12, fontweight="bold")
    fig.colorbar(im, ax=ax, fraction=0.022, pad=0.02)
    fig.text(0.5, 0.012, "红＝相对偏高，蓝＝相对偏低；按 definitions 顺序排列；m126 无观测显示为中性。",
             ha="center", fontsize=8.4, color="#6B7280")
    fig.subplots_adjust(left=0.215, right=0.90, top=0.975, bottom=0.055)
    fig.savefig(ROOT / "图4_全梗指标热力图.png", dpi=150, facecolor="white"); plt.close(fig)

    # 图5：可行性与覆盖
    fig, ax = plt.subplots(figsize=(10, 5.6))
    labels = ["每日帖子数", "每日评论数", "每日弹幕数", "反感线索占比", "文本相似度",
              "语境剥离率", "主题贴合度", "突变点", "转折主题字组", "外部月度弹幕"]
    cover = [len(df), len(df), 0,
             int((df["反感率可信度"] == "可算").sum()),
             int(df["文本相似度均值"].notna().sum()),
             int(df["语境剥离率_评论"].notna().sum()),
             int((df["主题贴合度可用率"] > 0.2).sum()),
             int((df["突变点可判定"] == "是").sum()),
             int(pd.read_csv(ROOT / "关键转折事件_主题字组.csv", encoding="utf-8-sig").meme_id.nunique()),
             int(df["B站弹幕合计_外部月度"].notna().sum())]
    colors = ["#4C7BB5" if c > 0 else "#C9CED6" for c in cover]
    bars = ax.barh(labels[::-1], cover[::-1], color=colors[::-1])
    for b, c in zip(bars, cover[::-1]):
        ax.text(b.get_width() + 2, b.get_y() + b.get_height() / 2,
                f"{c}/150" + ("  不可计算" if c == 0 else ""), va="center", fontsize=9)
    ax.set_xlim(0, 172); ax.set_xlabel("可计算的梗数（共 150 个定义词条）")
    ax.set_title("各指标的数据覆盖：哪些能算、哪些不能算", fontsize=13, fontweight="bold")
    ax.grid(axis="x", alpha=0.3)
    fig.text(0.5, 0.012, "每日弹幕数＝0：主库 5 个平台均无弹幕，外部 B 站表只有月度汇总；不可替代为每日序列。",
             ha="center", fontsize=8.8, color="#B03030")
    fig.tight_layout(rect=[0, 0.04, 1, 1])
    fig.savefig(ROOT / "图5_指标覆盖与可行性.png", dpi=150, facecolor="white"); plt.close(fig)


# ----------------------------- 文档 -----------------------------
def md_table(frame, cols, headers=None, maxrows=200):
    f = frame[cols].head(maxrows).copy()
    hs = headers or cols
    out = ["| " + " | ".join(hs) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
    for _, r in f.iterrows():
        cells = []
        for c in cols:
            v = r[c]
            if pd.isna(v):
                v = "—"
            elif isinstance(v, float):
                v = f"{v:.4f}"
            cells.append(str(v).replace("|", "\\|").replace("\n", " "))
        out.append("| " + " | ".join(cells) + " |")
    return "\n".join(out)


def write_docs(df, daily, cps, grams, evrec, defs, name_of, n_flag, n_danmaku, n_plats):
    ok = df[df["命中记录数"] >= 100]
    med = lambda c: pd.to_numeric(ok[c], errors="coerce").median()
    n_cp = int((df["突变点个数"] > 0).sum())
    n_reliable = int((df["反感率可信度"] == "可算").sum())
    n_risk = int(df["含单字别名"].sum())
    top_fat = df[df["疲劳信号指数"].notna()].nlargest(10, "疲劳信号指数")
    top_heat = df.nlargest(10, "命中记录数")
    type_counts = df["成因类型"].value_counts().to_dict()

    R = []
    A = R.append
    A("# MemeScope 逐梗指标提取报告")
    A("")
    A("> 数据来源：`input/memescope.sqlite3`（只读）、`input/evidence.sqlite3`（只读）、外部 `月度梗频率总表.csv`（只读）。  ")
    A("> 主区间：2025-11-01 ~ 2026-09-30（11 个完整月，UTC+8）；2025-10、2026-10 为采样半月，仅用于转折事件取证。  ")
    A("> 输出目录：`lifecycle_analysis/meme_indicators/`，未改动团队数据与任何既有分析结果。  ")
    A(f"> 生成脚本：`extract_indicators.py`；复现命令：`.venv/Scripts/python.exe meme_indicators/extract_indicators.py`。")
    A("")
    A("---")
    A("")
    A("## 0. 先说结论")
    A("")
    A(f"1. **七个指标里没有一个是「照字面就能算」的**。1 项完全不可计算（每日弹幕数），"
      f"3 项只能用代理指标（公众反感程度、语境滥用程度、关键转折事件），其余 3 项可算但必须校正采样偏差。"
      f"本报告对每个梗都给了值，但对代理项一律标注口径，不用 0 或猜测值填空。")
    A(f"2. 150 个定义词条中 **149 个有命中**，m126「换我我也宫斗」零命中；"
      f"{int((df['命中记录数'] >= 100).sum())} 个梗命中≥100 条，可做突变点判定；"
      f"{n_reliable} 个梗命中评论≥30 条，反感率标为「可算」，其余标为低可信。")
    _nhc = int(pd.to_numeric(df["命中评论数"], errors="coerce").sum())
    _zero = int((pd.to_numeric(ok["反感率_强线索"], errors="coerce") == 0).sum())
    A(f"3. **公众反感程度在本语料里基本测不出来**：主区间共 {_nhc:,} 条命中评论，"
      f"只有 {n_flag} 条命中强线索词表（{n_flag / max(_nhc, 1) * 100:.2f}%）；"
      f"命中≥100 条的梗里有 {_zero} 个反感率为 0，中位数也是 0。"
      "**更关键的是精度**：逐条阅读 122 条命中样本后，严格判为「明确针对该梗表达反感」的只有 18 条"
      "（**14.8%**），78.7% 是「够了＝足够」「别玩＝游戏」「烂到＝电影」这类误命中；"
      "加「含梗字」精筛后精度升到 44.8%，仍不足以当情感真值。"
      "`反感率_*` 因此只是**低精度线索命中率**，不能读作反感占比。"
      "样本与判定见 `反感线索命中样本.csv` / `反感线索复核.md`；`is_malicious` 非人工确认标签，只作辅助列。")
    A(f"4. 共检出 {len(cps)} 个突变点，覆盖 {n_cp} 个梗；但日采样量存在**月末尖峰**与"
      "2026-08/09 贴吧采集突增，突变可能来自采集批次。`突变点稳健性` 列给出三口径 ±7 天复现数，"
      "低复现的突变点不应解读为真实事件。")
    A("5. 「烂梗形成原因」由 4 个负向信号构造**疲劳信号指数**（操作性指标，不是价值判断），"
      "并给出成因类型；高信号梗导出 `人工复核清单.csv`（含空白人工判定列）。"
      "**模型逐条阅读的样本会单独标注，其余一律标「仅指标推断，待人工复核」，不冒充人工复核。**")
    A("")
    A("> **关于「语境滥用程度」的覆盖警告**：`主题贴合度` 只对「有实质残余表达的评论 + 所属主帖 context」可算，"
      "可用率中位约 8%；低 Jaccard 也只代表字面重合少，不代表语义跑题。因此该指标是弱辅助，"
      "「语境剥离率」（覆盖全部命中记录）才是主判据。若需要真正的语义相关性，须另做嵌入模型/LLM 逐对打分。")
    A("---")
    A("")
    A("## 1. 数据事实与为什么必须先校正")
    A("")
    A("| 项 | 事实 | 对指标的影响 |")
    A("|---|---|---|")
    A("| 记录构成 | 253,714 条：post 78,433 / comment 175,281；tieba 183,353、wb 40,326、zhihu 28,850、ks 733、xhs 452 | 评论占 69%，「每日帖子/评论数」必须分开统计 |")
    A("| 正文与主题 | `text` 全非空；`context` 190,976 条非空，贴吧评论保存了所属主帖标题/开头 | 这是「原帖主题」唯一可用来源，wb/zhihu 主帖无独立主题字段 |")
    A("| 命中偏移 | `hits.start/end` 为字符偏移，校验 0 条越界 | 可精确剔除梗词形，得到「除梗之外的表达」 |")
    A("| 去重 | 476,635 行 hits → 170,071 个 `(record_id, meme_id)` 对 | 同一对多别名命中合并为区间，避免重复计数 |")
    A("| 日采样量 | 主区间 min 112 / 中位 470 / max 4,001；每月最后一天尖峰 | 原始计数会把采集量当热度，必须用每千样本提及率 |")
    A(f"| 2026-08/09 突增 | 贴吧评论 12k→32k→26k，其余平台基本不变 | 采用「分平台归一化 + 主区间固定平台权重」合成日序列，共 {n_plats} 个平台 |")
    A("| 单字词形 | m100 给 34,040、m074 米 8,941、m073 寄 2,507 条命中，几乎全为普通用字 | 单列 `含单字别名` 风险列，这些梗的所有指标仅供参考 |")
    A(f"| 字面噪声风险 | 共 {n_risk} 个梗含单字别名（如「唐」） | 同名词条不自动合并语义，仅按词形分别统计 |")
    A("| 弹幕 | 主库 5 平台均无弹幕；外部 B 站表为 88 梗 × 13 月**月度汇总** | 每日弹幕数不可计算；B 站合计只作静态补充列 |")
    A("| 情感标签 | `is_malicious`/`is_meme` 按 `docs/ZHIHU_YEAR.md` **不是人工确认标签**，知乎/快手/小红书全 NULL | 不能当反感真值 |")
    A("| 分词 | `jieba` 不可用且安装被环境策略拦截 | 主题词与相似度改用 `sklearn` 字符 n-gram TF-IDF，输出为「高频字组」而非规范词语 |")
    A("")
    A("---")
    A("")
    A("## 2. 七项指标：可行性判定与实际口径")
    A("")
    A("| 指标 | 用户给的方法 | 判定 | 本文实际口径 |")
    A("|---|---|---|---|")
    A("| 传播热度 | 每日帖子、评论、弹幕数量 | **部分可算** | 帖子/评论按日记录数 + 每千样本提及率；**每日弹幕不可算**（主库无弹幕）。补 `B站弹幕合计_外部月度`（异源、月度、非每日） |")
    A("| 公众反感程度 | 表达反感的评论占比 | **代理可算，非真值；精度低** | 中文强线索词表命中率 + 「含梗字」精筛版 + 弱线索上界；命中评论 <30 标低可信；**122 条样本逐条复核严格精度仅 14.8%（精筛 44.8%）**；`is_malicious` 仅辅助 |")
    A("| 内容重复程度 | 文本相似度、重复表达比例 | **可算** | 精确重复率、规范化重复率、最高频模板占比、字符 2–3gram TF-IDF 两两余弦均值（每梗≤200 条抽样） |")
    A("| 语境滥用程度 | 梗与原帖主题的语义相关性 | **代理可算；语义相关性本身不可算** | 语境剥离率（剔除命中词形后残余≤2 字）、主题贴合度（残余与 `context` 的字符 2gram 包含度中位）、跨主题广度；真语义需嵌入模型/LLM 逐对打分 |")
    A("| 关键转折时间 | 时间序列突变点检测 | **可算，须校正采样** | 分平台校正率 7 日平滑 + L2 二分分割（BIC 型惩罚、最短 21 天、≤3 点）；另以原始计数/整体率/去月末三口径做稳健性 |")
    A("| 关键转折事件 | 突变前后热门帖子与评论主题提取 | **部分可算** | 只能给 ±14 天的高频字组与代表记录（含 record_id/URL）；**不能还原现实世界事件**，无外部事件库 |")
    A("| 烂梗形成原因 | LLM 辅助归纳 + 人工复核 | **可算，须区分推断与复核** | 4 负向信号百分位合成疲劳信号指数 + 成因类型 + 逐梗数值归纳；高信号梗给证据清单与空白复核列；模型不冒充人工复核 |")
    A("")
    A("### 关键公式")
    A("")
    A("- 每千样本提及率（日）＝ 该梗当日命中记录数 ÷ 当日样本数 × 1000；"
      "分平台校正率＝ Σₚ wₚ·(命中ₚ/样本ₚ×1000) / Σₚ wₚ（wₚ 为主区间该平台记录占比，固定不变）。")
    A("- 语境剥离率＝ #(剔除命中词形并清洗后残余长度 ≤ 2 字) / 命中记录数；评论版只用 `kind=comment`。")
    A("- 主题贴合度＝ |bigram(残余) ∩ bigram(主帖主题)| / |bigram(残余) ∪ bigram(主帖主题)|（Jaccard），"
      "**仅对评论与其所属主帖 `context` 比对**（主帖自身的主题就是自己，会退化成恒等于 1）；"
      "另要求残余≥6 字且主题可用，取中位数。用包含度会在长主题下饱和到 1，故改用 Jaccard。")
    A("- 疲劳信号指数＝ 100 × mean[语境剥离率、规范化重复率、反感强线索率、爆发集中度 的百分位排名]；"
      "命中<100 或命中评论<30 不出数。成因类型按四项百分位排名的最高项判定（需≥0.75 才命名，否则为混合/弱信号型）。")
    A("- 爆发集中度＝ 7 日均校正率的峰值 ÷ 全序列均值。`峰后回落比`＝(峰值−末 45 日均值)/峰值，"
      "因峰值按定义就是最大值，该比值对几乎所有梗都偏高，**仅作描述与相对排序，不作绝对衰退结论**。")
    A("")
    A("---")
    A("")
    A("## 3. 总体结果")
    A("")
    A("| 指标 | 中位数（命中≥100 的梗） | 说明 |")
    A("|---|---:|---|")
    for c, lab, note in [
        ("命中记录数", "命中记录数（条）", "采样语料内计数，非全网热度"),
        ("反感率_强线索", "反感强线索占比", f"仅 {n_reliable} 个梗标为可算；精度 14.8%"),
        ("反感率_精筛", "反感率(含「梗」字精筛)", "精度 44.8%，仍非真值"),
        ("规范化重复率", "规范化重复率", "去标点/空白/回复前缀后"),
        ("文本相似度均值", "文本相似度均值", "字符 2–3gram 余弦"),
        ("语境剥离率_评论", "语境剥离率（评论）", "残余表达≤2 字"),
        ("主题贴合度中位数", "主题贴合度中位(Jaccard)", "字面代理，非语义相关性"),
        ("主题贴合度可用率", "比例", "可计算贴合度的记录占比；中位仅约 8%，覆盖不足"),
        ("爆发集中度", "爆发集中度", "峰值 / 全序列均值"),
        ("疲劳信号指数", "疲劳信号指数", "0–100 操作性指标"),
    ]:
        v = med(c)
        A(f"| {lab} | {'—' if pd.isna(v) else f'{v:.4f}'} | {note} |")
    A("")
    A(f"成因类型分布：" + "、".join(f"{k} {v} 个" for k, v in type_counts.items()) + "。")
    A("")
    A("**疲劳信号 Top10（仅操作性排序，不代表这些梗「更烂」）**")
    A("")
    A(md_table(top_fat, ["名称", "命中记录数", "语境剥离率_评论", "规范化重复率",
                         "反感率_强线索", "爆发集中度", "疲劳信号指数", "主导负向信号", "成因类型"],
               ["梗", "命中", "语境剥离", "重复率", "反感率", "爆发集中度", "疲劳指数", "主导信号", "成因类型"]))
    A("")
    A("**传播热度 Top10（注意：3 个单字词形是字面误命中）**")
    A("")
    A(md_table(top_heat, ["名称", "命中记录数", "主帖数", "评论数", "活跃天数", "含单字别名"],
               ["梗", "命中", "主帖", "评论", "活跃天数", "字面噪声"]))
    A("")
    A("---")
    A("")
    A("## 4. 关键转折时间与「事件」")
    A("")
    A(f"共 {len(cps)} 个突变点 / {n_cp} 个梗；`关键转折点.csv` 给出日期、方向、前后 21 日均值、"
      "分割增益与三口径稳健性。`关键转折事件_主题字组.csv` 给出突变前后 ±14 天的高频字组（字符 2–4gram "
      "TF-IDF 差异），`关键转折事件_代表记录.csv` 给出热门/长评论记录的正文、主帖主题、URL 与 record_id。")
    A("")
    A("**必须说明**：字组是字符片段（如「玩梗」「别刷」），不是规范词；"
      "它们只能说明「突变前后语料里哪些字组变多」，**不能据此命名某个现实事件**，"
      "更不能说该事件导致了转折。没有外部新闻/事件库，也没有因果标注。")
    A("")
    if len(cps):
        A("突变强度最高的 12 个转折点：")
        A("")
        A(md_table(cps.nlargest(12, "强度"), ["名称", "日期", "方向", "强度", "前21日均值", "后21日均值"],
                   ["梗", "日期", "方向", "强度", "前均值", "后均值"]))
    A("")
    A("---")
    A("")
    A("## 5. 烂梗形成原因：归纳框架与复核")
    A("")
    A("「烂梗」没有标注真值，本文不判定某个梗是不是烂梗，只把 4 类**可观测的负向信号**"
      "合成为可解释指数，并归纳成因类型：")
    A("")
    A("成因类型**不用绝对阈值**，而用四项信号在有观测梗中的**百分位排名**：取最高项，"
      "且该排名 ≥0.75 才命名；否则为「混合/弱信号型」。"
      "原因是绝对阈值在本数据上不可比——例如 `峰后回落比` 以峰值为分母，几乎所有梗都 >0.6，"
      "用 0.6 当阈值会把 78/150 个梗误归为同一类。")
    A("")
    A("| 成因类型 | 主导信号（百分位最高且 ≥0.75） | 证据来源 |")
    A("|---|---|---|")
    A("| 语境剥离型 | 评论语境剥离率 | 剔除命中词形后的残余长度 |")
    A("| 模板复读型 | 规范化重复率 | 原文哈希 / 规范化文本 / 字符 n-gram 余弦 |")
    A("| 反感累积型 | 反感强线索率 | 词表命中样本（须逐条复核） |")
    A("| 过热衰减型 | 爆发集中度（峰值/均值） | 分平台校正日序列 |")
    A("| 混合/弱信号型 | 最高排名 <0.75 | 负向信号弱，不宜判定为烂梗 |")
    A("| 证据不足 / 无观测 | 命中<100 或评论<30 / 零命中 | 全部标低可信，不作判断 |")
    A("")
    A("**复核边界（重要）**：`人工复核清单.csv` 为疲劳指数 Top15 每个梗提供 5 条原始记录"
      "（record_id、正文、主帖主题、URL）与**空白的 `人工判定` / `复核备注` 列**，供你逐条填写。"
      f"模型已对这 {int((df['复核状态'] != '待人工复核（仅指标推断）').sum())} 个梗逐条阅读并写入 "
      "`逐梗成因归纳_复核.md`（主表 `复核状态` 标「已逐条阅读证据（模型单次判读）」），"
      "其余梗一律为「待人工复核（仅指标推断）」。")
    A("")
    A("**复核结论要点**：15 个梗里**没有一个能仅凭当前证据稳妥判定为「烂梗」及其成因**——"
      "2 个证据相对一致（那咋了、666，候选「空转回复/模板复读」）、6 个混杂需先做词义消歧、"
      "7 个以字面多义污染为主（mj≈迈克尔·杰克逊、颗秒≈游戏术语、666≈数字、老铁≈称呼语等），"
      "当前指标不可信。特别地，标为「反感累积型」的 5 个梗在证据里**没有一个得到明确反感支持**，"
      "该类型应视为待验证假设。**模型阅读不等于人工复核，不替代多人独立标注。**")
    A("")
    A("---")
    A("")
    A("## 6. 限制（读表前请一并看）")
    A("")
    A("1. **采样语料 ≠ 全网**。所有计数都是 MediaCrawler 采集样本内的计数；日采样量波动 112~4,001，"
      "月末尖峰与 2026-08/09 贴吧突增是采集构成变化，已用分平台归一化缓解但无法完全消除。")
    A("2. **反感率不是情感分析结果，且精度很低**。122 条命中样本逐条复核：严格精度 14.8%、"
      "宽松 21.3%、精筛版 44.8%；主要误命中是「够了＝足够」「别玩＝游戏」「烂到/烂活/烂大街＝作品」"
      "「刷屏＝他人行为」「烂梗＝话题词」。还有反讽、引用、否定（「不算烂梗」也会被命中）。"
      "详见 `反感线索复核.md`；`is_malicious` 不是人工确认标签，不可当真值。"
      "此外 `hits` 是**子串字面命中**，多个梗（mj、颗秒、666、老铁、牛马、雨姐、酸黄瓜等）"
      "大量命中其实是普通词义，所有指标都继承此污染，须先做词义消歧。")
    A("3. **语境相关性是字面代理，不是语义**。改用字符 bigram Jaccard 后仍受短文本与主题缺失影响；"
      "主帖没有独立主题字段（其主题就是自己），故贴合度**只对评论与其所属主帖 `context` 计算**，主帖不参与。"
      "为控制超长正文（最长 99,374 字）与长 `context`（最长 10,525 字）的计算量，参与比对的字符串截断到前 300 字、"
      "重复表达截断到前 200 字（命中词形仍按完整原文的 offset 剔除）。"
      "**贴合度可用率中位仅约 8%**（多数记录是主帖或残余≤2 字的短评论，无法计算），"
      "因此 `语境剥离率`（覆盖全部命中记录）才是本文「语境滥用」的主判据，贴合度只作辅助；"
      "且低 Jaccard 只说明字面重合少，不等于语义不相关。真语义相关性需嵌入模型或 LLM 逐对打分，本文未做全量。")
    A("4. **突变点可能是采集伪影**。低 `突变点稳健性`（0/3 或 1/3 复现）的日期不要解读为真实转折。")
    A("5. **转折事件只到「字组+代表记录」**，无外部事件库、无因果证据；不得写成「某事件导致梗变烂」。")
    A("6. **单字别名误命中**：m100 给 / m074 米 / m073 寄 及所有含单字别名的梗，"
      "字面命中大量是普通用字，指标仅作参考，不参与成因判断的可信部分。")
    A("7. **不合并同名词条**：`definitions` 中多 ID 同词形分别统计；外部 B 站表按名称对齐只是口径对齐，非同义判定。")
    A("8. **外部弹幕不可比**：B 站表是「每周必看热门视频弹幕、子串匹配」的月度汇总，"
      "与主库平台、分母、粒度都不同，只作静态补充，不进入每日序列、不参与任何指数。")
    A("9. **左右截断**：首次/末次观测不等于诞生/消亡；峰值落在 2026-09 的梗可能是右截断，不是仍在增长。")
    A("10. **共现、相关、突变都不等于因果**。本报告全部结论为语料内观测描述。")
    A("")
    A("---")
    A("")
    A("## 7. 文件索引")
    A("")
    A("| 文件 | 内容 |")
    A("|---|---|")
    A("| `00_方案与口径.md` | 数据核查、七项指标可行性分级与统一口径 |")
    A("| `逐梗指标总表.csv` | **主表**：150 行 × 全指标（含不可计算项的空值/标记） |")
    A("| `逐梗指标_字段说明.csv` | 每个字段的定义、单位、口径与可信度说明 |")
    A("| `逐梗指标卡.md` | 150 个梗逐梗卡片（全指标 + 成因 + 复核状态） |")
    A("| `每日热度序列.csv` | 149 梗 × 334 天：命中数、整体率、分平台校正率、7 日均、样本量、月末标记 |")
    A("| `关键转折点.csv` | 逐突变点：日期、方向、强度、前后均值、分割增益 |")
    A("| `关键转折事件_主题字组.csv` | 突变前后 ±14 天高频字组与区分度 |")
    A("| `关键转折事件_代表记录.csv` | 代表帖子/评论正文、主帖主题、URL、record_id |")
    A("| `反感线索命中样本.csv` | 强线索命中评论样本（含 `模型判定` / `模型判定依据`；`人工判定` / `复核备注` 留空） |")
    A("| `反感线索复核.md` | 逐条复核后的规则精度（14.8% / 精筛 44.8%）与典型误命中类型 |")
    A("| `人工复核清单.csv` | 疲劳 Top15 × 5 条证据 + 空白复核列 |")
    A("| `逐梗成因归纳_复核.md` | 15 个已逐条阅读证据的梗：证据所见与复核结论 |")
    A("| `reviewed_memes.json` | 已逐条阅读证据的 meme_id 清单（脚本据此写 `复核状态`） |")
    A("| `图1_指标分布.png` ~ `图5_指标覆盖与可行性.png` | 5 张图 |")
    A("| `extract_indicators.py` | 一键复现脚本（只读数据库） |")
    A("")
    (ROOT / "Meme梗指标提取报告.md").write_text("\n".join(R), encoding="utf-8")

    # 字段说明
    fdesc = [
        ("meme_id", "ID", "definitions 主键"), ("名称", "词形", "定义词条名"),
        ("含单字别名", "0/1", "1＝含单字别名，字面误命中风险高"),
        ("命中记录数", "条", "主区间 (record_id,meme_id) 去重后计数"),
        ("主帖数/评论数", "条", "kind=post/comment"),
        ("B站弹幕合计_外部月度", "次", "外部 MediaCrawler 11 个月原始频次合计；异源、月度、非每日"),
        ("每日弹幕数", "—", "不可计算：主库无弹幕，外部表无每日粒度（全表留空）"),
        ("反感率_强线索", "比例", "强线索词表命中评论 / 命中评论；低精度线索率，非情感分析真值（复核严格精度 14.8%）"),
        ("反感率_精筛", "比例", "强线索命中且同一评论含「梗」字；复核严格精度 44.8%，仍非真值"),
        ("反感率_含弱线索上界", "比例", "含一般负面词的上界，仅作敏感性参考"),
        ("反感率可信度", "标记", "命中评论<30 标低可信"),
        ("恶意标记占比_辅助非人工确认", "比例", "is_malicious 均值；项目文档明确非人工确认标签"),
        ("精确重复率", "比例", "1 - 原文 md5 去重数 / 命中数"),
        ("规范化重复率", "比例", "1 - 去标点/空白/回复前缀后去重数 / 命中数"),
        ("最高频模板占比", "比例", "最常见规范化文本占比"),
        ("文本相似度均值", "余弦", "字符 2–3gram TF-IDF 两两余弦均值，抽样≤200 条"),
        ("语境剥离率_全部/_评论", "比例", "剔除命中词形后残余≤2 字的记录占比"),
        ("主题贴合度中位数", "比例", "评论残余与所属主帖 context 的字符 2gram Jaccard 中位（主帖不参与，避免退化）；字面代理，非语义相关性"),
        ("主题贴合度可用率", "比例", "可计算贴合度的记录占比；低则该列不可用"),
        ("跨主题广度", "比例", "不同 post_id 数 / 命中评论数，辅助"),
        ("突变点个数/转折N_日期", "个/日期", "二分分割结果；命中<100 不判定"),
        ("转折N_强度", "标准化", "前后 21 日均值差 / 全序列标准差"),
        ("突变点稳健性", "标记", "主突变点在原始计数/整体率/去月末三口径 ±7 天内复现数"),
        ("峰后回落比", "比例", "(峰值7日均 - 末45日均值)/峰值；因峰值即最大值，该值普遍偏高，仅作描述与相对排序"),
        ("爆发集中度", "倍", "7 日均校正率峰值 ÷ 全序列均值；越大越呈短时爆发"),
        ("疲劳信号指数", "0–100", "语境剥离/重复/反感/爆发集中度 4 项百分位排名均值×100；命中<100 或评论<30 不出数"),
        ("主导负向信号", "类别", "4 项信号中百分位最高者；排名<0.75 记为无主导信号"),
        ("成因类型", "类别", "由主导负向信号百分位（≥0.75）判定；否则混合/弱信号型；证据不足优先"),
        ("成因归纳", "文本", "引用该梗真实数值的一句话归纳"),
        ("复核状态", "标记", "默认「待人工复核（仅指标推断）」；已逐条阅读证据者另见复核文档"),
    ]
    pd.DataFrame(fdesc, columns=["字段", "单位", "定义与口径"]).to_csv(
        ROOT / "逐梗指标_字段说明.csv", index=False, encoding="utf-8-sig")

    # 逐梗指标卡
    C = ["# 逐梗指标卡（150 个定义词条）", "",
         "> 每个梗一张卡。数值均来自 `逐梗指标总表.csv`；`—`＝不可计算或低可信未计算。",
         "> 反感/语境/贴合度为代理指标；突变点可能为采集伪影；成因归纳为模型推断，须人工复核。", ""]
    for i, (_, r) in enumerate(df.iterrows(), 1):
        def g(k):
            v = r.get(k, "")
            if v is None or (isinstance(v, float) and pd.isna(v)) or v == "":
                return "—"
            return f"{v:.4f}" if isinstance(v, (float, np.floating)) else str(v)
        C += [f"## {i:03d} · {r['名称']}  `{r['meme_id']}`", "",
              f"- **词形/别名**：{r['别名']}　|　含单字别名：{r['含单字别名']}",
              f"- **传播热度**：命中 {g('命中记录数')} 条（主帖 {g('主帖数')} / 评论 {g('评论数')}），"
              f"活跃 {g('活跃天数')} 天，日均 {g('日均命中')}；点赞 {g('点赞合计')}、"
              f"转发 {g('转发合计')}；B站月度弹幕(外部) {g('B站弹幕合计_外部月度')}；"
              "**每日弹幕数：不可计算**",
              f"- **公众反感（低精度线索，非真值）**：强线索 {g('反感强线索数')}/{g('命中评论数')} 条评论 "
              f"＝ {g('反感率_强线索')}，精筛(含「梗」字) {g('反感率_精筛')}，"
              f"含弱线索上界 {g('反感率_含弱线索上界')}，可信度「{g('反感率可信度')}」；"
              f"恶意标记(辅助,非人工确认) {g('恶意标记占比_辅助非人工确认')}",
              f"- **内容重复**：精确重复 {g('精确重复率')}、规范化重复 {g('规范化重复率')}、"
              f"最高频模板 {g('最高频模板占比')}（{g('最高频模板')}）、文本相似度 {g('文本相似度均值')}",
              f"- **语境滥用（代理）**：语境剥离 全部 {g('语境剥离率_全部')} / 评论 {g('语境剥离率_评论')}、"
              f"主题贴合度 {g('主题贴合度中位数')}（可用率 {g('主题贴合度可用率')}）、"
              f"跨主题广度 {g('跨主题广度')}",
              f"- **关键转折**：{g('突变点可判定')}，{g('突变点个数')} 个；"
              f"峰值日 {g('峰值日')}，峰后回落 {g('峰后回落比')}、爆发集中度 {g('爆发集中度')}；"
              f"转折1 {g('转折1_日期')} {g('转折1_方向')} (强度 {g('转折1_强度')})；"
              f"稳健性 {g('突变点稳健性')}",
              f"- **烂梗形成原因**：疲劳信号指数 {g('疲劳信号指数')}，主导负向信号「{r['主导负向信号']}」，"
              f"成因类型「{r['成因类型']}」。{r['成因归纳']}",
              f"- **复核状态**：{r['复核状态']}", ""]
    (ROOT / "逐梗指标卡.md").write_text("\n".join(C), encoding="utf-8")


if __name__ == "__main__":
    main()
