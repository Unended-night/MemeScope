"""Bounded, resumable public-search observations. Never claims whole-site coverage."""
from __future__ import annotations
import hashlib
import json
import re
import uuid
from collections import Counter
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path
from . import store
from .collection_plan import LIMITS

LOCAL = timezone(timedelta(hours=8))
WINDOWS = store.DATA / 'crawler' / 'windows'
WARNING = ('这是关键词条件检索样本，不是微博全站数据库或全站频率。仅先采帖子文本及互动快照，评论文本后续小样本补充。'
           '每批最多12次API请求、间隔至少15秒；不按每词固定条数截齐，首轮结束不是整月完成。'
           '平台拒绝/验证停止且不重试；无可校验响应的传输中断须人工授权复核，仅允许原页重发一次。')
CLOSED_QUERY = {'visible_end', 'repeat_stopped', 'unusable_response'}


def bounds(start_date, end_date):
    start, end = date.fromisoformat(start_date), date.fromisoformat(end_date)
    if start.isoformat() != start_date or end.isoformat() != end_date or end < start:
        raise ValueError('日期需为YYYY-MM-DD，结束日期不能早于开始日期。')
    if (end-start).days >= 366 or end >= datetime.now(LOCAL).date():
        raise ValueError('使用至多366个完整自然日，不包含今天或未来日期。')
    return (datetime.combine(start, time.min, LOCAL).astimezone(timezone.utc),
            datetime.combine(end+timedelta(days=1), time.min, LOCAL).astimezone(timezone.utc))


def plan(start_date, end_date, limit=30):
    lower, upper = bounds(start_date, end_date)
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 30:
        raise ValueError('选择原表前1—30条资料')
    source = store.load_catalog()[:limit]
    parent = list(range(len(source)))
    def root(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index
    seen_aliases = {}
    eligible = []
    for index, item in enumerate(source):
        aliases = [a.strip() for a in item['aliases'] if a.strip() and not any(c in a for c in '/／,，\n\r\x00')]
        aliases = aliases or [item['name'].strip()]
        eligible.append(aliases)
        for alias in aliases:
            key = alias.casefold()
            if key in seen_aliases:
                left, right = root(index), root(seen_aliases[key])
                parent[max(left, right)] = min(left, right)
            seen_aliases[key] = index
    groups = {}
    for index, item in enumerate(source):
        groups.setdefault(root(index), []).append(index)
    queries = []
    for indices in groups.values():
        keyword = eligible[indices[0]][0]
        if not keyword or len(keyword) > 80 or keyword.startswith('-') or any(c in keyword for c in ',，\n\r\x00'):
            raise ValueError('原表主检索词不适合直接提交，需人工确认')
        aliases = list(dict.fromkeys(a for index in indices for a in source[index]['aliases']))
        queries.append({'keyword': keyword, 'meme_ids': [source[i]['id'] for i in indices],
                        'source_rows': [source[i]['provenance']['row'] for i in indices],
                        'aliases_omitted': [a for a in aliases if a.casefold() != keyword.casefold()]})
    return {'platform': 'wb', 'start_date': start_date, 'end_date': end_date, 'time_zone': 'Asia/Shanghai',
            'start_utc': lower.isoformat(), 'end_utc_exclusive': upper.isoformat(),
            'source_count': len(source), 'query_count': len(queries), 'queries': queries,
            'ordering': 'upstream_real_time_no_monotonic_or_full_history_guarantee', 'native_date_filter_verified': False,
            'warning': WARNING}


def folder(cid):
    if not re.fullmatch(r'[a-f0-9]{32}', str(cid)):
        raise ValueError('无效时间窗批次ID')
    target = WINDOWS / cid
    if not target.resolve().is_relative_to(WINDOWS.resolve()):
        raise ValueError('批次目录超出允许范围')
    return target


def save(state):
    target = folder(state['id'])
    target.mkdir(parents=True, exist_ok=True)
    temporary = target / 'state.tmp'
    temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding='utf-8')
    temporary.replace(target / 'state.json')


def load(cid):
    target = folder(cid) / 'state.json'
    if not target.exists():
        raise ValueError('未找到时间窗批次')
    state = json.loads(target.read_text(encoding='utf-8'))
    if state.get('id') != cid or state.get('version') != 1:
        raise ValueError('批次状态无效，不能自动继续')
    bounds(state['start_date'], state['end_date'])
    return state


