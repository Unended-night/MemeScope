"""TEMP-only OTHER excerpt packaging and hostile portable-proof tests.

Only the separately tested annual corpus loader is stubbed. Membership checks,
ZIP IO, hashing, field projections, LF indexes and semantic validation are real.
"""
import copy
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import zipfile
from uuid import uuid4

import pytest

from scripts import package_weibo_other_evidence as pkg

A, B = 'a' * 32, 'b' * 32
NATIVE = f'data/crawler/{A}/output/weibo-search.jsonl'
MC = f'data/crawler/{B}/output/weibo/jsonl/search_contents_2026-10-25.jsonl'
CUTOFF = '2026-10-26T05:59:17.205702+08:00'


def epoch(value):
    return int(datetime.fromisoformat(value).timestamp())


def post(ident, body, stamp, precision, batch):
    dt = datetime.fromisoformat(stamp)
    return {'source_id': ident, 'text': body, 'published_at': dt.astimezone(timezone.utc).isoformat(),
            'published_date_shanghai': dt.astimezone(pkg.SHANGHAI).date().isoformat(),
            'published_precision': precision, 'batch': batch, 'query': '' if batch == A else 'query',
            'sample_source': 'native' if batch == A else 'MediaCrawler', 'current_campaign': False}


def native(ident, body, stamp='2026-06-05 12:34'):
    return {'keyword': 'query', 'weibo': {'id': ident, 'text': body, 'created_at': stamp,
                'screen_name': 'SYNTHETIC-EXCLUDED-AUTHOR', 'user_id': 'SYNTHETIC-PRIVATE-ID',
                'pics': 'SYNTHETIC-MEDIA', 'ip': 'SYNTHETIC-LOCATION'},
            'cookies': 'SYNTHETIC-EXCLUDED-SECRET'}


def mc(ident, body, stamp):
    return {'note_id': ident, 'content': body, 'create_time': epoch(stamp), 'create_date_time': stamp,
            'source_keyword': 'query', 'creator_hash': 'SYNTHETIC-HASHED-PERSON',
            'nickname': 'SYNTHETIC-MASKED-PERSON', 'last_modify_ts': 9999999999}


def staged(tmp_path, monkeypatch, split_count=22, delimiter=b'\n', terminal=True):
    def no_db(*args, **kwargs):
        pytest.fail('Package code attempted database access')
    monkeypatch.setattr(sqlite3, 'connect', no_db)
    posts = [post('1001', '原始正文\u2028同一帖\n内部行', '2026-06-05T12:34:00+08:00', 'minute', A),
             post('1002', '保持未标定精度', '2026-06-05T11:11:12+08:00', 'unspecified', B)]
    raws = {NATIVE: [native('1001', posts[0]['text'])],
            MC: [mc('1002', '\u3000' + posts[1]['text'] + ' \n', '2026-06-05T11:11:12+08:00')]}
    choices = [('1001', NATIVE, 1, NATIVE, 1), ('1002', MC, 1, MC, 1)]
    for i in range(split_count):
        ident = str(2000 + i)
        second = i + 1 if i != 21 else 0
        stamp = f'2026-06-05T12:34:{second:02}+08:00'
        body = f'完整冻结正文{i}；内部空格 A B'
        posts.append(post(ident, body, stamp, 'second', B))
        raws[NATIVE].append(native(ident, body))
        raws[MC].append(mc(ident, 'SYNTHETIC-UNDISCLOSED-TIMESTAMP-BODY', stamp))
        choices.append((ident, NATIVE, len(raws[NATIVE]), MC, len(raws[MC])))
    # A campaign row must NEVER appear in OTHER coverage or excerpts.
    campaign = copy.deepcopy(posts[0]); campaign['source_id'] = '9999'; campaign['current_campaign'] = True
    posts.append(campaign)
    refs = {}
    for name, rows in raws.items():
        lines = [pkg.json_bytes(row) for row in rows]
        blob = delimiter.join(lines) + (delimiter if terminal else b'')
        path = tmp_path / name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(blob)
        offset = 0
        for number, line in enumerate(blob.split(b'\n'), 1):
            if not line: continue
            refs[name, number] = {'path': name, 'schema': 'native_feeds' if name == NATIVE else 'mediacrawler_jsonl',
                'file_sha256': pkg.sha(blob), 'lf_line_1based': number, 'byte_offset_0based': offset,
                'byte_length_excluding_lf': len(line), 'raw_line_sha256_excluding_lf': pkg.sha(line)}
            offset += len(line) + 1
    by_id = {p['source_id']: p for p in posts}
    mapping = []
    for ident, bn, bl, tn, tl in choices:
        p = by_id[ident]
        mapping.append({'source_id': ident, 'frozen_body_sha256': pkg.sha(p['text'].encode()),
            'frozen_body_chars': len(p['text']), 'frozen_batch': p['batch'], 'frozen_query': p['query'],
            'frozen_sample_source': p['sample_source'], 'frozen_published_at': p['published_at'],
            'frozen_published_date_shanghai': p['published_date_shanghai'],
            'frozen_precision_KEEP_UNCHANGED': p['published_precision'],
            'body_day_source': refs[bn, bl], 'published_at_source': refs[tn, tl]})
    original = tmp_path / 'frozen.zip'; original.write_bytes(b'SYNTHETIC-CORPUS')
    mapping_path = tmp_path / 'field-map.jsonl'; mapping_path.write_bytes(pkg.jsonl_bytes(mapping))
    monkeypatch.setattr(pkg, 'ROOT', tmp_path)
    monkeypatch.setattr(pkg, 'corpus', lambda path: (posts, {'generated_at': CUTOFF}, pkg.sha(Path(path).read_bytes())))
    return original, mapping_path, posts, mapping


