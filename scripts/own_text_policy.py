"""Frozen-catalog matching in human-authored body text, with original offsets.

Tags, mentions, URLs and explicit credits are evidence-excluded, not deleted
from source text. These conservative guards are not a semantic classifier.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import re
import sqlite3

from backend import store

VERSION = 'human-body-no-tags-v1'
MASKS = (
    r'[＃#][^＃#\r\n]*?\[话题\][＃#]',
    r'[＃#][^＃#\r\n]+[＃#](?=$|[\s＃#，。！？；：、,!?:;])',
    r'[＃#][^\s＃#，。！？；：、,!?:;]+',
    r'@[^\s@＃#，。！？；：、,!?:;]+',
    r'(?:https?://|www\.)[^\s<>]+',
    r'(?:实习生|作者|记者|摄影|编辑|剪辑|出镜|拍摄|主播|编导|文案)\s*[:：]\s*[^\s＃#，。！？；：、,!?:;]+',
)
TANG_ORDINARY = re.compile(r'唐(?:僧|朝|代|诗|三藏|玄奘|老鸭|三|山|太宗|高宗|玄宗|伯虎|人街)|(?:大|初|盛|晚)唐')
CHRYSANTHEMUM_ORDINARY = re.compile(r'菊花茶|枸杞|陈皮|麦冬|甘草|泡茶|泡水|花茶|赏花|养花|赏菊|花期|花卉|金丝皇菊|菊花\s*[+＋➕]')
HAN_OR_WORD = re.compile(r'[\w\u3400-\u9fff]')


def masked_body(text):
    """Use spaces, not concatenation: all returned match offsets remain original."""
    value = text
    for pattern in MASKS:
        value = re.sub(pattern, lambda m: ' ' * len(m.group()), value, flags=re.I)
    return value


def body_hits(text, catalog):
    body = masked_body(text)
    hits = []
    ordinary_tang = list(TANG_ORDINARY.finditer(body))
    for item in catalog:
        for hit in store.find_matches(body, [item]):
            a, b, term = hit['start'], hit['end'], hit['term']
            if term == '给' and ((a and HAN_OR_WORD.fullmatch(body[a-1])) or
                                (b < len(body) and HAN_OR_WORD.fullmatch(body[b]))):
                continue  # The original entry specifies a standalone utterance.
            if term in ('唐', '唐人') and any(m.start() <= a and b <= m.end() for m in ordinary_tang):
                continue
            if term == '菊花' and CHRYSANTHEMUM_ORDINARY.search(body[max(0, a-32):b+32]):
                continue
            hits.append({k: hit[k] for k in ('meme_id', 'term', 'start', 'end')})
    return hits


def policy_metadata(text, hits):
    return dict(own_text_policy=VERSION, matching_scope='body_excluding_hashtags_mentions_urls_credits',
                body_sha256=hashlib.sha256(masked_body(text).encode('utf-8')).hexdigest(),
                body_meme_ids=sorted({h['meme_id'] for h in hits}),
                semantic_review='literal_body_candidate_not_human_confirmed')


def ensure_exclusions(con):
    con.execute('''CREATE TABLE IF NOT EXISTS caption_policy_exclusions (
        platform TEXT NOT NULL, source_id TEXT NOT NULL, record_id TEXT NOT NULL,
        text_sha256 TEXT NOT NULL, reason TEXT NOT NULL, rule_version TEXT NOT NULL,
        excluded_at TEXT NOT NULL, PRIMARY KEY(platform,source_id))''')


def was_excluded(con, platform, source_id):
    if not con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='caption_policy_exclusions'").fetchone():
        return False
    return bool(con.execute('SELECT 1 FROM caption_policy_exclusions WHERE platform=? AND source_id=?',
                            (platform, source_id)).fetchone())


def cleanup_plan(con, catalog, *, explicitly_remove=()):
    """Stage only KS/XHS real posts. Other platforms and original text stay intact."""
    con.row_factory = sqlite3.Row
    explicit = set(explicitly_remove)
    actions = []
    for row in con.execute("SELECT * FROM records WHERE platform IN ('ks','xhs') AND kind='post' AND data_mode='real'"):
        row = dict(row)
        hits = body_hits(row['text'], catalog)
        reason = 'user_rejected_example' if row['id'] in explicit else 'no_original_catalog_match_in_human_body' if not hits else None
        actions.append(dict(record=row, hits=hits, delete_reason=reason))
    if not explicit <= {a['record']['id'] for a in actions}:
        raise ValueError('explicit_deletion_target_missing')
    return actions


def apply_cleanup(con, actions):
    """One short transaction; no caption backup, only rejection hashes/IDs."""
    if con.in_transaction:
        raise ValueError('cleanup_requires_own_transaction')
    con.execute('PRAGMA foreign_keys=ON')
    con.execute('PRAGMA secure_delete=ON')
    counts, deleted = Counter(), []
    try:
        con.execute('BEGIN IMMEDIATE')
        ensure_exclusions(con)
        for action in actions:
            r = action['record']
            current = con.execute('SELECT text,metadata FROM records WHERE id=?', (r['id'],)).fetchone()
            if current is None or tuple(current) != (r['text'], r['metadata']):
                raise ValueError('cleanup_source_changed')
            if action['delete_reason']:
                digest = hashlib.sha256(r['text'].encode('utf-8')).hexdigest()
                con.execute('INSERT OR REPLACE INTO caption_policy_exclusions VALUES (?,?,?,?,?,?,?)',
                            (r['platform'], r['source_id'], r['id'], digest, action['delete_reason'],
                             VERSION, datetime.now(timezone.utc).isoformat()))
                con.execute('DELETE FROM records WHERE id=?', (r['id'],))
                counts[r['platform'] + '_deleted'] += 1
                deleted.append(dict(platform=r['platform'], record_id=r['id'], source_id=r['source_id'],
                                    text_sha256=digest, reason=action['delete_reason']))
            else:
                metadata = json.loads(r['metadata'])
                metadata.update(policy_metadata(r['text'], action['hits']))
                if r['platform'] == 'xhs':
                    metadata['literal_meme_ids'] = sorted({h['meme_id'] for h in action['hits']})
                con.execute('UPDATE records SET metadata=? WHERE id=?', (json.dumps(metadata, ensure_ascii=False), r['id']))
                con.execute('DELETE FROM hits WHERE record_id=?', (r['id'],))
                for h in action['hits']:
                    con.execute('INSERT INTO hits VALUES (?,?,?,?,?)', (r['id'], h['meme_id'], h['term'], h['start'], h['end']))
                counts[r['platform'] + '_retained'] += 1
        con.commit()
    except BaseException:
        con.rollback()
        raise
    return dict(counts, deleted=deleted, rule_version=VERSION, database_transaction_committed=True)
