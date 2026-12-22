"""Optional scheduled JobRadar subprocess bridge; disabled in Settings by default."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
from datetime import datetime, timezone
from uuid import uuid4
import yaml
from scripts.collect_jobradar import ingest_envelope


def collect_configured_sources(storage, *, python, source_paths, runner=subprocess.run):
    if storage is None or not python or not source_paths:
        raise ValueError('JobRadar requires explicit storage, interpreter and source files')
    receipts=[]
    for source_path in source_paths:
        try:
            config=yaml.safe_load(Path(source_path).read_text(encoding='utf-8'))
            if not isinstance(config,dict) or not config.get('id') or 'sources' in config:
                raise ValueError('Each configured file must declare one stable source ID')
        except (OSError, ValueError, yaml.YAMLError) as exc:
            from packages.storage.job_lifecycle import Observation, observe
            source='invalid-config:'+hashlib.sha256(str(Path(source_path).resolve()).encode()).hexdigest()
            receipts.append({'written':0,'lifecycle':observe(storage,Observation(
                source,source,uuid4().hex,datetime.now(timezone.utc),succeeded=False,
                evidence={'error_type':type(exc).__name__}),[])})
            continue
        if config.get('enabled',True) is False:
            receipts.append({'source':config['id'],'status':'disabled'})
            continue
        stamp=datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory(prefix='recruitops-radar-') as tmp:
            output=Path(tmp)/'observation.json'
            command=[python,str(Path(__file__).resolve().parents[2]/'scripts/jobradar_collect.py'),
                str(Path(source_path).resolve()),'--full','--output',str(output)]
            try:
                runner(command,check=True,timeout=90,capture_output=True,text=True)
                envelope=json.loads(output.read_text(encoding='utf-8'))
                if (not isinstance(envelope,dict)
                        or envelope.get('observation',{}).get('source') != config['id']
                        or not isinstance(envelope.get('rows'),list)):
                    raise ValueError('Collector envelope source mismatch or invalid structure')
                # Validate before any database write; malformed one-source output
                # must not abort remaining configured sources.
                from packages.storage.job_radar import adapt
                from packages.domain.models import Job
                from packages.storage.job_ingestion import CollectionContext
                CollectionContext(**envelope['context']).validate()
                datetime.fromisoformat(envelope['observation']['observed_at'])
                for row in envelope['rows']:
                    Job(**adapt(row))
            except (subprocess.SubprocessError,OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
                envelope={'context':{'run_id':'radar-failed-'+uuid4().hex,'kind':'incomplete',
                    'scope':config['id']+':process','status':'failed'},'rows':[],
                    'observation':{'source':config['id'],'observed_at':stamp,
                    'complete_scope':False,'complete_pages':False,'error_type':type(exc).__name__}}
            receipts.append(ingest_envelope(storage,envelope,
                lifecycle_apply=os.environ.get('RECRUITOPS_LIFECYCLE_TEST_APPLY')=='true',
                return_receipt=True))
    return receipts
