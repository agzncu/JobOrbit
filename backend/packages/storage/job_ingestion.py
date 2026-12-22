"""Collector boundary. No missing-job reconciliation or model calls."""
from dataclasses import dataclass, asdict
from hashlib import sha256
from sqlalchemy import select
from packages.domain.models import Job
from packages.storage.models import JobSnapshot, CompanySnapshot
from packages.storage.sync import upsert_job_snapshot

@dataclass(frozen=True)
class CollectionContext:
    run_id: str
    kind: str  # full, incremental, filtered, incomplete
    scope: str
    status: str = 'ok'
    observation: object = None
    lifecycle_apply: bool = False

    def validate(self):
        if self.kind not in {'full', 'incremental', 'filtered', 'incomplete'}:
            raise ValueError('Unknown collection kind')
        if self.status not in {'ok', 'failed', 'partial'} or not self.run_id or not self.scope:
            raise ValueError('Explicit run, scope and status required')

def ingest_jobs(storage, jobs, context):
    context.validate()
    jobs = list(jobs)
    from datetime import datetime, timezone
    from dataclasses import replace
    from packages.storage.job_lifecycle import Observation
    if context.observation is None:
        source = jobs[0].source if jobs else 'unspecified'
        context = replace(context, observation=Observation(source, context.scope, context.run_id,
            datetime.now(timezone.utc), succeeded=context.status != 'failed', expected_count=len(jobs)))
    if context.observation:
        o = context.observation
        if o.run_id != context.run_id or o.scope != context.scope:
            raise ValueError('Observation and collection context must identify the same batch')
        if context.kind != 'full' or context.status != 'ok':
            context = replace(context, observation=replace(o, complete_scope=False,
                complete_pages=False, filtered=True, succeeded=context.status != 'failed'))
    # Failed batches cannot mutate snapshots. Return receipt even for an empty run.
    serialized_context = asdict(context)
    serialized_context['observation']['observed_at'] = context.observation.observed_at.isoformat()
    receipt = dict(context=serialized_context, received=len(jobs), written=0, missing_jobs_closed=0)
    if context.status == 'failed':
        if context.observation:
            from dataclasses import replace
            from packages.storage.job_lifecycle import observe
            receipt['lifecycle'] = observe(storage, replace(context.observation, succeeded=False), [])
        return receipt
    from packages.internships.classification_storage import load_manual_reviews, persist_classification
    from packages.matching.rules import is_internship
    reviews = load_manual_reviews()
    with storage.write_transaction() as session:
        from packages.storage.job_lifecycle import batches, key, attempts
        from sqlalchemy import text
        from uuid import uuid4
        o = context.observation
        if session.bind.dialect.name == 'postgresql':
            session.execute(text('SELECT pg_advisory_xact_lock(491704029)'))
        bid = key(o.source, o.scope, o.run_id)
        prior = session.execute(select(batches).where(batches.c.id == bid)).first()
        newer = session.execute(select(batches).where(batches.c.source == o.source,
            batches.c.scope == o.scope, batches.c.status.in_(['success','partial']),
            batches.c.observed_at >= o.observed_at.astimezone(timezone.utc).isoformat())).first()
        if prior or newer:
            status = 'duplicate' if prior else 'out_of_order'
            session.execute(attempts.insert().values(id=uuid4().hex,batch_id=bid,
                received_at=datetime.now(timezone.utc).isoformat(),details={'status':status}))
            receipt['lifecycle'] = {'status':status,'candidates':[]}
            return receipt
        from packages.storage.job_lifecycle import preflight, reject_batch
        rejection = preflight(session, o, [(job.source,job.source_ref) for job in jobs])
        if rejection and rejection != 'incomplete_scope_or_pages':
            receipt['lifecycle'] = reject_batch(session,o,len(jobs),rejection)
            return receipt
        metadata_events = []
        for job in jobs:
            if not job.source or not job.source_ref:
                raise ValueError('Stable source and source_ref required')
            if session.bind.dialect.name == 'postgresql':
                from sqlalchemy import text
                lock_key = int(sha256((job.source + '\n' + job.source_ref).encode()).hexdigest()[:15], 16)
                session.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': lock_key})
            existing = session.scalar(select(JobSnapshot).where(JobSnapshot.source == job.source, JobSnapshot.source_ref == job.source_ref))
            fields = ('title','city','jd_raw','detail_url')
            changed_fields = [name for name in fields if existing is None or
                              str(getattr(existing,name) or '') != str(getattr(job,name) or '')]
            if existing is None or changed_fields:
                metadata_events.append({'job_id':existing.id if existing else job.id,
                    'event':'created' if existing is None else 'updated','fields':changed_fields})
            evidence = dict(existing.capture_evidence or {}) if existing else {}
            evidence.update(job.capture_evidence)
            evidence['collection_context'] = {k:v for k,v in asdict(context).items() if k not in ('observation','lifecycle_apply')}
            # Exact URL is only a candidate relation, never a destructive merge.
            peers = session.scalars(select(JobSnapshot).where(JobSnapshot.detail_url == str(job.detail_url), JobSnapshot.source != job.source)).all()
            evidence['identity_candidates'] = [p.id for p in peers]
            evidence['identity_basis'] = 'exact_url_requires_review'
            changes = dict(capture_evidence=evidence)
            if existing:
                changes.update(id=existing.id, first_seen_at=existing.first_seen_at)
                if not job.jd_raw:
                    changes.update(jd_raw=existing.jd_raw, capture_status=existing.capture_status)
            if context.status == 'partial' or context.kind == 'incomplete':
                changes['availability_status'] = existing.availability_status if existing else 'active'
            upsert_job_snapshot(session, job.model_copy(update=changes), preserve_existing_score=True)
            stored = session.scalar(select(JobSnapshot).where(
                JobSnapshot.id == changes.get('id', job.id)).execution_options(populate_existing=True))
            if stored.source == 'job_radar' or is_internship(stored):
                company = session.get(CompanySnapshot, stored.company_id)
                persist_classification(stored, company.name if company else stored.company_id, reviews)
                session.flush()
            receipt['written'] += 1
        if context.observation:
            from contextlib import contextmanager
            from packages.storage.job_lifecycle import observe
            class TransactionStorage:
                engine = storage.engine
                @contextmanager
                def write_transaction(self):
                    yield session
            ids = [session.scalar(select(JobSnapshot.id).where(JobSnapshot.source == job.source,
                    JobSnapshot.source_ref == job.source_ref)) for job in jobs]
            receipt['lifecycle'] = observe(TransactionStorage(), context.observation, ids,
                apply=context.lifecycle_apply)
            receipt['lifecycle']['metadata_events'] = metadata_events
            session.execute(batches.update().where(batches.c.id == bid).values(details=receipt['lifecycle']))
    return receipt

def ingest_original(storage, jobs, context):
    """Original collectors already emit domain Job and retain their existing IDs."""
    return ingest_jobs(storage, jobs, context)