def packaged(tmp_path, monkeypatch, **kwargs):
    original, mapping_path, posts, mapping = staged(tmp_path, monkeypatch, **kwargs)
    before = copy.deepcopy((posts, mapping))
    evidence = pkg.pack(original, mapping_path)
    assert (posts, mapping) == before
    return original, evidence, posts


def package_data(evidence):
    with zipfile.ZipFile(evidence) as archive:
        data = {name[len(pkg.PREFIX):]: archive.read(name) for name in archive.namelist()}
    return (pkg.json_value(data['manifest.json']), pkg.jsonl(data['provenance.jsonl']),
            pkg.jsonl(data['excerpts.jsonl']), data)


def altered(tmp_path, evidence, mutation, rehash=True):
    manifest, provenance, excerpts, data = package_data(evidence)
    mutation(manifest, provenance, excerpts, data)
    data['provenance.jsonl'] = pkg.jsonl_bytes(provenance)
    data['excerpts.jsonl'] = pkg.jsonl_bytes(excerpts)
    if rehash:
        manifest['sha256'] = {name: pkg.sha(data[name]) for name in pkg.FILES}
    data['manifest.json'] = pkg.json_bytes(manifest)
    result = tmp_path / f'tampered-{uuid4().hex}.zip'
    with zipfile.ZipFile(result, 'x') as archive:
        for name, blob in data.items(): archive.writestr(pkg.PREFIX + name, blob)
    return result


def test_full_roles_22_split_witnesses_and_privacy(tmp_path, monkeypatch):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    result = pkg.verify(original, evidence)
    assert result['summary'] == {'snapshot_posts': 25, 'campaign_posts_outside_scope': 1, 'other_posts': 24,
        'body_matches': {'exact_raw_body': 23, 'outer_strip': 1},
        'frozen_precision_counts': {'minute': 1, 'second': 22, 'unspecified': 1},
        'body_source_same_frozen_batch': 2, 'body_source_cross_frozen_batch': 22,
        'separate_publication_witnesses': 22, 'excerpt_rows': 46, 'body_rows': 24,
        'timestamp_only_rows': 22, 'source_files': 2}
    manifest, provenance, excerpts, data = package_data(evidence)
    for e in excerpts:
        if e['roles'] == ['published_at']:
            assert 'content' not in e['payload'] and 'text' not in e['payload'].get('weibo', {})
    disclosed = b'\n'.join(data.values())
    for forbidden in ('SYNTHETIC-UNDISCLOSED', 'SYNTHETIC-EXCLUDED', 'SYNTHETIC-PRIVATE',
                      'SYNTHETIC-HASHED', 'SYNTHETIC-MASKED', 'SYNTHETIC-MEDIA', 'SYNTHETIC-LOCATION'):
        assert forbidden.encode() not in disclosed
    assert '\u2028'.encode() in data['excerpts.jsonl']
    assert not result['claim_boundary']['zip_only_proves_membership_in_omitted_raw_files']
    assert 'cannot independently prove' in data['README.md'].decode()
    assert 'NOT independently verified' in result['raw_membership_verification']
    assert next(p for p in provenance if p['source_id'] == '1002')['frozen_precision'] == 'unspecified'


