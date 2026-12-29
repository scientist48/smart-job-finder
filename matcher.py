"""Member 3 (Atif Hussain): score, explain and rank jobs against a CV profile.

final = 0.55 * skill + 0.30 * text + 0.15 * experience   (each 0-100)
Text similarity is TF-IDF + cosine. No sentence embeddings are used.
"""
import html
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from skills import extract_skills

WEIGHTS = {"skill": 0.55, "text": 0.30, "experience": 0.15}
FIELDS = ("source", "title", "company", "location", "url", "description")

_N = r"\b(\d{1,2})\s*(?:\+|(?:-|–|to)\s*\d{1,2}\s*\+?)?\s*(?:years?|yrs?|jahren?)\b"
_REQUIRED = (
    re.compile(_N + r"[^.\n;]{0,40}?(?:experience|erfahrung)", re.I),
    re.compile(r"(?:experience|erfahrung)\b[^.\n;\d]{0,25}?" + _N, re.I),
)


def plain_text(value):
    """Remove HTML tags and entities; None becomes an empty string."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def required_years(text):
    """Highest stated minimum (lower end of a range), or None. Over 15 is ignored."""
    found = [int(n) for p in _REQUIRED for n in p.findall(text)]
    return max((n for n in found if 0 < n <= 15), default=None)


def experience_score(candidate, required):
    """100 if nothing is required. Unknown candidate experience earns 0."""
    if not required:
        return 100.0
    if candidate is None:
        return 0.0
    return min(100.0, 100.0 * candidate / required)


def final_score(skill, text, experience):
    return (WEIGHTS["skill"] * skill + WEIGHTS["text"] * text
            + WEIGHTS["experience"] * experience)


def text_scores(cv_text, documents):
    """Cosine similarity, rescaled so the closest job in this list scores 100."""
    if not cv_text.strip() or not documents:
        return [0.0] * len(documents)
    try:
        matrix = TfidfVectorizer(stop_words="english", ngram_range=(1, 2)) \
            .fit_transform([cv_text] + documents)
    except ValueError:  # only stop words or empty text
        return [0.0] * len(documents)
    raw = cosine_similarity(matrix[:1], matrix[1:])[0]
    top = raw.max()
    return [float(100 * r / top) if top > 0 else 0.0 for r in raw]


def rank_jobs(jobs, candidate_profile):
    """Return new job dicts with scores and explanations, best first."""
    jobs = [dict(j) for j in jobs or []]
    for job in jobs:
        for field in FIELDS:
            value = job.get(field)
            job[field] = value if isinstance(value, str) else ""

    candidate = candidate_profile.get("skills") or []
    have = {s.lower() for s in candidate}
    years = candidate_profile.get("years_experience")
    documents = [plain_text(f"{j['title']}. {j['description']}") for j in jobs]
    similarity = text_scores(candidate_profile.get("text") or "", documents)

    for job, document, text in zip(jobs, documents, similarity):
        needed = extract_skills(document)
        matched = [s for s in needed if s in have]
        skill = 100.0 * len(matched) / len(needed) if needed else 0.0
        req = required_years(document)
        exp = experience_score(years, req)
        job.update(
            score=round(final_score(skill, text, exp), 2),
            skill_score=round(skill, 1),
            text_score=round(text, 1),
            experience_score=round(exp, 1),
            matched_skills=matched,
            missing_skills=[s for s in needed if s not in have],
            required_years=req,
        )
    return sorted(jobs, key=lambda j: j["score"], reverse=True)
