"""SQLite records, provenance-preserving imports and scoped statistics."""
from __future__ import annotations
import csv
import hashlib
import io
import json
import math
import re
import sqlite3
import threading
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from ipaddress import ip_address
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from .read_cache import ProjectionCache, database_sources, disk_projection, source_signature

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data'
CATALOG_PATH = DATA / 'catalog.json'
DB_PATH = DATA / 'memescope.sqlite3'
# Concurrent sqlite3 row iteration amplifies GIL/materialization contention.
# Share only this short read phase with annual._rows, never the aggregations.
READ_MATERIALIZATION_LOCK = threading.RLock()
PLATFORMS = {'bili': '哔哩哔哩', 'wb': '微博', 'xhs': '小红书', 'dy': '抖音', 'ks': '快手', 'tieba': '贴吧', 'zhihu': '知乎'}
SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
METHODOLOGY = ('按导入样本中的词形位置统计出现次数，同一记录的相同起止位置只计一次。'
               '词卡保留各条释义，排行按词卡的别名范围统计，同名或同组只列一项。'
               '含词记录相对指数=100×log(1+含词记录数)/log(1+样本最高含词记录数)。'
               '时间曲线按上海时间的发表日期汇总，缺失或无效日期不计入曲线。互动数取自采集时的记录。')


def load_catalog():
    return json.loads(CATALOG_PATH.read_text(encoding='utf-8'))


def connect():
    DATA.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    with connect() as con:
        con.executescript('''
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS records (
            id TEXT PRIMARY KEY, platform TEXT NOT NULL, kind TEXT NOT NULL,
            source_id TEXT NOT NULL, post_id TEXT, parent_id TEXT,
            text TEXT NOT NULL, context TEXT, url TEXT, published_at TEXT,
            collected_at TEXT NOT NULL, likes INTEGER DEFAULT 0,
            comments INTEGER DEFAULT 0, shares INTEGER DEFAULT 0, views INTEGER DEFAULT 0,
            data_mode TEXT NOT NULL CHECK(data_mode IN ('real','demo')),
            query TEXT, batch TEXT, metadata TEXT DEFAULT '{}');
        CREATE INDEX IF NOT EXISTS record_mode ON records(data_mode);
        CREATE INDEX IF NOT EXISTS record_statistics ON records(
            data_mode,id,platform,kind,published_at,likes,comments,shares);
        CREATE INDEX IF NOT EXISTS record_post ON records(platform,post_id);
        CREATE TABLE IF NOT EXISTS hits (
            record_id TEXT NOT NULL REFERENCES records(id) ON DELETE CASCADE,
            meme_id TEXT NOT NULL, term TEXT NOT NULL, start INTEGER NOT NULL, end INTEGER NOT NULL,
            PRIMARY KEY(record_id,meme_id,start,end));
        CREATE INDEX IF NOT EXISTS hit_meme ON hits(meme_id);
        CREATE TABLE IF NOT EXISTS analysis_runs (
            id TEXT PRIMARY KEY, created_at TEXT, engine TEXT, model TEXT,
            prompt_version TEXT, input_hash TEXT, result TEXT);
        ''')


def alias_index(catalog=None):
    catalog = catalog or load_catalog()
    index = {}
    # Keep the first, usually fuller, source entry for shared aliases.
    for item in catalog:
        for alias in item['aliases']:
            index.setdefault(alias.casefold(), (alias, item))
    return index


def find_matches(text: str, catalog=None):
    candidates = []
    for folded, (alias, item) in alias_index(catalog).items():
        pattern = re.escape(alias)
        if re.fullmatch(r'[A-Za-z0-9 +]+', alias):
            pattern = r'(?<![A-Za-z0-9])' + pattern + r'(?![A-Za-z0-9])'
        for match in re.finditer(pattern, text, re.IGNORECASE):
            candidates.append({'meme_id': item['id'], 'term': match.group(), 'start': match.start(), 'end': match.end(), 'item': item})
    selected = []
    for match in sorted(candidates, key=lambda x: (-(x['end'] - x['start']), x['start'], x['meme_id'])):
        if not any(match['start'] < s['end'] and match['end'] > s['start'] for s in selected):
            selected.append(match)
    return sorted(selected, key=lambda x: x['start'])


