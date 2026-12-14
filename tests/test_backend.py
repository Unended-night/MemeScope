import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from backend import semantic_review, store, semantics
from backend.main import app
from test_semantic_review import bundle


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.sqlite3')
    monkeypatch.setattr(semantics, 'ENV_PATH', tmp_path / '.env')
    for key in ['LLM_API_KEY', 'LLM_BASE_URL', 'LLM_MODEL']:
        monkeypatch.delenv(key, raising=False)
    with TestClient(app) as test:
        yield test


def test_catalog_is_actual_workbook(client):
    body = client.get('/api/memes').json()
    assert body['total'] == 150
    assert body['items'][0]['provenance']['file'] == '150个梗.xlsx'
    assert all(m['stats']['heat_score'] is None for m in body['items'])
    assert all('未' in m['source_status'] or '待' in m['source_status'] for m in body['items'])


def test_search_and_filters(client):
    body = client.get('/api/memes', params={'q': '绿茶'}).json()
    assert len(body['items']) >= 2  # source duplicate entries are preserved
    assert client.get('/api/memes', params={'data_mode': 'fake'}).status_code == 422
    assert client.get('/api/memes/unknown').status_code == 404


def test_import_dedup_and_no_fake_dates(client):
    rows = [{'video_id': 'v1', 'title': '喝绿茶', 'desc': '一杯茶汤', 'liked_count': '1.2万', 'create_time': 1720000000},
            {'comment_id': 'c1', 'video_id': 'v1', 'content': '我今天又当牛马了'},
            {'comment_id': 'c2', 'video_id': 'v1', 'content': '我今天又当牛马了'}]
    payload = {'platform': 'bili', 'format': 'json', 'content': json.dumps(rows, ensure_ascii=False)}
    result = client.post('/api/import', json=payload).json()
    assert result['imported_posts'] == 1 and result['imported_comments'] == 2
    assert result['warnings']  # missing creation times not silently imputed
    duplicate = client.post('/api/import', json=payload).json()
    assert duplicate['skipped'] == 3
    assert duplicate['imported_comments'] == 0
    status = client.get('/api/status').json()
    assert status['real_posts'] == 1 and status['real_comments'] == 2
    assert status['demo_comments'] == 0
    overview = client.get('/api/overview').json()
    assert overview['total_mentions'] == 3
    assert len(overview['series']) == 1
    assert '按导入样本中的词形位置统计出现次数' in overview['methodology']
    with store.connect() as con:
        post = con.execute("SELECT * FROM records WHERE kind='post'").fetchone()
        assert post['likes'] == 12000
        assert con.execute("SELECT count(*) FROM records WHERE published_at IS NULL").fetchone()[0] == 2


def test_nested_comments_and_csv(client):
    content = {'posts': [{'id': '1', 'text': '人机交互系统'}], 'comments': [{'id': '2', 'text': '我今天又当牛马了'}]}
    result = client.post('/api/import', json={'platform': 'wb', 'content': json.dumps(content), 'format': 'json'}).json()
    assert result['imported_comments'] == 1
    result = client.post('/api/import', json={'platform': 'bili', 'format': 'csv', 'content': 'comment_id,content\nc3,我今天又当牛马了\n'}).json()
    assert result['imported_comments'] == 1
    assert client.post('/api/import', json={'platform': 'bili', 'format': 'json', 'content': '{broken'}).status_code == 422


def test_modes_are_isolated(client):
    store.import_records([({'id': 'demo1', 'text': '牛马', 'published_at': '2026-10-01'}, '')], 'bili', mode='demo')
    assert client.get('/api/overview').json()['total_mentions'] == 0
    assert client.get('/api/overview?data_mode=demo').json()['total_mentions'] == 1
    assert any(m['stats']['heat_score'] is not None for m in client.get('/api/memes?data_mode=demo').json()['items'])
    assert all(m['stats']['heat_score'] is None for m in client.get('/api/memes').json()['items'])


def test_detail_relations_ignore_new_cooccurrences(client, bundle, monkeypatch):
    monkeypatch.setattr(store, 'CATALOG_PATH', bundle[2])
    monkeypatch.setattr(semantic_review, 'REVIEW_PATH', bundle[3])
    before = client.get('/api/memes/m001').json()
    relation, = before['relations']
    assert relation['status'] == 'accepted' and relation['claim'] == bundle[1]['relations'][0]['claim']
    assert before['review'] == client.get('/api/semantic-review/m001').json()['review']
    rows = [({'comment_id': f'g{i}', 'content': '甲和乙'}, '') for i in range(2)]
    store.import_records(rows, 'bili')
    after = client.get('/api/memes/m001').json()
    assert len(after['examples']) == 2
    assert after['relations'] == before['relations']


