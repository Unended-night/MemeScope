"""Read-only annual Weibo sample report, independent of collection execution."""
from __future__ import annotations

import json
import re
import sqlite3
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from typing import NamedTuple

from . import store
from .read_cache import ProjectionCache, revision, source_signature
from .weibo_aliases import ALIAS_EVIDENCE, alias_evidence, effective_aliases

START, END = date(2025, 10, 26), date(2026, 10, 25)
SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
STATE_PATH = store.DATA / 'weibo_year' / 'state.json'
METHODOLOGY = (
    '仅统计2025-10-26至2026-10-25（上海时区）已入库真实微博帖子，不是全微博总量。'
    '分母按源帖子ID去重，评论、演示记录、未知日期及窗外记录排除。'
    '150条释义分别匹配别名，同一释义内最长词形优先且不重叠；同名释义共享词形证据，不能相加。'
    '原目录及150条定义不变；年度匹配仅为m149“退退退”补充真实回执已证实的精确词形“退！退！退！”，'
    '补充证据见该条alias_evidence；不使用标点通配或单字扩展，不新增检索关键词。'
    '含词帖数与字面出现次数不等于梗义频率。每千帖比例仅以该时段已入库样本为分母。'
    '无样本日期/月显示未知，不插值；有样本时的0仅指样本内未命中。'
    '旧真实帖子可以进入年度样本，但不能证明本年度任务检索覆盖；可见列表结束也不等于全量采集。'
    '可选择全部年度真实样本或仅本任务已观察样本，分母、时间序列与例帖随范围一致重算；检索覆盖不变。'
    '按来源筛选和每千帖归一化都不能消除关键词检索、排序及不均匀采样偏差，也不能估计平台真实频率。'
    '按缺口定向补样并非随机抽样，不代表全微博趋势。'
    '首尾月份不足整月；搜索排序、删除、分页上限与采样量不同使月间变化不可直接解释为流行增速。'
)