def create(start_date, end_date, limit=30):
    state = {'version': 1, 'id': uuid.uuid4().hex, 'created_at': datetime.now(timezone.utc).isoformat(),
             **plan(start_date, end_date, limit), 'status': 'ready', 'cursor': 0, 'inflight': None, 'jobs': []}
    for query in state['queries']:
        query.update(next_page=1, pages_scanned=0, status='pending', seen_ids=[], observations={},
                     signatures=[], outside_window=0, unknown_dates=0, unknown_date_examples=[])
    save(state)
    return state


def published(raw):
    try:
        stamp = datetime.strptime(raw, '%a %b %d %H:%M:%S %z %Y')
        return stamp.astimezone(timezone.utc) if stamp.tzinfo is not None else None
    except (TypeError, ValueError, OverflowError, IndexError):
        return None


def next_query(state):
    queries = state['queries']
    for offset in range(len(queries)):
        index = (state['cursor'] + offset) % len(queries)
        if queries[index]['status'] not in CLOSED_QUERY:
            return index
    return None


def begin_page(state, index):
    if state.get('inflight'):
        raise ValueError('上一页请求状态未确认，不自动重试；需人工核验。')
    query = state['queries'][index]
    state['inflight'] = {'index': index, 'page': query['next_page']}
    state['status'] = 'running'
    save(state)  # Persist BEFORE a platform request, so crash never silently retries it.


def inspect_page(state, index, result, cards):
    query = state['queries'][index]
    lower, upper = bounds(state['start_date'], state['end_date'])
    if not isinstance(result.get('cards'), list):
        raise ValueError('搜索cards结构异常')
    if len(cards) > 1000:
        raise ValueError('搜索页结构超出可审计范围')
    candidates = {}
    for card in cards:
        blog = card.get('mblog') if isinstance(card, dict) else None
        if not isinstance(blog, dict):
            continue
        ident = str(blog.get('id') or '')
        if re.fullmatch(r'[0-9]{1,32}', ident) and isinstance(blog.get('text'), str) and blog['text'].strip():
            candidates.setdefault(ident, card)
    signature = hashlib.sha256('\n'.join(sorted(candidates)).encode()).hexdigest()
    selected, observations = [], {}
    if not result['cards']:
        outcome = 'visible_end'  # Only the visible search list ended; NOT whole-site completeness.
    elif not candidates:
        outcome = 'unusable_response'
    elif signature in query['signatures'] or set(candidates) <= set(query['seen_ids']):
        outcome = 'repeat_stopped'
    else:
        outcome = 'in_progress'
        already = set(query['seen_ids'])
        for ident, card in candidates.items():
            if ident in already:
                continue
            raw_date = card['mblog'].get('created_at')
            stamp = published(raw_date)
            if stamp is not None:
                normalized = stamp.isoformat()
                query['dated_candidates_recorded'] = query.get('dated_candidates_recorded', 0) + 1
                query['earliest_seen_at'] = min(query.get('earliest_seen_at') or normalized, normalized)
                query['latest_seen_at'] = max(query.get('latest_seen_at') or normalized, normalized)
                relation = 'before_window' if stamp < lower else 'after_window' if stamp >= upper else 'in_window'
                if relation != 'in_window':
                    query[relation] = query.get(relation, 0) + 1
                examples = query.setdefault('date_examples', [])
                example = {'source_id': ident, 'published_at': normalized, 'relation': relation}
                if len(examples) < 4:
                    examples.append(example)
                elif relation not in {item['relation'] for item in examples}:
                    # Keep early evidence, but reserve a slot for a newly observed
                    # date relation instead of showing four redundant outside dates.
                    counts = Counter(item['relation'] for item in examples)
                    replacement = next((i for i in range(len(examples)-1, -1, -1)
                                        if counts[examples[i]['relation']] > 1), None)
                    if replacement is not None:
                        examples[replacement] = example
            if stamp is None:
                query['unknown_dates'] += 1
                if len(query['unknown_date_examples']) < 3:
                    query['unknown_date_examples'].append({'post_id': ident, 'time_original': str(raw_date)[:80]})
            elif lower <= stamp < upper:
                selected.append(card)
                observations[ident] = stamp.isoformat()
            else:
                query['outside_window'] += 1
    return selected, observations, signature, list(candidates), outcome


def finish_page(state, index, observations, signature, candidates, outcome):
    query = state['queries'][index]
    query['observations'].update(observations)
    query['seen_ids'] = list(dict.fromkeys([*query['seen_ids'], *candidates]))
    query['signatures'].append(signature)
    query['pages_scanned'] += 1
    query['next_page'] += 1
    query['status'] = outcome
    state['cursor'] = (index+1) % len(state['queries'])
    state['inflight'] = None
    save(state)


