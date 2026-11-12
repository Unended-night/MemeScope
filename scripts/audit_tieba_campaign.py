"""Read-only audit of the 150-ID Tieba campaign against its pre-campaign backup.

The source is opened mode=ro, never initialized or changed. A paged SQLite backup
into RAM releases source locks between pages; all expensive comparisons run on
that memory snapshot, not a long live-source transaction. The static baseline is
attached immutable/read-only. No network or crawler SDK imports.

Default CLI only prints JSON. --out explicitly creates a NEW independent JSON
file with exclusive creation; existing files are never overwritten. Exit 0 means
preservation and new-real-Tieba annual-publication checks passed, not corpus
completeness. Baseline date defects are not blamed on new imports; zero new
records pass the added-date rule vacuously. window_complete is always false.
Live checkpoint and DB snapshots are deliberately reported separately:
an import can commit just before its page checkpoint without being an error.
"""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import contextmanager
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from scripts import tieba_campaign_state as progress
from scripts.import_tieba_year import publication

TABLES = ('records', 'hits', 'analysis_runs')


def _now():
    return datetime.now(timezone.utc).isoformat()


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _quoted(value):
    return '"' + value.replace('"', '""') + '"'


def _file(path):
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError('requires_existing_file: ' + str(path))
    return path


@contextmanager
def memory_snapshot(database):
    """No explicit source BEGIN; each backup step copies at most 128 pages."""
    path = _file(database)
    snapshot = sqlite3.connect(':memory:', uri=True)
    info = {'source': str(path), 'started_at': _now(), 'backup_pages_per_step': 128}
    try:
        source = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True, timeout=0.1)
        try:
            source.execute('PRAGMA query_only=ON')
            info['source_journal_mode'] = source.execute('PRAGMA journal_mode').fetchone()[0]
            source.backup(snapshot, pages=128, sleep=0.01)
        finally:
            source.close()
        info['finished_at'] = _now()
        snapshot.execute('PRAGMA temp_store=MEMORY')
        snapshot.execute('PRAGMA query_only=ON')
        yield snapshot, info
    finally:
        snapshot.close()


def _count(con, sql, parameters=()):
    return con.execute('SELECT COUNT(*) FROM (' + sql + ')', parameters).fetchone()[0]


def _schema(con, name):
    rows = con.execute(f'SELECT type,name,tbl_name,sql FROM {name}.sqlite_master ORDER BY type,name').fetchall()
    return {'objects': rows, 'user_version': con.execute(f'PRAGMA {name}.user_version').fetchone()[0],
            'application_id': con.execute(f'PRAGMA {name}.application_id').fetchone()[0]}


def _columns(con, schema, table):
    return con.execute(f'PRAGMA {schema}.table_info({_quoted(table)})').fetchall()


def _table_report(con, table):
    before = _columns(con, 'baseline', table)
    after = _columns(con, 'main', table)
    if not before:
        raise ValueError('baseline_missing_required_table: ' + table)
    quoted = _quoted(table)
    old_count = _count(con, f'SELECT 1 FROM baseline.{quoted}')
    new_count = _count(con, f'SELECT 1 FROM main.{quoted}') if after else 0
    result = {'baseline_rows': old_count, 'snapshot_rows': new_count,
              'comparable': before == after, 'existing_rows_preserved': False}
    if before != after:
        result['reason'] = 'table_definition_changed_or_missing'
        return result
    keys = [row[1] for row in sorted(before, key=lambda row: row[5]) if row[5]]
    if not keys:
        raise ValueError('baseline_table_requires_primary_key: ' + table)
    join = ' AND '.join(f'b.{_quoted(key)} IS c.{_quoted(key)}' for key in keys)
    # Binary values AND SQLite storage types must match, including NULL and BLOB.
    same = ' AND '.join(f'(b.{_quoted(row[1])} COLLATE BINARY IS c.{_quoted(row[1])} COLLATE BINARY '
                       f'AND typeof(b.{_quoted(row[1])})=typeof(c.{_quoted(row[1])}))' for row in before)
    selections = {
        'missing': (f'FROM baseline.{quoted} b WHERE NOT EXISTS '
                    f'(SELECT 1 FROM main.{quoted} c WHERE {join})', 'b'),
        'changed': (f'FROM baseline.{quoted} b JOIN main.{quoted} c ON {join} WHERE NOT ({same})', 'b'),
        'added': (f'FROM main.{quoted} c WHERE NOT EXISTS '
                  f'(SELECT 1 FROM baseline.{quoted} b WHERE {join})', 'c'),
    }
    for label, (tail, alias) in selections.items():
        result[label + '_rows'] = _count(con, 'SELECT 1 ' + tail)
        columns = ','.join(f'{alias}.{_quoted(key)}' for key in keys)
        result[label + '_key_samples'] = [dict(zip(keys, row)) for row in
                                           con.execute(f'SELECT {columns} {tail} LIMIT 5')]
    result['unchanged_rows'] = old_count - result['missing_rows'] - result['changed_rows']
    result['existing_rows_preserved'] = result['missing_rows'] == result['changed_rows'] == 0
    return result


