"""Additional sources used by personalized internship discovery."""
import json
import os
import sqlite3
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from sqlalchemy import select, text as sql_text
from sqlalchemy.orm import load_only

from packages.domain.models import Job
from packages.internships.regions import region_result
from packages.matching.rules import is_internship
from packages.recruitment_core.crawlers.jd import JDCrawler
from packages.recruitment_core.crawlers.kuaishou import KuaishouCrawler
from packages.storage.job_ingestion import CollectionContext, ingest_original
from packages.storage.job_radar import import_rows
from packages.storage.models import JobSnapshot


def collect_original(storage, progress, page_limit=None, *, terms=()):
    total = 0
    incomplete = []
    jd = JDCrawler("京东", "https://campus.jd.com/")
    jd.TYPES = ("internship",)
    ks = KuaishouCrawler("快手", "https://campus.kuaishou.cn/")
    for crawler, name, slug in [(jd, "京东", "jd"), (ks, "快手", "kuaishou")]:
        if page_limit:
            crawler.MAX_PAGES = page_limit
        progress("RecruitOps · " + name, total)
        jobs = []
        for row in crawler.fetch():
            if crawler is not jd and not is_internship(row):
                continue
            url = row.get("jd_url")
            if not url:
                continue
            ref = sha256(url.encode()).hexdigest()
            desc = row.get("jd_raw") or ""
            searchable = (name + " " + row["title"] + " " + desc).casefold()
            if terms and not any(term.casefold() in searchable for term in terms):
                continue
            jobs.append(Job(id="intern-official:" + ref, company_id=slug, source="recruitops_official",
                source_ref=ref, title=row["title"], city=row.get("city"), detail_url=url,
                jd_raw=desc, batch="internship", capture_status="complete" if desc else "pending",
                last_seen_at=datetime.now(timezone.utc), capture_evidence={
                    "company":name, "source_id":slug, "publish_at":row.get("published_at"),
                    "description":desc, "last_seen":datetime.now(timezone.utc).isoformat()}))
        for i in range(0, len(jobs), 50):
            receipt = ingest_original(storage, jobs[i:i+50],
                CollectionContext(uuid4().hex, "filtered", slug + ":intern"))
            total += receipt["written"]
            progress("RecruitOps · " + name, total)
        if crawler.fetch_incomplete:
            incomplete.append(name)
    if incomplete:
        raise RuntimeError("未完成的企业官网：" + "、".join(incomplete))
    return total


def collect_snapshot(storage, terms, cities, nearby, query, progress):
    home = Path(os.environ.get("JOBRADAR_HOME") or Path.home() / ".jobradar")
    home.mkdir(parents=True, exist_ok=True)
    check = home / ".recruitops-last-check"
    if not os.environ.get("JOBRADAR_MANAGED_INDEX") and (not check.exists() or time.time() - check.stat().st_mtime > 86400):
        progress("JobRadar · 更新全国索引", 0)
        try:
            subprocess.run([sys.executable, "-m", "jobradar", "update", "--plain-text"],
                           env={**os.environ, "JOBRADAR_HOME": str(home)}, timeout=300,
                           capture_output=True, check=True)
            check.touch()
        except (OSError, subprocess.SubprocessError):
            if not (home / ".active.json").is_file():
                raise
    return import_snapshot(storage, home, progress, terms=terms, cities=cities, nearby=nearby, query=query)


def import_snapshot(storage, home, progress, *, terms=None, cities=(), nearby=False, query=""):
    directory = home / json.loads((home / ".active.json").read_text())["directory"]
    with sqlite3.connect((directory / "jobs.db").as_uri() + "?mode=ro", uri=True) as metadata:
        observed = metadata.execute("select max(ts) from source_run").fetchone()[0]
    label = "JobRadar · 全国索引（" + str(observed)[:10] + "）"
    progress(label, 0)
    words = tuple(w.casefold() for w in [*(terms or ()), query.strip()] if w)
    total = 0
    with sqlite3.connect((directory / "jobs.db").as_uri() + "?mode=ro", uri=True) as db:
        db.row_factory = sqlite3.Row
        db.execute("attach database ? as jd", ((directory / "jd_text.db").as_uri() + "?mode=ro",))
        rows = db.execute("""select j.*,c.name as company,t.description,t.requirements from job j
            join company c on j.company_id=c.id left join jd.job_text t on t.job_id=j.id
            where j.recruit_type='intern' and j.closed_at is null
            and (nullif(j.apply_end,'') is null or substr(j.apply_end,1,10)>=?)""",(date.today().isoformat(),))
        with storage.transaction(write=terms is None) as session:
            if terms is None:
                if session.get_bind().dialect.name == "postgresql":
                    session.execute(sql_text("SELECT pg_advisory_xact_lock(491704029)"))
                states = dict(db.execute("select id,closed_at from job where recruit_type='intern'"))
                stored = session.scalars(select(JobSnapshot).options(load_only(
                    JobSnapshot.source_ref, JobSnapshot.capture_evidence, JobSnapshot.availability_status
                )).where(JobSnapshot.source == "job_radar"))
                for job in stored:
                    if job.source_ref not in states:
                        continue
                    closed_at = states[job.source_ref]
                    evidence = job.capture_evidence or {}
                    if closed_at:
                        status = "inactive"
                    elif evidence.get("closed_at"):
                        status = "active"
                    else:
                        continue
                    if job.availability_status != status or evidence.get("closed_at") != closed_at:
                        job.availability_status = status
                        job.capture_evidence = {**evidence, "closed_at": closed_at}
                        total += 1
            seen = dict(session.execute(select(
                JobSnapshot.source_ref, JobSnapshot.capture_evidence["last_seen"].as_string()
            ).where(JobSnapshot.source == "job_radar")).all())
        batch = []
        for row in rows:
            if str(seen.get(row["id"]) or "") >= str(row["last_seen"]):
                continue
            text = " ".join(row[k] or "" for k in ("title","description","requirements")).casefold()
            if terms is not None and not any(word in text for word in words):
                continue
            if cities and not region_result(" / ".join(json.loads(row["cities"] or "[]")), cities, nearby, None)["visible"]:
                continue
            batch.append(dict(row))
            if len(batch) == 80:
                total += import_rows(storage, batch, CollectionContext(uuid4().hex, "filtered", "jobradar:national-index"))
                progress(label, total)
                batch.clear()
        if batch:
            total += import_rows(storage, batch, CollectionContext(uuid4().hex, "filtered", "jobradar:national-index"))
    return total