def recover_written_observations(state, job):
    from . import crawler
    if job['id'] not in state['jobs']:
        raise ValueError('任务不属于此时间窗')
    output = crawler._folder(job['id']) / 'output'
    lower, upper = bounds(state['start_date'], state['end_date'])
    queries = {q['keyword']: q for q in state['queries']}
    recovered = 0
    for path in output.rglob('*.jsonl') if output.exists() else []:
        if 'comment' in path.name or not path.resolve().is_relative_to(output.resolve()):
            continue
        for line in path.read_text(encoding='utf-8').splitlines():
            try:
                raw = json.loads(line)
                query = queries.get(raw.get('source_keyword')) if isinstance(raw, dict) else None
                if query is None:
                    continue
                record = store.normalize(raw, 'wb')
                stamp = datetime.fromisoformat(record['published_at'])
                ident = record['source_id']
                if record['kind'] == 'post' and re.fullmatch(r'[0-9]{1,32}', ident) and stamp.tzinfo and lower <= stamp.astimezone(timezone.utc) < upper:
                    recovered += ident not in query['observations']
                    query['observations'][ident] = stamp.astimezone(timezone.utc).isoformat()
            except (ValueError, TypeError, KeyError):
                continue  # An incomplete final line never fabricates a record.
    state['recovered_query_memberships'] = state.get('recovered_query_memberships', 0) + recovered


def review_transport(cid, job_id, error_class):
    """Internal: caller first verifies an owned, finished, no-response transport failure."""
    state = load(cid)
    if not state['jobs'] or state['jobs'][-1] != job_id:
        raise ValueError('只能复核本窗口最新且属于本窗口的任务。')
    if state['status'] not in {'risk_stopped', 'review', 'transport_interrupted'} or not state.get('inflight'):
        raise ValueError('当前没有可复核的未确认传输页。')
    if report(state)['unimported_observed_posts']:
        raise ValueError('已有输出尚未导入，先恢复本地数据，不重发平台请求。')
    allowed = {'httpx.RemoteProtocolError', 'httpx.ReadTimeout', 'httpx.ConnectTimeout',
               'httpx.ConnectError', 'httpx.ReadError', 'httpx.WriteError', 'httpx.WriteTimeout', 'httpx.PoolTimeout'}
    if error_class not in allowed:
        raise ValueError('不是已确认的无响应传输错误，不允许复核续采。')
    inflight = state['inflight']
    index, page = inflight['index'], inflight['page']
    if not isinstance(index, int) or not 0 <= index < len(state['queries']) or page != state['queries'][index]['next_page']:
        raise ValueError('未确认页游标无效，不能重发。')
    reviews = state.setdefault('transport_reviews', [])
    if any(r['index'] == index and r['page'] == page for r in reviews):
        raise ValueError('这页已有一次人工重发授权；再次失败不再重发。')
    reviews.append({'campaign_id': cid, 'job_id': job_id, 'index': index, 'page': page,
                    'error_class': error_class, 'reviewed_at': datetime.now(timezone.utc).isoformat(),
                    'authorization': 'direct_user_requested_continuation', 'prior_request_outcome': 'unconfirmed_no_response'})
    query = state['queries'][index]
    query['status'] = 'in_progress' if query['pages_scanned'] else 'pending'
    state['cursor'], state['inflight'], state['status'] = index, None, 'ready'
    state['warning'] = WARNING
    state['last_job_message'] = '传输中断经人工授权复核；保留原失败记录，仅允许该未确认页重发一次。'
    save(state)
    return state


def finish_job(cid, job):
    state = load(cid)
    recover_written_observations(state, job)
    if state.get('inflight'):
        state['queries'][state['inflight']['index']]['status'] = 'request_unconfirmed'
    if job['status'] in {'risk_stopped', 'transport_interrupted'}:
        state['status'] = job['status']
    elif job['status'] != 'completed' or state.get('inflight') or state['status'] == 'running':
        state['status'] = 'review'
    state['last_job_status'] = job['status']
    state['last_job_message'] = job['message']
    if report(state)['unimported_observed_posts']:
        state['status'] = 'risk_stopped' if job['status'] == 'risk_stopped' else 'review'
        state['last_job_message'] += ' 实际窗口观察尚有未导入记录，需核验已有输出，不重新请求平台。'
    save(state)


