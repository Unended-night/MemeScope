"""Validate the immutable annual export without querying or changing the live DB."""
import csv
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile


def jsonl_records(blob):
    # Unicode U+2028/U+2029 are legal inside JSON strings. str.splitlines()
    # incorrectly treats them as record boundaries; JSONL delimiters are LF.
    return [json.loads(line) for line in blob.split(b'\n') if line.strip()]


from collections import Counter


def validate_scope(report, posts, comparisons, scope):
    assert report['cohort']['scope'] == scope, 'Wrong report cohort'
    assert len(posts) == report['summary']['sample_posts'], 'Cohort post count mismatch'
    by_month = Counter(post['published_date_shanghai'][:7] for post in posts)
    current = Counter(post['published_date_shanghai'][:7] for post in posts if post['current_campaign'])
    by_id = {post['source_id']: post for post in posts}
    assert report['summary']['current_campaign_posts'] == sum(current.values())
    assert report['summary']['other_real_posts'] == len(posts) - sum(current.values())
    assert len(report['items']) == 150 and len(comparisons) == 1950
    csv_rows = {(row['meme_id'], row['month']): row for row in comparisons}
    assert len(csv_rows) == 1950
    for month in report['months']:
        name = month['month']
        assert month['sample_posts'] == (by_month[name] or None), 'Monthly denominator mismatch'
        assert month['current_campaign_posts'] == current[name]
        assert month['other_real_posts'] == by_month[name] - current[name]
    for item in report['items']:
        for example in item['examples']:
            assert example['source_id'] in by_id, 'Example outside selected cohort'
            assert example['current_campaign'] == by_id[example['source_id']]['current_campaign']
        assert len(item['monthly']) == 13
        for month in item['monthly']:
            n = by_month[month['month']]
            assert month['sample_posts'] == n
            count = month['matched_posts']
            assert count is None if not n else isinstance(count, int) and 0 <= count <= n
            assert month['per_1000'] == (round(1000 * count / n, 3) if n else None)
            csv_row = csv_rows[item['id'], month['month']]
            for key in ('sample_posts', 'matched_posts', 'occurrences', 'per_1000'):
                assert csv_row[key] == ('' if month[key] is None else str(month[key])), 'CSV/report mismatch'
            assert csv_row['annual_matched_posts'] == ('' if item['matched_posts'] is None else str(item['matched_posts']))
            assert csv_row['annual_occurrences'] == ('' if item['occurrences'] is None else str(item['occurrences']))
        assert item['matched_posts'] == (sum(month['matched_posts'] or 0 for month in item['monthly']) if posts else None)


def validate(path):
    with zipfile.ZipFile(path) as archive:
        assert archive.testzip() is None,'ZIP CRC mismatch'
        def get(name):return archive.read('weibo-year/'+name)
        manifest=json.loads(get('manifest.json'))
        for name,expected in manifest['sha256'].items():
            assert hashlib.sha256(get(name)).hexdigest()==expected,name
        report=json.loads(get('annual-report.json'))
        posts=jsonl_records(get('posts.jsonl'))
        comparisons=list(csv.DictReader(io.StringIO(get('monthly-comparison.csv').decode('utf-8-sig'))))
        coverage=list(csv.DictReader(io.StringIO(get('query-month-coverage.csv').decode('utf-8-sig'))))
        assert len(posts)==report['summary']['sample_posts']==manifest['summary']['sample_posts']
        assert len({post['source_id'] for post in posts})==len(posts)
        assert all(post['data_mode']=='real' and post['platform']=='wb' and post['kind']=='post' for post in posts)
        assert all(report['start_date']<=post['published_date_shanghai']<=report['end_date'] for post in posts)
        assert len(report['items'])==150 and len(comparisons)==1950
        assert len({row['meme_id'] for row in comparisons})==150
        assert len(coverage)==report['summary']['keyword_months']==1859
        assert manifest['window_complete'] is False and manifest['global_frequency'] is None
        campaign_posts = None
        if 'cohort' in report or 'campaign_summary' in manifest:
            assert {'campaign-annual-report.json', 'campaign-monthly-comparison.csv'} <= manifest['sha256'].keys()
            campaign_report = json.loads(get('campaign-annual-report.json'))
            campaign_comparisons = list(csv.DictReader(io.StringIO(get('campaign-monthly-comparison.csv').decode('utf-8-sig'))))
            assert all(type(post['current_campaign']) is bool for post in posts)
            campaign_posts = [post for post in posts if post['current_campaign']]
            info = report['cohort']
            assert info['all_sample_posts'] == len(posts) and info['current_campaign_posts'] == len(campaign_posts)
            assert info['other_real_posts'] == len(posts) - len(campaign_posts)
            assert campaign_report['cohort'] == info | {'scope': 'campaign'}
            assert manifest['cohort'] == info and manifest['campaign_summary'] == campaign_report['summary']
            assert manifest['campaign_monthly_comparison_rows'] == 1950
            for key in ('coverage', 'campaign', 'dates', 'start_date', 'end_date'):
                assert report[key] == campaign_report[key], 'Cohorts use different frozen state/calendar'
            assert [item['id'] for item in report['items']] == [item['id'] for item in campaign_report['items']]
            validate_scope(report, posts, comparisons, 'all')
            validate_scope(campaign_report, campaign_posts, campaign_comparisons, 'campaign')
        summary={'bundle':str(path),'posts':len(posts),'definitions':150,'definitions_with_samples':sum(item['matched_posts']>0 for item in report['items']),
                 'monthly_rows':len(comparisons),'coverage_cells':len(coverage),'sha256_verified':len(manifest['sha256']),'crc_valid':True,'source_ids_unique':True,
                 'generated_at':manifest['generated_at'],'days_with_samples':report['summary']['days_with_samples'],'requested_keyword_months':report['summary']['requested_keyword_months'],
                 'without_samples':[item['name'] for item in report['items'] if not item['matched_posts']]}
        if campaign_posts is not None:
            summary['campaign_posts'] = len(campaign_posts)
            summary['cohort_monthly_rows_verified'] = 3900
        print(json.dumps(summary,ensure_ascii=False,indent=2))
        return summary


if __name__=='__main__':validate(Path(sys.argv[1]).resolve())