def integer(value):
    if value is None or isinstance(value, bool):
        return 0
    s = str(value).replace(',', '').strip()
    try:
        multiplier = 100000000 if '亿' in s else 10000 if '万' in s or 'w' in s.lower() else 1
        return max(0, int(float(re.sub(r'[^\d.+-]', '', s)) * multiplier))
    except (ValueError, OverflowError):
        return 0


def timestamp(value):
    if not value:
        return None
    s = str(value).strip()
    try:
        if re.fullmatch(r'\d{10,13}(?:\.\d+)?', s):
            v = float(s)
            if v > 1e11:
                v /= 1000
            return datetime.fromtimestamp(v, timezone.utc).isoformat()
        if re.fullmatch(r'\d{8}', s):
            return datetime.strptime(s, '%Y%m%d').replace(tzinfo=timezone.utc).isoformat()
        dt = datetime.fromisoformat(s.replace('Z', '+00:00'))
        return dt.isoformat()
    except (ValueError, OverflowError, OSError):
        return None


def first(record, keys, default=None):
    for key in keys:
        if record.get(key) is not None and record.get(key) != '':
            return record[key]
    return default


METRIC_KEYS = {
    'likes': ('likes', 'liked_count', 'like_count', 'digg_count', 'voteup_count'),
    'comments': ('comments', 'comment_count', 'comments_count', 'video_comment', 'answer_count', 'sub_comment_count'),
    'shares': ('shares', 'share_count', 'shared_count', 'reposts_count'),
    'views': ('views', 'video_play_count', 'view_count', 'play_count'),
}
PLATFORM_METRIC_KEYS = {
    'bili': {'shares': ('video_share_count',)},
    'wb': {'likes': ('comment_like_count',)},
    'ks': {'views': ('viewd_count',)},
    'tieba': {'comments': ('total_replay_num',)},
}


def engagement_metrics(raw, platform):
    """Keep legacy zero defaults, but distinguish absent/unusable snapshots."""
    values, missing = {}, []
    for metric, keys in METRIC_KEYS.items():
        value = first(raw, keys + PLATFORM_METRIC_KEYS.get(platform, {}).get(metric, ()))
        usable = value is not None and not isinstance(value, bool)
        if usable:
            try:
                numeric = re.sub(r'[^\d.+-]', '', str(value).replace(',', '').strip())
                usable = math.isfinite(float(numeric))
            except (ValueError, OverflowError):
                usable = False
        values[metric] = integer(value)
        if not usable:
            missing.append(metric)
    return values, missing


