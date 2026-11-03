"""Synthetic TEMP-only tests for evidence-gated legacy body repair."""
import copy
from datetime import datetime
import json
import sqlite3
import sys
import pytest
from backend import store
from scripts import repair_weibo_probe_text as repair


@pytest.fixture
def offline(tmp_path,monkeypatch):
    monkeypatch.setattr(store,'DATA',tmp_path)
    monkeypatch.setattr(store,'DB_PATH',tmp_path/'test.sqlite3')
    monkeypatch.setattr(repair.year,'FOLDER',tmp_path)
    monkeypatch.setattr(repair.year,'STATE',tmp_path/'state.json')
    store.init_db()
    catalog=[{'id':'fixture','name':'人机','aliases':['人机']}]
    pairs={}
    for number,source_id in enumerate(sorted(repair.TARGET_IDS)):
        clean=f'人机 synthetic fixture {number}'
        pairs[source_id]={'old_text':clean+repair.SUFFIX,'clean_text':clean,'published_at':'2025-11-30T15:58:00+00:00'}
        with store.connect() as con:
            con.execute('INSERT INTO records (id,platform,kind,source_id,text,published_at,collected_at,data_mode,metadata,likes,batch) VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                (source_id,'wb','post',source_id,clean+repair.SUFFIX,'2025-11-30T15:58:00+00:00','2026-10-26T01:00:00+08:00','real','{"keep":"original"}',9,'native-original'))
            con.execute('INSERT INTO hits VALUES (?,?,?,?,?)',(source_id,'fixture','人机',0,2))
    return pairs,catalog,tmp_path/'before.json'


def all_rows(con):
    return [dict(r) for r in con.execute('SELECT * FROM records ORDER BY id')]


def test_dry_plan_does_not_write_and_apply_is_exact_and_idempotent(offline):
    pairs,catalog,backup=offline
    con=repair.connect('ro');before=all_rows(con)
    assert len([p for p in repair.plan(con,pairs) if p['needs_repair']])==7
    assert not backup.exists();assert all_rows(con)==before;con.close()
    con=repair.connect('rw')
    result=repair.repair(con,pairs,catalog,backup)
    assert len(result['changed_source_ids'])==7
    after=all_rows(con)
    for a,b in zip(before,after):assert b=={**a,'text':pairs[a['source_id']]['clean_text']}
    saved=json.loads(backup.read_text(encoding='utf-8'))
    assert saved['before_records']==before
    assert len(saved['before_hits'])==7
    assert con.execute('SELECT COUNT(*) FROM hits').fetchone()[0]==7
    second=repair.repair(con,pairs,catalog,backup.with_name('unused.json'))
    assert not second['changed_source_ids'] and second['already_clean']==7
    assert not backup.with_name('unused.json').exists();con.close()


@pytest.mark.parametrize('field,value',[('text','richer independent body'),('published_at','2025-11-29T15:58:00+00:00'),('published_at','2025-11-30T15:58:00'),('data_mode','demo')])
def test_unexpected_current_row_aborts_entire_transaction(offline,field,value):
    pairs,catalog,backup=offline;con=repair.connect('rw')
    con.execute(f'UPDATE records SET {field}=? WHERE id=?',(value,sorted(pairs)[-1]));con.commit()
    before=all_rows(con)
    with pytest.raises(ValueError):repair.repair(con,pairs,catalog,backup)
    assert all_rows(con)==before and not backup.exists();con.close()


def test_backup_failure_prevents_any_database_change(offline,monkeypatch):
    pairs,catalog,backup=offline;con=repair.connect('rw');before=all_rows(con)
    def fail(*args):raise OSError('backup unavailable')
    monkeypatch.setattr(repair,'save_new',fail)
    with pytest.raises(OSError):repair.repair(con,pairs,catalog,backup)
    assert all_rows(con)==before;con.close()


def test_hit_rebuild_failure_rolls_back_all_text_and_hits(offline,monkeypatch):
    pairs,catalog,backup=offline;con=repair.connect('rw');before=all_rows(con)
    hits=[tuple(r) for r in con.execute('SELECT * FROM hits ORDER BY record_id')]
    def fail(*args):raise RuntimeError('failed derived index')
    monkeypatch.setattr(store,'find_matches',fail)
    with pytest.raises(RuntimeError):repair.repair(con,pairs,catalog,backup)
    assert all_rows(con)==before
    assert [tuple(r) for r in con.execute('SELECT * FROM hits ORDER BY record_id')]==hits
    assert backup.exists();con.close()


def evidence():
    posts=[{'id':sid,'text':'人机 test '+sid,'date_text':'2025年11月30日 23:58','date_title':'','truncated':False} for sid in sorted(repair.TARGET_IDS)]
    flags={'http_status':200,'challenge':False,'login':False,'no_results':False}
    new={'url':'https://example.invalid/fixture','result':{**flags,'posts':copy.deepcopy(posts)}}
    old={**flags,'requested_url':new['url'],'posts':posts}
    for p in old['posts']:p['text']+=repair.SUFFIX
    return old,new


def test_exact_evidence_and_hash_gates(tmp_path):
    old,new=evidence();assert set(repair.evidence_pairs(old,new))==repair.TARGET_IDS
    file=tmp_path/'evidence.json';text=json.dumps(new);file.write_text(text,encoding='utf-8')
    assert repair.verified_json(file,repair.digest(text))==new
    with pytest.raises(ValueError,match='hash mismatch'):repair.verified_json(file,'0'*64)


@pytest.mark.parametrize('change',['changed_body','wrong_date','truncated','challenge','duplicate','different_url'])
def test_any_unproven_evidence_change_is_rejected(change):
    old,new=evidence();post=new['result']['posts'][0]
    if change=='changed_body':post['text']+=' do not guess'
    elif change=='wrong_date':post['date_text']='2025年11月29日 23:58'
    elif change=='truncated':post['truncated']=True
    elif change=='challenge':new['result']['challenge']=True
    elif change=='duplicate':new['result']['posts'].append(copy.deepcopy(post))
    else:new['url']+='different'
    with pytest.raises(ValueError):repair.evidence_pairs(old,new)


@pytest.mark.skipif(sys.platform!='win32',reason='Windows maintenance lock')
@pytest.mark.parametrize('status,in_flight,stop',[('running',None,True),('paused',{'attempt_id':'fixture'},True),('paused',None,False),('needs_verification',None,True)])
def test_maintenance_requires_clean_paused_state(offline,status,in_flight,stop):
    folder=repair.year.FOLDER
    (folder/'runner.lock').write_bytes(b'0')
    repair.year.STATE.write_text(json.dumps({'status':status,'in_flight':in_flight}),encoding='utf-8')
    if stop:(folder/'STOP').write_text('offline fixture',encoding='utf-8')
    with pytest.raises(ValueError):
        with repair.maintenance_lock():pytest.fail('Unsafe state entered maintenance')