def report(state):
    wanted = {ident for q in state['queries'] for ident in q['observations']}
    lower, upper = bounds(state['start_date'], state['end_date'])
    with store.connect() as con:
        rows = [dict(r) for r in con.execute("SELECT source_id,text,published_at FROM records WHERE data_mode='real' AND platform='wb' AND kind='post'") if r['source_id'] in wanted]
    valid = []
    for row in rows:
        try:
            stamp = datetime.fromisoformat(row['published_at'])
            if stamp.tzinfo is not None and lower <= stamp.astimezone(timezone.utc) < upper:
                valid.append(row)
        except (TypeError, ValueError):
            pass
    catalog = store.load_catalog()
    matches = {r['source_id']: store.find_matches(r['text'], catalog) for r in valid}
    denominator = len(valid)
    query_reports, per_term = [], []
    for query in state['queries']:
        mids = set(query['meme_ids'])
        hits = {ident: [m for m in found if m['meme_id'] in mids] for ident, found in matches.items()}
        count = sum(bool(found) for found in hits.values())
        occurrences = sum(len(found) for found in hits.values())
        daily = Counter()
        for row in valid:
            if hits[row['source_id']]:
                daily[datetime.fromisoformat(row['published_at']).astimezone(LOCAL).date().isoformat()] += 1
        query_reports.append({k: query[k] for k in ['keyword', 'meme_ids', 'source_rows', 'aliases_omitted', 'next_page', 'pages_scanned', 'status', 'outside_window', 'unknown_dates']})
        query_reports[-1]['observed_posts'] = len(query['observations'])
        query_reports[-1]['unknown_date_examples'] = query['unknown_date_examples']
        query_reports[-1].update({k: query.get(k) for k in ['earliest_seen_at', 'latest_seen_at', 'before_window', 'after_window']})
        query_reports[-1]['date_examples'] = query.get('date_examples', [])
        query_reports[-1]['dated_candidates_recorded'] = query.get('dated_candidates_recorded', 0)
        query_reports[-1]['candidate_ids_without_date_diagnostics'] = max(0, len(query['seen_ids']) - query.get('dated_candidates_recorded', 0))
        available_ids = {r['source_id'] for r in valid}
        ambiguous_zero = (not query['pages_scanned'] or query['unknown_dates'] > 0
                          or query['status'] in {'repeat_stopped', 'unusable_response'}
                          or not query['observations'] or bool(set(query['observations']) - available_ids))
        count_value = count if count or not ambiguous_zero else None
        occurrence_value = occurrences if occurrences or not ambiguous_zero else None
        per_term.append({'keyword': query['keyword'], 'records_with_wordform': count_value,
                         'wordform_occurrences': occurrence_value,
                         'sample_per_1000': round(count/denominator*1000, 3) if denominator and query['pages_scanned'] and count_value is not None else None,
                         'daily_observed_records': [{'date': day, 'count': n} for day, n in sorted(daily.items())]})
    return {k: state[k] for k in ['id', 'status', 'start_date', 'end_date', 'time_zone', 'created_at', 'source_count', 'query_count', 'warning', 'ordering', 'native_date_filter_verified']} | {
        'jobs': state['jobs'], 'last_job_status': state.get('last_job_status'),
        'last_job_message': state.get('last_job_message'),
        'unconfirmed_pages': int(bool(state.get('inflight'))),
        'transport_reviews': state.get('transport_reviews', []),
        'visible_queries_ended': sum(q['status'] == 'visible_end' for q in state['queries']),
        'returned_candidate_posts': len({ident for q in state['queries'] for ident in q['seen_ids']}),
        'outside_window_candidates_by_query': sum(q['outside_window'] for q in state['queries']),
        'recovered_query_memberships': state.get('recovered_query_memberships', 0),
        'queried_count': sum(q['pages_scanned'] > 0 for q in state['queries']),
        'first_round_complete': all(q['pages_scanned'] > 0 for q in state['queries']),
        'search_pages': sum(q['pages_scanned'] for q in state['queries']),
        'observed_posts': len(wanted), 'imported_observed_posts': denominator,
        'unimported_observed_posts': len(wanted)-denominator, 'queries': query_reports,
        'window_complete': False,
        'statistics': {'sample_denominator_posts': denominator, 'per_term': per_term, 'global_frequency': None,
                       'methodology': '分母N为本时间窗已导入、去重的关键词条件检索帖子合集；每千样本帖含词帖数=1000×records_with_wordform/N，不是每千词词频或全站频率。仅返回短文本，长文/详情未请求，普通词义、别名遗漏、可见性、排序、未知日期和分页截尾均有偏差；词形命中非梗义/有害性判断。未检索、无分母或零值证据不充分时不生成频率。'}
    }


def recent():
    paths = sorted(WINDOWS.glob('*/state.json'), key=lambda p: p.stat().st_mtime, reverse=True) if WINDOWS.exists() else []
    results = []
    for path in paths[:5]:
        try:
            results.append(report(load(path.parent.name)))
        except (ValueError, OSError):
            continue
    return results
