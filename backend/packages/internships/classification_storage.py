"""Input identity contract for stored base classification; shared by ingestion and read-only queries.

Call with the EFFECTIVE row supplied to relevance(): description must already
include the jd_raw fallback, company the CompanySnapshot fallback, and flags
must include manual_reviews[source_ref]. Hashing raw capture_evidence alone is
insufficient. Rule version is compared separately from this content hash.

City, selected cities, nearby, dates, URLs, IDs, scores and personal profiles are
not base-rule inputs. If a future rule reads another field, update this contract
and bump the classifier rule version. Text is preserved (no lossy normalization).
"""
import hashlib
import json

BASE_CLASSIFICATION_INPUT_FIELDS = (
    'title', 'description', 'requirements', 'degree_min', 'company',
    'recruit_type', 'flags',
)


def classification_input_hash(effective_row):
    """SHA-256 over all current relevance() dependencies, with its defaults."""
    payload = {k: effective_row.get(k) or '' for k in ('title', 'description', 'requirements')}
    payload.update(degree_min=effective_row.get('degree_min'),
                   company=effective_row.get('company', '未知'),
                   recruit_type=effective_row.get('recruit_type', 'intern'),
                   flags=list(effective_row.get('flags') or []))
    encoded = json.dumps({'schema': 1, 'input': payload}, ensure_ascii=False,
                         sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(encoded.encode('utf-8')).hexdigest()


# Bump whenever relevance() semantics change; review contents are input data.
CLASSIFICATION_RULE_VERSION = 'internship-base-v3'


def load_manual_reviews():
    from pathlib import Path
    import os
    path = Path(os.environ.get('RECRUITOPS_MANUAL_REVIEWS_PATH') or
                (Path(__file__).with_name('data') / 'manual_reviews.json'))
    # Clean isolated installations have no historical manual review records.
    # Existing files are always honored; malformed files still fail explicitly.
    if not path.exists() and os.environ.get('RECRUITOPS_MANUAL_REVIEWS_PATH'):
        raise FileNotFoundError('Configured manual review file is missing')
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def effective_input(job, company_name, reviews):
    evidence = dict(job.capture_evidence or {})
    evidence.setdefault('company', company_name)
    return dict(evidence, title=job.title,
                description=evidence.get('description') or job.jd_raw,
                requirements=evidence.get('requirements'),
                recruit_type=evidence.get('recruit_type') or 'intern',
                flags=list(evidence.get('flags') or []) + list(reviews.get(job.source_ref, [])))


def stored_status(job, fingerprint):
    if (job.classification_input_hash != fingerprint
            or job.classification_rule_version != CLASSIFICATION_RULE_VERSION):
        return 'pending'
    return job.classification_status


def persist_classification(job, company_name, reviews):
    from datetime import datetime, timezone
    from packages.internships.classification import relevance
    fingerprint = None
    try:
        raw = effective_input(job, company_name, reviews)
        fingerprint = classification_input_hash(raw)
        status = stored_status(job, fingerprint)
        if status == 'ready' or (status == 'pending' and job.classified_at is not None
                                 and (job.classification_result or {}).get('pending_reason')
                                 and job.classification_input_hash == fingerprint
                                 and job.classification_rule_version == CLASSIFICATION_RULE_VERSION):
            return
        result = relevance(raw)
        pending = result.get('status') == 'pending'
        excluded = not pending and result['grade'] == '排除'
        job.relevance_grade = None if pending else result['relevance']
        job.base_grade = None if pending or excluded else result['grade']
        job.classification_decision = None if pending else ('excluded' if excluded else 'eligible')
        job.exclusion_reason = result['reason'] if excluded else None
        job.classification_result = {k: result[k] for k in ('flags', 'directions', 'evidence')}
        if pending:job.classification_result['pending_reason'] = result['pending_reason']
        job.classification_status = 'pending' if pending else 'ready'
    except Exception as exc:
        job.classification_status = 'failed'
        job.relevance_grade = job.base_grade = None
        job.classification_decision = job.exclusion_reason = None
        job.classification_result = {'error_type': type(exc).__name__, 'error_message': str(exc)[:1000]}
    job.classification_input_hash = fingerprint
    job.classification_rule_version = CLASSIFICATION_RULE_VERSION
    job.classified_at = datetime.now(timezone.utc)