def _new_scope(con, tables, catalog_ids):
    if not all(row['comparable'] for row in tables.values()):
        return {'valid': False, 'reason': 'cannot_validate_additions_with_changed_table_definitions'}
    new_record = 'NOT EXISTS (SELECT 1 FROM baseline.records b WHERE b.id IS r.id)'
    bad_records = _count(con, 'SELECT 1 FROM main.records r WHERE ' + new_record
                         + " AND NOT (r.platform IS 'tieba' AND r.data_mode IS 'real')")
    new_hit = ('NOT EXISTS (SELECT 1 FROM baseline.hits b WHERE b.record_id IS h.record_id '
               'AND b.meme_id IS h.meme_id AND b.start IS h.start AND b.end IS h.end)')
    placeholders = ','.join('?' for _ in catalog_ids)
    bad_hits = _count(con, 'SELECT 1 FROM main.hits h LEFT JOIN main.records r ON r.id=h.record_id WHERE '
                      + new_hit + " AND (NOT (r.platform IS 'tieba' AND r.data_mode IS 'real') "
                      + f'OR h.meme_id IS NULL OR h.meme_id NOT IN ({placeholders}))', catalog_ids)
    analysis_added = tables['analysis_runs']['added_rows']
    return {'valid': not (bad_records or bad_hits or analysis_added),
            'new_records_not_real_tieba': bad_records,
            'new_hits_without_real_tieba_original_id_owner': bad_hits,
            'analysis_runs_added': analysis_added,
            'rule': 'New records and hit owners must be real/tieba; hit meme IDs must be original; analysis_runs is unchanged.'}


def _protected_files(manifest, root):
    if manifest is None:
        return {'checked': False, 'unchanged': None, 'files': {}}
    manifest_path = _file(manifest)
    raw = manifest_path.read_bytes()
    payload = json.loads(raw)
    expected = payload.get('files')
    if not isinstance(expected, dict):
        raise ValueError('protection_manifest_requires_file_hashes')
    rows = {}
    root = Path(root).resolve()
    for name, digest in expected.items():
        if (not isinstance(name, str) or not isinstance(digest, str) or len(digest) != 64
                or any(char not in '0123456789abcdef' for char in digest)):
            raise ValueError('protection_manifest_requires_valid_sha256')
        path = (root / name).resolve()
        if not path.is_relative_to(root):
            raise ValueError('protected_file_outside_project_root')
        current = _sha(path.read_bytes()) if path.is_file() else None
        rows[name] = {'expected_sha256': digest, 'actual_sha256': current, 'unchanged': current == digest}
    return {'checked': True, 'manifest_sha256': _sha(raw),
            'unchanged': all(row['unchanged'] for row in rows.values()), 'files': rows}


def _publication_day(kind, published_at, metadata):
    """Revalidate original publication evidence, never a search/collection date."""
    try:
        meta = json.loads(metadata)
    except (ValueError, TypeError):
        return None
    if not isinstance(meta, dict) or kind not in ('post', 'comment'):
        return None
    info = publication({'value': meta.get('time_original'), 'source': meta.get('time_source'),
                        'timezone': meta.get('source_timezone')}, kind)
    if (not info or meta.get('time_missing') is not False
            or meta.get('published_date_shanghai') != info['published_date_shanghai']):
        return None
    expected = info['published_at']
    if expected is None:
        if published_at is not None:
            return None
    else:
        try:
            actual = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            if actual.tzinfo is None or actual.astimezone(timezone.utc).isoformat() != expected:
                return None
        except (AttributeError, ValueError):
            return None
    return info['published_date_shanghai']