def test_verify_needs_only_two_zips_no_source_or_mapping(tmp_path, monkeypatch):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    def forbidden(*_): pytest.fail('ZIP-only verifier attempted raw-source access')
    monkeypatch.setattr(pkg, 'load_source', forbidden)
    monkeypatch.setattr(pkg, 'ROOT', tmp_path / 'does-not-exist')
    assert pkg.verify(original, evidence)['no_unused_or_duplicate_evidence']


@pytest.mark.parametrize('delimiter,terminal', [(b'\n', True), (b'\r\n', True), (b'\n', False), (b'\r\n', False)])
def test_lf_bytes_cr_and_unicode_separators(tmp_path, monkeypatch, delimiter, terminal):
    original, evidence, _ = packaged(tmp_path, monkeypatch, split_count=0, delimiter=delimiter, terminal=terminal)
    assert pkg.verify(original, evidence)['summary']['other_posts'] == 2
    _, _, excerpts, _ = package_data(evidence)
    for e in excerpts:
        s = e['source']; raw = (tmp_path / s['path']).read_bytes()
        row = raw.split(b'\n')[s['lf_line_1based']-1]
        assert pkg.sha(row) == s['raw_line_sha256_excluding_lf']
        assert raw[s['byte_offset_0based']:s['byte_offset_0based']+s['byte_length_excluding_lf']] == row


@pytest.mark.parametrize('change', ['file_sha', 'line_sha', 'offset', 'length', 'line_number',
                                   'changed_excluded_field', 'duplicate_target', 'missing_target', 'campaign_target',
                                   'body_snapshot', 'date_snapshot', 'precision_snapshot', 'query_snapshot'])
def test_pack_rejects_bad_membership_or_map_before_output(tmp_path, monkeypatch, change):
    original, map_path, _, mapping = staged(tmp_path, monkeypatch, split_count=0)
    ref = mapping[0]['body_day_source']
    if change == 'file_sha': ref['file_sha256'] = '0' * 64
    if change == 'line_sha': ref['raw_line_sha256_excluding_lf'] = '0' * 64
    if change == 'offset': ref['byte_offset_0based'] += 1
    if change == 'length': ref['byte_length_excluding_lf'] -= 1
    if change == 'line_number': ref['lf_line_1based'] = 999
    if change == 'changed_excluded_field':
        path = tmp_path / NATIVE
        path.write_bytes(path.read_bytes().replace(b'SYNTHETIC-EXCLUDED-AUTHOR', b'SYNTHETIC-CHANGED-AUTHOR'))
    if change == 'duplicate_target': mapping.append(copy.deepcopy(mapping[0]))
    if change == 'missing_target': mapping.pop()
    if change == 'campaign_target': mapping[0]['source_id'] = '9999'
    if change == 'body_snapshot': mapping[0]['frozen_body_sha256'] = '0' * 64
    if change == 'date_snapshot': mapping[0]['frozen_published_date_shanghai'] = '2026-06-06'
    if change == 'precision_snapshot': mapping[1]['frozen_precision_KEEP_UNCHANGED'] = 'second'
    if change == 'query_snapshot': mapping[0]['frozen_query'] = 'replacement'
    map_path.write_bytes(pkg.jsonl_bytes(mapping))
    output = tmp_path / 'must-not-exist.zip'
    with pytest.raises(ValueError): pkg.pack(original, map_path, output)
    assert not output.exists()