def test_semantic_endpoint_unavailable_unknown_and_demo(client, tmp_path, monkeypatch):
    monkeypatch.setattr(semantic_review, 'REVIEW_PATH', tmp_path / 'not-present.json')
    result = client.get('/api/semantic-review/m001')
    assert result.status_code == 200
    assert result.json()['review'] is None
    assert result.json()['review_meta']['status'] == 'unavailable'
    assert client.get('/api/semantic-review/unknown').status_code == 404
    assert client.get('/api/semantic-review/m001?data_mode=fake').status_code == 422
    demo = client.get('/api/semantic-review/m001?data_mode=demo').json()
    assert demo['review'] is None and demo['review_meta']['status'] == 'real_only'
    detail = client.get('/api/memes/m001').json()
    assert detail['review'] is None and detail['relations'] == []
    assert detail['review_meta']['status'] == 'unavailable'


@pytest.mark.parametrize('payload', [{}, {'mode': 'rules'}, {'mode': 'auto'}, {'mode': 'llm'}])
def test_analysis_requires_model_configuration_and_never_falls_back(client, payload):
    response = client.post('/api/analyze', json={'text': '我今天又当牛马了。', **payload})
    assert response.status_code == 409
    assert '配置' in response.json()['detail']
    with store.connect() as con:
        assert con.execute('SELECT count(*) FROM analysis_runs').fetchone()[0] == 0


def test_unicode_offsets_and_overlap():
    matches = store.find_matches('😀你真是个唐完了。')
    assert len(matches) == 1
    m = matches[0]
    assert '😀你真是个唐完了。'[m['start']:m['end']] == '唐完了'
    assert not store.find_matches('manifest')  # man is not matched inside English word


def test_llm_unconfigured_is_not_fake_success(client):
    response = client.post('/api/analyze', json={'text': '唐', 'mode': 'llm'})
    assert response.status_code == 409
    assert '尚未配置' in response.json()['detail']


def test_configuration_hides_key(client):
    response = client.post('/api/config', json={'base_url': 'https://example.com/v1', 'model': 'test-model', 'api_key': 'secret-test'})
    assert response.status_code == 200 and response.json()['configured']
    assert 'secret-test' not in response.text
    assert 'secret-test' not in client.get('/api/config').text
    client.post('/api/config', json={'base_url': 'https://example.com/v1', 'model': 'new-model', 'api_key': ''})
    assert semantics.configuration()['LLM_API_KEY'] == 'secret-test'
    assert client.post('/api/config', json={'base_url': 'file:///etc/passwd', 'model': 'x'}).status_code == 422


def test_security_and_limits(client):
    assert client.post('/api/analyze', json={'text': 'x'}, headers={'Origin': 'https://evil.example'}).status_code == 403
    assert client.post('/api/analyze', content='text', headers={'content-type': 'text/plain'}).status_code == 415
    assert client.post('/api/analyze', json={'text': ' '}).status_code == 422
    assert client.post('/api/analyze', json={'text': 'x' * 3001}).status_code == 422
    assert store.normalize({'text': '<script>alert(1)</script>', 'url': 'javascript:alert(1)'}, 'bili')['url'] == ''


def test_audit_does_not_store_sentence(client, monkeypatch):
    sentence = '我出生于2001年，出生地在安徽。'
    client.post('/api/config', json={'base_url': 'https://example.com/v1', 'model': 'test-model', 'api_key': 'test-key'})
    async def fake_analysis(text, context, **kwargs):
        return {'engine': 'llm', 'model': 'test-model', 'warning': None, 'overall_label': 'normal',
                'summary': '模拟结果', 'matches': []}
    monkeypatch.setattr(semantics, 'model_analysis', fake_analysis)
    response = client.post('/api/analyze', json={'text': sentence})
    assert response.status_code == 200
    with store.connect() as con:
        row = con.execute('SELECT * FROM analysis_runs').fetchone()
        assert sentence not in str(dict(row))
        assert 'matches' in row['result']
