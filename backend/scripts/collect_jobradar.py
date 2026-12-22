"""Explicit manual bridge; production schedules and source SQLite never touched."""
import argparse,json,os,subprocess,tempfile
from pathlib import Path
from packages.storage import Storage
from packages.storage.job_radar import import_rows
from packages.storage.job_ingestion import CollectionContext

def ingest_envelope(storage,envelope, *, lifecycle_apply=False, return_receipt=False):
 from datetime import datetime, timezone
 from packages.storage.job_lifecycle import Observation
 raw = dict(envelope['context'])
 proof = envelope.get('observation', {})
 raw['observation'] = Observation(
  proof.get('source', raw['scope']), raw['scope'], raw['run_id'],
  datetime.fromisoformat(proof['observed_at']) if proof.get('observed_at') else datetime.now(timezone.utc),
  complete_scope=bool(proof.get('complete_scope',False)),
  complete_pages=bool(proof.get('complete_pages',False)),
  filtered=raw['kind'] != 'full', succeeded=raw['status']=='ok',
  expected_count=proof.get('expected_count'),evidence=proof)
 raw["lifecycle_apply"] = lifecycle_apply
 context=CollectionContext(**raw);context.validate()
 from packages.storage.job_ingestion import ingest_jobs
 from packages.storage.job_radar import adapt
 from packages.domain.models import Job
 result=ingest_jobs(storage,[Job(**adapt(row)) for row in envelope['rows']],context)
 return result if return_receipt else result['written']

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--radar-python',required=True);p.add_argument('--source',required=True);p.add_argument('--apply',action='store_true');p.add_argument('--output',required=True);p.add_argument('--full',action='store_true');a=p.parse_args()
 subprocess.run([a.radar_python,str(Path(__file__).with_name('jobradar_collect.py')),a.source,'--output',a.output]+(['--full'] if a.full else []),check=True,timeout=90)
 envelope=json.loads(Path(a.output).read_text(encoding='utf-8'))
 if a.apply:
  url=os.environ['RECRUITOPS_DATABASE_URL']
  # This manual bounded bridge is intentionally restricted to dedicated test databases.
  from sqlalchemy.engine import make_url
  if make_url(url).database != 'recruitops_phase4_test':p.error('Use the isolated recruitops_phase4_test database')
  print('written',ingest_envelope(Storage.from_url(url),envelope))
 else:print('preview only',len(envelope['rows']))