@pytest.mark.parametrize('name', ['../private.jsonl', '/data/crawler/' + A + '/output/weibo-search.jsonl',
    'C:/data/crawler/' + A + '/output/weibo-search.jsonl', NATIVE.replace('/', '\\'),
    NATIVE.replace('/output/', '/output/../output/'), NATIVE.replace(A, 'z' * 32),
    NATIVE.replace('weibo-search.jsonl', 'cookies.jsonl'), MC.replace('2026-10-25', '2026-99-99'),
    NATIVE.replace('weibo-search.jsonl', 'search_comments_2026-10-25.jsonl')])
def test_strict_source_paths_rejected_before_loader(tmp_path, monkeypatch, name):
    original, map_path, _, mapping = staged(tmp_path, monkeypatch, split_count=0)
    mapping[0]['body_day_source']['path'] = name
    map_path.write_bytes(pkg.jsonl_bytes(mapping))
    def forbidden(*_): pytest.fail('Invalid path reached raw loader')
    monkeypatch.setattr(pkg, 'load_source', forbidden)
    with pytest.raises(ValueError): pkg.pack(original, map_path)


def test_source_symlink_flag_is_rejected(tmp_path, monkeypatch):
    original, map_path, _, _ = staged(tmp_path, monkeypatch, split_count=0)
    original_is_symlink = Path.is_symlink
    monkeypatch.setattr(Path, 'is_symlink', lambda self: self == tmp_path / 'data' or original_is_symlink(self))
    with pytest.raises(ValueError, match='symlink'): pkg.pack(original, map_path)


def test_real_source_file_symlink_outside_root_rejected(tmp_path, monkeypatch):
    root = tmp_path / 'root'; root.mkdir()
    outside = tmp_path / 'external.jsonl'; outside.write_bytes(b'SYNTHETIC-EXTERNAL')
    path = root / NATIVE; path.parent.mkdir(parents=True)
    try: path.symlink_to(outside)
    except OSError as exc: pytest.skip(f'Host cannot create TEMP symlink: {exc}')
    monkeypatch.setattr(pkg, 'ROOT', root)
    with pytest.raises(ValueError, match='symlink|outside'): pkg.load_source(NATIVE)


def test_resolved_path_outside_root_is_rejected(tmp_path, monkeypatch):
    original, _, _, _ = staged(tmp_path, monkeypatch, split_count=0)
    outside = tmp_path / 'external.jsonl'; outside.write_bytes(b'SYNTHETIC-EXTERNAL')
    real_resolve = Path.resolve
    monkeypatch.setattr(Path, 'resolve', lambda self, *a, **kw: outside if self == tmp_path / NATIVE else real_resolve(self, *a, **kw))
    with pytest.raises(ValueError, match='outside ROOT'): pkg.load_source(NATIVE)


@pytest.mark.parametrize('change', [
    'raw_body', 'inner_whitespace', 'trim_claim', 'date', 'seconds', 'epoch_render_disagree',
    'timestamp_id', 'body_id', 'unknown_precision_upgrade', 'unsupported_precision',
    'wrong_body_length', 'wrong_summary', 'wrong_split_claim', 'timestamp_body_leak',
    'body_missing', 'body_for_timestamp_only', 'extra_author', 'extra_top', 'schema_mismatch',
    'path_traversal', 'outside_path', 'wrong_file_sha', 'wrong_line_sha', 'row_bound',
    'duplicate_provenance', 'missing_provenance', 'duplicate_excerpt', 'unused_excerpt',
    'duplicate_rawfile', 'unused_rawfile', 'claim_overreach', 'readme_overreach',
    'snapshot_sha', 'snapshot_time', 'extra_manifest', 'extra_hash_key', 'missing_hash_key',
    'claim_bool_as_int', 'summary_int_as_float', 'body_length_as_float',
    'native_nested_query', 'mc_nested_query', 'display_time_object', 'display_time_naive',
    'epoch_bool', 'native_created_at_object'])
