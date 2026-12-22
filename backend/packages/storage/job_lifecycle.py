"""Conservative source-observation ledger. No production activation in phase four."""
from dataclasses import dataclass, field, asdict
from datetime import date, datetime, timezone, timedelta
from hashlib import sha256
from uuid import uuid4
from sqlalchemy import Column, String, Integer, JSON, Table, select, text, ForeignKey
from packages.storage.models import Base, JobSnapshot

batches = Table('job_lifecycle_batches', Base.metadata,
    Column('id', String(64), primary_key=True), Column('source', String(255), nullable=False),
    Column('scope', String(255), nullable=False), Column('run_id', String(255), nullable=False),
    Column('observed_at', String(40), nullable=False), Column('status', String(20), nullable=False),
    Column('count', Integer, nullable=False), Column('details', JSON, nullable=False))
states = Table('job_lifecycle_sources', Base.metadata,
    Column('id', String(64), primary_key=True), Column('source', String(255), nullable=False),
    Column('scope', String(255), nullable=False), Column('job_id', String(128), nullable=False),
    Column('missing', Integer, nullable=False), Column('reason', String(40)),
    Column('observed_at', String(40), nullable=False))

attempts = Table('job_lifecycle_attempts', Base.metadata,
    Column('id', String(64), primary_key=True), Column('batch_id', String(64), nullable=False),
    Column('received_at', String(40), nullable=False), Column('details', JSON, nullable=False))

@dataclass(frozen=True)
class Observation:
    source: str
    scope: str
    run_id: str
    observed_at: datetime
    complete_scope: bool = False
    complete_pages: bool = False
    filtered: bool = True
    succeeded: bool = True
    expected_count: int | None = None
    confirmed_empty: bool = False
    evidence: dict = field(default_factory=dict)


def key(*parts):
    return sha256('\n'.join(parts).encode()).hexdigest()


def observe(storage, observation, job_ids, *, deadlines=None, apply=False):
    """Persist observations and decisions; apply is restricted to the test database.

    A known source remains protective until it independently confirms closure.
    This intentionally favors false negatives over accidental closure.
    """
    if apply and (storage.engine.dialect.name != 'postgresql' or
                  storage.engine.url.database != 'recruitops_phase4_test'):
        raise ValueError('Actual writes are restricted to the isolated phase4 PostgreSQL test database')
    o = observation
    if not all((o.source, o.scope, o.run_id)) or o.observed_at.tzinfo is None:
        raise ValueError('Explicit source, scope, run ID and timezone required')
    ids = list(job_ids)
    stamp = o.observed_at.astimezone(timezone.utc).isoformat()
    bid = key(o.source, o.scope, o.run_id)
    with storage.write_transaction() as session:
        if session.bind.dialect.name == 'postgresql':
            session.execute(text('SELECT pg_advisory_xact_lock(491704029)'))
        prior = session.execute(select(batches).where(batches.c.id == bid)).mappings().first()
        if prior:
            result = dict(status='duplicate', candidates=[], original=dict(prior))
            session.execute(attempts.insert().values(id=uuid4().hex,batch_id=bid,
                received_at=datetime.now(timezone.utc).isoformat(),details=result))
            return result
        reason = preflight(session, o, ids)
        known = {j.id for j in session.scalars(select(JobSnapshot).where(JobSnapshot.id.in_(ids)))}
        if known != set(ids): reason = 'unknown_job_identity'
        if len(ids) != len(set(ids)): reason = 'duplicate_jobs'
        events = []
        positive_only = reason == 'incomplete_scope_or_pages' and o.succeeded and o.evidence.get('positive_identity_verified') is True
        if reason is None or positive_only:
            current = session.execute(select(states).where(states.c.source == o.source,
                states.c.scope == o.scope)).mappings().all()
            by_id = {s['job_id']: s for s in current}
            for jid in (set(ids) if positive_only else set(ids) | set(by_id)):
                old = by_id.get(jid)
                missing = 0 if jid in known else old['missing'] + 1
                job = session.get(JobSnapshot, jid)
                raw_deadline = (deadlines or {}).get(jid) or (job.capture_evidence or {}).get('apply_end')
                try: deadline = date.fromisoformat(str(raw_deadline)[:10]) if raw_deadline else None
                except ValueError: deadline = None
                closure = 'deadline' if deadline and deadline < o.observed_at.astimezone(timezone(timedelta(hours=8))).date() else ('missing_3' if missing >= 3 else None)
                values = dict(id=key(o.source,o.scope,jid),source=o.source,scope=o.scope,
                    job_id=jid,missing=missing,reason=closure,observed_at=stamp)
                if old: session.execute(states.update().where(states.c.id == old['id']).values(**values))
                else: session.execute(states.insert().values(**values))
                events.append(dict(job_id=jid,missing=missing,reason=closure,
                    event='reappeared' if old and old['reason'] and not closure else 'observed'))
        candidates = []
        decisions = {}
        for event in events:
            group = session.scalar(select(links.c.group_id).where(links.c.job_id == event['job_id']))
            members = list(session.scalars(select(links.c.job_id).where(links.c.group_id == group))) if group else [event['job_id']]
            sources = session.execute(select(states).where(states.c.job_id.in_(members))).mappings().all()
            all_closed = set(members) <= {s['job_id'] for s in sources} and all(s['reason'] for s in sources)
            if all_closed:
                for jid in members:
                    decisions[jid] = ('inactive', event['reason'] or 'all_confirmed_sources_closed')
                    candidates.append(dict(job_id=jid,reason=event['reason'] or 'all_confirmed_sources_closed'))
            elif event['job_id'] in known and not event['reason']:
                for jid in members:
                    decisions[jid] = ('active', 'source_confirmed_active')
        candidates = list({c['job_id']: c for c in candidates}.values())
        changes = []
        if apply and (reason is None or positive_only):
            for jid, (desired, cause) in decisions.items():
                job = session.get(JobSnapshot, jid)
                if desired != job.availability_status:
                    changes.append(dict(job_id=jid,before=job.availability_status,after=desired,
                        reason=cause,batch_id=bid))
                    job.availability_status = desired
                    evidence = dict(job.capture_evidence or {})
                    evidence['lifecycle_close_reason'] = cause if desired == 'inactive' else None
                    job.capture_evidence = evidence
        result = dict(status='failed' if not o.succeeded else ('partial' if reason == 'incomplete_scope_or_pages' else ('rejected' if reason else 'success')),
            reason=reason,events=events,candidates=candidates,dry_run=not apply,auto_close_enabled=False,changes=changes,evidence=asdict(o))
        result['evidence']['observed_at'] = stamp
        session.execute(batches.insert().values(id=bid,source=o.source,scope=o.scope,
            run_id=o.run_id,observed_at=stamp,status=result['status'],count=len(ids),details=result))
        return result


