import asyncio
from .config import *
from .normalization import normalize, dedupe, now
from .providers import public, other


def queries(profile, filters):
    vals = (profile.get("job_titles") or []) + (filters.get("keywords") or [])
    if not vals:
        vals = (profile.get("skills") or [])[:3]
    out = []
    for x in vals:
        x = str(x).strip()
        if x and x.lower() not in [v.lower() for v in out]:
            out.append(x)
    return out[:5] or [""]


def matches(j, f):
    txt = " ".join(str(j.get(k) or "") for k in ("country", "location", "title", "description", "employment_type")).lower()
    if f.get("countries") and not any(str(x).lower() in txt for x in f["countries"]):
        return False
    if f.get("locations") and not any(str(x).lower() in txt for x in f["locations"]):
        return False
    pref = (f.get("remote_preference") or "any").lower()
    if pref == "remote" and j.get("remote") is not True:
        return False
    if pref == "onsite" and j.get("remote") is True:
        return False
    if pref == "hybrid" and "hybrid" not in txt:
        return False
    if f.get("employment_types") and not any(str(x).lower() in str(j.get("employment_type") or "").lower() for x in f["employment_types"]):
        return False
    if f.get("keywords") and not any(str(x).lower() in txt for x in f["keywords"]):
        return False
    return True


async def collect_jobs(candidate_profile=None, filters=None, limit=None):
    """Collect and normalize jobs from configured sources."""
    profile = candidate_profile or {}
    filters = filters or {}
    qs = queries(profile, filters)
    jobs, errors, counts, attempted = [], [], {}, []

    async def run(name, call):
        attempted.append(name)
        try:
            raw = await call
            rows = [normalize(x, name.split(":")[0]) for x in (raw or []) if isinstance(x, dict)]
            rows = [x for x in rows if x["title"] and x["url"]]
            counts[name] = len(rows)
            jobs.extend(rows[:MAX_PER_SOURCE])
        except Exception as e:
            counts[name] = 0
            errors.append({"source": name, "error": str(e)[:400]})

    # General public feeds are fetched once per collection request.
    await asyncio.gather(
        run("arbeitnow", public.arbeitnow()),
        run("remoteok", public.remoteok()),
        run("himalayas", public.himalayas()),
    )

    # Jobicy is a public remote-job feed. Use candidate queries where available;
    # each call is limited to one API page and the provider's documented page cap.
    jobicy_queries = [q for q in qs if len(q.strip()) >= 2] or [""]
    for q in jobicy_queries:
        source_name = "jobicy" if not q else f"jobicy:{q}"
        await run(source_name, public.jobicy(q, JOBICY_GEO or None, min(MAX_PER_SOURCE, 100)))

    for q in qs:
        if q:
            for c in ADZUNA_COUNTRIES:
                await run(f"adzuna:{c}:{q}", other.adzuna(q, c))
            await run(f"jooble:{q}", other.jooble(q))

    # USAJOBS covers US federal vacancies only; use the candidate's title queries.
    if USAJOBS_API_KEY and USAJOBS_USER_AGENT:
        usajobs_queries = [q for q in qs if q] or [""]
        for q in usajobs_queries:
            loc = (filters.get("locations") or [None])[0]
            source_name = "usajobs" if not q else f"usajobs:{q}"
            await run(source_name, other.usajobs(q, loc, min(MAX_PER_SOURCE, 500), 1))

    for slug in GREENHOUSE:
        await run("greenhouse:" + slug, other.greenhouse(slug))
    for slug in LEVER:
        await run("lever:" + slug, other.lever(slug))
    for slug in ASHBY:
        await run("ashby:" + slug, other.ashby(slug))

    unique = dedupe(jobs)
    filtered = [x for x in unique if matches(x, filters)]
    result = filtered[:max(1, min(int(limit or LIMIT), 1000))]
    return {
        "jobs": result,
        "metadata": {
            "queries_used": qs,
            "sources_attempted": attempted,
            "source_counts": counts,
            "errors": errors,
            "collected_count": len(jobs),
            "unique_count": len(unique),
            "filtered_count": len(filtered),
            "returned_count": len(result),
            "collected_at": now(),
            "notice": "Coverage depends on provider access, region support, rate limits and configured company board IDs. Jobicy listings require source attribution; USAJOBS requires configured developer credentials and returns US federal vacancies.",
        },
    }
