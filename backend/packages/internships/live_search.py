"""Search public internship listings with resume-derived occupational terms."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from packages.internships.regions import nearby_cities
from packages.storage.job_ingestion import CollectionContext
from packages.storage.job_radar import import_rows


def collect(storage, terms, cities, nearby, query, report, *, page_limit=None):
    from jobradar.adapters.base import load_all, make_client
    from jobradar.sources import load_sources
    from jobradar.pipeline.crawl import _enrich

    # The portal uses its own city identifiers. Learn additional identifiers from
    # official list responses, using local region filtering when codes are unknown.
    codes = {"上海": "CT_125"}
    target = set(cities)
    if nearby:
        for city in cities:
            target.update(nearby_cities(city))
    base = load_sources(Path(__file__).resolve().parents[2] / "config/internship-search.yaml")[0]
    seen = set()
    for term in dict.fromkeys(filter(None, [query.strip(), *terms])):
        params = {"keyword": term, "page_size": 20}
        if page_limit:
            params["max_pages"] = page_limit
        source = base.model_copy(update={"params": params})
        report(term, len(seen))
        with make_client() as client:
            adapter = load_all()[source.adapter](source, client)
            request = adapter.request_json
            city_codes = sorted(codes[c] for c in target) if target <= codes.keys() else []

            def search(method, url, **kwargs):
                if not url.endswith("/api/v1/search/job/posts"):
                    return request(method, url, **kwargs)
                kwargs["json"]["location_code_list"] = city_codes
                result = request(method, url, **kwargs)
                if result.get("code", 0) not in (0, "0"):
                    raise ValueError("招聘源返回业务错误")
                for post in result["data"]["job_post_list"]:
                    for place in post.get("city_list") or [post.get("city_info") or {}]:
                        if place.get("name") and place.get("code"):
                            codes[place["name"]] = place["code"]
                return result

            adapter.request_json = search
            batch = []
            def flush():
                if batch:
                    import_rows(storage, batch, CollectionContext(uuid4().hex, "filtered", "bytedance:intern"))
                    seen.update(row["id"] for row in batch)
                    batch.clear()
                    report(term, len(seen))

            try:
                for job in adapter.fetch_all():
                    if job.id in seen:
                        continue
                    _enrich(job)
                    now = datetime.now(timezone.utc).isoformat()
                    batch.append(dict(job.model_dump(), id=job.id, first_seen=now, last_seen=now))
                    if len(batch) >= 20:
                        flush()
            finally:
                flush()
    return len(seen)
