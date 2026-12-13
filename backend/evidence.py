"""Immutable derived corpus evidence. GET paths never open the original database."""
from __future__ import annotations

from contextlib import contextmanager
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from . import store

SCHEMA_VERSION = 1
MATCH_METHOD = 'stored_hits_verified_v1'
SNAPSHOT_ROOT = store.ROOT / 'artifacts' / 'evidence-snapshots'
CATALOG_PATH = store.CATALOG_PATH
REVIEW_PATH = store.DATA / 'semantic_review.json'
START, END = '2025-10-26', '2026-10-25'
MONTHS = [f'{y}-{m:02}' for y, span in ((2025, range(10, 13)), (2026, range(1, 11))) for m in span]
ID_PATTERN = re.compile(r'ev1-[0-9a-f]{32}\Z')


class EvidenceError(Exception):
    def __init__(self, status_code, code, message):
        self.status_code, self.code, self.message = status_code, code, message
        super().__init__(message)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def file_sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


@lru_cache(maxsize=4)
def _verified_artifact(path, size, mtime, ctime, expected_sha):
    if file_sha(path) != expected_sha:
        raise ValueError('snapshot_database_sha_mismatch')
    info = Path(path).stat()
    if (info.st_size, info.st_mtime_ns, info.st_ctime_ns) != (size, mtime, ctime):
        raise ValueError('snapshot_changed_during_sha')
    return True


def _current_sha(path):
    return file_sha(path)


@contextmanager
def connect_snapshot(path):
    con = None
    try:
        path = Path(path).resolve()
        # Only immutable derived snapshots, never a live WAL database.
        con = sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True, timeout=5)
        con.row_factory = sqlite3.Row
        con.execute('PRAGMA query_only=ON')
        yield con
    finally:
        if con is not None:
            con.close()


def require_snapshot(snapshot_id: str | None = None):
    """Resolve CURRENT and check its frozen bindings; never fall back to source DB."""
    if snapshot_id is not None and (not isinstance(snapshot_id, str) or not ID_PATTERN.fullmatch(snapshot_id)):
        raise EvidenceError(422, 'invalid_snapshot_id', '证据快照ID格式无效。')
    try:
        pointer = json.loads((SNAPSHOT_ROOT / 'CURRENT.json').read_text(encoding='utf-8'))
        active = pointer['snapshot_id']
        if pointer.get('schema_version') != SCHEMA_VERSION or not isinstance(active, str) or not ID_PATTERN.fullmatch(active):
            raise ValueError('pointer')
        if snapshot_id is not None and snapshot_id != active:
            raise EvidenceError(409, 'snapshot_changed', '证据快照已更新，请重新读取统计后查看例句。')
        folder = SNAPSHOT_ROOT / active
        manifest = json.loads((folder / 'manifest.json').read_text(encoding='utf-8'))
        if (manifest.get('schema_version') != SCHEMA_VERSION or manifest.get('snapshot_id') != active
                or manifest.get('status') != 'ready' or manifest.get('literal_match_method') != MATCH_METHOD
                or manifest.get('window', {}).get('start') != START or manifest.get('window', {}).get('end') != END
                or manifest.get('window', {}).get('timezone') != 'Asia/Shanghai'):
            raise ValueError('manifest')
        if manifest.get('catalog_sha256') != _current_sha(CATALOG_PATH) or manifest.get('review_sha256') != _current_sha(REVIEW_PATH):
            raise EvidenceError(503, 'snapshot_binding_changed', '词表或冻结研读与证据快照不一致，请离线重建。')
        database = folder / 'evidence.sqlite3'
        if not database.is_file() or database.stat().st_size != manifest.get('database_bytes'):
            raise ValueError('database_size')
        for suffix in ('-wal', '-journal'):
            sidecar = Path(str(database) + suffix)
            if sidecar.exists() and sidecar.stat().st_size:
                raise ValueError('snapshot_not_static')
        info = database.stat()
        _verified_artifact(str(database), info.st_size, info.st_mtime_ns, info.st_ctime_ns, manifest.get('database_sha256'))
        with connect_snapshot(database) as con:
            meta = dict(con.execute('SELECT key,value FROM meta'))
            expected = {'schema_version': str(SCHEMA_VERSION), 'snapshot_id': active,
                        'catalog_sha256': manifest['catalog_sha256'], 'review_sha256': manifest['review_sha256'],
                        'literal_match_method': MATCH_METHOD, 'window_start': START, 'window_end': END}
            if any(meta.get(key) != value for key, value in expected.items()):
                raise ValueError('database_binding')
        return manifest, database
    except EvidenceError:
        raise
    except FileNotFoundError as exc:
        raise EvidenceError(503, 'snapshot_missing', '尚无完整的离线证据快照，请先构建快照。') from exc
    except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error) as exc:
        raise EvidenceError(503, 'snapshot_invalid', '证据快照不完整、格式不兼容或不可读。') from exc


