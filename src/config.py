"""Central project configuration loaded from environment variables."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
SAMPLE_DIR = DATA_DIR / "sample"
REPORTS_DIR = PROJECT_ROOT / "reports"
LOGS_DIR = PROJECT_ROOT / "logs"
SQL_DIR = PROJECT_ROOT / "sql"
SCREENSHOTS_DIR = PROJECT_ROOT / "screenshots"

for _dir in (RAW_DIR, PROCESSED_DIR, SAMPLE_DIR, REPORTS_DIR, LOGS_DIR, SCREENSHOTS_DIR):
    _dir.mkdir(parents=True, exist_ok=True)


def _env_bool(key: str, default: bool = False) -> bool:
    raw = os.getenv(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "y", "on"}


def _env_int(key: str, default: int) -> int:
    raw = os.getenv(key)
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except ValueError:
        return default


def _env_float(key: str, default: float) -> float:
    raw = os.getenv(key)
    if raw is None:
        return default
    try:
        return float(raw.strip())
    except ValueError:
        return default


# Database settings
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5432/german_jobs",
)
USE_SQLITE_FALLBACK = _env_bool("USE_SQLITE_FALLBACK", True)
SQLITE_PATH = PROJECT_ROOT / os.getenv("SQLITE_PATH", "data/german_jobs.db")

# API settings
BA_API_BASE_URL = os.getenv(
    "BA_API_BASE_URL",
    "https://rest.arbeitsagentur.de/jobboerse/jobsuche-service",
).rstrip("/")
BA_API_KEY = os.getenv("BA_API_KEY", "jobboerse-jobsuche")
BA_FETCH_DETAILS = _env_bool("BA_FETCH_DETAILS", False)
BA_MAX_PAGES_PER_QUERY = _env_int("BA_MAX_PAGES_PER_QUERY", 5)
BA_PAGE_SIZE = _env_int("BA_PAGE_SIZE", 100)

ARBEITNOW_API_URL = os.getenv(
    "ARBEITNOW_API_URL",
    "https://www.arbeitnow.com/api/job-board-api",
)
ARBEITNOW_MAX_PAGES = _env_int("ARBEITNOW_MAX_PAGES", 15)

ADZUNA_APP_ID = os.getenv("ADZUNA_APP_ID", "").strip()
ADZUNA_APP_KEY = os.getenv("ADZUNA_APP_KEY", "").strip()
ADZUNA_MAX_PAGES_PER_QUERY = _env_int("ADZUNA_MAX_PAGES_PER_QUERY", 3)
ADZUNA_RESULTS_PER_PAGE = _env_int("ADZUNA_RESULTS_PER_PAGE", 50)

DESTATIS_API_BASE_URL = os.getenv(
    "DESTATIS_API_BASE_URL",
    "https://www-genesis.destatis.de/genesisWS/rest/2020",
).rstrip("/")
DESTATIS_USERNAME = os.getenv("DESTATIS_USERNAME", "").strip()
DESTATIS_PASSWORD = os.getenv("DESTATIS_PASSWORD", "").strip()

# HTTP / pipeline settings
API_REQUEST_TIMEOUT = _env_int("API_REQUEST_TIMEOUT", 20)
API_MAX_RETRIES = _env_int("API_MAX_RETRIES", 3)
API_RATE_LIMIT_DELAY = _env_float("API_RATE_LIMIT_DELAY", 0.35)
API_MAX_WORKERS = _env_int("API_MAX_WORKERS", 4)
TARGET_JOB_COUNT = _env_int("TARGET_JOB_COUNT", 10000)
ALLOW_SAMPLE_FALLBACK = _env_bool("ALLOW_SAMPLE_FALLBACK", True)
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()

# Target job categories for collection and role normalization
TARGET_JOB_ROLES = [
    "Data Analyst",
    "Data Scientist",
    "Business Analyst",
    "Business Intelligence Analyst",
    "Data Engineer",
    "Machine Learning Engineer",
    "AI Engineer",
    "Power BI Developer",
    "SQL Developer",
    "Working Student - Data Analytics",
    "Internship - Data Analytics",
]

# German and English search queries mapped to normalized categories
BA_SEARCH_QUERIES = [
    ("Data Analyst", "Data Analyst"),
    ("Datenanalyst", "Data Analyst"),
    ("Data Scientist", "Data Scientist"),
    ("Business Analyst", "Business Analyst"),
    ("Business Intelligence Analyst", "Business Intelligence Analyst"),
    ("BI Analyst", "Business Intelligence Analyst"),
    ("BI Developer", "Power BI Developer"),
    ("Data Engineer", "Data Engineer"),
    ("Datenbankentwickler", "SQL Developer"),
    ("Machine Learning Engineer", "Machine Learning Engineer"),
    ("AI Engineer", "AI Engineer"),
    ("Kuenstliche Intelligenz", "AI Engineer"),
    ("Power BI", "Power BI Developer"),
    ("SQL Developer", "SQL Developer"),
    ("SQL Entwickler", "SQL Developer"),
    ("Werkstudent Data", "Working Student - Data Analytics"),
    ("Werkstudent Analytics", "Working Student - Data Analytics"),
    ("Werkstudent Business Intelligence", "Working Student - Data Analytics"),
    ("Praktikum Data", "Internship - Data Analytics"),
    ("Praktikum Analytics", "Internship - Data Analytics"),
    ("Praktikant Business Intelligence", "Internship - Data Analytics"),
]

# Canonical dataset columns required across the pipeline
DATASET_COLUMNS = [
    "job_id",
    "job_title",
    "normalized_role",
    "company_name",
    "industry",
    "city",
    "federal_state",
    "country",
    "latitude",
    "longitude",
    "salary_min",
    "salary_max",
    "salary_average",
    "salary_currency",
    "salary_period",
    "salary_disclosed",
    "employment_type",
    "experience_level",
    "required_experience_years",
    "education_level",
    "required_skills",
    "programming_languages",
    "german_language_requirement",
    "english_language_requirement",
    "remote_work_type",
    "visa_sponsorship",
    "job_description",
    "job_posting_date",
    "collection_date",
    "job_url",
    "data_source",
    "is_sample_data",
]

# All 16 German federal states with representative coordinates & major cities
GERMAN_STATES: dict[str, tuple[float, float]] = {
    "Baden-Württemberg": (48.6616, 9.3501),
    "Bavaria": (48.7904, 11.4979),
    "Berlin": (52.5200, 13.4050),
    "Brandenburg": (52.4125, 12.5316),
    "Bremen": (53.0793, 8.8017),
    "Hamburg": (53.5511, 9.9937),
    "Hesse": (50.6521, 9.1624),
    "Lower Saxony": (52.6367, 9.8451),
    "Mecklenburg-Western Pomerania": (53.6127, 12.4296),
    "North Rhine-Westphalia": (51.4332, 7.6616),
    "Rhineland-Palatinate": (49.9129, 7.4500),
    "Saarland": (49.3964, 7.0230),
    "Saxony": (51.1045, 13.2017),
    "Saxony-Anhalt": (51.9503, 11.6923),
    "Schleswig-Holstein": (54.2194, 9.6961),
    "Thuringia": (50.7440, 11.0000),
}

# German/English/abbreviation aliases -> English canonical federal state name
STATE_ALIASES: dict[str, str] = {
    "baden-württemberg": "Baden-Württemberg",
    "baden-wuerttemberg": "Baden-Württemberg",
    "baden württemberg": "Baden-Württemberg",
    "bw": "Baden-Württemberg",
    "bayern": "Bavaria",
    "bavaria": "Bavaria",
    "by": "Bavaria",
    "berlin": "Berlin",
    "be": "Berlin",
    "brandenburg": "Brandenburg",
    "bb": "Brandenburg",
    "bremen": "Bremen",
    "hb": "Bremen",
    "hamburg": "Hamburg",
    "hh": "Hamburg",
    "hessen": "Hesse",
    "hesse": "Hesse",
    "he": "Hesse",
    "niedersachsen": "Lower Saxony",
    "lower saxony": "Lower Saxony",
    "ni": "Lower Saxony",
    "mecklenburg-vorpommern": "Mecklenburg-Western Pomerania",
    "mecklenburg-western pomerania": "Mecklenburg-Western Pomerania",
    "mv": "Mecklenburg-Western Pomerania",
    "nordrhein-westfalen": "North Rhine-Westphalia",
    "north rhine-westphalia": "North Rhine-Westphalia",
    "nrw": "North Rhine-Westphalia",
    "nw": "North Rhine-Westphalia",
    "rheinland-pfalz": "Rhineland-Palatinate",
    "rhineland-palatinate": "Rhineland-Palatinate",
    "rp": "Rhineland-Palatinate",
    "saarland": "Saarland",
    "sl": "Saarland",
    "sachsen": "Saxony",
    "saxony": "Saxony",
    "sn": "Saxony",
    "sachsen-anhalt": "Saxony-Anhalt",
    "saxony-anhalt": "Saxony-Anhalt",
    "st": "Saxony-Anhalt",
    "schleswig-holstein": "Schleswig-Holstein",
    "sh": "Schleswig-Holstein",
    "thüringen": "Thuringia",
    "thueringen": "Thuringia",
    "thuringia": "Thuringia",
    "th": "Thuringia",
}

# Major German cities -> (canonical_city, federal_state, lat, lon)
CITY_LOOKUP: dict[str, tuple[str, str, float, float]] = {
    "berlin": ("Berlin", "Berlin", 52.5200, 13.4050),
    "münchen": ("Munich", "Bavaria", 48.1351, 11.5820),
    "muenchen": ("Munich", "Bavaria", 48.1351, 11.5820),
    "munich": ("Munich", "Bavaria", 48.1351, 11.5820),
    "hamburg": ("Hamburg", "Hamburg", 53.5511, 9.9937),
    "frankfurt": ("Frankfurt am Main", "Hesse", 50.1109, 8.6821),
    "frankfurt am main": ("Frankfurt am Main", "Hesse", 50.1109, 8.6821),
    "frankfurt/main": ("Frankfurt am Main", "Hesse", 50.1109, 8.6821),
    "köln": ("Cologne", "North Rhine-Westphalia", 50.9375, 6.9603),
    "koeln": ("Cologne", "North Rhine-Westphalia", 50.9375, 6.9603),
    "cologne": ("Cologne", "North Rhine-Westphalia", 50.9375, 6.9603),
    "düsseldorf": ("Düsseldorf", "North Rhine-Westphalia", 51.2277, 6.7735),
    "duesseldorf": ("Düsseldorf", "North Rhine-Westphalia", 51.2277, 6.7735),
    "dusseldorf": ("Düsseldorf", "North Rhine-Westphalia", 51.2277, 6.7735),
    "stuttgart": ("Stuttgart", "Baden-Württemberg", 48.7758, 9.1829),
    "dortmund": ("Dortmund", "North Rhine-Westphalia", 51.5136, 7.4653),
    "essen": ("Essen", "North Rhine-Westphalia", 51.4556, 7.0116),
    "leipzig": ("Leipzig", "Saxony", 51.3397, 12.3731),
    "bremen": ("Bremen", "Bremen", 53.0793, 8.8017),
    "dresden": ("Dresden", "Saxony", 51.0504, 13.7373),
    "hannover": ("Hanover", "Lower Saxony", 52.3759, 9.7320),
    "hanover": ("Hanover", "Lower Saxony", 52.3759, 9.7320),
    "nürnberg": ("Nuremberg", "Bavaria", 49.4521, 11.0767),
    "nuernberg": ("Nuremberg", "Bavaria", 49.4521, 11.0767),
    "nuremberg": ("Nuremberg", "Bavaria", 49.4521, 11.0767),
    "duisburg": ("Duisburg", "North Rhine-Westphalia", 51.4344, 6.7623),
    "bochum": ("Bochum", "North Rhine-Westphalia", 51.4818, 7.2162),
    "wuppertal": ("Wuppertal", "North Rhine-Westphalia", 51.2562, 7.1508),
    "bielefeld": ("Bielefeld", "North Rhine-Westphalia", 52.0302, 8.5325),
    "bonn": ("Bonn", "North Rhine-Westphalia", 50.7374, 7.0982),
    "münster": ("Münster", "North Rhine-Westphalia", 51.9607, 7.6261),
    "muenster": ("Münster", "North Rhine-Westphalia", 51.9607, 7.6261),
    "karlsruhe": ("Karlsruhe", "Baden-Württemberg", 49.0069, 8.4037),
    "mannheim": ("Mannheim", "Baden-Württemberg", 49.4875, 8.4660),
    "augsburg": ("Augsburg", "Bavaria", 48.3705, 10.8978),
    "wiesbaden": ("Wiesbaden", "Hesse", 50.0782, 8.2398),
    "mönchengladbach": ("Mönchengladbach", "North Rhine-Westphalia", 51.1805, 6.4428),
    "braunschweig": ("Braunschweig", "Lower Saxony", 52.2689, 10.5268),
    "kiel": ("Kiel", "Schleswig-Holstein", 54.3233, 10.1228),
    "chemnitz": ("Chemnitz", "Saxony", 50.8278, 12.9214),
    "aachen": ("Aachen", "North Rhine-Westphalia", 50.7753, 6.0839),
    "halle": ("Halle (Saale)", "Saxony-Anhalt", 51.4969, 11.9688),
    "halle (saale)": ("Halle (Saale)", "Saxony-Anhalt", 51.4969, 11.9688),
    "magdeburg": ("Magdeburg", "Saxony-Anhalt", 52.1205, 11.6276),
    "freiburg": ("Freiburg im Breisgau", "Baden-Württemberg", 47.9990, 7.8421),
    "freiburg im breisgau": ("Freiburg im Breisgau", "Baden-Württemberg", 47.9990, 7.8421),
    "lübeck": ("Lübeck", "Schleswig-Holstein", 53.8655, 10.6866),
    "luebeck": ("Lübeck", "Schleswig-Holstein", 53.8655, 10.6866),
    "erfurt": ("Erfurt", "Thuringia", 50.9848, 11.0299),
    "rostock": ("Rostock", "Mecklenburg-Western Pomerania", 54.0924, 12.0991),
    "mainz": ("Mainz", "Rhineland-Palatinate", 49.9929, 8.2473),
    "kassel": ("Kassel", "Hesse", 51.3127, 9.4797),
    "saarbrücken": ("Saarbrücken", "Saarland", 49.2402, 6.9969),
    "saarbruecken": ("Saarbrücken", "Saarland", 49.2402, 6.9969),
    "potsdam": ("Potsdam", "Brandenburg", 52.3906, 13.0645),
    "ludwigshafen": ("Ludwigshafen am Rhein", "Rhineland-Palatinate", 49.4774, 8.4452),
    "oldenburg": ("Oldenburg", "Lower Saxony", 53.1435, 8.2146),
    "heidelberg": ("Heidelberg", "Baden-Württemberg", 49.3988, 8.6724),
    "darmstadt": ("Darmstadt", "Hesse", 49.8728, 8.6512),
    "regensburg": ("Regensburg", "Bavaria", 49.0134, 12.1016),
    "ingolstadt": ("Ingolstadt", "Bavaria", 48.7665, 11.4258),
    "würzburg": ("Würzburg", "Bavaria", 49.7913, 9.9534),
    "wuerzburg": ("Würzburg", "Bavaria", 49.7913, 9.9534),
    "wolfsburg": ("Wolfsburg", "Lower Saxony", 52.4227, 10.7865),
    "ulm": ("Ulm", "Baden-Württemberg", 48.4011, 9.9876),
    "heilbronn": ("Heilbronn", "Baden-Württemberg", 49.1427, 9.2109),
    "göttingen": ("Göttingen", "Lower Saxony", 51.5413, 9.9158),
    "goettingen": ("Göttingen", "Lower Saxony", 51.5413, 9.9158),
    "erlangen": ("Erlangen", "Bavaria", 49.5897, 11.0120),
    "jena": ("Jena", "Thuringia", 50.9271, 11.5892),
    "walldorf": ("Walldorf", "Baden-Württemberg", 49.3063, 8.6428),
    "koblenz": ("Koblenz", "Rhineland-Palatinate", 50.3569, 7.5890),
    "trier": ("Trier", "Rhineland-Palatinate", 49.7499, 6.6371),
    "schwerin": ("Schwerin", "Mecklenburg-Western Pomerania", 53.6355, 11.4012),
    "osnabrück": ("Osnabrück", "Lower Saxony", 52.2799, 8.0472),
    "osnabrueck": ("Osnabrück", "Lower Saxony", 52.2799, 8.0472),
    "eschborn": ("Eschborn", "Hesse", 50.1433, 8.5700),
    "herzogenaurach": ("Herzogenaurach", "Bavaria", 49.5692, 10.8834),
    "leverkusen": ("Leverkusen", "North Rhine-Westphalia", 51.0459, 7.0192),
    "paderborn": ("Paderborn", "North Rhine-Westphalia", 51.7189, 8.7575),
    "weimar": ("Weimar", "Thuringia", 50.9795, 11.3235),
    "flensburg": ("Flensburg", "Schleswig-Holstein", 54.7937, 9.4469),
    "cottbus": ("Cottbus", "Brandenburg", 51.7563, 14.3329),
    "kaiserslautern": ("Kaiserslautern", "Rhineland-Palatinate", 49.4401, 7.7491),
    "offenbach": ("Offenbach am Main", "Hesse", 50.0956, 8.7761),
    "böblingen": ("Böblingen", "Baden-Württemberg", 48.6857, 9.0114),
    "sindelfingen": ("Sindelfingen", "Baden-Württemberg", 48.7133, 9.0029),
    "friedrichshafen": ("Friedrichshafen", "Baden-Württemberg", 47.6542, 9.4792),
    "kempten": ("Kempten", "Bavaria", 47.7267, 10.3168),
    "braunschw": ("Braunschweig", "Lower Saxony", 52.2689, 10.5268),
    "gütersloh": ("Gütersloh", "North Rhine-Westphalia", 51.9069, 8.3785),
    "guetersloh": ("Gütersloh", "North Rhine-Westphalia", 51.9069, 8.3785),
    "kaisersl": ("Kaiserslautern", "Rhineland-Palatinate", 49.4401, 7.7491),
    "neuss": ("Neuss", "North Rhine-Westphalia", 51.2042, 6.6880),
    "krefeld": ("Krefeld", "North Rhine-Westphalia", 51.3388, 6.5853),
    "oberhausen": ("Oberhausen", "North Rhine-Westphalia", 51.4963, 6.8638),
    "hagen": ("Hagen", "North Rhine-Westphalia", 51.3671, 7.4633),
    "hamm": ("Hamm", "North Rhine-Westphalia", 51.6739, 7.8160),
    "mülheim": ("Mülheim an der Ruhr", "North Rhine-Westphalia", 51.4275, 6.8825),
    "solingen": ("Solingen", "North Rhine-Westphalia", 51.1652, 7.0845),
    "reutlingen": ("Reutlingen", "Baden-Württemberg", 48.4914, 9.2043),
    "tübingen": ("Tübingen", "Baden-Württemberg", 48.5216, 9.0576),
    "tuebingen": ("Tübingen", "Baden-Württemberg", 48.5216, 9.0576),
    "konstanz": ("Konstanz", "Baden-Württemberg", 47.6779, 9.1732),
    "garching": ("Garching bei München", "Bavaria", 48.2489, 11.6514),
    "unterschleißheim": ("Unterschleißheim", "Bavaria", 48.2800, 11.5764),
    "bad homburg": ("Bad Homburg", "Hesse", 50.2268, 8.6181),
}


def setup_logging(name: str = "german_jobs", log_file: str | None = "etl.log") -> logging.Logger:
    """Configure console and optional file logging without duplicate handlers."""
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    level = getattr(logging, LOG_LEVEL, logging.INFO)
    logger.setLevel(level)
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(formatter)
    logger.addHandler(console)

    if log_file:
        LOGS_DIR.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(LOGS_DIR / log_file, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
