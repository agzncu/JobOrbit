"""Offline job_radar adapter; never invokes crawlers or scoring models."""
import json
from datetime import date, datetime, timezone, timedelta
from hashlib import sha256
from sqlalchemy import select, func
from packages.storage.models import JobSnapshot, ApplicationSnapshot, CompanySnapshot

SOURCE = 'job_radar'

def adapt(row):
    cities = row.get('cities') or []
    if isinstance(cities, str):
        cities = json.loads(cities)
    reasons = [f for f in row.get('flags', []) if any(x in f for x in ('冲突', '矛盾', '地点', '城市', '类型'))]
    if row.get('recruit_type') != 'intern':
        reasons.append('招聘类型待核验')
    if not cities:
        reasons.append('城市待核验')
    if not row.get('description'):
        reasons.append('JD待补全')
    jd = '\n\n'.join(str(row.get(k) or '') for k in ('description', 'requirements')).strip()
    evidence = {k: row.get(k) for k in ('company', 'recruit_type', 'publish_at', 'last_seen', 'first_seen', 'apply_end', 'closed_at', 'source_id', 'source_job_id', 'description', 'requirements', 'degree_min', 'grad_year', 'cities', 'flags', 'city', 'location', 'work_location', 'workplace', 'job_location')}
    evidence.update(review_reasons=reasons, jd_hash=sha256(jd.encode()).hexdigest(), adapter_version=1)
    from packages.internships.regions import extract_location
    location = extract_location(row, row.get('title', ''), jd)
    return dict(id='radar:' + sha256(row['id'].encode()).hexdigest(), company_id='radar:' + sha256(row['company'].encode()).hexdigest(), title=row['title'], city=location, detail_url=row['url'], jd_raw=jd, cohort=None, cohort_status='unknown', batch='unknown', match_score=None, source=SOURCE, source_ref=row['id'], source_platform=SOURCE, native_job_id=row.get('source_job_id'), first_seen_at=datetime.fromisoformat(row['first_seen'].replace('Z','+00:00')) if row.get('first_seen') else None, last_seen_at=datetime.fromisoformat(row['last_seen'].replace('Z','+00:00')) if row.get('last_seen') else None, capture_status='complete' if jd else 'pending', availability_status='inactive' if row.get('closed_at') else 'active', capture_evidence=evidence)

def import_rows(storage, rows, context=None):
    from packages.domain.models import Job
    from packages.storage.job_ingestion import CollectionContext, ingest_jobs
    from uuid import uuid4
    context = context or CollectionContext('job-radar-local-' + uuid4().hex, 'filtered', 'V2 JD筛选候选，不代表完整来源')
    jobs = [Job(**adapt(row)) for row in rows]
    return ingest_jobs(storage, jobs, context)['written']


def browse(storage, query='', city='', sort='published', today=None, cities=(), nearby=False, personalized=False, added_since=None):
    from packages.internships.classification_storage import effective_input, classification_input_hash, stored_status, load_manual_reviews
    from packages.internships.regions import region_result, resolve
    reviews = load_manual_reviews()
    selected=set(cities) | resolve(city)
    today = today or datetime.now(timezone(timedelta(hours=8))).date()
    with storage.session() as session:
        from packages.matching.rules import is_internship
        statement = select(JobSnapshot)
        if added_since is not None:
            # A second source can insert another row for an already listed opening.
            from sqlalchemy.orm import aliased
            older = aliased(JobSnapshot)
            prior_listing = select(older.id).where(
                older.created_at < added_since,
                older.detail_url == JobSnapshot.detail_url,
                older.company_id == JobSnapshot.company_id,
                older.title == JobSnapshot.title,
                older.city.is_not_distinct_from(JobSnapshot.city),
            ).exists()
            statement = statement.where(JobSnapshot.created_at >= added_since, ~prior_listing)
        rows = session.scalars(statement).all()
        stages = {r.job_id: r.stage for r in session.scalars(select(ApplicationSnapshot)).all()}
        companies={r.id:r.name for r in session.scalars(select(CompanySnapshot)).all()}
        items, seen = [], set()
        for row in rows:
            if row.source != SOURCE and not is_internship(row):continue
            e = dict(row.capture_evidence or {})
            e.setdefault('company',companies.get(row.company_id,row.company_id))
            if row.availability_status != 'active' or e.get('closed_at'):
                continue
            try:
                deadline = date.fromisoformat(str(e['apply_end'])[:10]) if e.get('apply_end') else None
            except ValueError:
                deadline = None
            if deadline and deadline < today:
                continue
            if query.casefold() not in (row.title + ' ' + e['company'] + ' ' + (row.jd_raw or '')).casefold():
                continue
            try:
                fingerprint = classification_input_hash(effective_input(row, companies.get(row.company_id, row.company_id), reviews))
                status = stored_status(row, fingerprint)
            except Exception:
                status = 'failed' if row.classification_status == 'failed' else 'pending'
            ready = status == 'ready'
            if not personalized and ready and row.classification_decision == 'excluded':continue
            base_grade = row.base_grade if ready else None
            region=region_result(row.city, selected, nearby, None if personalized else base_grade)
            if not ready:region['grade'] = None
            if not region['visible']:continue
            key = (row.detail_url, e['company'], row.title, row.city)
            if key in seen:
                continue
            seen.add(key)
            items.append(dict(id=row.id, company=e['company'], company_name=e['company'], company_id=row.company_id, source=row.source, is_internship=True, grade=region['grade'], classification_status=status, classification_decision=row.classification_decision if ready else None, classification_error={k: v for k, v in (row.classification_result or {}).items() if k in ('error_type', 'error_message')} if status == 'failed' else None, pending_reason=(row.classification_result or {}).get('pending_reason', '分类结果缺失或已失效') if status == 'pending' else None, relevance_grade=row.relevance_grade if ready else None, region_status=region['region_status'], classification_flags=(row.classification_result or {}).get('flags', []) if ready else [], platform=e.get('source_id') or SOURCE, category_label='实习', matched_directions=[], match_score=None, application_stage=stages.get(row.id), title=row.title, city=row.city, recruit_type='实习', url=row.detail_url, description=e.get('description') or row.jd_raw, requirements=e.get('requirements'), published=e.get('publish_at'), observed=e.get('last_seen'), jd_hash=e.get('jd_hash')))
        # Missing publication dates sort last; stable ID breaks ties (never crawl time).
        items.sort(key=lambda r: r['id'])
        items.sort(key=lambda r: publication_key(r.get('published')), reverse=True)
        items.sort(key=lambda r: {'A': 0, 'B': 1, 'C': 2}.get(r['grade'], 3))
        return items


