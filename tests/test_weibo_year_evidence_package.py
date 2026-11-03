"""Pure proof validation and TEMP-only portable packaging tests."""
import copy
from datetime import datetime
import json
from pathlib import Path
import zipfile

import pytest

from scripts import package_weibo_year_evidence as pkg
from scripts.audit_weibo_year_traceability import trace

NAME = 'data/weibo_year/responses/' + 'a' * 32 + '.json'
CUTOFF = '2026-10-26T01:00:00+08:00'


def fixture():
    posts = [{'source_id': '1001', 'text': '原始正文\u2028同一帖', 'published_date_shanghai': '2026-06-05', 'current_campaign': True}]
    payload = {'url': 'https://s.weibo.com/weibo?q=test&timescope=custom:2026-06-01-0:2026-07-01-0',
        'observed_at': '2026-10-26T00:30:00+08:00', 'result': {'http_status': 200, 'challenge': False,
        'login': False, 'no_results': False, 'posts': [{'id': '1001', 'text': posts[0]['text'],
        'date_title': '2026-06-05 12:00', 'date_text': ''}]}}
    blob = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    proof = trace(posts, [(NAME, blob)], datetime.fromisoformat(CUTOFF))
    return posts, payload, blob, proof


def test_verified_final_scope_survives_exact_portable_proof():
    posts, payload, _, _ = fixture()
    payload['url'] += '&typeall=1&suball=1'
    payload['result'].update(final_url=payload['url']+'&page=1', final_scope_verified=True)
    blob = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    proof = trace(posts, [(NAME, blob)], datetime.fromisoformat(CUTOFF))
    assert pkg.check_proof(posts, proof, lambda name: blob) == {NAME: blob}


@pytest.mark.parametrize('change', ['missing_url', 'missing_flag', 'false_flag', 'numeric_flag', 'changed_query', 'changed_page', 'unknown_token', 'credentials', 'not_string'])
def test_new_final_scope_fields_fail_closed(change):
    _, payload, _, _ = fixture()
    payload['url'] += '&typeall=1&suball=1'
    result = payload['result']
    result.update(final_url=payload['url'], final_scope_verified=True)
    if change == 'missing_url': result.pop('final_url')
    if change == 'missing_flag': result.pop('final_scope_verified')
    if change == 'false_flag': result['final_scope_verified'] = False
    if change == 'numeric_flag': result['final_scope_verified'] = 1
    if change == 'changed_query': result['final_url'] = payload['url'].replace('q=test', 'q=other')
    if change == 'changed_page': result['final_url'] += '&page=2'
    if change == 'unknown_token': result['final_url'] += '&token=synthetic'
    if change == 'credentials': result['final_url'] = payload['url'].replace('https://', 'https://user:synthetic@')
    if change == 'not_string': result['final_url'] = 7
    with pytest.raises(ValueError, match='Final search scope'):
        pkg.safe_receipt(payload)


def test_exact_proof_and_input_unchanged():
    posts, _, blob, proof = fixture()
    before = copy.deepcopy((posts, proof))
    assert pkg.check_proof(posts, proof, lambda name: blob) == {NAME: blob}
    assert (posts, proof) == before


@pytest.mark.parametrize('name', ['../secret.json', '/data/weibo_year/responses/'+'a'*32+'.json',
    'data/weibo_year/../secret.json', 'data/weibo_year/responses/cookies.json',
    'C:/data/weibo_year/responses/'+'a'*32+'.json'])
def test_no_arbitrary_file_loading(name):
    posts, _, _, proof = fixture(); proof['evidence'][0]['receipt'] = name
    def forbidden(_):
        pytest.fail('Forbidden path reached loader')
    with pytest.raises(ValueError, match='allowed'):
        pkg.check_proof(posts, proof, forbidden)


