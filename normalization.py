import hashlib,re
from datetime import datetime,timezone
def now(): return datetime.now(timezone.utc).isoformat()
def clean(v):
    if v is None:return ""
    return re.sub(r"\\s+"," ",str(v)).strip()
def normalize(raw,source):
    title=clean(raw.get("title") or raw.get("position") or raw.get("name"))
    company=clean(raw.get("company") or raw.get("company_name") or raw.get("organization"))
    location=clean(raw.get("location") or raw.get("candidate_required_location") or raw.get("workplace"))
    url=clean(raw.get("url") or raw.get("redirect_url") or raw.get("apply_url") or raw.get("job_url"))
    desc=clean(raw.get("description") or raw.get("description_text") or raw.get("content"))
    remote=raw.get("remote")
    if remote is None:
        probe=(location+" "+desc).lower()
        remote=True if any(x in probe for x in ("remote","work from home","anywhere")) else None
    elif isinstance(remote,str): remote=remote.lower() in ("true","yes","remote","1")
    skills=raw.get("required_skills") or raw.get("skills") or []
    tags=raw.get("tags") or []
    if isinstance(skills,str): skills=[x.strip() for x in re.split(r"[,;|]",skills) if x.strip()]
    if isinstance(tags,str): tags=[x.strip() for x in re.split(r"[,;|]",tags) if x.strip()]
    digest=hashlib.sha1((source+"|"+(url or title+company)).encode()).hexdigest()[:16]
    return {"job_id":source+":"+digest,"source":source,"title":title,"company":company,
      "location":location,"description":desc,"url":url,
      "date_posted":clean(raw.get("date_posted") or raw.get("publication_date") or raw.get("created_at")) or None,
      "employment_type":clean(raw.get("employment_type") or raw.get("job_type") or raw.get("type")) or None,
      "salary":clean(raw.get("salary") or raw.get("salary_range")) or None,"remote":remote,
      "required_skills":skills,"tags":tags,"country":clean(raw.get("country")) or None,"collected_at":now()}
def dedupe(jobs):
    seen=set(); out=[]
    for j in jobs:
        key=(j.get("url") or "").lower().rstrip("/") or (j.get("title","").lower(),j.get("company","").lower())
        if key not in seen:seen.add(key);out.append(j)
    return out
