
import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .service import collect_jobs
from .export import save_jobs_csv

app = FastAPI(
    title="Smart Job Finder – Job Collection API",
    version="1.0.0"
)

origins = [
    x.strip()
    for x in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173"
    ).split(",")
    if x.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


class Request(BaseModel):
    candidate_profile: dict[str, Any] = Field(default_factory=dict)
    filters: dict[str, Any] = Field(default_factory=dict)
    limit: int = Field(default=200, ge=1, le=1000)


@app.get("/api/health")
async def health():
    return {
        "status": "ok",
        "service": "job-collection",
        "version": "1.0.0"
    }


@app.get("/api/sources")
async def sources():
    from .config import (
        ADZUNA_ID, ADZUNA_KEY, JOOBLE_KEY,
        USAJOBS_API_KEY, USAJOBS_USER_AGENT, JOBICY_GEO,
        GREENHOUSE, LEVER, ASHBY
    )

    return {
        "public_feeds": ["arbeitnow", "remoteok", "himalayas", "jobicy"],
        "credentialed": ["adzuna", "jooble", "usajobs"],
        "company_boards": {
            "greenhouse": GREENHOUSE,
            "lever": LEVER,
            "ashby": ASHBY
        },
        "credential_status": {
            "adzuna_configured": bool(ADZUNA_ID and ADZUNA_KEY),
            "jooble_configured": bool(JOOBLE_KEY),
            "usajobs_configured": bool(USAJOBS_API_KEY and USAJOBS_USER_AGENT)
        },
        "provider_settings": {
            "jobicy_geo": JOBICY_GEO or None
        }
    }


@app.post("/api/jobs/collect")
async def collect(req: Request):
    try:
        result = await collect_jobs(
            req.candidate_profile,
            req.filters,
            req.limit
        )

        try:
            csv_path = Path(__file__).resolve().parent.parent / "data" / "jobs.csv"
            save_jobs_csv(result.get("jobs", []), str(csv_path))

            result["metadata"]["csv_export"] = {
                "status": "success",
                "path": "data/jobs.csv"
            }

        except Exception as export_error:
            result["metadata"]["csv_export"] = {
                "status": "failed",
                "error": str(export_error)[:300]
            }

        return result

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)[:300]
        )
