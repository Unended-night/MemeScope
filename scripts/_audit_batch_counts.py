import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend import store
with store.connect() as con:
    rows=[dict(x) for x in con.execute("SELECT batch,COUNT(*) AS n,MIN(collected_at) AS first_seen,MAX(collected_at) AS last_seen FROM records WHERE data_mode='real' AND platform='wb' AND kind='post' GROUP BY batch")]
    print(json.dumps(rows,ensure_ascii=False,indent=2))
    other=[dict(x) for x in con.execute("SELECT source_id,batch,collected_at,substr(text,1,80) AS text,metadata FROM records WHERE data_mode='real' AND platform='wb' AND kind='post' AND batch != 'weibo-year-20251026-20261025' ORDER BY collected_at DESC LIMIT 5")]
    print(json.dumps(other,ensure_ascii=False,indent=2))
