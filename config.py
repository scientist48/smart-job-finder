import os
from dotenv import load_dotenv

load_dotenv()


def csv_env(k, default=""):
    return [x.strip() for x in os.getenv(k, default).split(",") if x.strip()]


TIMEOUT = float(os.getenv("REQUEST_TIMEOUT_SECONDS", "20"))
MAX_PER_SOURCE = int(os.getenv("MAX_JOBS_PER_SOURCE", "100"))
LIMIT = int(os.getenv("DEFAULT_RESULT_LIMIT", "200"))
ADZUNA_ID = os.getenv("ADZUNA_APP_ID", "")
ADZUNA_KEY = os.getenv("ADZUNA_APP_KEY", "")
ADZUNA_COUNTRIES = csv_env("ADZUNA_COUNTRIES", "gb,us,ca,au,de,fr,in,za,nl,pl")
JOOBLE_KEY = os.getenv("JOOBLE_API_KEY", "")
USAJOBS_API_KEY = os.getenv("USAJOBS_API_KEY", "")
USAJOBS_USER_AGENT = os.getenv("USAJOBS_USER_AGENT", "")
JOBICY_GEO = os.getenv("JOBICY_GEO", "")
GREENHOUSE = csv_env("GREENHOUSE_BOARD_IDS")
LEVER = csv_env("LEVER_SITE_IDS")
ASHBY = csv_env("ASHBY_BOARD_IDS")