def test_rehashed_semantic_schema_and_claim_tampering(tmp_path, monkeypatch, change):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    def mutate(m, p, rows, data):
        by_id = {e['row_id']: e for e in rows}
        regular = next(e for e in p if e['source_id'] == '1001')
        split = next(e for e in p if e['source_id'] == '2000')
        unknown = next(e for e in p if e['source_id'] == '1002')
        b, t = by_id[regular['body_row']], by_id[split['publication_row']]
        if change == 'raw_body': b['payload']['weibo']['text'] += 'later-version'
        if change == 'inner_whitespace': b['payload']['weibo']['text'] = b['payload']['weibo']['text'].replace('\n', ' ')
        if change == 'trim_claim': unknown['body_match'] = 'exact_raw_body'
        if change in ('date', 'seconds'):
            t['payload']['create_time'] += 86400 if change == 'date' else 1
            t['payload']['create_date_time'] = datetime.fromtimestamp(t['payload']['create_time'], pkg.SHANGHAI).isoformat()
        if change == 'epoch_render_disagree': t['payload']['create_time'] += 1
        if change == 'timestamp_id': t['payload']['note_id'] = '123456'
        if change == 'body_id': b['payload']['weibo']['id'] = '123456'
        if change == 'unknown_precision_upgrade': unknown['frozen_precision'] = 'second'
        if change == 'unsupported_precision': unknown['frozen_precision'] = 'invented-precision'
        if change == 'wrong_body_length': regular['frozen_body_chars'] += 1
        if change == 'wrong_summary': m['summary']['body_matches'] = {'exact_raw_body': 24}
        if change == 'wrong_split_claim': split['field_origins'] = 'same_raw_row'
        if change == 'timestamp_body_leak': t['payload']['content'] = 'SYNTHETIC-LEAK'
        if change == 'body_missing': del b['payload']['weibo']['text']
        if change == 'body_for_timestamp_only': split['body_row'] = split['publication_row']
        if change == 'extra_author': b['payload']['weibo']['user_id'] = 'synthetic'
        if change == 'extra_top': b['cookies'] = 'synthetic'
        if change == 'schema_mismatch': b['source']['schema'] = 'mediacrawler_jsonl'
        if change == 'path_traversal': b['source']['path'] = '../private.jsonl'
        if change == 'outside_path': b['source']['path'] = 'C:/private.jsonl'
        if change == 'wrong_file_sha': m['raw_files'][0]['sha256'] = '0'*64
        if change == 'wrong_line_sha': b['source']['raw_line_sha256_excluding_lf'] = '0'*64
        if change == 'row_bound': m['raw_files'][0]['bytes'] = 1
        if change == 'duplicate_provenance': p.append(copy.deepcopy(p[0]))
        if change == 'missing_provenance': p.pop()
        if change == 'duplicate_excerpt': rows.append(copy.deepcopy(rows[0]))
        if change == 'unused_excerpt':
            unused = copy.deepcopy(rows[0]); unused['source']['lf_line_1based'] += 1
            unused['source']['byte_offset_0based'] += 1; unused['row_id'] = pkg.row_id(unused['source'])
            rows.append(unused)
        if change == 'duplicate_rawfile': m['raw_files'].append(copy.deepcopy(m['raw_files'][0]))
        if change == 'unused_rawfile':
            unused = copy.deepcopy(m['raw_files'][0]); unused['path'] = unused['path'].replace(A, 'c'*32)
            m['raw_files'].append(unused)
        if change == 'claim_overreach': m['claim_boundary']['zip_only_proves_membership_in_omitted_raw_files'] = True
        if change == 'readme_overreach': data['README.md'] = b'Original raw HTTP evidence, origin independently proved.'
        if change == 'snapshot_sha': m['source_bundle_sha256'] = '0'*64
        if change == 'snapshot_time': m['source_generated_at'] = '2026-10-26T09:00:00+08:00'
        if change == 'extra_manifest': m['cookies'] = 'synthetic'
        if change == 'claim_bool_as_int': m['claim_boundary']['raw_http_receipts'] = 0
        if change == 'summary_int_as_float': m['summary']['other_posts'] = float(m['summary']['other_posts'])
        if change == 'body_length_as_float': regular['frozen_body_chars'] = float(regular['frozen_body_chars'])
        if change == 'native_nested_query': b['payload']['keyword'] = {'cookies': 'synthetic'}
        if change == 'mc_nested_query': t['payload']['source_keyword'] = {'profile': 'synthetic'}
        if change == 'display_time_object': t['payload']['create_date_time'] = {'cookies': 'synthetic'}
        if change == 'display_time_naive': t['payload']['create_date_time'] = '2026-06-05 12:34:01'
        if change == 'epoch_bool': t['payload']['create_time'] = True
        if change == 'native_created_at_object': b['payload']['weibo']['created_at'] = {'headers': 'synthetic'}
        # These two modifications are reapplied below after legitimate member hashing.
    bad = altered(tmp_path, evidence, mutate)
    if change in ('extra_hash_key', 'missing_hash_key'):
        def hashes(m, p, rows, data):
            if change == 'extra_hash_key': m['sha256']['private.json'] = '0'*64
            else: m['sha256'].pop('README.md')
        bad = altered(tmp_path, bad, hashes, rehash=False)
    with pytest.raises(ValueError): pkg.verify(original, bad)


