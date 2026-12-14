"""Transport tests use a fake provider ONLY; no real API success is claimed."""
import json
import pytest
import httpx
from fastapi.testclient import TestClient
from backend import store, semantics, crawler
from backend.main import app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'tests.sqlite3')
    monkeypatch.setattr(semantics, 'ENV_PATH', tmp_path / '.env')
    for k in ['LLM_API_KEY', 'LLM_BASE_URL', 'LLM_MODEL']:
        monkeypatch.delenv(k, raising=False)
    with TestClient(app) as test:
        test.post('/api/config', json={'base_url': 'https://test-provider.invalid/v1', 'model': 'fake-test-only', 'api_key': 'test-secret'})
        yield test


def fake_provider(monkeypatch, response):
    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, url, json, headers):
            assert url == 'https://test-provider.invalid/v1/chat/completions'
            assert headers['Authorization'] == 'Bearer test-secret'
            assert json['messages'][0]['role'] == 'system'
            return response
    monkeypatch.setattr(semantics.httpx, 'AsyncClient', FakeClient)


def output(matches, overall='normal'):
    return {'overall_label': overall, 'summary': '这是模拟传输测试，不是真实模型。', 'matches': matches}


def match(index=0, label='normal'):
    return {'index': index, 'label': label, 'meaning': '正常出生含义。', 'evidence': ['出生于2001年', '并不存在的证据'], 'reason': '原句涉及出生时间。'}


def response(body):
    return httpx.Response(200, json={'choices': [{'message': {'content': json.dumps(body, ensure_ascii=False)}}]})


def test_volcengine_responses_endpoint_uses_responses_payload_and_parses_output(client, monkeypatch):
    import json as jsonlib
    endpoint = 'https://ark.cn-beijing.volces.com/api/v3/responses'
    model = 'deepseek-v4-1-flash-261017'
    configured = client.post('/api/config', json={'base_url': endpoint, 'model': model, 'api_key': 'ark-test-key'})
    assert configured.status_code == 200
    sent = []
    class ResponsesClient:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, json, headers):
            sent.append((url, json, headers))
            assert [item['role'] for item in json['input']] == ['user']
            user = json['input'][0]
            assert user['content'][0]['type'] == 'input_text'
            payload = jsonlib.loads(user['content'][0]['text'])
            result = {'overall_label': 'normal', 'summary': '模拟 Responses API 返回。', 'matches': [
                {'index': item['index'], 'label': 'normal', 'meaning': '正常用法。', 'reason': '模拟依据。', 'evidence': [item['term']]}
                for item in payload['candidates']
            ]}
            return httpx.Response(200, json={'status': 'completed', 'output': [{'type': 'reasoning'}, {
                'type': 'message', 'role': 'assistant', 'content': [{'type': 'output_text', 'text': jsonlib.dumps(result, ensure_ascii=False)}]
            }]})
    monkeypatch.setattr(semantics.httpx, 'AsyncClient', ResponsesClient)
    response = client.post('/api/analyze', json={'text': '你就是个伞兵。', 'context': '这次是游戏语境。'})
    assert response.status_code == 200, response.text
    assert len(sent) == 1
    url, body, headers = sent[0]
    assert url == endpoint
    assert headers['Authorization'] == 'Bearer ark-test-key'
    assert body['model'] == model
    assert body['instructions'] == semantics.SYSTEM_PROMPT
    assert 'messages' not in body and body['max_output_tokens'] == 3000
    assert body['store'] is False
    payload = jsonlib.loads(body['input'][0]['content'][0]['text'])
    assert payload['text'] == '你就是个伞兵。' and payload['context'] == '这次是游戏语境。'
    assert response.json()['model'] == model and response.json()['engine'] == 'llm'
    assert response.json()['summary'] == '模拟 Responses API 返回。'
    assert 'ark-test-key' not in response.text
    test = client.post('/api/config/test', json={'base_url': endpoint, 'model': model})
    assert test.status_code == 200 and test.json()['model'] == model
    assert len(sent) == 2 and sent[1][0] == endpoint


@pytest.mark.parametrize('reply', [
    {'status': 'incomplete', 'output': [{'type': 'message', 'role': 'assistant', 'content': [
        {'type': 'output_text', 'text': json.dumps(output([]))}]}]},
    {'status': 'completed', 'output': [{'type': 'reasoning'}]},
    {'status': 'failed', 'error': {'message': 'PRIVATE-PROVIDER-ERROR'}},
])
def test_ark_invalid_response_is_not_a_result(client, monkeypatch, reply):
    client.post('/api/config', json={'base_url': 'https://ark.cn-beijing.volces.com/api/v3', 'model': 'test', 'api_key': 'fixture'})
    async def respond(self, url, **kwargs):
        assert url == 'https://ark.cn-beijing.volces.com/api/v3/responses'
        return httpx.Response(200, json=reply)
    monkeypatch.setattr(httpx.AsyncClient, 'post', respond)
    result = client.post('/api/analyze', json={'text': '早上好'})
    assert result.status_code == 502 and 'PRIVATE-PROVIDER-ERROR' not in result.text


