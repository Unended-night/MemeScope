import json
import pytest
from scripts.validate_weibo_year_export import jsonl_records


@pytest.mark.parametrize('separator',['\u0085','\u2028','\u2029'])
def test_jsonl_preserves_legal_unicode_separators_in_source_text(separator):
    rows=[{'source_id':'1','text':f'人机{separator}真实正文'}, {'source_id':'2','text':'正常\n转义换行'}]
    blob=b'\n'.join(json.dumps(row,ensure_ascii=False).encode('utf-8') for row in rows)+b'\n'
    assert jsonl_records(blob)==rows


def test_jsonl_accepts_crlf_without_changing_records():
    assert jsonl_records(b'{"a":1}\r\n{"a":2}\r\n')==[{'a':1},{'a':2}]
