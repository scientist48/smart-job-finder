from .http import get


def map_jobicy_job(item):
    """Map a Jobicy API record to the common provider-neutral input schema."""
    salary = None
    low, high = item.get("salaryMin"), item.get("salaryMax")
    currency = item.get("salaryCurrency") or ""
    period = item.get("salaryPeriod") or ""
    if low is not None or high is not None:
        amount = f"{low if low is not None else ''}-{high if high is not None else ''}".strip("-")
        salary = " ".join(x for x in (amount, currency, period) if x)

    job_types = item.get("jobType") or item.get("jobTypeSlugs") or []
    industries = item.get("jobIndustry") or []
    tags = list(industries) if isinstance(industries, list) else [str(industries)]
    level = item.get("jobLevel")
    if level:
        tags.append(str(level))

    return {
        "title": item.get("jobTitle"),
        "company": item.get("companyName"),
        "location": item.get("jobGeo") or "Remote",
        "description": item.get("jobDescription") or item.get("jobExcerpt"),
        "url": item.get("url"),
        "date_posted": item.get("pubDate"),
        "employment_type": ", ".join(job_types) if isinstance(job_types, list) else job_types,
        "salary": salary,
        "remote": True,
        "required_skills": [],
        "tags": tags,
        "country": item.get("jobGeo") or None,
        "provider_job_id": item.get("id"),
    }


async def jobicy(query=None, geo=None, count=100):
    """Fetch one public Jobicy page. Public API needs no key; retain Jobicy URLs."""
    params = {"count": max(1, min(int(count or 100), 100))}
    tag = (query or "").strip()
    if len(tag) >= 2:
        params["tag"] = tag[:140]
    if geo:
        params["geo"] = geo
    payload = await get("https://jobicy.com/api/jobs", params=params,
                        headers={"Accept": "application/json", "User-Agent": "SmartJobFinder/1.0"})
    if isinstance(payload, dict) and payload.get("success") is False:
        raise RuntimeError(payload.get("error") or "Jobicy API returned an unsuccessful response")
    rows = payload.get("jobs", []) if isinstance(payload, dict) else []
    return [map_jobicy_job(row) for row in rows if isinstance(row, dict)]


async def arbeitnow():
    x = await get("https://www.arbeitnow.com/api/job-board-api")
    return x.get("data", [])


async def remoteok():
    x = await get("https://remoteok.com/api", headers={"User-Agent": "SmartJobFinder/1.0"})
    return x[1:] if isinstance(x, list) else []


async def himalayas():
    x = await get("https://himalayas.app/jobs/api")
    return x.get("jobs", [])
