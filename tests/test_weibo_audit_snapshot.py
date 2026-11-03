"""Auditing a running collector must not mix two DB read snapshots."""
import json
from scripts import verify_weibo_year as audit


def test_audit_freezes_report_and_provenance_on_one_read_snapshot(tmp_path,monkeypatch):
    root=tmp_path; (root/'artifacts').mkdir()
    state={'keywords':[{'keyword':'人机'}],'tasks':[{'keyword':'人机','pages':1,'status':'pending'}],
           'request_count':1,'status':'running','updated_at':'2026-10-26T02:00:00+08:00','in_flight':None}
    state_path=root/'state.json';state_path.write_text(json.dumps(state),encoding='utf-8')
    monkeypatch.setattr(audit,'ROOT',root);monkeypatch.setattr(audit,'STATE',state_path)
    db=[{'source_id':'123','text':'人机','published_at':'2026-01-05T12:00:00+00:00',
         'metadata':'{}','batch':audit.CAMPAIGN,'url':'https://m.weibo.cn/detail/123'}]
    commands=[]
    class Connection:
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def execute(self,sql):
            commands.append(sql)
            if sql.startswith('SELECT *'):return list(db)
            return self
        def fetchone(self):return (0,)
    monkeypatch.setattr(audit.store,'connect',Connection)
    monkeypatch.setattr(audit.store,'load_catalog',lambda:[{'aliases':['人机'],'id':'m001'}])
    def forbidden():raise AssertionError('A second live snapshot must not be used')
    monkeypatch.setattr(audit.annual,'_rows',forbidden)
    state_reads=[]
    def read_state():
        state_reads.append(True)
        assert len(state_reads)==1
        return state,None
    monkeypatch.setattr(audit.annual,'_state',read_state)
    def report():
        rows=audit.annual._rows()
        assert audit.annual._state() is not None
        # Simulate a concurrent importer committing after the audit's SELECT.
        db.append({'source_id':'would_fail_provenance_if_reread'})
        return {'generated_at':'2026-10-26T02:00:01+08:00','catalog_count':150,
                'items':[{'id':'m001','name':'人机','matched_posts':1}],
                'summary':{'sample_posts':len(rows),'current_campaign_posts':len(rows),
                           'other_real_posts':0,'months_with_samples':1,'days_with_samples':1}}
    monkeypatch.setattr(audit.annual,'report',report)
    audit.main()
    result=json.loads((root/'artifacts/weibo-year-audit.json').read_text(encoding='utf-8'))
    assert result['annual_sample_posts']==result['campaign_observed_posts']==1
    assert result['other_annual_posts']==0 and not result['issues']
    assert commands[0]=='BEGIN'
    assert audit.annual._rows is forbidden and audit.annual._state is read_state
    assert len(state_reads)==1
