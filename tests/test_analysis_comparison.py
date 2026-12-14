"""Model settings and comparison transport; all provider calls are mocked."""
import asyncio
import json as jsonlib

import httpx
import pytest
from fastapi.testclient import TestClient

from backend import semantics, store
from backend.main import app


@pytest.fixture()
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(store, 'DB_PATH', tmp_path / 'test.sqlite3')
    monkeypatch.setattr(semantics, 'ENV_PATH', tmp_path / '.env')
    for key in ('LLM_BASE_URL', 'LLM_MODEL', 'LLM_API_KEY'):
        monkeypatch.delenv(key, raising=False)
    with TestClient(app) as client:
        yield client


def provider(monkeypatch, fail_context=False):
    sent = []
    class Client:
        def __init__(self, **kwargs):
            pass
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            pass
        async def post(self, url, json, headers):
            payload = jsonlib.loads(json['messages'][1]['content'])
            sent.append((url, payload, headers))
            if fail_context and payload['context']:
                return httpx.Response(401, text='SECRET-PROVIDER-BODY')
            result = {'overall_label': 'uncertain', 'summary': '模拟传输测试', 'matches': [
                {'index': row['index'], 'label': 'uncertain', 'meaning': '测试词义', 'reason': '测试依据',
                 'evidence': [row['term']]} for row in payload['candidates']]}
            return httpx.Response(200, json={'choices': [{'message': {'content': jsonlib.dumps(result)}}]})
    monkeypatch.setattr(semantics.httpx, 'AsyncClient', Client)
    return sent


def configure(client):
    return client.post('/api/config', json={'base_url': 'https://provider.invalid/v1', 'model': 'test-model', 'api_key': 'test-key'})


def test_compare_requires_config_and_nonempty_context(isolated, monkeypatch):
    sent = provider(monkeypatch)
    assert isolated.post('/api/analyze/compare', json={'text': '人才', 'context': '上下文'}).status_code == 409
    configure(isolated)
    for text, context in [('人才', ''), (' ', '语境'), ('人才', ' ')]:
        assert isolated.post('/api/analyze/compare', json={'text': text, 'context': context}).status_code == 422
    assert not sent


def test_compare_is_same_config_and_candidates_only_context_changes(isolated, monkeypatch):
    configure(isolated)
    sent = provider(monkeypatch)
    response = isolated.post('/api/analyze/compare', json={'text': '你真是个人才', 'context': '他刚刚修好了电脑，朋友真诚称赞。'})
    assert response.status_code == 200
    data = response.json()
    assert [row['id'] for row in data['columns']] == ['sentence', 'context']
    assert all(row['result']['engine'] == 'llm' for row in data['columns'])
    assert all(row['status'] == 'ok' and row['elapsed_ms'] >= 0 for row in data['columns'])
    assert len(sent) == 2
    assert sent[0][0] == sent[1][0] == 'https://provider.invalid/v1/chat/completions'
    left, right = sent[0][1], sent[1][1]
    assert left['text'] == right['text'] == data['text']
    assert left['context'] == '' and right['context'] == data['context']
    assert left['candidates'] == right['candidates']
    assert 'test-key' not in response.text
    with store.connect() as con:
        assert con.execute('SELECT count(*) FROM analysis_runs').fetchone()[0] == 0


def test_compare_retains_partial_failure_without_rules_substitution(isolated, monkeypatch):
    configure(isolated)
    provider(monkeypatch, fail_context=True)
    response = isolated.post('/api/analyze/compare', json={'text': '人才', 'context': '反话'})
    columns = response.json()['columns']
    assert [row['status'] for row in columns] == ['ok', 'error']
    assert 'result' not in columns[1]
    assert 'SECRET-PROVIDER-BODY' not in response.text


def test_connection_test_does_not_save_configuration_or_audit(isolated, monkeypatch):
    sent = provider(monkeypatch)
    response = isolated.post('/api/config/test', json={'base_url': 'https://test.invalid/v1', 'model': 'temporary', 'api_key': 'private-test'})
    assert response.status_code == 200
    assert response.json()['model'] == 'temporary'
    assert not semantics.ENV_PATH.exists()
    assert sent[0][1]['text'] == '伞兵部队正在进行跳伞训练。'
    assert 'private-test' not in response.text
    assert isolated.get('/api/config').json()['has_key'] is False


def test_connection_blank_key_uses_saved_key_and_validates_input(isolated, monkeypatch):
    configure(isolated)
    sent = provider(monkeypatch)
    response = isolated.post('/api/config/test', json={'base_url': 'https://provider.invalid/v1', 'model': 'test-model', 'api_key': ''})
    assert response.status_code == 200
    assert sent[0][2]['Authorization'] == 'Bearer test-key'
    assert isolated.post('/api/config/test', json={'base_url': 'file:///secret', 'model': 'x'}).status_code == 422
    assert len(sent) == 1


@pytest.mark.parametrize('text', [
    '别用唐骂人。你就是个伞兵，没脑子。',
    '伞兵部队正在训练。你就是个伞兵，没脑子。',
])
def test_rule_cues_do_not_leak_between_sentences(text):
    result = semantics.rule_analysis(text)
    matches = [row for row in result['matches'] if row['term'] in {'唐', '伞兵'}]
    assert matches[0]['label'] == 'normal'
    assert matches[-1]['label'] == 'harmful'
    assert result['overall_label'] == 'harmful'


def test_direct_insult_is_not_overridden_by_domain_word_in_context():
    result = semantics.rule_analysis('你就是个伞兵，没脑子。', '他们在讨论军事游戏。')
    assert result['matches'][0]['label'] == 'harmful'


def test_address_change_requires_new_key(isolated, monkeypatch):
    configure(isolated)
    sent = provider(monkeypatch)
    for path in ('/api/config/test', '/api/config'):
        response = isolated.post(path, json={'base_url': 'https://new.invalid/v1', 'model': 'temporary'})
        assert response.status_code == 422
    assert not sent
    assert isolated.get('/api/config').json()['base_url'] == 'https://provider.invalid/v1'


def test_literal_role_with_direct_address():
    assert semantics.rule_analysis('他是个伞兵，正在参加跳伞训练。')['overall_label'] == 'normal'


def test_comparison_freezes_config_before_await(monkeypatch):
    config = {'LLM_BASE_URL': 'https://first.invalid/v1', 'LLM_MODEL': 'first', 'LLM_API_KEY': 'first-key'}
    monkeypatch.setattr(semantics, 'configuration', lambda: dict(config))
    seen = []
    async def fake(text, context, *, config_override):
        seen.append(dict(config_override))
        config['LLM_MODEL'] = 'changed'
        await asyncio.sleep(0)
        return {'engine': 'llm', 'model': config_override['LLM_MODEL']}
    monkeypatch.setattr(semantics, 'model_analysis', fake)
    result = asyncio.run(semantics.compare('人才', '语境'))
    assert result['model'] == 'first'
    assert [row['LLM_MODEL'] for row in seen] == ['first', 'first']