def test_member_hash_mismatch(tmp_path, monkeypatch):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    def mutate(m, p, rows, data): p[0]['frozen_body_chars'] += 1
    bad = altered(tmp_path, evidence, mutate, rehash=False)
    with pytest.raises(ValueError, match='SHA256'): pkg.verify(original, bad)


@pytest.mark.parametrize('name', [pkg.PREFIX + 'unexpected.txt', pkg.PREFIX + '../private.json',
                                  '/absolute.json', 'C:/private.json'])
def test_extra_or_traversal_zip_entry_rejected(tmp_path, monkeypatch, name):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    with zipfile.ZipFile(evidence, 'a') as archive: archive.writestr(name, b'synthetic')
    with pytest.raises(ValueError, match='ZIP entries'): pkg.verify(original, evidence)


def test_duplicate_zip_entry_rejected(tmp_path, monkeypatch):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    with zipfile.ZipFile(evidence, 'a') as archive:
        blob = archive.read(pkg.PREFIX + 'manifest.json')
        with pytest.warns(UserWarning, match='Duplicate'): archive.writestr(pkg.PREFIX + 'manifest.json', blob)
    with pytest.raises(ValueError, match='Duplicate ZIP'): pkg.verify(original, evidence)


def test_zip_symlink_rejected(tmp_path, monkeypatch):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    _, _, _, data = package_data(evidence)
    bad = tmp_path / 'symlink.zip'
    with zipfile.ZipFile(bad, 'x') as archive:
        for name, blob in data.items():
            info = zipfile.ZipInfo(pkg.PREFIX + name)
            if name == 'excerpts.jsonl': info.create_system = 3; info.external_attr = 0o120777 << 16
            archive.writestr(info, blob)
    with pytest.raises(ValueError, match='symlink'): pkg.verify(original, bad)


@pytest.mark.parametrize('blob', [b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":-Infinity}'])
def test_duplicate_keys_and_nonfinite_json_rejected(blob):
    with pytest.raises(ValueError): pkg.json_value(blob)


def test_no_upgrading_same_instant_minute_to_second(tmp_path, monkeypatch):
    original, evidence, _ = packaged(tmp_path, monkeypatch)
    def mutate(m, p, rows, data):
        x = next(e for e in p if e['source_id'] == '2021')  # Instant :00, precision still second.
        old = x['publication_row']; x['publication_row'] = x['body_row']; x['field_origins'] = 'same_raw_row'
        rows[:] = [e for e in rows if e['row_id'] != old]
        next(e for e in rows if e['row_id'] == x['body_row'])['roles'] = ['body', 'published_at']
    bad = altered(tmp_path, evidence, mutate)
    with pytest.raises(ValueError, match='precision'): pkg.verify(original, bad)


def test_exclusive_output_never_overwrites(tmp_path, monkeypatch):
    original, mapping_path, _, _ = staged(tmp_path, monkeypatch, split_count=0)
    output = tmp_path / 'already.zip'; output.write_bytes(b'PRESERVE-EXISTING')
    with pytest.raises(FileExistsError): pkg.pack(original, mapping_path, output)
    assert output.read_bytes() == b'PRESERVE-EXISTING'
    with pytest.raises(FileExistsError): pkg.pack(original, mapping_path, original)
    assert original.read_bytes() == b'SYNTHETIC-CORPUS'
