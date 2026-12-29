from ..config import *
from .http import get, post


async def adzuna(q, country):
    if not ADZUNA_ID or not ADZUNA_KEY:
        return []
    x = await get(
        f"https://api.adzuna.com/v1/api/jobs/{country}/search/1",
        {"app_id": ADZUNA_ID, "app_key": ADZUNA_KEY, "what": q, "results_per_page": MAX_PER_SOURCE},
    )
    return x.get("results", [])


async def jooble(q):
    if not JOOBLE_KEY:
        return []
    x = await post(f"https://jooble.org/api/{JOOBLE_KEY}", {"keywords": q})
    return x.get("jobs", [])


def map_usajobs_item(item):
    """Map a USAJOBS SearchResultItem into the common job schema."""
    desc = item.get("MatchedObjectDescriptor") or item
    locations = desc.get("PositionLocationDisplay")
    if not locations:
        location_items = desc.get("PositionLocation") or []
        locations = ", ".join(
            str(x.get("LocationName", "")).strip()
            for x in location_items if isinstance(x, dict) and x.get("LocationName")
        )

    schedule = desc.get("PositionSchedule") or []
    employment_type = ", ".join(
        str(x.get("Name", "")).strip()
        for x in schedule if isinstance(x, dict) and x.get("Name")
    ) or None

    remuneration = desc.get("PositionRemuneration") or []
    salary = None
    if remuneration and isinstance(remuneration[0], dict):
        pay = remuneration[0]
        minimum = pay.get("MinimumRange")
        maximum = pay.get("MaximumRange")
        interval = pay.get("RateIntervalCode") or ""
        if minimum is not None or maximum is not None:
            salary = f"{minimum if minimum is not None else ''}-{maximum if maximum is not None else ''} {interval}".strip(" -")

    user_area = desc.get("UserArea") or {}
    details = user_area.get("Details") or {}
    description_parts = [desc.get("PositionSummary") or ""]
    duties = details.get("MajorDuties") or []
    if isinstance(duties, list):
        description_parts.extend(str(x) for x in duties if x)
    elif duties:
        description_parts.append(str(duties))
    description = "\n".join(x for x in description_parts if x) or desc.get("QualificationSummary") or ""

    telework = details.get("TeleworkEligible", desc.get("TeleworkEligible"))
    if isinstance(telework, str):
        telework = telework.strip().lower() in {"true", "yes", "1"}
    if not isinstance(telework, bool):
        telework = None

    return {
        "title": desc.get("PositionTitle"),
        "company": desc.get("OrganizationName") or desc.get("DepartmentName"),
        "location": locations or "United States",
        "description": description,
        "url": desc.get("PositionURI"),
        "date_posted": desc.get("PublicationStartDate"),
        "employment_type": employment_type,
        "salary": salary,
        "remote": telework,
        "required_skills": [],
        "tags": [str(x) for x in (desc.get("JobCategory") or []) if x],
        "country": "United States",
    }


async def usajobs(q=None, location=None, results_per_page=100, page=1):
    """Search USAJOBS. Returns [] until both developer credentials are configured."""
    if not USAJOBS_API_KEY or not USAJOBS_USER_AGENT:
        return []
    params = {
        "ResultsPerPage": max(1, min(int(results_per_page or 100), 500)),
        "Page": max(1, int(page or 1)),
    }
    if q and str(q).strip():
        params["Keyword"] = str(q).strip()
    if location and str(location).strip():
        params["LocationName"] = str(location).strip()
    headers = {
        "Host": "data.usajobs.gov",
        "User-Agent": USAJOBS_USER_AGENT,
        "Authorization-Key": USAJOBS_API_KEY,
    }
    payload = await get("https://data.usajobs.gov/api/search", params=params, headers=headers)
    result = (payload.get("SearchResult") or {}) if isinstance(payload, dict) else {}
    items = result.get("SearchResultItems") or []
    return [map_usajobs_item(item) for item in items if isinstance(item, dict)]


async def greenhouse(slug):
    x = await get(f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", {"content": "true"})
    return x.get("jobs", [])


async def lever(slug):
    x = await get(f"https://api.lever.co/v0/postings/{slug}", {"mode": "json"})
    return x if isinstance(x, list) else []


async def ashby(slug):
    x = await get(f"https://api.ashbyhq.com/posting-api/job-board/{slug}")
    return x.get("jobs", [])
