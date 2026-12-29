import csv
from pathlib import Path
FIELDS="job_id source title company location description url date_posted employment_type salary remote required_skills tags country collected_at".split()
def save_jobs_csv(jobs,path="data/jobs.csv"):
    p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open("w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=FIELDS,extrasaction="ignore");w.writeheader()
        for j in jobs:
            x=dict(j);x["required_skills"]=", ".join(x.get("required_skills") or []);x["tags"]=", ".join(x.get("tags") or []);w.writerow(x)
    return str(p)
