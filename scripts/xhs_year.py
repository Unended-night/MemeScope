"""XHS own-text qualification and append-only imports into the existing schema.

No browser, transport, login state or campaign side effects are imported here.
Only explicit note.time publication evidence is eligible for the frozen year.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import sqlite3

from backend import store

SHANGHAI = timezone(timedelta(hours=8), 'Asia/Shanghai')
START = datetime(2025, 10, 26, tzinfo=SHANGHAI)
END = datetime(2026, 10, 26, tzinfo=SHANGHAI)
WINDOW = ['2025-10-26', '2026-10-25']
ORIGINAL_CATALOG_SHA256 = '272abd447e3fc76042a8252ec088214ce058047e605b801802b6f7b3c4ccd935'
RECEIPT_SCHEMA = 'memescope.xhs.qualified-receipt.v1'


def response_diagnostic(status, headers, payload):
    """Allowlisted refusal facts; never export free text, IDs, headers or tokens."""
    names = {str(key).lower(): value for key, value in headers.items()}
    code = payload.get('code') if isinstance(payload, dict) else None
    code = code if type(code) is int and -(2 ** 31) <= code < 2 ** 31 else None
    if status == 200 and isinstance(payload, dict) and payload.get('success') is True:
        category = 'success'
    elif status in {461, 471}:
        category = 'verification_required'
    elif status == 429:
        category = 'rate_limited'
    elif status == 401:
        category = 'authentication_required'
    elif status == 403 or code in {300011, 300012}:
        category = 'access_restricted'
    else:
        category = 'unclassified_refusal'
    retry = str(names.get('retry-after', ''))
    retry_seconds = int(retry) if re.fullmatch(r'[0-9]{1,5}', retry) and int(retry) <= 86400 else None
    return {'category': category, 'http_status': status, 'api_code': code,
            'json_object': isinstance(payload, dict),
            'verify_type_header_present': 'verifytype' in names,
            'verify_id_header_present': 'verifyuuid' in names,
            'retry_after_seconds': retry_seconds}


def load_original_catalog(path=store.CATALOG_PATH):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != ORIGINAL_CATALOG_SHA256:
        raise ValueError('original_150_catalog_bytes_changed')
    catalog = json.loads(raw)
    if len(catalog) != 150 or {item['id'] for item in catalog} != {f'm{i:03d}' for i in range(1, 151)}:
        raise ValueError('requires_original_150_definition_ids')
    return catalog


def keyword_plan(catalog):
    """The unchanged minimal-alias query policy used by the annual collectors."""
    queries = {}
    for item in catalog:
        aliases = list(dict.fromkeys(a.strip() for a in item['aliases'] if a.strip()
                                    and not any(c in a for c in '/／（）()')))
        if not aliases:
            aliases = [item['name']]
        minimal = [a for a in aliases if not any(b.casefold() != a.casefold()
                   and b.casefold() in a.casefold() for b in aliases)]
        for alias in minimal:
            row = queries.setdefault(alias.casefold(), {'keyword': alias, 'meme_ids': []})
            if item['id'] not in row['meme_ids']:
                row['meme_ids'].append(item['id'])
    return list(queries.values())


def prepare_note(note, query, catalog, *, batch, collected_at, response_sha256):
    """Return a credential-free receipt, or an explicit exclusion reason."""
    target_catalog = [item for item in catalog if query.casefold() in {a.casefold() for a in item['aliases']}]
    if not target_catalog:
        raise ValueError('query_not_in_original_catalog')
    ident = note.get('note_id')
    if not isinstance(ident, str) or not re.fullmatch(r'[0-9a-f]{24}', ident):
        return None, 'invalid_note_identity'
    if note.get('type') != 'normal':
        return None, 'not_text_image_note'
    title, desc = note.get('title', ''), note.get('desc', '')
    if not isinstance(title, str) or not isinstance(desc, str):
        return None, 'invalid_text'
    if len(title) + len(desc) + 1 > 100000:
        return None, 'text_exceeds_unchanged_schema_limit'
    stamp = note.get('time')
    if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or not 1e12 <= stamp < 1e13:
        return None, 'unknown_publication'
    try:
        published = datetime.fromtimestamp(stamp / 1000, timezone.utc)
    except (ValueError, OverflowError, OSError):
        return None, 'unknown_publication'
    if not START <= published < END:
        return None, 'outside_annual_window'
    raw = {'note_id': ident, 'kind': 'post', 'type': 'normal', 'title': title,
           'desc': desc, 'time': stamp, 'published_at': published.isoformat(),
           'context': '', 'query': query, 'note_url': f'https://www.xiaohongshu.com/explore/{ident}'}
    metrics = note.get('interact_info')
    if isinstance(metrics, dict):
        for key in ('liked_count', 'comment_count', 'share_count'):
            value = metrics.get(key)
            if isinstance(value, (str, int, float)) and not isinstance(value, bool):
                raw[key] = value
    rec = store.normalize(raw, 'xhs', batch=batch)
    if rec is None or not store.find_matches(rec['text'], target_catalog):
        return None, 'own_text_missing_target_alias'
    # Same literal can belong to multiple original definitions; preserve them all.
    hits = [hit for item in catalog for hit in store.find_matches(rec['text'], [item])]
    return {'schema': RECEIPT_SCHEMA, 'catalog_sha256': ORIGINAL_CATALOG_SHA256,
            'batch': batch, 'collected_at': collected_at, 'query': query,
            'record': raw, 'published_date_shanghai': published.astimezone(SHANGHAI).date().isoformat(),
            'text_sha256': hashlib.sha256(rec['text'].encode()).hexdigest(),
            'response_sha256': response_sha256,
            'hits': [{k: h[k] for k in ('meme_id', 'term', 'start', 'end')} for h in hits]}, None


def import_receipt(receipt, *, db_path, catalog, target=10000):
    """Revalidate and atomically append one receipt; never update an old record.

    The hard cap is rechecked in the same write transaction. A durable receipt
    can safely be replayed after an interrupted import without any API request.
    """
    if receipt.get('schema') != RECEIPT_SCHEMA or receipt.get('catalog_sha256') != ORIGINAL_CATALOG_SHA256:
        raise ValueError('invalid_receipt_schema_or_catalog')
    raw = receipt['record']
    synthetic = {'note_id': raw.get('note_id'), 'type': raw.get('type'),
                 'title': raw.get('title'), 'desc': raw.get('desc'), 'time': raw.get('time'),
                 'interact_info': {k: raw[k] for k in ('liked_count', 'comment_count', 'share_count') if k in raw}}
    verified, reason = prepare_note(synthetic, receipt['query'], catalog, batch=receipt['batch'],
                                   collected_at=receipt['collected_at'], response_sha256=receipt['response_sha256'])
    if reason or verified != receipt:
        raise ValueError('receipt_revalidation_failed')
    if not isinstance(receipt['response_sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', receipt['response_sha256']):
        raise ValueError('invalid_response_sha256')
    observed = datetime.fromisoformat(receipt['collected_at'])
    if observed.tzinfo is None:
        raise ValueError('collected_at_requires_timezone')
    rec = store.normalize(raw, 'xhs', batch=receipt['batch'])
    rec['collected_at'] = receipt['collected_at']
    from scripts import own_text_policy as policy
    body_hits = policy.body_hits(rec['text'], catalog)
    if not body_hits:
        return 'excluded_by_own_body_policy'
    metadata = json.loads(rec['metadata'])
    metadata.update(sample_source='xhs-year/native-client', evidence_role='literal_candidate',
                    published_date_shanghai=receipt['published_date_shanghai'], published_precision='millisecond',
                    time_source='note.time', source_timezone='UTC', content_type='normal',
                    catalog_sha256=ORIGINAL_CATALOG_SHA256, response_sha256=receipt['response_sha256'],
                    receipt_sha256=hashlib.sha256(json.dumps(receipt, sort_keys=True, ensure_ascii=False,
                                                           separators=(',', ':')).encode()).hexdigest(),
                    literal_meme_ids=sorted({h['meme_id'] for h in body_hits}))
    metadata.update(policy.policy_metadata(rec['text'], body_hits))
    rec['metadata'] = json.dumps(metadata, ensure_ascii=False)
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=rw', uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    try:
        with con:
            con.execute('BEGIN IMMEDIATE')
            if policy.was_excluded(con, 'xhs', rec['source_id']):
                return 'excluded_by_own_body_policy'
            existing = con.execute('SELECT platform,kind,source_id,data_mode,text FROM records WHERE id=?', (rec['id'],)).fetchone()
            if existing:
                if tuple(existing) != ('xhs', 'post', raw['note_id'], 'real', rec['text']):
                    raise ValueError('existing_source_identity_or_text_conflict')
                return 'existing'
            if qualified_count(con) >= target:
                return 'target_reached'
            cols = list(rec)
            con.execute(f"INSERT INTO records ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})", [rec[k] for k in cols])
            for hit in body_hits:
                con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (rec['id'], hit['meme_id'], hit['term'], hit['start'], hit['end']))
        return 'inserted'
    finally:
        con.close()


def qualified_count(con):
    return con.execute('''SELECT count(*) FROM records r WHERE platform='xhs' AND data_mode='real'
        AND kind='post' AND julianday(published_at)>=julianday(?) AND julianday(published_at)<julianday(?)
        AND EXISTS(SELECT 1 FROM hits h WHERE h.record_id=r.id)''', (START.isoformat(), END.isoformat())).fetchone()[0]


def existing_sources(db_path):
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True, timeout=30)
    try:
        con.execute('PRAGMA query_only=ON')
        con.execute('BEGIN')
        return ({row[0] for row in con.execute("SELECT source_id FROM records WHERE platform='xhs' AND data_mode='real' AND kind='post'")},
                qualified_count(con))
    finally:
        con.close()