@pytest.mark.parametrize('change', ['body', 'date', 'future', 'cookie_field', 'headers_field'])
def test_rehashed_semantic_or_unsafe_tampering_is_rejected(change):
    posts, payload, _, proof = fixture()
    if change == 'body': payload['result']['posts'][0]['text'] = '篡改正文'
    if change == 'date': payload['result']['posts'][0]['date_title'] = '2026-06-06 12:00'
    if change == 'future': payload['observed_at'] = '2026-10-26T01:01:00+08:00'
    if change == 'cookie_field': payload['cookies'] = 'SYNTHETIC-NOT-A-SECRET'
    if change == 'headers_field': payload['result']['headers'] = {'extra': 'synthetic'}
    blob = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    proof['evidence'][0]['receipt_sha256'] = pkg.sha(blob)
    with pytest.raises(ValueError): pkg.check_proof(posts, proof, lambda name: blob)


@pytest.mark.parametrize('change', ['duplicate', 'missing', 'wrong_status', 'wrong_summary', 'wrong_hash',
                                  'wrong_observed_at', 'wrong_length', 'wrong_other_count', 'wrong_body_counts'])
def test_proof_cardinality_and_claims_are_checked(change):
    posts, _, blob, proof = fixture()
    if change == 'duplicate': proof['evidence'] *= 2
    if change == 'missing': proof['evidence'] = []
    if change == 'wrong_status': proof['evidence'][0]['status'] = 'different_body'
    if change == 'wrong_summary': proof['traced_source_and_day'] = 0
    if change == 'wrong_hash': proof['evidence'][0]['receipt_sha256'] = '0'*64
    if change == 'wrong_observed_at': proof['evidence'][0]['observed_at'] = '2026-10-26T00:00:00+08:00'
    if change == 'wrong_length': proof['evidence'][0]['receipt_body_characters'] += 1
    if change == 'wrong_other_count': proof['other_real_posts_not_audited'] += 1
    if change == 'wrong_body_counts': proof['body_status_counts']['exact_body'] += 1
    with pytest.raises(ValueError): pkg.check_proof(posts, proof, lambda name: blob)


def packaged(tmp_path, monkeypatch):
    posts, _, blob, proof = fixture()
    # Stub only the separately tested original-corpus validator; all evidence ZIP
    # writing, hashing, loading, body/date checking here is real and TEMP-only.
    original = tmp_path / 'frozen.zip'; original.write_bytes(b'SYNTHETIC-CORPUS')
    digest = pkg.sha(original.read_bytes())
    proof['source_bundle_sha256'] = digest
    trace_path = tmp_path / 'trace.json'; trace_path.write_text(json.dumps(proof), encoding='utf-8')
    receipt_path = tmp_path / NAME; receipt_path.parent.mkdir(parents=True); receipt_path.write_bytes(blob)
    monkeypatch.setattr(pkg, 'ROOT', tmp_path)
    monkeypatch.setattr(pkg, 'corpus', lambda path: (posts, {'generated_at': CUTOFF}, digest))
    return original, pkg.pack(original, trace_path)


def test_portable_verifier_needs_no_original_receipt_directory(tmp_path, monkeypatch):
    original, evidence = packaged(tmp_path, monkeypatch)
    monkeypatch.setattr(pkg, 'ROOT', tmp_path / 'unavailable-source-directory')
    result = pkg.verify(original, evidence)
    assert result['campaign_posts_verified'] == result['receipt_files_verified'] == 1
    assert result['all_bodies_exact'] and result['all_publication_days_match']
    assert not result['source_url_availability_checked']


def test_unhashed_zip_entries_rejected(tmp_path, monkeypatch):
    original, evidence = packaged(tmp_path, monkeypatch)
    with zipfile.ZipFile(evidence, 'a') as archive:
        archive.writestr('evidence/unexpected.txt', 'synthetic')
    with pytest.raises(ValueError, match='Unhashed'):
        pkg.verify(original, evidence)


def test_duplicate_zip_entry_rejected(tmp_path, monkeypatch):
    original, evidence = packaged(tmp_path, monkeypatch)
    with zipfile.ZipFile(evidence, 'a') as archive:
        content = archive.read('evidence/manifest.json')
        with pytest.warns(UserWarning, match='Duplicate'):
            archive.writestr('evidence/manifest.json', content)
    with pytest.raises(ValueError, match='duplicate'):
        pkg.verify(original, evidence)