def sanitize_url(value):
    """Retain a public HTTP(S) link, never userinfo, fragments or login keys."""
    if not isinstance(value, str):
        return ''
    value = value.strip()
    # Reject parser/browser disagreements rather than guessing a usable link.
    if not value or re.search(r'[\x00-\x20\x7f\\]', value):
        return ''
    try:
        parts = urlsplit(value)
        host, port = parts.hostname, parts.port
        if parts.scheme.lower() not in {'http', 'https'} or not host:
            return ''
        if ':' in host:
            ip_address(host)
            host = '[' + host + ']'
        else:
            host = host.encode('idna').decode('ascii')
            labels = host.rstrip('.').split('.')
            if len(host) > 253 or not all(re.fullmatch(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', label) for label in labels):
                return ''
        if port is not None:
            host += ':' + str(port)
        query = []
        for key, val in parse_qsl(parts.query, keep_blank_values=True):
            compact = re.sub(r'[^a-z0-9]', '', key.casefold())
            sensitive = (re.search(r'token|cookie|password|passwd|apikey|authorization|authentication', compact)
                         or compact in {'auth', 'oauth', 'pwd', 'pass', 'secret', 'clientsecret', 'secretkey', 'accesskey', 'apisecret', 'sessdata', 'sessionid'}
                         or re.fullmatch(r'(?:auth|oauth)(?:key|code|ticket|secret|signature|sig)', compact))
            if not sensitive:
                query.append((key, val))
        return urlunsplit((parts.scheme.lower(), host, parts.path, urlencode(query), ''))
    except (ValueError, UnicodeError):
        return ''


def normalize(raw, platform, mode='real', batch='', kind_hint=''):
    kind = 'comment' if ('comment_id' in raw or raw.get('kind') == 'comment' or kind_hint == 'comment') else 'post'
    # These types share numeric ID spaces; arbitrary raw fields are not metadata.
    content_type = str(first(raw, ['content_type'], '')).strip().casefold() if platform == 'zhihu' else ''
    if content_type not in {'answer', 'article', 'zvideo'}:
        content_type = ''
    if kind == 'comment':
        text = str(first(raw, ['text', 'content', 'comment_text', 'comment_content'], '')).strip()
        source_id = first(raw, ['comment_id', 'id'])
    else:
        body_keys = ['content_text', 'text', 'content', 'desc', 'description'] if platform == 'zhihu' else ['text', 'desc', 'description', 'content', 'content_text']
        parts = [str(first(raw, ['title', 'note_title'], '')).strip(), str(first(raw, body_keys, '')).strip()]
        text = '\n'.join(dict.fromkeys(p for p in parts if p))
        source_id = first(raw, ['source_id', 'note_id', 'video_id', 'aweme_id', 'content_id', 'thread_id', 'id'])
    if not text:
        return None
    if len(text) > 100000:
        text = text[:100000]
    pub_raw = first(raw, ['published_at', 'create_time', 'publish_time', 'time', 'created_time', 'created_at', 'publish_date'])
    published = timestamp(pub_raw)
    post_id = str(first(raw, ['post_id', 'note_id', 'video_id', 'aweme_id', 'content_id', 'thread_id'], '') or '')
    source_id = str(source_id or hashlib.sha256((platform + kind + str(pub_raw) + text + str(raw.get('user_id', ''))).encode()).hexdigest()[:24])
    if kind == 'post' and not post_id:
        post_id = source_id
    parent_id = str(first(raw, ['parent_id', 'parent_comment_id'], '') or '')
    # Weibo first-level comments can report rootid equal to their own ID.
    # A root marker is not a self-parent; keep the post relationship instead.
    if kind == 'comment' and parent_id == source_id:
        parent_id = ''
    if content_type:
        source_id = content_type + ':' + source_id
        post_id = content_type + ':' + post_id if post_id else ''
        parent_id = content_type + ':' + parent_id if parent_id else ''
    url = sanitize_url(first(raw, ['url', 'note_url', 'video_url', 'aweme_url', 'content_url', 'thread_url'], ''))
    metrics, metrics_missing = engagement_metrics(raw, platform)
    metadata = {'time_original': str(pub_raw or ''), 'time_missing': published is None,
                'metrics_missing': metrics_missing, 'sample_source': '示例构造' if mode == 'demo' else 'MediaCrawler/用户导入'}
    if content_type:
        metadata['content_type'] = content_type
    identity = f'{mode}:{platform}:{kind}:{source_id}'
    # No username, avatar, cookies or raw user identifier enters the application dataset.
    return {'id': hashlib.sha256(identity.encode()).hexdigest(), 'platform': platform, 'kind': kind,
            'source_id': source_id, 'post_id': post_id, 'parent_id': parent_id,
            'text': text, 'context': str(first(raw, ['context', 'parent_content', 'post_title'], '') or '')[:30000],
            'url': url, 'published_at': published, 'collected_at': datetime.now(timezone.utc).isoformat(),
            **metrics,
            'data_mode': mode, 'query': str(first(raw, ['query', 'source_keyword'], '') or ''), 'batch': batch,
            'metadata': json.dumps(metadata, ensure_ascii=False)}


def unpack_records(data, hint=''):
    if isinstance(data, list):
        return [(r, hint) for r in data if isinstance(r, dict)]
    if isinstance(data, dict):
        out = []
        for key in ['posts', 'comments', 'records', 'items', 'data', 'notes']:
            if isinstance(data.get(key), (list, dict)):
                out.extend(unpack_records(data[key], 'comment' if key == 'comments' else hint))
        return out or [(data, hint)]
    return []


def parse_content(content, fmt):
    if fmt == 'json':
        return unpack_records(json.loads(content))
    if fmt == 'jsonl':
        return [pair for line in content.splitlines() if line.strip() for pair in unpack_records(json.loads(line))]
    if fmt == 'csv':
        return [(r, '') for r in csv.DictReader(io.StringIO(content.lstrip('\ufeff')))]
    raise ValueError('仅支持JSON、JSONL、CSV')


def import_records(pairs, platform, mode='real', batch=''):
    if platform not in PLATFORMS or mode not in {'real', 'demo'}:
        raise ValueError('不支持的平台或数据模式')
    catalog = load_catalog()
    counts = Counter()
    warnings = []
    with connect() as con:
        for raw, hint in pairs:
            rec = normalize(raw, platform, mode, batch, hint)
            if rec is None:
                counts['skipped'] += 1
                continue
            existing = con.execute('SELECT likes,comments,shares,views,metadata FROM records WHERE id=?', (rec['id'],)).fetchone()
            if existing:
                # Missing snapshots must not erase known counts (including true zero).
                missing = set(json.loads(rec['metadata'])['metrics_missing'])
                try:
                    metadata = json.loads(existing['metadata'])
                    if not isinstance(metadata, dict):
                        metadata = {}
                except (ValueError, TypeError):
                    metadata = {}
                previous_missing = set(metadata.get('metrics_missing', []))
                metadata['metrics_missing'] = [key for key in METRIC_KEYS if key in previous_missing and key in missing]
                snapshot = [existing[key] if key in missing else rec[key] for key in METRIC_KEYS]
                con.execute('UPDATE records SET likes=?,comments=?,shares=?,views=?,collected_at=?,metadata=? WHERE id=?',
                            (*snapshot, rec['collected_at'], json.dumps(metadata, ensure_ascii=False), rec['id']))
                counts['skipped'] += 1
                continue
            cols = list(rec)
            con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", [rec[k] for k in cols])
            matches = find_matches(rec['text'], catalog)
            for m in matches:
                con.execute('INSERT OR IGNORE INTO hits VALUES (?,?,?,?,?)', (rec['id'], m['meme_id'], m['term'], m['start'], m['end']))
            counts['imported_' + ('comments' if rec['kind'] == 'comment' else 'posts')] += 1
            counts['matched_records'] += bool(matches)
            if rec['published_at'] is None:
                counts['missing_time'] += 1
    if counts['missing_time']:
        warnings.append(f"{counts['missing_time']}条记录缺少可解析发表时间，保留记录但不纳入时间曲线。")
    if counts['skipped']:
        warnings.append('重复源ID或空文本被跳过；不同源ID的相同文本不去重。')
    return {k: counts[k] for k in ['imported_posts', 'imported_comments', 'matched_records', 'skipped']} | {'warnings': warnings}


def crawler_batch(path):
    """Recognize only data/crawler/<jobid>/output, including nested exports."""
    try:
        resolved = Path(path).resolve()
    except (OSError, ValueError):
        return ''
    for folder in (resolved, *resolved.parents):
        job = folder.parent
        if (folder.name == 'output' and re.fullmatch(r'[a-f0-9]{32}', job.name)
                and job.parent.name == 'crawler' and job.parent.parent.name == 'data'):
            return job.name
    return ''


def import_directory(path, platform, query=''):
    result = Counter()
    warnings = []
    batch = crawler_batch(path)
    for file in sorted(Path(path).rglob('*')):
        if file.is_file() and file.suffix.lower() in {'.json', '.jsonl', '.csv'}:
            if file.stat().st_size > 30_000_000:
                warnings.append(f'{file.name}过大，需分批导入。')
                continue
            try:
                pairs = parse_content(file.read_text(encoding='utf-8-sig'), file.suffix.lower()[1:])
                if 'comment' in file.name.lower():
                    pairs = [(r, 'comment') for r, _ in pairs]
                if query:
                    pairs = [(r if first(r, ['query', 'source_keyword'], '') else {**r, 'query': query}, hint) for r, hint in pairs]
                current = import_records(pairs, platform, batch=batch or crawler_batch(file.parent) or file.name)
                for key in ['imported_posts', 'imported_comments', 'matched_records', 'skipped']:
                    result[key] += current[key]
                warnings.extend(current['warnings'])
            except (ValueError, UnicodeError, OSError) as exc:
                warnings.append(f'{file.name}: {str(exc)[:160]}')
    return {key: result[key] for key in ['imported_posts', 'imported_comments', 'matched_records', 'skipped']} | {'warnings': warnings}


STATISTICS_COLUMNS = 'id,platform,kind,published_at,likes,comments,shares'


def _read_dataset(con, mode, statistics_only):
    if statistics_only:
        # Include SQLite's insertion identity, but never expose it. Without an
        # SQL ORDER BY the covering index can serve this read without bodies,
        # contexts or metadata; sorting here preserves the legacy row order.
        rows = con.execute(f'SELECT {STATISTICS_COLUMNS},rowid AS _rowid FROM records WHERE data_mode=?', (mode,))
        records = {}
        for row in sorted(rows, key=lambda row: row['_rowid']):
            record = dict(row)
            record.pop('_rowid')
            records[record['id']] = record
    else:
        records = {r['id']: dict(r) for r in con.execute(
            'SELECT * FROM records WHERE data_mode=? ORDER BY rowid', (mode,))}
    # A new covering index must not silently change the first twelve examples
    # or tied overview entries. Freeze the former record/primary-key ordering.
    rows = con.execute('SELECT h.*,r.rowid AS _rowid FROM hits h JOIN records r ON r.id=h.record_id WHERE r.data_mode=?', (mode,))
    hits = []
    for row in sorted(rows, key=lambda row: (row['_rowid'], row['meme_id'], row['start'], row['end'])):
        hit = dict(row)
        hit.pop('_rowid')
        hits.append(hit)
    return records, hits


def dataset(mode='real', *, statistics_only=False):
    # The default remains the full record shape for existing data callers.
    with READ_MATERIALIZATION_LOCK, connect() as con:
        # Both SELECTs must share one WAL read snapshot while the collector
        # commits new records and hits. Otherwise hits can refer to a newer row.
        con.execute('BEGIN')
        return _read_dataset(con, mode, statistics_only)


_DETAIL_STATISTICS_CACHE = ProjectionCache(maxsize=2)
_SELECTED_DETAILS = ProjectionCache(maxsize=32)
_CARD_VERSION = 'catalog-cards-v3'


def _detail_cache_key(mode, catalog):
    return (mode, json.dumps(catalog, ensure_ascii=False, sort_keys=True), dataset, _read_dataset, compute_stats)


def _detail_plan(catalog, hits, stats):
    # Retain only aggregate results and <=12 source IDs per alias group, not
    # the raw records/hits. All definitions share this one versioned projection.
    groups = {tuple(sorted(canonical_ids(item, catalog))) for item in catalog}
    owners = defaultdict(list)
    for group in groups:
        for owner in group:
            owners[owner].append(group)
    examples = {group: [] for group in groups}
    for hit in hits:
        for group in owners[hit['meme_id']]:
            selected = examples[group]
            if len(selected) < 12 and hit['record_id'] not in selected:
                selected.append(hit['record_id'])
    return {'stats': stats, 'example_ids': examples}


def _detail_projection(con, catalog, mode):
    with READ_MATERIALIZATION_LOCK:
        records, hits = _read_dataset(con, mode, True)
    return _detail_plan(catalog, hits, compute_stats(catalog, records, hits, mode))


def _selected_detail(con, mode, group, heat):
    # Use the same two covering indexes as the homepage. Sorting by rowid in
    # SQL would force a scan of the full record bodies on this schema.
    marks = ','.join('?' for _ in group)
    with READ_MATERIALIZATION_LOCK:
        rows = con.execute(f'''SELECT r.rowid,r.id,r.platform,r.kind,r.published_at,r.likes,r.comments,r.shares,
                h.meme_id,h.start,h.end FROM records r JOIN hits h ON h.record_id=r.id
                WHERE r.data_mode=? AND h.meme_id IN ({marks}) ORDER BY r.id''', (mode, *group)).fetchall()
    rows.sort(key=lambda row: (row[0], row[8], row[9], row[10]))
    records = {row['id']: row for row in rows}
    hits = [{'record_id': row['id'], 'start': row['start'], 'end': row['end']} for row in rows]
    stats = _word_stats(records, hits, mode)
    stats['heat_score'] = heat
    return stats, list(records)[:12]


def _detail_snapshot(mode, wanted, *, catalog):
    """Reuse compact statistics; read selected bodies in their own WAL snapshot.

    Anchor the transaction before choosing the cache version. If a writer
    crosses that boundary, compute uncached from this transaction instead of
    combining old statistics with new examples or retrying a moving database.
    """
    with connect() as con:
        with READ_MATERIALIZATION_LOCK:
            before = _statistics_signature()
            con.execute('BEGIN')
            con.execute('SELECT id FROM records LIMIT 1').fetchone()
            after = _statistics_signature()
        snapshot = before if before == after else None
        group = tuple(sorted(wanted))
        cards = _STATISTICS_CACHE.peek((_CARD_VERSION, mode), snapshot) if snapshot and group else None
        if cards:
            # Heat is normalized over all definitions. Reuse only a card from
            # this exact snapshot; read the selected group's series on demand.
            selected = [item['id'] for item in catalog if item['id'] in wanted and canonical_ids(item, catalog) == wanted]
            heat = next(card['stats']['heat_score'] for card in cards[0] if card['id'] in selected)
            stats, ids = _SELECTED_DETAILS.get((mode, group), lambda: snapshot,
                lambda: _selected_detail(con, mode, group, heat))
            detail_stats = dict.fromkeys(selected, stats)
        else:
            projection = _DETAIL_STATISTICS_CACHE.get(_detail_cache_key(mode, catalog), lambda: snapshot,
                lambda: _detail_projection(con, catalog, mode))
            detail_stats, ids = projection['stats'], projection['example_ids'][group]
        if not ids:
            return detail_stats, []
        with READ_MATERIALIZATION_LOCK:
            placeholders = ','.join('?' for _ in ids)
            by_id = {r['id']: dict(r) for r in con.execute(
                f'SELECT * FROM records WHERE data_mode=? AND id IN ({placeholders})', (mode, *ids))}
            selected = [by_id[rid] for rid in ids]
            parent_clauses, parent_args = [], [mode]
            for row in selected:
                if not row['context'] and row['kind'] == 'comment':
                    parent_clauses.append("(platform=? AND ((kind='post' AND source_id=?) OR (kind='comment' AND source_id=?)))")
                    parent_args.extend((row['platform'], row['post_id'], row['parent_id'] or None))
            parents = []
            if parent_clauses:
                parents = [dict(r) for r in con.execute(
                    'SELECT id,platform,kind,source_id,text FROM records WHERE data_mode=? AND ('
                    + ' OR '.join(parent_clauses) + ') ORDER BY rowid', parent_args)]
            examples = []
            for row in selected:
                context = row['context']
                if not context and row['kind'] == 'comment':
                    context = '\n'.join(p['text'] for p in parents if p['platform'] == row['platform'] and
                        ((p['kind'] == 'post' and p['source_id'] == row['post_id']) or
                         (row['parent_id'] and p['kind'] == 'comment' and p['source_id'] == row['parent_id'])))[:10000]
                examples.append({'text': row['text'], 'context': context, 'platform': PLATFORMS.get(row['platform'], row['platform']),
                                 'published_at': row['published_at'], 'url': row['url'], 'kind': row['kind'], 'data_mode': mode})
    return detail_stats, examples


def canonical_ids(item, catalog):
    aliases = {a.casefold() for a in item['aliases']}
    ids = {m['id'] for m in catalog if aliases.intersection(a.casefold() for a in m['aliases'])}
    return ids


def _published_day(value):
    """Convert aware timestamps; preserve local dates and naive wall times."""
    if not value:
        return None
    try:
        stamp = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if stamp.tzinfo is not None:
            stamp = stamp.astimezone(SHANGHAI)
        return stamp.date().isoformat()
    except (ValueError, OverflowError):
        return None


def _word_stats(records, item_hits, mode):
    # Distinct spans, not duplicate definitions.
    spans = {(h['record_id'], h['start'], h['end']) for h in item_hits}
    rows = [records[rid] for rid in {h['record_id'] for h in item_hits}]
    dates = Counter()
    for rid, count in Counter(rid for rid, _, _ in spans).items():
        if day := _published_day(records[rid]['published_at']):
            dates[day] += count
    plats = Counter(PLATFORMS.get(r['platform'], r['platform']) for r in rows)
    return {'mentions': len(spans), 'matched_records': len(rows), 'posts': sum(r['kind'] == 'post' for r in rows),
            'interactions': sum(r['likes'] + r['comments'] + r['shares'] for r in rows),
            'heat_score': None, 'trend_pct': None,
            'series': [{'date': d, 'count': c} for d, c in sorted(dates.items())],
            'platforms': [{'name': n, 'count': c} for n, c in plats.items()],
            'data_mode': mode, 'coverage_start': min(dates) if dates else None,
            'coverage_end': max(dates) if dates else None}


def compute_stats(catalog, records, hits, mode):
    by_meme = defaultdict(list)
    for hit in hits:
        by_meme[hit['meme_id']].append(hit)
    base = {}
    for item in catalog:
        item_hits = [h for mid in canonical_ids(item, catalog) for h in by_meme[mid]]
        base[item['id']] = _word_stats(records, item_hits, mode)
    largest = max((s['matched_records'] for s in base.values()), default=0)
    for stats in base.values():
        if stats['matched_records'] and largest:
            stats['heat_score'] = round(100 * math.log1p(stats['matched_records']) / math.log1p(largest), 1)
    return base


def _catalog_with_stats(catalog, records, hits, mode):
    stats = compute_stats(catalog, records, hits, mode)
    return [dict(item, stats=stats[item['id']]) for item in catalog]


_STATISTICS_CACHE = ProjectionCache(maxsize=6)


def _statistics_signature():
    # Catalog statistics use stored hits and catalog aliases, not annual state
    # or the annual-only literal alias overlay.
    return source_signature((*database_sources(DB_PATH), CATALOG_PATH),
                            required=(DB_PATH, CATALOG_PATH))


def _catalog_projection(mode, include_overview):
    catalog = load_catalog()
    before = _statistics_signature()
    records, hits = dataset(mode, statistics_only=True)
    after = _statistics_signature()
    items = _catalog_with_stats(catalog, records, hits, mode)
    if before is not None and before == after:
        # The list has already read a coherent dataset: publish its compact
        # detail plan for the same version rather than rereading on first click.
        _DETAIL_STATISTICS_CACHE.get(_detail_cache_key(mode, catalog), lambda: before,
            lambda: _detail_plan(catalog, hits, {item['id']: item['stats'] for item in items}))
    return (items, _overview(catalog, records, hits, mode)) if include_overview else items


def catalog_with_stats(mode='real'):
    return _STATISTICS_CACHE.get(('catalog', mode, load_catalog, dataset), _statistics_signature,
                                 lambda: _catalog_projection(mode, False))


def catalog_with_overview(mode='real'):
    """Cache only projections from a single transaction, not raw records/hits."""
    return _STATISTICS_CACHE.get(('combined', mode, load_catalog, dataset), _statistics_signature,
                                 lambda: _catalog_projection(mode, True))


class _PositionCounts:
    """Both overview paths supply hits grouped by record, so sets stay small."""

    def __init__(self, catalog):
        self.groups = {item['id']: frozenset(canonical_ids(item, catalog)) for item in catalog}
        self.owners = defaultdict(list)
        for owner, group in self.groups.items():
            for mid in group:
                self.owners[mid].append(owner)
        self.total = 0
        self.dates = Counter()
        self.mentions = Counter()
        self.matched = Counter()
        self.spans, self.seen, self.words = set(), set(), set()
        self.previous = None

    def add(self, rid, published, mid, start, end):
        if rid != self.previous:
            self.previous = rid
            self.day = _published_day(published)
            self.spans.clear()
            self.seen.clear()
            self.words.clear()
        if (start, end) not in self.spans:
            self.spans.add((start, end))
            self.total += 1
            if self.day:
                self.dates[self.day] += 1
        for owner in self.owners[mid]:
            if owner not in self.words:
                self.matched[owner] += 1
                self.words.add(owner)
            if (owner, start, end) not in self.seen:
                self.mentions[owner] += 1
                self.seen.add((owner, start, end))

    def ranking(self, by_id, counts):
        # Use the first catalog definition for identical groups, even if only
        # a later definition has stored hits. Break frequency ties as before.
        order = {mid: i for i, mid in enumerate(counts)}

        def key(mid):
            return -self.mentions[mid], min(order[m] for m in self.groups[mid] if m in order)

        groups, names, top = set(), set(), []
        for mid in sorted((m for m in by_id if self.mentions[m]), key=key):
            group, name = self.groups[mid], by_id[mid]['name']
            if group in groups or name.casefold() in names:
                continue
            top.append({'id': mid, 'name': name, 'count': self.mentions[mid]})
            groups.add(group)
            names.add(name.casefold())
            if len(top) == 12:
                break
        return top


def _card_projection(mode):
    """Stream the two covering indexes, without materializing records or hits."""
    catalog = load_catalog()
    by_id = {item['id']: item for item in catalog}
    positions = _PositionCounts(catalog)
    kinds, platforms, counts = Counter(), Counter(), Counter()
    first_platform, first_hit = {}, {}
    previous = None
    with READ_MATERIALIZATION_LOCK, connect() as con:
        con.row_factory = None
        rows = con.execute('''SELECT r.rowid, r.platform, r.kind, r.published_at, h.meme_id, h.start, h.end
            FROM records r LEFT JOIN hits h ON h.record_id=r.id
            WHERE r.data_mode=? ORDER BY r.id''', (mode,))
        for rid, platform, kind, published, mid, start, end in rows:
            if rid != previous:
                previous = rid
                kinds[kind] += 1
                name = PLATFORMS.get(platform, platform)
                platforms[name] += 1
                if name not in first_platform or rid < first_platform[name]:
                    first_platform[name] = rid
            if mid is None:
                continue
            counts[mid] += 1
            if mid not in first_hit or rid < first_hit[mid]:
                first_hit[mid] = rid
            positions.add(rid, published, mid, start, end)

    # The full response breaks ties by record insertion order, then meme ID.
    platforms = Counter({p: platforms[p] for p in sorted(platforms, key=first_platform.get)})
    counts = Counter({m: counts[m] for m in sorted(counts, key=lambda m: (first_hit[m], m))})
    matched = positions.matched
    largest = max(matched.values(), default=0)
    cards = []
    for mid, item in by_id.items():
        card = {key: item[key] for key in ('id', 'name', 'category', 'aliases', 'original_meaning', 'current_meaning')}
        card['stats'] = {'mentions': positions.mentions[mid], 'trend_pct': None,
                         'heat_score': round(100 * math.log1p(matched[mid]) / math.log1p(largest), 1) if matched[mid] else None}
        cards.append(card)
    return [cards, _summary(mode, positions, kinds, platforms, counts, by_id)]


def catalog_cards(mode):
    path = ROOT / 'artifacts' / 'read-cache' / f'catalog-{mode}.json'
    key = (_CARD_VERSION, mode)
    return _STATISTICS_CACHE.get(key, _statistics_signature,
                                 lambda: disk_projection(path, key, _statistics_signature, lambda: _card_projection(mode)))


def overview(mode):
    def project():
        catalog = load_catalog()
        records, hits = dataset(mode, statistics_only=True)
        return _overview(catalog, records, hits, mode)
    return _STATISTICS_CACHE.get(('overview', mode, load_catalog, dataset), _statistics_signature, project)


def _overview(catalog, records, hits, mode):
    positions = _PositionCounts(catalog)
    counts = Counter()
    for hit in hits:
        rid, mid = hit['record_id'], hit['meme_id']
        counts[mid] += 1
        positions.add(rid, records[rid]['published_at'], mid, hit['start'], hit['end'])
    platforms = Counter(PLATFORMS.get(r['platform'], r['platform']) for r in records.values())
    by_id = {m['id']: m for m in catalog}
    kinds = Counter(r['kind'] for r in records.values())
    return _summary(mode, positions, kinds, platforms, counts, by_id)


def _summary(mode, positions, kinds, platforms, counts, by_id):
    # Categories still count stored definition hits, not alias-expanded cards.
    cats = Counter()
    for mid, n in counts.items():
        cats[by_id[mid]['category']] += n
    dates = positions.dates
    return {'data_mode': mode, 'total_mentions': positions.total, 'total_posts': kinds['post'], 'total_comments': kinds['comment'],
            'coverage_start': min(dates) if dates else None, 'coverage_end': max(dates) if dates else None,
            'series': [{'date': d, 'count': c} for d, c in sorted(dates.items())],
            'platforms': [{'name': n, 'count': c} for n, c in platforms.items()],
            'categories': [{'name': n, 'count': c} for n, c in cats.items()],
            'top': positions.ranking(by_id, counts),
            'methodology': METHODOLOGY}


def semantic_detail(mid, mode='real'):
    if not any(item['id'] == mid for item in load_catalog()):
        return None
    return _semantic_detail(mid, mode)


def _semantic_detail(mid, mode, *, include_relations=False):
    """Project one checked, request-owned review snapshot for a known ID."""
    from . import semantic_review
    document, meta = semantic_review.load_review(catalog_path=CATALOG_PATH) if mode == 'real' else (None, {
        'status': 'real_only', 'message': '演示模式不展示真实冻结语料的研读证据。'})
    if document is not None:
        meta['source_snapshot'] = document['source_snapshot']
    result = {'relations': semantic_review.expanded_relations(document, mid)} if include_relations else {}
    return {**result, 'review': semantic_review.expanded_word_review(document, mid) if document else None,
            'review_meta': meta}


def detail(mid, mode):
    catalog = load_catalog()
    original = next((m for m in catalog if m['id'] == mid), None)
    if original is None:
        return None
    stats, examples = _detail_snapshot(mode, canonical_ids(original, catalog), catalog=catalog)
    item = dict(original, stats=stats[mid])
    return {'meme': item, 'examples': examples, **_semantic_detail(mid, mode, include_relations=True)}