def _coverage(identities, evidence):
    days = Counter(evidence[ident] for ident in identities if evidence[ident] is not None)
    within = {day: count for day, count in sorted(days.items()) if progress.WINDOW[0] <= day <= progress.WINDOW[1]}
    months = Counter()
    for day, count in within.items():
        months[day[:7]] += count
    return {'records': len(identities), 'trusted_publication_records': sum(days.values()),
            'unknown_or_inconsistent_publication_records': len(identities) - sum(days.values()),
            'within_window_records': sum(within.values()),
            'outside_window_records': sum(days.values()) - sum(within.values()),
            'distinct_window_dates': len(within), 'min_date': min(within, default=None),
            'max_date': max(within, default=None), 'records_by_date': within,
            'records_by_month': dict(sorted(months.items())),
            'annual_calendar_days': (date.fromisoformat(progress.WINDOW[1]) - date.fromisoformat(progress.WINDOW[0])).days + 1,
            'window_complete': False}


def _query_summary(row):
    threads = row['details']['threads']
    return {'query_id': row['query_id'], 'keyword': row['keyword'], 'status': row['status'],
            'search': row['search'],
            'details': {'status': row['details']['status'], 'candidate_threads': len(threads),
                        'thread_status_counts': dict(Counter(thread['status'] for thread in threads.values())),
                        'imported_detail_receipts': sum(thread['receipt_count'] for thread in threads.values())}}


