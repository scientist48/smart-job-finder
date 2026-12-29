"""Member 3 (Atif Hussain): Streamlit page for Smart Job Finder."""
import asyncio
import tempfile
from pathlib import Path

import pandas as pd
import streamlit as st

from cv_parser import CVParseError, parse_cv
from job_collection import collect_jobs
from matcher import plain_text, rank_jobs

ROOT = Path(__file__).parent
SOURCES = {"Live job sites": None,
           "Saved jobs (offline)": ROOT / "data" / "jobs.csv",
           "Sample jobs (demo)": ROOT / "sample_data" / "sample_jobs.csv"}


def load_jobs(choice, keyword, location):
    """Return (jobs, names of failed sources)."""
    path = SOURCES[choice]
    if path is None:
        filters = {"keywords": [keyword] if keyword else [],
                   "locations": [location] if location else []}
        # Only the keyword and location leave this computer, never the CV.
        result = asyncio.run(collect_jobs({}, filters, limit=200))
        failed = [e["source"] for e in result["metadata"]["errors"]]
        return result["jobs"], failed
    jobs = pd.read_csv(path, encoding="utf-8-sig", dtype=str).fillna("").to_dict("records")
    k, place = keyword.lower(), location.lower()
    return [j for j in jobs
            if k in f"{j['title']} {j['description']}".lower()
            and place in j["location"].lower()], []


def read_cv(upload):
    """parse_cv needs a file path, so use a temporary file and delete it."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / f"cv{Path(upload.name).suffix.lower()}"
        path.write_bytes(upload.getvalue())
        return parse_cv(path)


def to_csv(ranked):
    """CSV for Excel. Text that looks like a formula is neutralised."""
    def safe(v):
        v = ", ".join(v) if isinstance(v, list) else v
        return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v
    columns = ["score", "title", "company", "location", "source", "url",
               "skill_score", "text_score", "experience_score",
               "matched_skills", "missing_skills", "required_years"]
    rows = [{c: safe(j[c]) for c in columns} for j in ranked]
    return pd.DataFrame(rows, columns=columns).to_csv(index=False).encode("utf-8-sig")


st.set_page_config(page_title="Smart Job Finder", layout="wide")
st.title("Smart Job Finder")

with st.sidebar:
    upload = st.file_uploader("Your CV", type=["pdf", "docx", "txt"])
    keyword = st.text_input("Job keyword", placeholder="data analyst").strip()
    location = st.text_input("Location (optional)").strip()
    years = st.number_input("Years of experience (optional)", 0.0, 50.0, value=None,
                            step=0.5, help="Overrides the value read from your CV.")
    choice = st.radio("Jobs from", list(SOURCES))
    go = st.button("Rank jobs", type="primary")

if go:
    st.session_state.pop("result", None)
    if upload is None:
        st.error("Upload your CV first (PDF, DOCX or TXT).")
    elif SOURCES[choice] is None and not keyword:
        st.error("Enter a job keyword to search live job sites.")
    else:
        try:
            profile = read_cv(upload)
            if years is not None:
                profile["years_experience"] = years
            with st.spinner("Collecting and ranking jobs…"):
                jobs, failed = load_jobs(choice, keyword, location)
                st.session_state["result"] = (profile, rank_jobs(jobs, profile), failed)
        except CVParseError as error:
            st.error(f"Could not read the CV. {error}")
        except Exception as error:  # keep details (they may hold keys) off the page
            st.error(f"Could not load jobs ({type(error).__name__}). "
                     "Try saved jobs, or check your connection and .env settings.")

if "result" not in st.session_state:
    st.info("Upload your CV, choose where to get jobs, then select Rank jobs.")
    st.stop()

profile, ranked, failed = st.session_state["result"]
found = profile["years_experience"]
st.write(f"**Skills found:** {', '.join(profile['skills']) or 'none'}")
st.write(f"**Experience:** {'not found' if found is None else f'{found} years'}")
if found is None:
    st.warning("Jobs that ask for experience get 0 for that part. "
               "Enter your years in the sidebar and rank again.")
if failed:
    st.warning("These sources failed and were skipped: " + ", ".join(failed))
if not ranked:
    st.info("No jobs found. Try a shorter keyword or clear the location.")
    st.stop()

table = pd.DataFrame(ranked)[["score", "title", "company", "location", "source", "url"]]
st.dataframe(table, hide_index=True, column_config={
    "score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f"),
    "url": st.column_config.LinkColumn("Link", display_text="Open job")})
st.download_button("Download results (CSV)", to_csv(ranked), "ranked_jobs.csv", "text/csv")

st.subheader("Why these jobs match (top 20)")
for job in ranked[:20]:
    with st.expander(f"{job['score']:.0f}  {job['title']} at {job['company'] or 'unknown company'}"):
        st.write(f"Skills {job['skill_score']:.0f}, text similarity {job['text_score']:.0f}, "
                 f"experience {job['experience_score']:.0f}")
        st.write("**Matched:** " + (", ".join(job["matched_skills"]) or "none"))
        st.write("**Missing:** " + (", ".join(job["missing_skills"]) or "none"))
        if not job["matched_skills"] and not job["missing_skills"]:
            st.caption("No known skills were detected in this job.")
        if job["url"].startswith(("http://", "https://")):
            st.link_button("Open job", job["url"])
        st.text(plain_text(job["description"])[:600])
