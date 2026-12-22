"""Run with the installed jobradar interpreter; emits a bounded collector envelope."""
import argparse,json,time
from datetime import datetime,timezone
from pathlib import Path
from jobradar.sources import load_sources
from jobradar.adapters.base import load_all,make_client
from jobradar.pipeline.crawl import _enrich

def collect(source,limit=5,budget=45):
 rows=[];started=time.monotonic();status='ok';error=None;pages=[];exhausted=False
 observed_at=datetime.now(timezone.utc).isoformat()
 try:
  if not source.enabled:raise ValueError('Source disabled')
  with make_client() as client:
   adapter=load_all()[source.adapter](source,client)
   adapter._crawl_deadline=started+budget
   request_json=adapter.request_json
   def audited_request(method,url,**kwargs):
    result=request_json(method,url,**kwargs)
    if source.adapter=='feishu_atsx' and url.endswith('/api/v1/search/job/posts'):
     if result.get('code',0) not in (0,'0'):
      raise ValueError('Source returned a business error')
     payload=result.get('data') or {}
     items=payload.get('job_post_list')
     pages.append(dict(offset=(kwargs.get('json') or {}).get('offset'),
       count=payload.get('count'),limit=(kwargs.get('json') or {}).get('limit'),ids=[str(r.get('id')) for r in items] if isinstance(items,list) else None))
    return result
   adapter.request_json=audited_request
   iterator=adapter.fetch_all()
   try:
    for job in iterator:
     _enrich(job)
     now=datetime.now(timezone.utc).isoformat()
     rows.append(dict(job.model_dump(),id=job.id,first_seen=now,last_seen=now))
     if limit is not None and len(rows)>=limit:break
    else:exhausted=True
   finally:iterator.close()
 except Exception as exc:
  status='failed';rows=[];error=type(exc).__name__
 raw_ids=[i for p in pages for i in (p['ids'] or [])]
 totals={p['count'] for p in pages if isinstance(p['count'],int)}
 complete=(status=='ok' and exhausted and source.adapter=='feishu_atsx' and bool(pages)
  and len(totals)==1 and all(p['ids'] is not None and isinstance(p['count'],int) and not isinstance(p['count'],bool) for p in pages)
  and all(p['offset']==sum(q['limit'] for q in pages[:i]) for i,p in enumerate(pages))
  and all(isinstance(p['limit'],int) and p['limit']>0 and len(p['ids'])<=p['limit'] for p in pages)
  and len(raw_ids)==len(set(raw_ids))==next(iter(totals),-1)==len(rows)
  and not source.params.get('keyword') and not source.max_pages
  and time.monotonic()-started < budget)
 scope=source.id+':'+str(source.params.get('base_url',''))+':'+str(source.params.get('website_path','campus'))+':'+','.join(sorted(source.recruit_types))
 return dict(context=dict(run_id='radar-'+observed_at,kind='full' if complete else 'incomplete',scope=scope,status=status),rows=rows,error=error,
  observation=dict(source=source.id,observed_at=observed_at,complete_scope=complete,complete_pages=complete,
   expected_count=len(rows) if complete else None,limit=limit,budget=budget,pages=pages,positive_identity_verified=status=='ok',
   protection_reason=None if complete else 'unverified_or_truncated_or_filtered'))

if __name__=='__main__':
 parser=argparse.ArgumentParser();parser.add_argument('source');parser.add_argument('--output',required=True);parser.add_argument('--limit',type=int,default=5);parser.add_argument('--full',action='store_true');args=parser.parse_args()
 sources=load_sources(Path(args.source))
 if len(sources)!=1 or not 1<=args.limit<=20:parser.error('Exactly one source and 1..20 jobs required')
 result=collect(sources[0],None if args.full else args.limit);Path(args.output).write_text(json.dumps(result,ensure_ascii=False),encoding='utf-8');print(json.dumps(dict(status=result['context']['status'],count=len(result['rows']),error=result['error'])))