def _filters(platform, role, month):
    if platform not in ('all', 'wb', 'tieba') or role not in ('all', 'post', 'floor', 'preview') or month not in ['all', *MONTHS]:
        raise EvidenceError(422, 'invalid_evidence_filter', '平台、记录类型或月份筛选无效。')
    return {'platform': platform, 'role': role, 'month': month}


def _base(manifest, filters):
    return {'schema_version': SCHEMA_VERSION, 'snapshot_id': manifest['snapshot_id'], 'status': 'ready',
            'built_at': manifest['built_at'], 'source_read_started_at': manifest['source_read_started_at'],
            'source_read_finished_at': manifest['source_read_finished_at'], 'filters': filters,
            'window': manifest['window'],
            'methodology': {**manifest['methodology'],
                            'denominator': '所选范围内日期有效的真实记录去重数，包含未命中的上下文记录。角色未知的记录计入全部类型。',
                            'evidence_scope': '统计已保存并通过位置校验的正文词形匹配。',
                            'sampling': '样本来自关键词检索已返回的页面，例句按快照内的排序展示。'},
            'warnings': ['首尾月按年度范围内的天数统计。', '展示已保存的纯文本，原句和回执的 SHA 分别记录。']}


def _load_cube(con, filters):
    row = con.execute('SELECT payload_json FROM summary_cube WHERE platform_filter=? AND role_filter=? AND month_filter=?',
                      tuple(filters.values())).fetchone()
    if row is None:
        raise EvidenceError(503, 'snapshot_invalid', '证据快照缺少所选范围统计。')
    return json.loads(row['payload_json'])


def summary(platform='tieba', role='all', month='all', snapshot_id=None):
    filters = _filters(platform, role, month)
    manifest, database = require_snapshot(snapshot_id)
    try:
        with connect_snapshot(database) as con:
            stats = _load_cube(con, filters)
            items = [json.loads(row['payload_json']) for row in con.execute(
                'SELECT payload_json FROM item_cube WHERE platform_filter=? AND role_filter=? AND month_filter=? ORDER BY ordinal',
                tuple(filters.values()))]
            if len(items) != 150:
                raise EvidenceError(503, 'snapshot_invalid', '证据快照未保留完整150条定义。')
        return {**_base(manifest, filters), 'summary': stats, 'items': items}
    except (sqlite3.Error, ValueError, TypeError) as exc:
        raise EvidenceError(503, 'snapshot_invalid', '证据统计暂不可读。') from exc