def _date(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', value) else None
    except ValueError:
        return None


def _object(value):
    try:
        result = json.loads(value) if isinstance(value, str) else value
        return result if isinstance(result, dict) else {}
    except (ValueError, TypeError):
        return {}


def published_day(row):
    """Explicit Shanghai dates or aware timestamps; never guess naive clock times."""
    metadata = _object(row.get('metadata'))
    explicit = _date(metadata.get('published_date_shanghai'))
    if explicit:
        return explicit
    calendar_day = _date(metadata.get('time_original')) or _date(row.get('published_at'))
    if calendar_day:
        return calendar_day  # Date-only Weibo records carry calendar-day precision.
    try:
        parsed = datetime.fromisoformat(str(row.get('published_at') or '').replace('Z', '+00:00'))
        return parsed.astimezone(SHANGHAI).date() if parsed.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def months():
    result, current = [], START
    while current <= END:
        following = date(current.year + (current.month == 12), current.month % 12 + 1, 1)
        last = min(END, following - timedelta(days=1))
        result.append({'month': current.strftime('%Y-%m'), 'start_date': current.isoformat(),
                       'end_date': last.isoformat(), 'days': (last - current).days + 1})
        current = following
    return result


def _state():
    try:
        result = json.loads(STATE_PATH.read_text(encoding='utf-8'))
        if not isinstance(result, dict) or not isinstance(result.get('tasks', []), list):
            raise ValueError('invalid state')
        if result.get('start_date') != START.isoformat() or result.get('end_date') != END.isoformat():
            return {}, '任务状态的日期范围与本年度不一致，未用作年度覆盖证据。'
        return result, None
    except FileNotFoundError:
        return {}, '尚无年度任务状态；已有真实样本不代表年度任务已覆盖。'
    except (OSError, ValueError):
        return {}, '年度任务状态暂不可读取；本次仅展示数据库样本，不推断采集覆盖。'


def _count(value):
    return max(0, value) if isinstance(value, int) and not isinstance(value, bool) else 0


def _instant(value):
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.replace(tzinfo=SHANGHAI) if parsed.tzinfo is None else parsed.astimezone(SHANGHAI)
    except (ValueError, TypeError):
        return None


def _interval(task):
    # The collector's explicit clock boundaries are half-open [start, end).
    if task.get('start_at') or task.get('end_at'):
        lo, hi = _instant(task.get('start_at')), _instant(task.get('end_at'))
        return (lo, hi) if lo and hi and hi > lo else None
    lo, hi = _date(task.get('start_date')), _date(task.get('end_date'))
    if lo and hi and hi >= lo:
        return datetime.combine(lo, time(), SHANGHAI), datetime.combine(hi + timedelta(days=1), time(), SHANGHAI)
    return None


def _covers(intervals, lo, hi):
    cursor = lo
    for start, end in sorted(intervals):
        if end <= cursor:
            continue
        if start > cursor:
            return False
        cursor = max(cursor, end)
        if cursor >= hi:
            return True
    return False


def coverage(state, catalog, month_slices):
    plans = state.get('keywords') if isinstance(state.get('keywords'), list) else []
    valid_ids = {item['id'] for item in catalog}
    queries = {}
    for entry in plans:
        if isinstance(entry, dict) and isinstance(entry.get('keyword'), str) and entry['keyword'].strip():
            keyword = entry['keyword'].strip()
            query = queries.setdefault(keyword, {'keyword': keyword, 'meme_ids': []})
            ids = entry.get('meme_ids', [])
            if isinstance(ids, list):
                query['meme_ids'] = sorted(set(query['meme_ids']) | {mid for mid in ids if isinstance(mid, str) and mid in valid_ids})
    plan_available = bool(queries)
    if not queries:
        for item in catalog:
            query = queries.setdefault(item['name'], {'keyword': item['name'], 'meme_ids': []})
            query['meme_ids'].append(item['id'])
    by_keyword = defaultdict(list)
    for task in state.get('tasks', []):
        if isinstance(task, dict) and isinstance(task.get('keyword'), str) and task['keyword'] in queries:
            interval = _interval(task)
            if interval:
                by_keyword[task['keyword']].append((task, interval))
    result = []
    for keyword, entry in queries.items():
        cells = []
        for month in month_slices:
            lo = datetime.combine(date.fromisoformat(month['start_date']), time(), SHANGHAI)
            hi = datetime.combine(date.fromisoformat(month['end_date']) + timedelta(days=1), time(), SHANGHAI)
            intersecting = [(task, span) for task, span in by_keyword[keyword] if span[0] < hi and span[1] > lo]
            leaves = [(task, span) for task, span in intersecting if task.get('status') != 'split']
            attempted = [(task, span) for task, span in intersecting if _count(task.get('pages')) > 0]
            finished = [span for task, span in leaves if task.get('status') == 'visible_end' and _count(task.get('pages')) > 0]
            complete = _covers(finished, lo, hi)
            blocked = any(task.get('status') in {'capped', 'interrupted', 'error'} or bool(task.get('error')) for task, _ in leaves)
            status = 'visible_end' if complete else 'blocked' if blocked else 'partial' if attempted else 'pending'
            cells.append({'month': month['month'], 'status': status, 'visible_end': complete,
                          'pages': sum(_count(task.get('pages')) for task, _ in intersecting),
                          'tasks': len(leaves), 'requested': bool(attempted)})
        result.append({**entry, 'months': cells})
    return result, plan_available


def _rows():
    if not store.DB_PATH.exists():
        return []
    # No init_db, importer or crawler side effects in this GET endpoint.
    # Release the shared materialization lock before date/alias processing.
    with store.READ_MATERIALIZATION_LOCK, sqlite3.connect(store.DB_PATH.resolve().as_uri() + '?mode=ro', uri=True, timeout=5) as con:
        con.row_factory = sqlite3.Row
        return [dict(row) for row in con.execute("SELECT id,source_id,text,url,published_at,collected_at,metadata,batch,query FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'")]


class _LiteralPattern(NamedTuple):
    regex: re.Pattern[str]
    equal_width: bool


def _pattern(aliases):
    pieces, widths = [], set()
    for alias in sorted(set(aliases), key=lambda value: (-len(value), value)):
        if not alias:
            continue
        widths.add(len(alias))
        piece = re.escape(alias)
        if re.fullmatch(r'[A-Za-z0-9 +]+', alias):
            piece = r'(?<![A-Za-z0-9])' + piece + r'(?![A-Za-z0-9])'
        pieces.append(piece)
    if not pieces:
        return None
    equal_width = len(widths) == 1
    source = '(' + '|'.join(pieces) + ')'
    if not equal_width:
        source = '(?=' + source + ')'
    return _LiteralPattern(re.compile(source, re.IGNORECASE), equal_width)


def _spans(pattern, text):
    if pattern is None:
        return []
    candidates = [match.span(1) for match in pattern.regex.finditer(text)]
    if pattern.equal_width:
        # Equal literal widths make longest-first selection start-ordered;
        # consuming finditer skips exactly the overlaps the old greedy rejects.
        return candidates
    selected = []
    for start, end in sorted(candidates, key=lambda span: (-(span[1] - span[0]), span[0])):
        if not any(start < other_end and end > other_start for other_start, other_end in selected):
            selected.append((start, end))
    return selected


def _might_match(folded_aliases, folded_text, unsafe_casefold=False):
    # Python IGNORECASE equates i/I/İ/ı, but casefold does not. Preserve those
    # cases by using the unchanged regex; ſ and K are already handled by casefold.
    return unsafe_casefold or any(alias in folded_text for alias in folded_aliases)


def _candidate_rows(catalog, rows):
    """Conservative batch prefilter, never a replacement for exact matching.

    Every substring accepted by the old per-row prefilter is still contiguous
    in this folded corpus. Find overlapping starts, map folded offsets back to
    rows, and expand every shared alias owner. Separator-crossing hits can only
    add candidates: the original per-row guard and regex still run afterward.
    """
    keys = list(dict.fromkeys(tuple(sorted(set(effective_aliases(item)))) for item in catalog))
    indices = {key: set() for key in keys}
    owners = defaultdict(list)
    unsafe_rows = {index for index, row in enumerate(rows) if row['_unsafe_casefold']}
    for key in keys:
        if any('İ' in alias or 'ı' in alias for alias in key):
            indices[key] = set(range(len(rows)))
            continue
        indices[key].update(unsafe_rows)
        for alias in dict.fromkeys(alias.casefold() for alias in key if alias):
            owners[alias].append(key)
    starts, parts, offset = [], [], 0
    for row in rows:
        starts.append(offset)
        parts.append(row['_folded_text'])
        offset += len(row['_folded_text']) + 1
    text = '\0'.join(parts)
    if owners:
        # Search all aliases together instead of rescanning the whole corpus for
        # each alias. Longest-first picks one literal at a start; every matching
        # shorter prefix must still expand to ALL of its original owners.
        prefixes = {alias: {key for prefix, values in owners.items() if alias.startswith(prefix)
                            for key in values} for alias in owners}
        pattern = re.compile('|'.join(re.escape(alias) for alias in sorted(owners, key=lambda value: (-len(value), value))))
        position = 0
        while (match := pattern.search(text, position)) is not None:
            index = bisect_right(starts, match.start()) - 1
            for key in prefixes[match.group()]:
                indices[key].add(index)
            # Do not consume the match: another alias may start inside it and
            # extend beyond it. Exact per-row guards and spans still run later.
            position = match.start() + 1
    return {key: [rows[index] for index in sorted(found)] for key, found in indices.items()}


def _belongs(row, campaign_id):
    return bool(campaign_id and (row['batch'] == campaign_id or _object(row.get('metadata')).get('annual_campaign') == campaign_id))


def _sample_rows(cohort='all'):
    """One read of state/rows, shared eligibility and dedup BEFORE any slice filter."""
    if cohort not in ('all', 'campaign'):
        raise ValueError('Unknown annual sample cohort')
    state, warning = _state()
    campaign_id = state.get('campaign_id')
    if not isinstance(campaign_id, str) or not campaign_id.strip():
        campaign_id = None
    if cohort == 'campaign' and not campaign_id:
        warning = ' '.join(part for part in (warning, '当前年度任务标识不可核实，无法提供本任务观察样本；未以全部样本替代。') if part)
    rows, seen, excluded = [], set(), Counter()
    for source in sorted(_rows(), key=lambda item: str(item.get('collected_at') or ''), reverse=True):
        row = dict(source)
        # Reuse one decode for eligibility/date/cohort, but do not retain an
        # expanded metadata dict for every sample. Only displayed examples need
        # metadata again; retaining the source string bounds the working set.
        row['metadata'] = _object(row.get('metadata'))
        if row['metadata'].get('annual_excluded_reason') == 'no_result_recommendation':
            excluded['source_recommendation'] += 1
            continue
        day = published_day(row)
        if day is None:
            excluded['unknown_date'] += 1
            continue
        if not START <= day <= END:
            excluded['outside_window'] += 1
            continue
        identity = row['source_id'] or row['id']
        if identity in seen:
            excluded['duplicate_source_id'] += 1
            continue
        seen.add(identity)
        row['day'], row['month'] = day.isoformat(), day.strftime('%Y-%m')
        row['_folded_text'] = row['text'].casefold()
        row['_unsafe_casefold'] = 'İ' in row['text'] or 'ı' in row['text']
        row['_current_campaign'] = _belongs(row, campaign_id)
        row['metadata'] = source.get('metadata')
        rows.append(row)
    all_count = len(rows)
    all_current = sum(row['_current_campaign'] for row in rows)
    cohort_info = {'scope': cohort, 'available': bool(campaign_id), 'all_sample_posts': all_count,
                   'current_campaign_posts': all_current, 'other_real_posts': all_count - all_current}
    if cohort == 'campaign':
        rows = [row for row in rows if row['_current_campaign']]
        if all_count != len(rows):
            excluded['out_of_cohort'] = all_count - len(rows)
    rows.sort(key=lambda row: (row['day'], row['source_id']), reverse=True)
    return rows, state, campaign_id, warning, cohort_info, excluded


class UnknownAnnualDefinition(ValueError):
    pass


def _example(row):
    metadata = _object(row['metadata'])
    return {'source_id': row['source_id'], 'text': row['text'][:700],
            'text_truncated': len(row['text']) > 700, 'url': store.sanitize_url(row['url']),
            'published_date_shanghai': row['day'], 'published_at': row['published_at'],
            'published_precision': metadata.get('published_precision') or 'unspecified',
            'query': row['query'], 'current_campaign': row['_current_campaign']}


def monthly_examples(meme_id, month, cohort='all'):
    """Independent current snapshot; not an atomic drill-down of a prior report."""
    if cohort not in ('all', 'campaign'):
        raise ValueError('Unknown annual sample cohort')
    interval = next((entry for entry in months() if entry['month'] == month), None)
    if interval is None:
        raise ValueError('Month is outside the fixed annual window')
    item = next((entry for entry in store.load_catalog() if entry['id'] == meme_id), None)
    if item is None:
        raise UnknownAnnualDefinition('Unknown annual definition')
    selected, _, _, warning, cohort_info, _ = _sample_rows(cohort)
    rows = [row for row in selected if row['month'] == month]
    aliases = tuple(sorted(set(effective_aliases(item))))
    pattern = _pattern(aliases)
    folded = tuple(alias.casefold() for alias in aliases if alias)
    unsafe = any('İ' in alias or 'ı' in alias for alias in aliases)
    examples, matched, occurrences = [], 0, 0
    for row in rows:
        if not _might_match(folded, row['_folded_text'], unsafe or row['_unsafe_casefold']):
            continue
        spans = _spans(pattern, row['text'])
        if not spans:
            continue
        matched += 1
        occurrences += len(spans)
        if len(examples) < 10:
            truncated = _object(row['metadata']).get('body_truncated')
            examples.append({**_example(row), 'body_truncated': truncated if isinstance(truncated, bool) else None})
    n = len(rows)
    current = sum(row['_current_campaign'] for row in rows)
    provenance = item.get('provenance')
    return {'generated_at': datetime.now(SHANGHAI).isoformat(), 'time_zone': 'Asia/Shanghai',
            'data_mode': 'real', 'platform': 'wb', 'cohort': cohort_info,
            'meme_id': item['id'], 'name': item['name'],
            'source_row': provenance.get('row') if isinstance(provenance, dict) else None,
            'month': month, 'start_date': interval['start_date'], 'end_date': interval['end_date'],
            'sample_posts': n, 'matched_posts': matched if n else None,
            'occurrences': occurrences if n else None,
            'per_1000': round(1000 * matched / n, 3) if n else None,
            'current_campaign_posts': current, 'other_real_posts': n - current,
            'limit': 10, 'examples': examples, 'warning': warning,
            'methodology': '按上海发表日期及源ID降序展示最多10条已入库字面命中例帖，并非随机代表样本。'
                '分母为当前选定范围该月片段的全部年度合格样本；零命中不等于平台无此用法，缺少分母时统计未知。'
                '先按年度资格及源ID去重，再筛范围及月份；不凭查询词补计正文命中。'
                '本次独立读取当前数据库和另行读取的任务状态，不保证与上方曲线是同一快照；采集增长可能导致数值不同。'
                '正文最多展示前700字符，展示截断与采集时识别的正文截断分别标记；未重新核验源链接在线状态。'
                '字面命中不等于目标梗义，也不代表全微博总体频率。'}


_REPORT_CACHE = ProjectionCache(maxsize=4)


def _report_signature():
    statistics = store._statistics_signature()
    state = source_signature((STATE_PATH,))
    if statistics is None or state is None:
        return None
    # State/cohort/exact alias evidence affect this report, but only DB/catalog
    # affect catalog statistics. Keep the latter independently identifiable.
    return (statistics, state, json.dumps(ALIAS_EVIDENCE, sort_keys=True, ensure_ascii=True),
            START.isoformat(), END.isoformat())


def _mark_revision(result, signature):
    result['data_revision'] = revision('catalog-statistics-v1', signature[0]) if signature is not None else None


def report(cohort='all'):
    if cohort not in ('all', 'campaign'):
        raise ValueError('Unknown annual sample cohort')
    providers = (_rows, _state, store.load_catalog, _candidate_rows, _pattern, _spans, effective_aliases)
    return _REPORT_CACHE.get((cohort, *providers), _report_signature,
                             lambda: _build_report(cohort), mark_revision=_mark_revision)


def _build_report(cohort='all'):
    if cohort not in ('all', 'campaign'):
        raise ValueError('Unknown annual sample cohort')
    catalog = store.load_catalog()
    rows, state, campaign_id, warning, cohort_info, excluded = _sample_rows(cohort)
    month_slices = months()
    dates = [(START + timedelta(days=n)).isoformat() for n in range((END - START).days + 1)]
    denominator = len(rows)
    daily_n = Counter(row['day'] for row in rows)
    monthly_n = Counter(row['month'] for row in rows)
    monthly_current = Counter(row['month'] for row in rows if row['_current_campaign'])
    coverage_rows, plan_available = coverage(state, catalog, month_slices)
    candidate_rows = _candidate_rows(catalog, rows)
    items, all_spans, matched_ids = [], set(), set()
    compiled = {}
    for item in catalog:
        aliases = effective_aliases(item)
        key = tuple(sorted(set(aliases)))
        if key not in compiled:
            compiled[key] = (_pattern(key), tuple(alias.casefold() for alias in key if alias),
                             any('İ' in alias or 'ı' in alias for alias in key))
        pattern, folded_aliases, unsafe_aliases = compiled[key]
        per_day_posts, per_day_hits, per_month_posts, per_month_hits = Counter(), Counter(), Counter(), Counter()
        examples = []
        for row in candidate_rows[key]:
            if not _might_match(folded_aliases, row['_folded_text'], unsafe_aliases or row['_unsafe_casefold']):
                continue
            spans = _spans(pattern, row['text'])
            if not spans:
                continue
            matched_ids.add(row['source_id'] or row['id'])
            all_spans.update((row['source_id'] or row['id'], start, end) for start, end in spans)
            per_day_posts[row['day']] += 1
            per_day_hits[row['day']] += len(spans)
            per_month_posts[row['month']] += 1
            per_month_hits[row['month']] += len(spans)
            if len(examples) < 3:
                examples.append(_example(row))
        monthly = []
        for month in month_slices:
            name, n = month['month'], monthly_n[month['month']]
            monthly.append({'month': name, 'sample_posts': n, 'matched_posts': per_month_posts[name] if n else None,
                            'occurrences': per_month_hits[name] if n else None,
                            'per_1000': round(1000 * per_month_posts[name] / n, 3) if n else None})
        total = sum(per_month_posts.values())
        items.append({key: item[key] for key in ('id', 'name', 'provenance', 'original_meaning', 'current_meaning')} | {
            'aliases': aliases,
            'matched_posts': total if denominator else None, 'occurrences': sum(per_month_hits.values()) if denominator else None,
            'per_1000': round(1000 * total / denominator, 3) if denominator else None,
            'monthly': monthly, 'daily_posts': [per_day_posts[day] if daily_n[day] else None for day in dates],
            'daily_occurrences': [per_day_hits[day] if daily_n[day] else None for day in dates], 'examples': examples})
        evidence = alias_evidence(item)
        if evidence:
            items[-1]['alias_evidence'] = evidence
    current_count = sum(row['_current_campaign'] for row in rows)
    # Reuse the selected, deduplicated rows snapshot; do not read DB/state again.
    # The last slice ends on END, not necessarily the calendar month's last day.
    month_slice_ends = [
        {'month': month['month'], 'end_date': month['end_date'],
         'sample_posts': daily_n[month['end_date']] or None,
         'share_of_month': daily_n[month['end_date']] / monthly_n[month['month']]
             if daily_n[month['end_date']] else None}
        for month in month_slices
    ]
    end_sample_posts = sum(day['sample_posts'] or 0 for day in month_slice_ends)
    sampling_quality = {
        'days_without_samples': len(dates) - len(daily_n),
        'days_with_1_to_5_posts': sum(1 <= count <= 5 for count in daily_n.values()),
        'month_slice_end_sample_posts': end_sample_posts,
        'month_slice_end_sample_share': end_sample_posts / denominator if denominator else None,
        'month_slice_ends': month_slice_ends,
        'items_with_literal_evidence': sum((item['matched_posts'] or 0) > 0 for item in items),
    }
    cells = [cell for row in coverage_rows for cell in row['months']]
    return {
        'start_date': START.isoformat(), 'end_date': END.isoformat(), 'time_zone': 'Asia/Shanghai',
        'days': len(dates), 'data_mode': 'real', 'platform': 'wb', 'catalog_count': len(catalog),
        'unique_names': len({item['name'] for item in catalog}), 'query_plan_available': plan_available,
        'generated_at': datetime.now(SHANGHAI).isoformat(), 'dates': dates,
        'daily_sample_posts': [daily_n[day] if daily_n[day] else None for day in dates],
        'cohort': cohort_info,
        'months': [{**month, 'sample_posts': monthly_n[month['month']] or None,
                    'current_campaign_posts': monthly_current[month['month']],
                    'other_real_posts': monthly_n[month['month']] - monthly_current[month['month']]}
                   for month in month_slices],
        'summary': {'sample_posts': denominator, 'matched_posts': len(matched_ids), 'occurrences': len(all_spans),
                    'current_campaign_posts': current_count, 'other_real_posts': denominator - current_count,
                    'days_with_samples': len(daily_n), 'months_with_samples': len(monthly_n),
                    'sampling_quality': sampling_quality,
                    'requested_keyword_months': sum(cell['requested'] for cell in cells),
                    'visible_end_keyword_months': sum(cell['visible_end'] for cell in cells),
                    'keyword_months': len(cells), 'excluded': dict(excluded)},
        'campaign': {'campaign_id': campaign_id, 'status': state.get('status', 'not_started'),
                     'updated_at': state.get('updated_at'), 'request_count': _count(state.get('request_count')),
                     'task_count': len(state.get('tasks', [])), 'query_count': len(coverage_rows) if plan_available else None,
                     'window_complete': False},
        'coverage': coverage_rows, 'items': items, 'warning': warning, 'methodology': METHODOLOGY,
    }