def test_valid_structured_output_positions_and_evidence(client, monkeypatch):
    fake_provider(monkeypatch, response(output([match(0), match(1)])))
    result = client.post('/api/analyze', json={'text': '😀我出生于2001年，出生地在安徽。', 'mode': 'llm'})
    assert result.status_code == 200, result.text
    body = result.json()
    assert body['model'] == 'fake-test-only' and body['engine'] == 'llm'
    assert body['matches'][0]['start'] == 2  # Python unicode code points, including emoji
    assert all('并不存在的证据' not in m['evidence'] for m in body['matches'])
    assert body['overall_label'] == 'normal'


@pytest.mark.parametrize('bad', [output([]), output([match(0), match(0)]), output([match(7)])])
def test_model_cannot_omit_duplicate_or_add_candidates(client, monkeypatch, bad):
    fake_provider(monkeypatch, response(bad))
    result = client.post('/api/analyze', json={'text': '出生于2001年，出生地在安徽。', 'mode': 'llm'})
    assert result.status_code == 502
    assert 'matches' not in result.json()


def test_provider_failure_not_silently_rules(client, monkeypatch):
    fake_provider(monkeypatch, httpx.Response(401, text='secret-provider-error'))
    result = client.post('/api/analyze', json={'text': '出生', 'mode': 'auto'})
    assert result.status_code == 502
    assert 'secret-provider-error' not in result.text
    assert 'test-secret' not in result.text
    with store.connect() as con:
        assert con.execute('SELECT count(*) FROM analysis_runs').fetchone()[0] == 0


def test_invalid_provider_json_rejected(client, monkeypatch):
    fake_provider(monkeypatch, httpx.Response(200, json={'choices': [{'message': {'content': 'not JSON'}}]}))
    assert client.post('/api/analyze', json={'text': '出生', 'mode': 'llm'}).status_code == 502


def test_label_cannot_hide_harmful_match(client, monkeypatch):
    fake_provider(monkeypatch, response(output([match(0, 'harmful')], overall='normal')))
    result = client.post('/api/analyze', json={'text': '你就是个伞兵。', 'mode': 'llm'})
    assert result.json()['overall_label'] == 'harmful'


def test_crawler_argument_boundaries():
    for platform, keywords, limit in [('fake', '牛马', 1), ('bili', '牛\n马', 1), ('bili', '--help', 1), ('bili', '牛马', 31)]:
        with pytest.raises(ValueError):
            crawler.start_job(platform, keywords, limit)
    assert crawler.get_job('../etc') is None


def test_crawler_uses_safe_argv_and_job_scoped_output(tmp_path, monkeypatch):
    captured = {}
    class FakeProcess:
        pid = 12345
        def wait(self, **kwargs):
            return 0
        def poll(self):
            return 0
    def fake_start(args, **kwargs):
        captured.update(args=args, kwargs=kwargs)
        return FakeProcess()
    class ImmediateThread:
        def __init__(self, target, args, **kwargs):
            self.target, self.args = target, args
        def start(self):
            self.target(*self.args)
    monkeypatch.setattr(crawler, 'ROOT', tmp_path)
    monkeypatch.setattr(crawler, 'JOBS', tmp_path / 'jobs')
    monkeypatch.setattr(crawler, 'status', lambda: {'ready': True})
    monkeypatch.setattr(crawler, '_browser', lambda: r'C:\Program Files\Google\Chrome\Application\chrome.exe')
    monkeypatch.setattr(crawler.subprocess, 'Popen', fake_start)
    monkeypatch.setattr(crawler.threading, 'Thread', ImmediateThread)
    monkeypatch.setattr(crawler, '_preflight', lambda *args: None)
    job = crawler.start_job('wb', '牛马 & echo nothing', 1, risk_acknowledged=True)
    args = captured['args']
    assert captured['kwargs']['shell'] is False
    assert '牛马 & echo nothing' in args  # one argv item, never evaluated as command
    assert args[args.index('--crawler_max_notes_count') + 1] == '1'
    assert args[args.index('--max_concurrency_num') + 1] == '1'
    assert args[args.index('--enable_ip_proxy') + 1] == 'false'
    assert '/output' in args[-1].replace('\\', '/')
    wrapper = (tmp_path / 'jobs' / job['id'] / 'runner.py').read_text(encoding='utf-8')
    assert "config.USER_DATA_DIR = 'memescope_%s_user_data_dir'" in wrapper
    assert 'config.CDP_CONNECT_EXISTING = False' in wrapper
    assert 'config.ENABLE_IP_PROXY = False' in wrapper
    assert 'max_comments=3' in wrapper and "purpose='crawl'" in wrapper
    assert args[args.index('--get_sub_comment') + 1] == 'false'
    # A zero exit from a fake process without guard-state is not verified collection.
    assert crawler.get_job(job['id'])['status'] == 'failed'


def test_heat_uses_record_count_but_frequency_counts_spans(client):
    store.import_records([({'id': 'n1', 'text': '牛马牛马'}, ''), ({'id': 'n2', 'text': '绿茶'}, ''), ({'id': 'n3', 'text': '绿茶'}, '')], 'bili')
    items = store.catalog_with_stats('real')
    cow = next(m for m in items if m['name'] == '牛马')
    tea = next(m for m in items if m['name'] == '绿茶')
    assert cow['stats']['mentions'] == 2 and cow['stats']['matched_records'] == 1
    assert cow['stats']['heat_score'] < tea['stats']['heat_score'] == 100
    assert store.overview('real')['total_mentions'] == 4
    assert sum(c['count'] for c in store.overview('real')['categories']) == 4
