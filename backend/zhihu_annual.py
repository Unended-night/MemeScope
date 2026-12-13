"""Read-only Zhihu annual corpus summary for the data workspace."""
from __future__ import annotations

import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

from . import annual, store
from .read_cache import ProjectionCache, disk_projection

_REPORT_CACHE = ProjectionCache(maxsize=1)


def report():
    key = ('zhihu-annual-v1', annual.START.isoformat(), annual.END.isoformat())
    path = store.ROOT / 'artifacts' / 'read-cache' / 'zhihu-annual.json'
    return _REPORT_CACHE.get(key, store._statistics_signature,
                             lambda: disk_projection(path, key, store._statistics_signature, _build_report))


def _build_report():
    month_slices = annual.months()
    month_by_day = {}
    for month in month_slices:
        current = annual._date(month['start_date'])
        end = annual._date(month['end_date'])
        while current and end and current <= end:
            month_by_day[current] = month['month']
            current = current.fromordinal(current.toordinal() + 1)

    sample_sources: dict[str, set[str]] = defaultdict(set)
    sample_days: set[str] = set()
    item_sources: dict[tuple[str, str], set[str]] = defaultdict(set)
    item_occurrences: Counter[tuple[str, str]] = Counter()
    source_hits: set[tuple[str, str, str, int, int]] = set()
    with store.READ_MATERIALIZATION_LOCK, sqlite3.connect(store.DB_PATH.resolve().as_uri() + '?mode=ro', uri=True, timeout=5) as con:
        # Read each post's metadata once, not once per hit. Both reads share
        # the same SQLite snapshot, including posts without any hits.
        con.execute('BEGIN')
        records = {}
        rows = con.execute('''SELECT id, source_id, published_at, metadata FROM records
                              WHERE data_mode='real' AND platform='zhihu' AND kind='post' ''')
        for record_id, source_id, published_at, metadata in rows:
            day = annual.published_day({'published_at': published_at, 'metadata': metadata})
            month = month_by_day.get(day)
            if month is None:
                continue
            source = source_id or record_id
            sample_sources[month].add(source)
            sample_days.add(day.isoformat())
            records[record_id] = (month, source)

        hits = con.execute('''SELECT h.record_id, h.meme_id, h.start, h.end
                              FROM records r JOIN hits h ON h.record_id=r.id
                              WHERE r.data_mode='real' AND r.platform='zhihu' AND r.kind='post' ''')
        for record_id, meme_id, start, end in hits:
            if record_id not in records:
                continue
            month, source = records[record_id]
            hit = (month, source, meme_id, start, end)
            if hit in source_hits:
                continue
            source_hits.add(hit)
            item_sources[(month, meme_id)].add(source)
            item_occurrences[(month, meme_id)] += 1

    catalog = store.load_catalog()
    months = []
    for month in month_slices:
        key = month['month']
        sample_posts = len(sample_sources[key])
        matched_records = sum(len(sources) for (item_month, _), sources in item_sources.items() if item_month == key)
        occurrences = sum(count for (item_month, _), count in item_occurrences.items() if item_month == key)
        months.append({**month, 'sample_posts': sample_posts,
                       'matched_records': matched_records if sample_posts else None,
                       'occurrences': occurrences if sample_posts else None})

    items = []
    total_matched = set()
    total_occurrences = 0
    for item in catalog:
        monthly = []
        matched_total = set()
        occurrences_total = 0
        for month in month_slices:
            key = month['month']
            sample_posts = len(sample_sources[key])
            matched = item_sources.get((key, item['id']), set())
            occurrences = item_occurrences.get((key, item['id']), 0)
            matched_total.update((key, source) for source in matched)
            occurrences_total += occurrences
            monthly.append({'month': key, 'sample_posts': sample_posts,
                            'matched_records': len(matched) if sample_posts else None,
                            'occurrences': occurrences if sample_posts else None,
                            'per_1000': round(1000 * len(matched) / sample_posts, 3) if sample_posts else None})
        total_matched.update(matched_total)
        total_occurrences += occurrences_total
        annual_posts = sum(len(item_sources.get((month['month'], item['id']), set())) for month in month_slices)
        annual_sample = sum(len(sample_sources[month['month']]) for month in month_slices)
        items.append({'meme_id': item['id'], 'name': item['name'], 'matched_records': annual_posts,
                      'occurrences': occurrences_total,
                      'per_1000': round(1000 * annual_posts / annual_sample, 3) if annual_sample else None,
                      'monthly': monthly})

    sample_posts = sum(len(sources) for sources in sample_sources.values())
    return {'platform': 'zhihu', 'data_mode': 'real', 'start_date': annual.START.isoformat(),
            'end_date': annual.END.isoformat(), 'time_zone': 'Asia/Shanghai',
            'generated_at': datetime.now(annual.SHANGHAI).isoformat(),
            'summary': {'sample_posts': sample_posts, 'days_with_samples': len(sample_days),
                        'matched_records': len(total_matched), 'occurrences': total_occurrences,
                        'catalog_count': len(catalog)},
            'months': months, 'items': items,
            'methodology': '统计年度范围内已入库知乎回答与文章，按源记录去重；匹配数和词形次数来自正式系统命中索引。'}