def trends(platform='tieba', role='all', snapshot_id=None):
    """Read all monthly projections from one immutable snapshot connection."""
    filters = _filters(platform, role, 'all')
    manifest, database = require_snapshot(snapshot_id)
    try:
        with connect_snapshot(database) as con:
            months = []
            for month in manifest['window']['months']:
                selected = _filters(platform, role, month['month'])
                items = [json.loads(row['payload_json']) for row in con.execute(
                    'SELECT payload_json FROM item_cube WHERE platform_filter=? AND role_filter=? AND month_filter=? ORDER BY ordinal',
                    tuple(selected.values()))]
                if len(items) != 150:
                    raise EvidenceError(503, 'snapshot_invalid', '月度统计缺少词条，请检查数据包。')
                months.append({**month, 'summary': _load_cube(con, selected), 'items': items})
            annual_items = [json.loads(row['payload_json']) for row in con.execute(
                'SELECT payload_json FROM item_cube WHERE platform_filter=? AND role_filter=? AND month_filter=? ORDER BY ordinal',
                tuple(filters.values()))]
            if len(annual_items) != 150:
                raise EvidenceError(503, 'snapshot_invalid', '年度统计缺少词条，请检查数据包。')
            return {**_base(manifest, filters), 'summary': _load_cube(con, filters), 'items': annual_items, 'months': months}
    except (sqlite3.Error, ValueError, TypeError) as exc:
        raise EvidenceError(503, 'snapshot_invalid', '月度统计暂不可读。') from exc


def _definition(con, meme_id):
    row = con.execute('SELECT meme_id,name FROM definitions WHERE meme_id=?', (meme_id,)).fetchone()
    if row is None:
        raise EvidenceError(404, 'unknown_definition', '未找到原词条定义。')
    return dict(row)


def format_records(con, record_ids, meme_id=None):
    """Public helper for offline consumers. Does not reinterpret or shorten saved text."""
    result = []
    for rid in record_ids:
        row = con.execute('SELECT r.*,t.text AS body,c.text AS saved_context FROM evidence_records r '
                          'JOIN contents t ON t.sha256=r.text_sha LEFT JOIN contents c ON c.sha256=r.context_sha '
                          'WHERE r.record_id=?', (rid,)).fetchone()
        if row is None:
            raise EvidenceError(503, 'snapshot_invalid', '证据记录或正文缺失。')
        record = dict(row)
        provenance = json.loads(record.pop('provenance_json'))
        flags = json.loads(record.pop('flags_json'))
        metrics = json.loads(record.pop('metrics_json'))
        args = [rid]
        clause = ''
        if meme_id is not None:
            clause = ' AND meme_id=?'
            args.append(meme_id)
        hits = [dict(hit) for hit in con.execute('SELECT record_id,meme_id,term,start,end FROM evidence_hits WHERE record_id=?' + clause + ' ORDER BY meme_id,start,end', args)]
        for hit in hits:
            if record['body'][hit['start']:hit['end']] != hit['term']:
                raise EvidenceError(503, 'snapshot_invalid', '证据字面位置校验失败。')
            hit['text'] = hit['term']
        if hashlib.sha256(record['body'].encode('utf-8')).hexdigest() != record['text_sha']:
            raise EvidenceError(503, 'snapshot_invalid', '证据正文SHA校验失败。')
        if record['context_sha'] and hashlib.sha256((record['saved_context'] or '').encode('utf-8')).hexdigest() != record['context_sha']:
            raise EvidenceError(503, 'snapshot_invalid', '证据上下文SHA校验失败。')
        record.update(text=record.pop('body'), context=record.pop('saved_context') or '', hits=hits,
                      quality=flags, provenance=provenance, metrics=metrics,
                      text_sha256=record.pop('text_sha'), context_sha256=record.pop('context_sha'),
                      record_sha256=record.pop('record_sha'), receipt_sha256s=provenance.get('receipt_sha256s', []),
                      context_sources=provenance.get('context_sources', []))
        result.append(record)
    return result


