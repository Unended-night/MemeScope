"""Evidence-pinned correction of seven legacy probe bodies; default is read-only.
No fetching, regex-wide cleaning, date/metric/provenance edits, or task changes.
--apply requires the annual collector paused with STOP present and no in-flight page.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend import store
from scripts import run_weibo_year as year

PROBE=year.ROOT/'artifacts/weibo-year-probe.json'
RECEIPT=year.FOLDER/'responses/e897d9d667a543ceb07b23a9d6bd32bd.json'
PROBE_SHA='e6f90a551922076c498b268b9ff7a5a674fcb4dab603024eef74a2f5d171d469'
RECEIPT_SHA='e116f1589b7c2a700dd7e93d18f5e1332d2bb30bf3b1874a486a11dd45010485'
TARGET_IDS=frozenset(('5238831944309478','5238831840496434','5238831827651158',
    '5238831822406795','5238831791997909','5238831701824054','5238831530115901'))
SUFFIX=' 收起d'


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def verified_json(path,expected):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError('Evidence file hash mismatch: '+str(path))
    return json.loads(raw)


def evidence_pairs(old,new):
    result=new['result']
    for value in (old,result):
        if value.get('http_status')!=200 or any(value.get(k) is not False for k in ('challenge','login','no_results')):
            raise ValueError('Evidence response not verified')
    if old['requested_url']!=new['url']:
        raise ValueError('Evidence queries differ')
    before={str(p['id']):p for p in old['posts']}
    after={str(p['id']):p for p in result['posts']}
    if len(before)!=len(old['posts']) or len(after)!=len(result['posts']):
        raise ValueError('Duplicate source identity in evidence')
    pairs={}
    for source_id in sorted(TARGET_IDS):
        a,b=before[source_id],after[source_id]
        if a['text']!=b['text']+SUFFIX or a['date_text']!=b['date_text'] or b.get('truncated') is not False:
            raise ValueError('Evidence is not the exact known control-only difference: '+source_id)
        info=year.publication(b['date_title']) or year.publication(b['date_text'])
        if not info or not info['published_at_utc'] or not b['date_text'].startswith('2025年11月30日 '):
            raise ValueError('Explicit publication date not verified: '+source_id)
        pairs[source_id]={'old_text':a['text'],'clean_text':b['text'],'published_at':info['published_at_utc']}
    return pairs


def plan(con,pairs):
    planned=[]
    for source_id,pair in sorted(pairs.items()):
        rows=con.execute('SELECT * FROM records WHERE data_mode=? AND platform=? AND kind=? AND source_id=?',
                         ('real','wb','post',source_id)).fetchall()
        if len(rows)!=1:raise ValueError('Expected one real source row: '+source_id)
        row=dict(rows[0])
        instant=datetime.fromisoformat(row['published_at'] or '')
        if instant.tzinfo is None or instant!=datetime.fromisoformat(pair['published_at']):
            raise ValueError('Stored publication instant differs: '+source_id)
        if row['text'] not in (pair['old_text'],pair['clean_text']):
            raise ValueError('Stored body changed; do not overwrite: '+source_id)
        planned.append({'before':row,'clean_text':pair['clean_text'],
                        'needs_repair':row['text']==pair['old_text']})
    return planned


def save_new(path,payload):
    # A verified before-image is flushed before committing the DB transaction.
    with path.open('x',encoding='utf-8') as handle:
        json.dump(payload,handle,ensure_ascii=False,indent=2)
        handle.flush();os.fsync(handle.fileno())


def repair(con,pairs,catalog,backup_path):
    con.execute('BEGIN IMMEDIATE')
    try:
        planned=plan(con,pairs)
        changed=[item for item in planned if item['needs_repair']]
        if changed:
            before_hits={item['before']['id']:[list(r) for r in con.execute(
                'SELECT * FROM hits WHERE record_id=?',(item['before']['id'],))] for item in changed}
            save_new(backup_path,{'created_at':year.now(),'probe_sha256':PROBE_SHA,'receipt_sha256':RECEIPT_SHA,
                'before_records':[item['before'] for item in changed],'before_hits':before_hits,
                'expected_after_text_sha256':{item['before']['source_id']:digest(item['clean_text']) for item in changed}})
        for item in changed:
            before=item['before'];ident=before['id'];text=item['clean_text']
            con.execute('UPDATE records SET text=? WHERE id=?',(text,ident))
            con.execute('DELETE FROM hits WHERE record_id=?',(ident,))
            for hit in store.find_matches(text,catalog):
                con.execute('INSERT OR IGNORE INTO hits VALUES (?,?,?,?,?)',
                    (ident,hit['meme_id'],hit['term'],hit['start'],hit['end']))
            after=dict(con.execute('SELECT * FROM records WHERE id=?',(ident,)).fetchone())
            if after!={**before,'text':text}:raise ValueError('Unexpected non-text change')
        con.commit()
    except BaseException:
        con.rollback();raise
    return {'changed_source_ids':[item['before']['source_id'] for item in changed],
            'already_clean':len(planned)-len(changed),'backup':str(backup_path) if changed else None,
            'only_text_and_derived_hits_changed':True,'external_requests':0}


@contextmanager
def maintenance_lock():
    import msvcrt
    with (year.FOLDER/'runner.lock').open('r+b') as handle:
        handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        try:
            state=json.loads(year.STATE.read_text(encoding='utf-8'))
            if state.get('status')!='paused' or state.get('in_flight') or not (year.FOLDER/'STOP').is_file():
                raise ValueError('Pause the collector with STOP and finish its in-flight receipt first')
            yield
        finally:
            handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)


def connect(mode):
    con=sqlite3.connect(store.DB_PATH.resolve().as_uri()+'?mode='+mode,uri=True,timeout=30)
    con.row_factory=sqlite3.Row
    return con


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    pairs=evidence_pairs(verified_json(PROBE,PROBE_SHA),verified_json(RECEIPT,RECEIPT_SHA))
    if not args.apply:
        con=connect('ro')
        try:
            con.execute('BEGIN');planned=plan(con,pairs)
            report={'mode':'dry-run','needs_repair':[i['before']['source_id'] for i in planned if i['needs_repair']],
                    'already_clean':sum(not i['needs_repair'] for i in planned),'external_requests':0}
        finally:con.close()
    else:
        with maintenance_lock():
            folder=year.ROOT/'artifacts/weibo-year-probe-text-repair';folder.mkdir(exist_ok=True)
            token=datetime.now(year.TZ).strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:8]
            con=connect('rw')
            try:report=repair(con,pairs,store.load_catalog(),folder/(token+'-before.json'))
            finally:con.close()
            report.update({'mode':'applied','completed_at':year.now(),'report_path':str(folder/(token+'-result.json'))})
            save_new(folder/(token+'-result.json'),report)
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