def audit_campaign(*, database, baseline, state_path, catalog_path, protections_path=None, root=ROOT):
    """Return a report. Never write a file, initialize DB, or touch live state."""
    started = _now()
    database, baseline = _file(database), _file(baseline)
    if database == baseline:
        raise ValueError('baseline_must_be_independent_pre_campaign_backup')
    # immutable is appropriate ONLY for this static standalone backup, never live DB.
    wal = baseline.with_name(baseline.name + '-wal')
    if wal.exists() and wal.stat().st_size:
        raise ValueError('static_baseline_has_wal_requires_consistent_standalone_backup')
    catalog_raw = _file(catalog_path).read_bytes()
    catalog = json.loads(catalog_raw)
    state_raw = _file(state_path).read_bytes()
    checkpoint = json.loads(state_raw)
    plan = checkpoint['plan']
    progress.validate_frozen(plan, catalog, progress._original_plan(catalog), catalog_sha256=_sha(catalog_raw))
    status = progress.completion_summary(plan)
    protected = _protected_files(protections_path, root)
    with memory_snapshot(database) as (con, snapshot):
        con.execute('ATTACH DATABASE ? AS baseline', (baseline.as_uri() + '?mode=ro&immutable=1',))
        before_schema, after_schema = _schema(con, 'baseline'), _schema(con, 'main')
        schema_same = before_schema == after_schema
        tables = {name: _table_report(con, name) for name in TABLES}
        scope = _new_scope(con, tables, [item['id'] for item in catalog])
        if not all(row['comparable'] for row in tables.values()):
            evidence, candidates, added = {}, {item['id']: set() for item in catalog}, set()
            coverage_available = False
        else:
            evidence, added = {}, set()
            for ident, kind, published, metadata, is_added in con.execute(
                    "SELECT r.id,r.kind,r.published_at,r.metadata,NOT EXISTS "
                    "(SELECT 1 FROM baseline.records b WHERE b.id IS r.id) FROM main.records r "
                    "WHERE r.platform='tieba' AND r.data_mode='real'"):
                evidence[ident] = _publication_day(kind, published, metadata)
                if is_added:
                    added.add(ident)
            candidates = {item['id']: set() for item in catalog}
            for meme_id, ident in con.execute(
                    "SELECT DISTINCT h.meme_id,h.record_id FROM main.hits h JOIN main.records r ON r.id=h.record_id "
                    "WHERE r.platform='tieba' AND r.data_mode='real'"):
                if meme_id in candidates:
                    candidates[meme_id].add(ident)
            coverage_available = True
    memes = []
    for item, row in zip(catalog, status['memes']):
        ids = candidates[item['id']]
        memes.append({'meme_id': item['id'], 'name': item['name'], 'status': row['status'],
                      'queries': [_query_summary(query) for query in row['queries']],
                      'literal_candidates': len(ids) if coverage_available else None,
                      'new_literal_candidates': len(ids & added) if coverage_available else None,
                      'publication_coverage': _coverage(ids, evidence) if coverage_available else None,
                      'window_complete': False})
    new_coverage = _coverage(added, evidence) if coverage_available else None
    # Validate only identities absent from the pre-campaign baseline. Existing
    # bad dates remain visible in overall coverage but are not new-import faults.
    # An empty addition set is valid; unavailable evidence is not a valid result.
    new_annual_import_valid = (coverage_available
                              and new_coverage['unknown_or_inconsistent_publication_records'] == 0
                              and new_coverage['outside_window_records'] == 0)
    passed = (schema_same and all(row['existing_rows_preserved'] for row in tables.values())
              and scope['valid'] and protected['unchanged'] is not False and new_annual_import_valid)
    return {'schema': 'memescope.tieba.campaign-audit.v1', 'started_at': started, 'finished_at': _now(),
            'passed': passed, 'database_snapshot': snapshot, 'baseline': str(baseline),
            'checkpoint_snapshot': {'sha256': _sha(state_raw), 'runtime_updated_at': checkpoint.get('runtime', {}).get('updated_at'),
                                    'not_atomic_with_database': True},
            'catalog': {'count': len(catalog), 'sha256': _sha(catalog_raw), 'frozen_plan_verified': True},
            'schema_preserved': schema_same, 'tables': tables, 'addition_scope': scope,
            'protected_files': protected, 'publication_coverage_available': coverage_available,
            'real_tieba_publication_coverage': _coverage(set(evidence), evidence) if coverage_available else None,
            'new_real_tieba_records': len(added) if coverage_available else None,
            'new_real_tieba_publication_coverage': new_coverage,
            'new_annual_import_valid': new_annual_import_valid,
            'query_count': status['query_count'], 'search_visible_end': status['search_visible_end'],
            'visible_work_done': status['visible_work_done'], 'window_complete': False,
            'paused': status['paused'], 'pause_reason': status['pause_reason'], 'memes': memes,
            'methodology': 'All baseline columns/storage types and primary keys compared exactly; counts are DISTINCT stored literal-hit identities, not semantic usage frequency. Dates revalidated from original publication fields; new_annual_import_valid checks only real/tieba identities absent from the baseline, requiring their own consistent publication evidence inside the annual window. Existing baseline date defects are not new-import faults. Calendar coverage and visible search completion do not prove platform-wide annual completeness. State and DB are separate concurrent snapshots.'}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=ROOT / 'data/memescope.sqlite3')
    parser.add_argument('--baseline', type=Path, default=ROOT / 'artifacts/tieba-year/before-campaign-20261104.sqlite3')
    parser.add_argument('--state', type=Path, default=ROOT / 'data/tieba_year/campaign-20251026-20261025/state.json')
    parser.add_argument('--catalog', type=Path, default=ROOT / 'data/catalog.json')
    parser.add_argument('--protections', type=Path, default=ROOT / 'artifacts/tieba-year/after-20261104.json')
    parser.add_argument('--root', type=Path, default=ROOT, help='Root for manifest relative file paths')
    parser.add_argument('--out', type=Path, help='Explicit NEW report file; never overwrite')
    args = parser.parse_args(argv)
    try:
        report = audit_campaign(database=args.db, baseline=args.baseline, state_path=args.state,
                                catalog_path=args.catalog, protections_path=args.protections, root=args.root)
        encoded = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
        if args.out is not None:
            with args.out.open('x', encoding='utf-8') as handle:
                handle.write(encoded + '\n')
        print(encoded)
        return 0 if report['passed'] else 1
    except (OSError, ValueError, KeyError, sqlite3.Error) as exc:
        print(json.dumps({'passed': False, 'window_complete': False, 'error': str(exc)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
