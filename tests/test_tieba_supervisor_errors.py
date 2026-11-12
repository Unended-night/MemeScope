"""Offline regression: preserve PermissionError evidence without retries or credential text."""
import json
from pathlib import Path
import pytest
from scripts import supervise_tieba_campaign as sup


def failure(root, winerror=32):
    exc=PermissionError(13, 'SECRET_TOKEN https://user:password@example.invalid', str(root/'data/state.json'))
    exc.winerror=winerror
    return exc


def test_codes_relative_location_and_no_exception_text(tmp_path):
    error=failure(tmp_path)
    try:
        raise error
    except PermissionError as exc:
        data=sup.local_error_evidence(exc,tmp_path)
    assert data[0]['errno']==13 and data[0]['winerror']==32
    assert data[0]['filename']==str(Path('data/state.json'))
    assert data[0]['frames'] and all(type(f['line']) is int for f in data[0]['frames'])
    assert 'SECRET_TOKEN' not in json.dumps(data) and 'password' not in json.dumps(data)


@pytest.mark.parametrize('filename', ['https://user:SECRET_TOKEN@example.invalid','../SECRET_TOKEN',None])
def test_external_and_nonabsolute_locations_redacted(tmp_path,filename):
    error=failure(tmp_path); error.filename=filename
    data=sup.local_error_evidence(error,tmp_path)
    assert data[0]['filename'] in (None,'<redacted>')
    assert 'SECRET_TOKEN' not in json.dumps(data)


@pytest.mark.parametrize('value',[True,'32',None])
def test_noninteger_codes_not_misclassified(tmp_path,value):
    error=failure(tmp_path); error.winerror=value
    assert sup.local_error_evidence(error,tmp_path)[0]['winerror'] is None


def test_chained_record_failure_preserves_original(tmp_path):
    try:
        try:
            raise failure(tmp_path,5)
        except PermissionError:
            raise failure(tmp_path,32)
    except PermissionError as exc:
        data=sup.local_error_evidence(exc,tmp_path)
    assert [x['winerror'] for x in data]==[32,5]
    assert all(x['frames'] for x in data)


def test_error_chain_cycle_is_bounded(tmp_path):
    error=failure(tmp_path); error.__context__=error
    assert len(sup.local_error_evidence(error,tmp_path))==1


def test_main_records_error_and_never_launches_or_retries(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(sup,'ROOT',tmp_path)
    calls=[]
    def observe(paths):
        calls.append(paths); raise failure(tmp_path,5)
    def forbidden(*args,**kwargs):
        raise AssertionError('local errors must not launch or retry')
    monkeypatch.setattr(sup,'observe',observe)
    monkeypatch.setattr(sup.subprocess,'Popen',forbidden)
    monkeypatch.setattr(sup.time,'sleep',forbidden)
    assert sup.main([])==2 and len(calls)==1
    status=json.loads((tmp_path/'data/tieba_year'/sup.CAMPAIGN/'supervisor/status.json').read_bytes())
    assert status['reason']=='local_supervisor_error' and status['launches']==0
    assert status['error_evidence'][0]['winerror']==5
    lines=[json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert lines[-1]['error_type']=='PermissionError' and lines[-1]['error_evidence'][0]['winerror']==5
    assert 'SECRET_TOKEN' not in json.dumps(lines)


def test_main_emits_original_when_metadata_record_also_fails(tmp_path,monkeypatch,capsys):
    monkeypatch.setattr(sup,'ROOT',tmp_path)
    def observe(paths): raise failure(tmp_path,5)
    def record(*args,**kwargs): raise failure(tmp_path,32)
    def forbidden(*args,**kwargs): raise AssertionError('must not spawn')
    monkeypatch.setattr(sup,'observe',observe)
    monkeypatch.setattr(sup,'atomic_json',record)
    monkeypatch.setattr(sup.subprocess,'Popen',forbidden)
    assert sup.main([])==2
    result=json.loads(capsys.readouterr().out)
    assert [x['winerror'] for x in result['error_evidence']]==[32,5]
    assert 'SECRET_TOKEN' not in json.dumps(result)
