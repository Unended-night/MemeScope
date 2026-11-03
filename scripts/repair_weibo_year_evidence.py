"""Offline correction of verified empty-result recommendations and right boundaries.
Uses preserved response receipts only. Requires a stopped annual collector.
"""
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend import store
from scripts import run_weibo_year as year


def main():
    import msvcrt
    with (year.FOLDER/'runner.lock').open('r+b') as lock:
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        try:
            state=json.loads(year.STATE.read_text(encoding='utf-8'))
            assert state['status'] in {'paused','interrupted'},state['status']
            assert not state.get('in_flight'),'Finish the in-flight response first'
            receipts=[]
            for path in (year.FOLDER/'responses').glob('*.json'):
                receipts.append(json.loads(path.read_text(encoding='utf-8')))
            latest={};normal_ids=set();recommended_ids=set()
            for receipt in sorted(receipts,key=lambda r:r['observed_at']):
                latest[receipt['task_id']]=receipt
                target=recommended_ids if receipt['result']['no_results'] else normal_ids
                target.update(str(row['id']) for row in receipt['result']['posts'])
            # Probe is a verified normal search observation outside the response queue.
            probe=json.loads((year.ROOT/'artifacts/weibo-year-probe.json').read_text(encoding='utf-8'))
            normal_ids.update(str(row['id']) for row in probe['posts'])
            corrections=[]
            for task in state['tasks']:
                if task['status']!='error' or task['error']!='requested_slice_not_verified' or task['id'] not in latest:
                    continue
                receipt=latest[task['id']];result=receipt['result']
                positions=[year.slice_position(row,task,receipt['observed_at']) for row in result['posts']]
                if result['no_results']:
                    task['status']='visible_end';task['error']=None
                    task['excluded_recommendations']=len(result['posts'])
                    task['posts']=max(0,task['posts']-len(result['posts']))
                    corrections.append({'task_id':task['id'],'keyword':task['keyword'],'action':'confirmed_empty_search_recommendations_excluded'})
                elif positions and all(pos=='right_boundary' for pos in positions) and result['next']:
                    task['status']='pending';task['error']=None
                    task['right_boundary_pages']=task.get('right_boundary_pages',0)+1
                    corrections.append({'task_id':task['id'],'keyword':task['keyword'],'action':'continue_valid_next_after_right_boundary','next_page':task['page']})
            marked=[]
            with store.connect() as con:
                for source_id in recommended_ids-normal_ids:
                    row=con.execute("SELECT id,batch,metadata FROM records WHERE data_mode='real' AND platform='wb' AND kind='post' AND source_id=?",(source_id,)).fetchone()
                    if row and row['batch']==year.CAMPAIGN:
                        metadata=json.loads(row['metadata'])
                        metadata['annual_excluded_reason']='no_result_recommendation'
                        con.execute('UPDATE records SET metadata=? WHERE id=?',(json.dumps(metadata,ensure_ascii=False),row['id']))
                        marked.append(source_id)
            summary={'at':year.now(),'tasks_corrected':corrections,'recommendation_only_posts_excluded':marked,
                     'raw_source_posts_deleted':0,'external_requests':0}
            state['offline_repairs']=state.get('offline_repairs',[])+[summary]
            year.checkpoint(state)
            target=year.ROOT/'artifacts/weibo-year-offline-repair.json'
            target.write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
            print(json.dumps(summary,ensure_ascii=False,indent=2))
        finally:
            lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)


if __name__=='__main__':main()
