"""Skills dictionary and skill extraction (Smart Job Finder - CV module).

The same function must be used for CVs and for job descriptions, so both
sides are compared on the same list of normalized skill names.

    from skills import extract_skills
    extract_skills("MS Excel, PowerBI and PostgreSQL")
    # -> ['excel', 'sql', 'power bi']

To add a skill: add a lowercase normalized name with all its spellings
(including the name itself). A space or hyphen in an alias matches any run
of spaces, hyphens or line breaks, so "scikit learn" also matches
"Scikit-Learn".

LIMITATIONS of dictionary-based extraction
  * A skill that is not in SKILLS is invisible.
  * No understanding of meaning: "no experience with Python" still counts
    as python, and "database queries" does not count as sql.
  * Misspellings ("Pyhton") are not detected.
  * Ambiguous words are restricted on purpose: bare "C" and "Go" are not
    matched, "R" only counts inside a list next to another tool, and the
    verb in "to excel in" is skipped (other verb uses can still slip through).
"""

from __future__ import annotations

import re
import unicodedata

SKILLS: dict[str, list[str]] = {
    # Spreadsheets, databases, BI
    "excel": ["excel", "ms excel", "microsoft excel", "advanced excel"],
    "sql": ["sql", "mysql", "postgres", "postgresql", "sql server",
            "mssql", "sqlite", "t-sql", "pl/sql"],
    "power bi": ["power bi", "powerbi"],
    "tableau": ["tableau"],
    "mongodb": ["mongodb", "mongo db"],
    "nosql": ["nosql"],
    # Programming languages
    "python": ["python", "python3"],
    "r": ["r programming", "r language", "rstudio", "r studio"],
    "java": ["java"],
    "javascript": ["javascript"],
    "typescript": ["typescript"],
    "c++": ["c++", "cpp"],
    "c#": ["c#", "c sharp"],
    # Data science and machine learning
    "machine learning": ["machine learning", "ml"],
    "deep learning": ["deep learning"],
    "artificial intelligence": ["artificial intelligence", "ai"],
    "natural language processing": ["natural language processing", "nlp"],
    "computer vision": ["computer vision"],
    "data analysis": ["data analysis", "data analytics"],
    "data visualization": ["data visualization", "data visualisation"],
    "statistics": ["statistics", "statistical analysis"],
    "pandas": ["pandas"],
    "numpy": ["numpy"],
    "matplotlib": ["matplotlib"],
    "scikit-learn": ["scikit learn", "sklearn"],
    "tensorflow": ["tensorflow"],
    "pytorch": ["pytorch"],
    "keras": ["keras"],
    "spark": ["apache spark", "pyspark", "spark sql"],
    "hadoop": ["hadoop"],
    "etl": ["etl"],
    # Web and software
    "html": ["html", "html5"],
    "css": ["css", "css3"],
    "react": ["react.js", "reactjs", "react"],
    "node.js": ["node.js", "nodejs", "node js"],
    "django": ["django"],
    "flask": ["flask"],
    "rest api": ["rest api", "rest apis", "restful api", "restful apis"],
    # Tools and cloud
    "git": ["git", "github", "gitlab"],
    "docker": ["docker"],
    "kubernetes": ["kubernetes", "k8s"],
    "linux": ["linux"],
    "aws": ["aws", "amazon web services"],
    "azure": ["azure", "microsoft azure"],
    "google cloud": ["google cloud", "gcp"],
}

# A skill may not touch a letter, digit or underscore on either side.
# "+" and "#" are also blocked afterwards so that "c" never matches "c++".
_BEFORE = r"(?<![a-z0-9_])"
_AFTER = r"(?![a-z0-9_+#])"

# Extra context rules for names that are also ordinary words or letters.
_R_NEIGHBOURS = r"(?:python|sql|sas|spss|matlab|stata)"
_SPECIAL_PATTERNS: dict[str, list[str]] = {
    "r": [
        rf"\b{_R_NEIGHBOURS} ?(?:,|/|\||&|and) ?r(?![\w&+#'\-]|\.\w)",
        rf"(?<![\w&+#'.\-])r ?(?:,|/|\||&|and) ?{_R_NEIGHBOURS}\b",
    ],
}
# Removed before matching: the verb "excel" in "to excel in", "I excel at".
_EXCEL_VERB = re.compile(r"\b(?:to|i|we|who) excel (?=in\b|at\b)")
_EMAIL_OR_URL = re.compile(r"\S+@\S+|(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|org|net|io)/\S*")


def normalize_text(text: str) -> str:
    """Lowercase, unify odd characters and collapse whitespace.

    Punctuation is kept, so "c++", "c#" and "node.js" survive.
    """
    text = unicodedata.normalize("NFKC", text or "")   # fixes PDF ligatures
    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)  # all dashes -> "-"
    text = text.replace("\u00ad", "")                   # soft hyphen
    return re.sub(r"\s+", " ", text).strip().lower()


def _alias_pattern(alias: str) -> str:
    parts = [re.escape(p) for p in re.split(r"[\s\-]+", alias.lower().strip()) if p]
    return _BEFORE + r"[\s\-]+".join(parts) + _AFTER


def extract_skills(text: str, skills: dict[str, list[str]] | None = None) -> list[str]:
    """Return normalized skill names found in text, without duplicates.

    The result follows the order of the dictionary. Empty or None text
    gives an empty list.
    """
    skills = SKILLS if skills is None else skills
    clean = normalize_text(text)
    clean = _EMAIL_OR_URL.sub(" ", clean)  # "github.com/ali" is not a skill
    clean = _EXCEL_VERB.sub(" ", clean)

    found = []
    for name, aliases in skills.items():
        patterns = [_alias_pattern(a) for a in aliases] + _SPECIAL_PATTERNS.get(name, [])
        if any(re.search(p, clean) for p in patterns):
            found.append(name)
    return found
