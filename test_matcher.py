import json
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from matcher import experience_score, final_score, rank_jobs, required_years  # noqa: E402

PROFILE = json.loads((ROOT / "sample_data/sample_profile.json").read_text())
JOBS = pd.read_csv(ROOT / "sample_data/sample_jobs.csv").to_dict("records")


def test_worked_example():
    assert final_score(75, 60, 100) == pytest.approx(74.25)


def test_order_and_explanations():
    ranked = rank_jobs(JOBS, PROFILE)
    assert ranked[0]["title"] == "Data Analyst"
    assert [j["score"] for j in ranked] == sorted((j["score"] for j in ranked), reverse=True)
    ml = next(j for j in ranked if j["title"].startswith("Machine"))
    assert "python" in ml["matched_skills"] and "docker" in ml["missing_skills"]
    assert ml["experience_score"] == 50


def test_job_without_skills_and_empty_input():
    job = rank_jobs([{"title": "Gardener", "description": None}], PROFILE)[0]
    assert job["skill_score"] == 0 and job["company"] == ""
    assert rank_jobs([], PROFILE) == []


def test_experience():
    assert experience_score(None, 3) == 0
    assert experience_score(None, None) == 100
    assert required_years("3-5 years of experience") == 3
    assert required_years("experience of at least 2 years") == 2
    assert required_years("We were founded 10 years ago.") is None


def test_app_runs():
    from streamlit.testing.v1 import AppTest
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not app.exception
    app.button[0].click().run()
    assert "Upload your CV" in app.error[0].value
