import sqlite3
from backend import store


def test_dataset_holds_one_snapshot_while_collector_commits(tmp_path,monkeypatch):
    monkeypatch.setattr(store,'DATA',tmp_path)
    monkeypatch.setattr(store,'DB_PATH',tmp_path/'snapshot-test.sqlite3')
    store.init_db()
    connect=store.connect
    reader=connect()
    inserted=False

    class ConcurrentRead:
        def __enter__(self):
            reader.__enter__()
            return self
        def __exit__(self,*args):
            return reader.__exit__(*args)
        def execute(self,sql,args=()):
            nonlocal inserted
            if sql.startswith('SELECT h.') and not inserted:
                with sqlite3.connect(store.DB_PATH) as writer:
                    writer.execute("INSERT INTO records(id,platform,kind,source_id,text,collected_at,data_mode) VALUES('new','wb','post','1','人机','2026-10-26','real')")
                    writer.execute("INSERT INTO hits VALUES('new','m001','人机',0,2)")
                inserted=True
            return reader.execute(sql,args)

    monkeypatch.setattr(store,'connect',lambda:ConcurrentRead())
    records,hits=store.dataset('real')
    assert inserted
    assert records=={} and hits==[]
    assert all(hit['record_id'] in records for hit in hits)
    reader.close()
    with sqlite3.connect(store.DB_PATH) as check:
        assert check.execute('SELECT COUNT(*) FROM records').fetchone()[0]==1
        assert check.execute('SELECT COUNT(*) FROM hits').fetchone()[0]==1