class TransactionStorage:
    def __init__(self, session):
        self.engine = session.get_bind()
        self._session = session
    def write_transaction(self):
        from contextlib import nullcontext
        return nullcontext(self._session)


def record_partial(session, source, scope, job_ids, observed_at, run_id=None):
    """Daily filtered/detail writes provide positive evidence, never absence proof."""
    return observe(TransactionStorage(session), Observation(source, scope,
        run_id or uuid4().hex, observed_at, expected_count=len(job_ids)), job_ids)


links = Table('job_lifecycle_identity_links', Base.metadata,
    Column('job_id', String(128), ForeignKey('job_snapshots.id'), primary_key=True),
    Column('group_id', String(128), nullable=False),
    Column('reviewer', String(255), nullable=False),
    Column('evidence', JSON, nullable=False))


def confirm_identity(storage, job_ids, *, reviewer, evidence):
    """Explicit reviewed relationship only; preserves all IDs and user records."""
    ids = sorted(set(job_ids))
    if len(ids) < 2 or not reviewer.strip() or not evidence:
        raise ValueError('Two jobs, reviewer and independent identity evidence required')
    if set(evidence) <= {'url'}:
        raise ValueError('URL alone cannot confirm identity')
    with storage.write_transaction() as session:
        if session.bind.dialect.name == 'postgresql':
            session.execute(text('SELECT pg_advisory_xact_lock(491704029)'))
        if len(list(session.scalars(select(JobSnapshot.id).where(JobSnapshot.id.in_(ids))))) != len(ids):
            raise ValueError('Unknown identity')
        if session.execute(select(links).where(links.c.job_id.in_(ids))).first():
            raise ValueError('Existing reviewed relationship cannot be silently replaced')
        for jid in ids:
            session.execute(links.insert().values(job_id=jid,group_id=ids[0],reviewer=reviewer,evidence=evidence))


def preflight(session, observation, identities):
    """Reject unsafe batches before metadata or lifecycle changes."""
    o = observation
    if o.observed_at.tzinfo is None:
        raise ValueError('Timezone-aware observation required')
    stamp = o.observed_at.astimezone(timezone.utc).isoformat()
    if not o.succeeded:
        return 'fetch_failed'
    if len(identities) != len(set(identities)):
        return 'duplicate_jobs'
    latest = session.scalar(select(batches.c.observed_at).where(
        batches.c.source == o.source, batches.c.scope == o.scope,
        batches.c.status.in_(['success','partial'])).order_by(batches.c.observed_at.desc()).limit(1))
    if latest and stamp <= latest:
        return 'out_of_order'
    if o.expected_count is not None and o.expected_count != len(identities):
        return 'count_not_verified'
    if not o.complete_scope or not o.complete_pages or o.filtered:
        return 'incomplete_scope_or_pages'
    if o.expected_count is None:
        return 'count_not_verified'
    if not identities and not o.confirmed_empty:
        return 'unconfirmed_empty'
    baseline = session.scalar(select(batches.c.count).where(
        batches.c.source == o.source, batches.c.scope == o.scope,
        batches.c.status == 'success').order_by(batches.c.observed_at.desc()).limit(1))
    if baseline and len(identities) < baseline * .5:
        return 'abnormal_drop'
    return None


def reject_batch(session, observation, count, reason):
    o = observation
    evidence = asdict(o)
    evidence['observed_at'] = o.observed_at.astimezone(timezone.utc).isoformat()
    result = dict(status='failed' if reason=='fetch_failed' else 'rejected',reason=reason,
        events=[],changes=[],candidates=[],dry_run=True,auto_close_enabled=False,evidence=evidence)
    session.execute(batches.insert().values(id=key(o.source,o.scope,o.run_id),source=o.source,
        scope=o.scope,run_id=o.run_id,observed_at=evidence['observed_at'],
        status=result['status'],count=count,details=result))
    return result


def admit_metadata(session, job_id, source, observed_at):
    """Call under the lifecycle transaction lock before daily metadata/analysis writes.

    Hydration from the same observation is allowed; older checkpoints cannot
    overwrite a newer committed observation, even before its batch is finalized.
    """
    job = session.get(JobSnapshot, job_id)
    previous = (job.capture_evidence or {}).get('lifecycle_metadata_observed_at') if job else None
    if not observed_at:
        return not previous
    stamp = datetime.fromisoformat(observed_at).astimezone(timezone.utc).isoformat()
    latest = session.scalar(select(batches.c.observed_at).where(
        batches.c.source == source, batches.c.status.in_(['success', 'partial'])
    ).order_by(batches.c.observed_at.desc()).limit(1))
    return not ((previous and previous > stamp) or (latest and latest > stamp))
