"""Create isolated, explicitly synthetic samples for UI exploration."""
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend import store


def seed():
    store.init_db()
    with store.connect() as con:
        if con.execute("SELECT count(*) FROM records WHERE data_mode='demo'").fetchone()[0]:
            print('Demo already seeded; real data is untouched.')
            return
    rng = random.Random(20261023)
    catalog = store.load_catalog()
    end = date.today()
    entries = []
    # Artificial activity patterns: NOT real observations or classifications.
    for idx, item in enumerate(catalog):
        count = 3 + (idx * 13) % 23
        for n in range(count):
            day = end - timedelta(days=rng.randrange(30))
            alias = max(item['aliases'], key=len)
            other = catalog[(idx + 7) % len(catalog)]['aliases'][0]
            text = f'【合成示例，非真实评论】讨论“{alias}”的不同含义。'
            if n % 4 == 0:
                text += f'也比较“{other}”的用法。'
            entries.append(({'id': f'demo-{idx}-{n}', 'kind': 'comment' if n % 3 else 'post', 'text': text,
                             'context': '此记录由程序构造，只用于检验图表和交互；不作为研究或模型评测证据。',
                             'published_at': day.isoformat(), 'likes': rng.randrange(200), 'comments': rng.randrange(15),
                             'shares': rng.randrange(10), 'query': alias}, ''))
    # All synthetic records in one isolated mode even if platform varies.
    platforms = ['bili', 'wb', 'xhs', 'dy']
    summary = []
    for i, platform in enumerate(platforms):
        summary.append(store.import_records(entries[i::4], platform, mode='demo', batch='synthetic-demo-v1'))
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == '__main__':
    seed()