def examples(meme_id, platform='tieba', role='all', month='all', limit=6, snapshot_id=None):
    filters = _filters(platform, role, month)
    if type(limit) is not int or not 1 <= limit <= 12:
        raise EvidenceError(422, 'invalid_limit', '例句数量须为1至12。')
    if snapshot_id is None:
        raise EvidenceError(422, 'snapshot_id_required', '请传入统计响应的snapshot_id，避免版本混合。')
    manifest, database = require_snapshot(snapshot_id)
    try:
        with connect_snapshot(database) as con:
            definition = _definition(con, meme_id)
            stats = _load_cube(con, filters)
            item = con.execute('SELECT payload_json FROM item_cube WHERE platform_filter=? AND role_filter=? AND month_filter=? AND meme_id=?',
                               (*filters.values(), meme_id)).fetchone()
            if item is None:
                raise EvidenceError(503, 'snapshot_invalid', '缺少词条范围统计。')
            matched = json.loads(item['payload_json'])['matched_records']
            ids = [row['record_id'] for row in con.execute('SELECT record_id FROM example_pool WHERE platform_filter=? AND role_filter=? AND month_filter=? AND meme_id=? ORDER BY rank LIMIT ?',
                                                           (*filters.values(), meme_id, limit))]
            records = format_records(con, ids, meme_id)
        return {**_base(manifest, filters), **definition, 'sample_status': stats['sample_status'],
                'matched_records': matched, 'selection_method': 'display_examples_not_representative', 'examples': records}
    except (sqlite3.Error, ValueError, TypeError) as exc:
        raise EvidenceError(503, 'snapshot_invalid', '证据例句暂不可读。') from exc


def cooccurrence(platform='tieba', role='all', month='all', limit=20, snapshot_id=None, left_id=None, right_id=None):
    filters = _filters(platform, role, month)
    if (left_id is None) != (right_id is None) or type(limit) is not int or not 1 <= limit <= 100:
        raise EvidenceError(422, 'invalid_cooccurrence_filter', '端点须同时提供，数量须为1至100。')
    if left_id is not None and left_id == right_id:
        raise EvidenceError(422, 'identical_endpoints', '共现端点须为两个不同定义。')
    if snapshot_id is None:
        raise EvidenceError(422, 'snapshot_id_required', '请传入统计响应的snapshot_id。')
    manifest, database = require_snapshot(snapshot_id)
    try:
        with connect_snapshot(database) as con:
            stats = _load_cube(con, filters)
            base_args = tuple(filters.values())
            if left_id is not None:
                _definition(con, left_id)
                _definition(con, right_id)
                left, right = sorted((left_id, right_id))
                row = con.execute('SELECT * FROM pair_cube WHERE platform_filter=? AND role_filter=? AND month_filter=? AND left_id=? AND right_id=?',
                                  (*base_args, left, right)).fetchone()
                pair = dict(row) if row else {'left_id': left, 'right_id': right, 'shared_records': 0,
                                              'supporting_threads': 0, 'same_form_overlap': False}
                if stats['sample_status'] == 'no_sample':
                    pair['shared_records'] = pair['supporting_threads'] = None
                ids = [r['record_id'] for r in con.execute('SELECT record_id FROM pair_example_pool WHERE platform_filter=? AND role_filter=? AND month_filter=? AND left_id=? AND right_id=? ORDER BY rank LIMIT 6',
                                                          (*base_args, left, right))]
                pair['examples'] = format_records(con, ids)
                pairs = [pair]
            else:
                pairs = [dict(row) for row in con.execute('SELECT * FROM pair_cube WHERE platform_filter=? AND role_filter=? AND month_filter=? ORDER BY supporting_threads DESC,shared_records DESC,left_id,right_id LIMIT ?',
                                                         (*base_args, limit))]
            for pair in pairs:
                for key in ('platform_filter', 'role_filter', 'month_filter'):
                    pair.pop(key, None)
                pair['same_form_overlap'] = bool(pair['same_form_overlap'])
                pair['semantic_status'] = 'unreviewed'
        result = {**_base(manifest, filters), 'status': 'statistical_candidates_only', 'sample_status': stats['sample_status'],
                  'items': pairs, 'notice': '两个词条的词形出现在同一条正文中，按记录和讨论串分别计数。'}
        if left_id is not None:
            result['pair_summary'] = {key: pairs[0][key] for key in ('left_id', 'right_id', 'shared_records', 'supporting_threads', 'same_form_overlap', 'semantic_status')}
            result['examples'] = pairs[0]['examples']
        return result
    except (sqlite3.Error, ValueError, TypeError) as exc:
        raise EvidenceError(503, 'snapshot_invalid', '共现候选暂不可读。') from exc