def publication_key(value):
    from datetime import timezone
    try:
        dt = datetime.fromisoformat(str(value).replace('Z', '+00:00'))
        return dt.replace(tzinfo=dt.tzinfo or timezone.utc).timestamp()
    except (ValueError, TypeError, OverflowError):
        return float('-inf')


# A page token refers to one already sorted result set in this worker.
from collections import deque
from threading import Lock
from uuid import uuid4
from time import monotonic

_pages = deque(maxlen=3)
_page_lock = Lock()


from concurrent.futures import ThreadPoolExecutor
from heapq import nlargest

_sort_worker = ThreadPoolExecutor(max_workers=1)


# Cache the region-independent catalog. Each request scores its own copies.
_catalogs = {}
_catalog_lock = Lock()
_catalog_worker = ThreadPoolExecutor(max_workers=1)


def _load_catalog(storage):
    return [(job, " ".join((job["title"], job["company"], job.get("description") or "",
                            job.get("requirements") or "")).casefold())
            for job in browse(storage, personalized=True)]


def _renew_catalog(url):
    from packages.storage import Storage
    db = Storage.from_url(url)
    try:
        return _load_catalog(db)
    finally:
        db.engine.dispose()


def personalized_candidates(storage, query, cities, nearby):
    from packages.internships.regions import region_result
    url = storage.engine.url
    if url.get_backend_name() != "postgresql":
        return browse(storage, query=query, cities=cities, nearby=nearby, personalized=True)
    with _catalog_lock:
        entry = _catalogs.get(url)
        if entry is None:
            entry = [None, 0, None]
            _catalogs[url] = entry
        rows, updated, pending = entry
        if pending and pending.done():
            entry[2] = None
            rows = pending.result()
            entry[:] = [rows, monotonic(), None]
        if rows is None or monotonic() - entry[1] > 15:
            if entry[2] is None:
                entry[2] = _catalog_worker.submit(_renew_catalog, url.render_as_string(hide_password=False))
            pending = entry[2]
    if rows is None:
        rows = pending.result()
    needle = query.casefold()
    places = {}
    result = []
    for job, text in rows:
        if needle and needle not in text:
            continue
        place = job["city"]
        if place not in places:
            places[place] = region_result(place, cities, nearby, None)
        region = places[place]
        if region["visible"]:
            result.append(dict(job, region_status=region["region_status"],
                               grade=region["grade"] if job["classification_status"] == "ready" else None))
    return result


class RankedPages:
    def __init__(self, rows, priority):
        self.first = nlargest(150, rows, key=priority)
        self.full = _sort_worker.submit(sorted, rows, key=priority, reverse=True)

    def __getitem__(self, page):
        return (self.first if page.stop <= 150 else self.full.result())[page]


def snapshot_page(storage, filters, token, offset, limit, build, resume_revision=None):
    key = (str(storage.engine.url), filters)
    revision = None
    if not token:
        with storage.session() as session:
            revision = (resume_revision, *(tuple(session.execute(
                select(func.count(), func.max(model.updated_at)).select_from(model)).one())
                for model in (JobSnapshot, ApplicationSnapshot, CompanySnapshot)))
    with _page_lock:
        snapshot = next((entry for entry in reversed(_pages) if entry[1] == key
                         and monotonic() - entry[2] < 600
                         and (entry[0] == token if token else entry[5] == revision)), None)
    if snapshot is None:
        items, stats = build()
        snapshot = (uuid4().hex, key, monotonic(), items, stats, revision)
        with _page_lock:
            _pages.append(snapshot)
    response = dict(snapshot=snapshot[0], items=snapshot[3][offset:offset+limit], **snapshot[4])
    if not offset and limit in (50,100):
        response["upcoming"] = snapshot[3][limit:150]
    return response


def added_since(days):
    if not days:
        return None
    zone = timezone(timedelta(hours=8))
    return datetime.now(zone).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=days - 1)


def grade_filter(items, grade, personalized=False):
    if not grade:
        return items
    return [job for job in items if ((job["resume_match"] if personalized else job)["grade"] or "ungraded") == grade]


def browse_page(storage, *, offset=0, limit=50, snapshot=None, grade="", **filters):
    def build():
        items = grade_filter(browse(storage, **filters), grade)
        return items, dict(total=len(items), companies=len({row['company'] for row in items}),
                           high=sum(row['grade'] == 'A' for row in items),
                           unscored=sum(not row['grade'] for row in items))
    return snapshot_page(storage, ("browse", filters, grade), snapshot, offset, limit, build)
