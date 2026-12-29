# Smart Job Finder

Upload a CV, collect jobs, and see them ranked with matched and missing skills.

## Run (Python 3.10+)
    python -m venv .venv
    .venv\Scripts\activate          # Windows   (Mac/Linux: source .venv/bin/activate)
    pip install -r requirements.txt
    streamlit run app.py

Test: `python -m pytest`

Offline demo: upload `tests/sample_cvs/cv_data_analyst.pdf`, pick "Sample jobs (demo)".
API keys are optional: copy `.env.example` to `.env` and fill in what you have.

## Who wrote what
| Part | Files | Member |
|---|---|---|
| Job collection | `job_collection/` | Talha Talib |
| CV parsing | `cv_parser.py`, `skills.py` | Samiullah |
| Matching and UI | `matcher.py`, `app.py`, `tests/test_matcher.py` | Atif Hussain |

## Scoring
Final = 0.55 skill + 0.30 text + 0.15 experience.
- Skill: share of the job's known skills found in the CV (0 if the job has none).
- Text: TF-IDF (1-2 words) cosine similarity, divided by the best value in the list, so
  scores are relative to the current search.
- Experience: 100 if the requirement is met or not stated, otherwise proportional.
  If the CV's years are unknown and a job requires some, this part is 0.

## Limits
- Skills not in `skills.py` are invisible. Required years are found by pattern and can be wrong.
- Scanned PDFs are not supported. Sentence embeddings are future work.
- "Saved jobs" are a snapshot from Arbeitnow (100 jobs, many in German).
