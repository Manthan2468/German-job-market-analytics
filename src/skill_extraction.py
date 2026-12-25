"""Bilingual (German & English) rule-based extractor for job attributes.

Extracts structured fields strictly from text actually present in a posting:
- Technical skills & programming languages
- German and English CEFR language requirements (A1-C2)
- Visa sponsorship mentions
- Remote / hybrid / on-site work model
- Experience level and required years
- Education level
- Explicit salary figures in EUR

Whenever a signal is missing from the posting text, it returns "Unknown" or None
so missing data is never confused with a negative requirement.
"""

from __future__ import annotations

import re
from typing import Any

# Skill taxonomy: canonical name -> (category, regex pattern)
SKILL_TAXONOMY: dict[str, tuple[str, str]] = {
    # Programming languages
    "Python": ("Programming Language", r"\bpython\b"),
    "SQL": ("Programming Language", r"\bsql\b|\bmysql\b|\bpostgresql\b|\bpostgres\b|\bt-sql\b|\bpl/sql\b"),
    "R": ("Programming Language", r"(?:(?<=[,\s/(])R(?=[,\s/)])|\br-studio\b|\brstudio\b|\btidyverse\b)"),
    "Scala": ("Programming Language", r"\bscala\b"),
    "Java": ("Programming Language", r"\bjava\b(?!script)"),
    "JavaScript": ("Programming Language", r"\bjavascript\b|\bnode\.?js\b"),
    "TypeScript": ("Programming Language", r"\btypescript\b"),
    "C++": ("Programming Language", r"c\+\+"),
    "C#": ("Programming Language", r"(?<!\w)c#(?!\w)"),
    "Bash": ("Programming Language", r"\bbash\b|\bshell\s*script"),
    "Julia": ("Programming Language", r"\bjulia\b"),
    "DAX": ("Programming Language", r"\bdax\b"),
    "VBA": ("Programming Language", r"\bvba\b|\bmacros?\b"),
    # BI & Visualization
    "Power BI": ("BI & Visualization", r"\bpower\s*bi\b|\bpowerbi\b"),
    "Tableau": ("BI & Visualization", r"\btableau\b"),
    "Looker": ("BI & Visualization", r"\blooker\b|\blooker\s*studio\b|\bdata\s*studio\b"),
    "Qlik": ("BI & Visualization", r"\bqlik\b|\bqliksense\b|\bqlik\s*sense\b|\bqlikview\b"),
    "Excel": ("BI & Visualization", r"\bexcel\b|\bpivot\s*tables?\b"),
    "Power Query": ("BI & Visualization", r"\bpower\s*query\b"),
    "SAP Analytics Cloud": ("BI & Visualization", r"\bsap\s*analytics\s*cloud\b|\bsac\b"),
    "Superset": ("BI & Visualization", r"\bsuperset\b"),
    "Metabase": ("BI & Visualization", r"\bmetabase\b"),
    "Plotly": ("BI & Visualization", r"\bplotly\b"),
    "Matplotlib": ("BI & Visualization", r"\bmatplotlib\b"),
    "Seaborn": ("BI & Visualization", r"\bseaborn\b"),
    "Streamlit": ("BI & Visualization", r"\bstreamlit\b"),
    # Databases & Warehouses
    "PostgreSQL": ("Database", r"\bpostgresql\b|\bpostgres\b"),
    "MySQL": ("Database", r"\bmysql\b|\bmariadb\b"),
    "SQL Server": ("Database", r"\bsql\s*server\b|\bmssql\b"),
    "Oracle": ("Database", r"\boracle\b"),
    "Snowflake": ("Database", r"\bsnowflake\b"),
    "BigQuery": ("Database", r"\bbigquery\b|\bbig\s*query\b"),
    "Redshift": ("Database", r"\bredshift\b"),
    "Databricks": ("Database", r"\bdatabricks\b"),
    "Synapse": ("Database", r"\bsynapse\b"),
    "MongoDB": ("Database", r"\bmongodb\b"),
    "Elasticsearch": ("Database", r"\belasticsearch\b"),
    "Redis": ("Database", r"\bredis\b"),
    "ClickHouse": ("Database", r"\bclickhouse\b"),
    # Cloud Platforms
    "AWS": ("Cloud", r"\baws\b|\bamazon\s*web\s*services\b"),
    "Azure": ("Cloud", r"\bazure\b"),
    "GCP": ("Cloud", r"\bgcp\b|\bgoogle\s*cloud\b"),
    # Data Engineering & Workflow
    "Apache Spark": ("Data Engineering", r"\bspark\b|\bpyspark\b"),
    "Apache Airflow": ("Data Engineering", r"\bairflow\b"),
    "dbt": ("Data Engineering", r"\bdbt\b"),
    "Kafka": ("Data Engineering", r"\bkafka\b"),
    "ETL / ELT": ("Data Engineering", r"\betl\b|\belt\b"),
    "Docker": ("DevOps & MLOps", r"\bdocker\b"),
    "Kubernetes": ("DevOps & MLOps", r"\bkubernetes\b|\bk8s\b"),
    "Terraform": ("DevOps & MLOps", r"\bterraform\b"),
    "Git": ("DevOps & MLOps", r"\bgit\b|\bgithub\b|\bgitlab\b"),
    "CI/CD": ("DevOps & MLOps", r"\bci/cd\b|\bci-cd\b|\bjenkins\b|\bgithub\s*actions\b"),
    "Linux": ("DevOps & MLOps", r"\blinux\b"),
    "REST API": ("Data Engineering", r"\brest\s*api\b|\bapis?\b"),
    # Analytics, Stats & ML/AI
    "Pandas": ("Python Ecosystem", r"\bpandas\b"),
    "NumPy": ("Python Ecosystem", r"\bnumpy\b"),
    "Polars": ("Python Ecosystem", r"\bpolars\b"),
    "Scikit-learn": ("ML & AI", r"\bscikit[- ]?learn\b|\bsklearn\b"),
    "TensorFlow": ("ML & AI", r"\btensorflow\b"),
    "PyTorch": ("ML & AI", r"\bpytorch\b"),
    "NLP": ("ML & AI", r"\bnlp\b|\bnatural\s*language\s*processing\b"),
    "LLMs / GenAI": ("ML & AI", r"\bllm\b|\blarge\s*language\s*model|\bgenai\b|\bgenerative\s*ai\b|\brag\b|\bopenai\b|\blangchain\b"),
    "MLflow": ("DevOps & MLOps", r"\bmlflow\b"),
    "Statistics": ("Analytics", r"\bstatistics?\b|\bstatistik\b|\bhypothesis\s*test|\ba/b[- ]test"),
    "Data Modeling": ("Analytics", r"\bdata\s*model|\bdatenmodell|\bstar\s*schema\b|\bdimensional\s*model"),
    # Enterprise / German ecosystem
    "SAP": ("Enterprise", r"\bsap\b|\bsap\s*bw\b|\bs/4hana\b|\bhana\b"),
    "Salesforce": ("Enterprise", r"\bsalesforce\b"),
    "Jira": ("Collaboration", r"\bjira\b"),
    "Confluence": ("Collaboration", r"\bconfluence\b"),
    "Agile / Scrum": ("Collaboration", r"\bagile\b|\bscrum\b|\bkanban\b"),
    "KNIME": ("BI & Visualization", r"\bknime\b"),
    "Alteryx": ("BI & Visualization", r"\balteryx\b"),
}

PROGRAMMING_LANGUAGES = {
    name for name, (cat, _) in SKILL_TAXONOMY.items() if cat == "Programming Language"
}

_COMPILED_SKILLS: dict[str, tuple[str, re.Pattern[str]]] = {
    name: (cat, re.compile(pattern, re.IGNORECASE))
    for name, (cat, pattern) in SKILL_TAXONOMY.items()
}

CEFR_ORDER = ["A1", "A2", "B1", "B2", "C1", "C2"]

GERMAN_PATTERNS = [
    (re.compile(r"\b(?:deutsch|german)[^.\n;]{0,40}\b(c2|muttersprachlich|native)\b|\b(c2|native)\b[^.\n;]{0,25}\b(?:deutsch|german)", re.I), "C2"),
    (re.compile(r"\b(?:deutsch|german)[^.\n;]{0,40}\b(c1|verhandlungssicher|fließend|fliessend|fluent|business\s*fluent)\b|\b(c1|verhandlungssicher|fließend|fliessend|fluent)\b[^.\n;]{0,25}\b(?:deutsch|german)", re.I), "C1"),
    (re.compile(r"\b(?:deutsch|german)[^.\n;]{0,40}\b(b2|sehr\s*gut|good\s*command|upper[- ]intermediate)\b|\b(b2)\b[^.\n;]{0,25}\b(?:deutsch|german)", re.I), "B2"),
    (re.compile(r"\b(?:deutsch|german)[^.\n;]{0,40}\b(b1|gut|intermediate|conversational)\b|\b(b1)\b[^.\n;]{0,25}\b(?:deutsch|german)", re.I), "B1"),
    (re.compile(r"\b(?:deutsch|german)[^.\n;]{0,40}\b(a2|basic|grundkenntnisse)\b|\b(a2)\b[^.\n;]{0,25}\b(?:deutsch|german)", re.I), "A2"),
    (re.compile(r"\b(?:deutsch|german)[^.\n;]{0,40}\b(a1)\b|\b(a1)\b[^.\n;]{0,25}\b(?:deutsch|german)", re.I), "A1"),
    (re.compile(r"\b(no\s+german\s+(?:required|needed)|german\s+is\s+not\s+required|kein(?:e)?\s+deutsch(?:kenntnisse)?\s+(?:erforderlich|nötig|noetig)|german\s+(?:is\s+a\s+plus|nice\s+to\s+have|optional))\b", re.I), "Not Required / Optional"),
]

ENGLISH_PATTERNS = [
    (re.compile(r"\b(?:englisch|english)[^.\n;]{0,40}\b(c2|native|muttersprachlich)\b", re.I), "C2"),
    (re.compile(r"\b(?:englisch|english)[^.\n;]{0,40}\b(c1|fluent|verhandlungssicher|fließend|fliessend|business\s*fluent)\b|\b(fluent|verhandlungssicher|fließend|fliessend)\b[^.\n;]{0,25}\b(?:englisch|english)", re.I), "C1"),
    (re.compile(r"\b(?:englisch|english)[^.\n;]{0,40}\b(b2|sehr\s*gut|very\s*good|proficient)\b|\b(b2)\b[^.\n;]{0,25}\b(?:englisch|english)", re.I), "B2"),
    (re.compile(r"\b(?:englisch|english)[^.\n;]{0,40}\b(b1|gut|good|working\s*knowledge)\b|\b(b1)\b[^.\n;]{0,25}\b(?:englisch|english)", re.I), "B1"),
    (re.compile(r"\b(?:englisch|english)[^.\n;]{0,40}\b(a2|basic|grundkenntnisse)\b", re.I), "A2"),
    (re.compile(r"\b(?:english[- ]speaking|working\s+language\s+is\s+english|company\s+language\s+is\s+english|english\s+only|internationale[sr]?\s+team)\b", re.I), "Required (Level Unspecified)"),
]

ENGLISH_FRIENDLY_PATTERNS = re.compile(
    r"\b("
    r"no\s+german\s+(?:required|needed)|"
    r"german\s+(?:is\s+)?not\s+required|"
    r"german\s+(?:is\s+)?(?:a\s+plus|optional|nice\s+to\s+have)|"
    r"kein(?:e)?\s+deutsch(?:kenntnisse)?\s+(?:erforderlich|nötig|noetig)|"
    r"working\s+language\s+is\s+english|"
    r"company\s+language\s+is\s+english|"
    r"english[- ]speaking\s+(?:team|environment|workplace|role)|"
    r"english\s+only"
    r")\b",
    re.IGNORECASE,
)

VISA_SPONSOR_YES = re.compile(
    r"\b("
    r"visa\s+sponsorship|"
    r"sponsor(?:ing|s)?\s+(?:your\s+)?(?:work\s+)?visa|"
    r"blue\s*card\s+(?:support|sponsorship|eligible)|"
    r"relocation\s+(?:and\s+visa|support|package|assistance)|"
    r"visum(?:unterstützung|s?support)?|"
    r"arbeitsgenehmigung.{0,20}unterstütz"
    r")\b",
    re.IGNORECASE,
)
VISA_SPONSOR_NO = re.compile(
    r"\b("
    r"no\s+visa\s+sponsorship|"
    r"unable\s+to\s+sponsor|"
    r"cannot\s+sponsor\s+visa|"
    r"keine?\s+visum"
    r")\b",
    re.IGNORECASE,
)

REMOTE_PATTERNS = re.compile(
    r"\b(100\s*%\s*remote|fully\s*remote|full\s*remote|komplett\s*remote|ortsunabhängig|anywhere\s+in\s+germany)\b",
    re.IGNORECASE,
)
HYBRID_PATTERNS = re.compile(
    r"\b(hybrid|mobiles?\s*arbeiten|home[\s-]*office|flexibles?\s*arbeiten|remote\s*option|teilweise\s*remote|days?\s*(?:in|from)\s*(?:the\s*)?office|tage\s*im\s*büro)\b",
    re.IGNORECASE,
)
ONSITE_PATTERNS = re.compile(
    r"\b(on[- ]?site\s*only|vor\s*ort|präsenz(?:pflicht|arbeit)?|100\s*%\s*vor\s*ort|no\s+remote)\b",
    re.IGNORECASE,
)

EXP_YEARS_PATTERNS = [
    re.compile(r"\b(\d{1,2})\s*(?:\+|plus|bis|-|–|to)?\s*(\d{1,2})?\s*(?:years?|yrs?|jahre[n]?)\b[^.\n]{0,30}\b(?:experience|erfahrung|berufserfahrung)?", re.I),
    re.compile(r"\bmindestens\s*(\d{1,2})\s*jahre[n]?\b", re.I),
    re.compile(r"\bat\s+least\s*(\d{1,2})\s*years?\b", re.I),
]

SALARY_ANNUAL_PATTERNS = [
    re.compile(
        r"(?:€|eur|euro)\s*(\d{1,3})[.,]?(\d{3})?\s*(?:-|–|to|bis)\s*(?:€|eur|euro)?\s*(\d{1,3})[.,]?(\d{3})?",
        re.I,
    ),
    re.compile(
        r"(\d{1,3})[.,](\d{3})\s*(?:-|–|to|bis)\s*(\d{1,3})[.,](\d{3})\s*(?:€|eur|euro)",
        re.I,
    ),
    re.compile(
        r"\b(\d{2,3})\s*k\s*(?:-|–|to|bis)\s*(\d{2,3})\s*k\s*(?:€|eur|euro)?",
        re.I,
    ),
]


def extract_skills(text: str) -> tuple[list[str], list[str]]:
    """Return sorted (all_skills, programming_languages) mentioned in text."""
    if not text:
        return [], []
    found_skills: list[str] = []
    found_langs: list[str] = []
    for skill, (category, pattern) in _COMPILED_SKILLS.items():
        if pattern.search(text):
            found_skills.append(skill)
            if category == "Programming Language":
                found_langs.append(skill)
    return sorted(found_skills), sorted(found_langs)


def extract_skill_category(skill_name: str) -> str:
    """Lookup category for a canonical skill name."""
    meta = SKILL_TAXONOMY.get(skill_name)
    return meta[0] if meta else "Other"


def extract_german_requirement(text: str) -> str:
    """Return CEFR level (A1-C2), 'Not Required / Optional', or 'Unknown'."""
    if not text:
        return "Unknown"
    for pattern, label in GERMAN_PATTERNS:
        if pattern.search(text):
            return label
    # General German mention without level
    if re.search(r"\b(deutschkenntnisse|german\s+language\s+skills|gute\s+deutschkenntnisse|sehr\s+gute\s+deutschkenntnisse)\b", text, re.I):
        return "Required (Level Unspecified)"
    return "Unknown"


def extract_english_requirement(text: str) -> str:
    """Return English CEFR level, 'Required (Level Unspecified)', or 'Unknown'."""
    if not text:
        return "Unknown"
    for pattern, label in ENGLISH_PATTERNS:
        if pattern.search(text):
            return label
    return "Unknown"


def accepts_english_only(text: str, german_req: str) -> bool:
    """True only when a posting explicitly says German is not required or English is the working language."""
    if german_req == "Not Required / Optional":
        return True
    if text and ENGLISH_FRIENDLY_PATTERNS.search(text):
        return True
    return False


def extract_visa_sponsorship(text: str) -> str:
    """Return 'Yes', 'No', or 'Unknown' based strictly on explicit text."""
    if not text:
        return "Unknown"
    if VISA_SPONSOR_NO.search(text):
        return "No"
    if VISA_SPONSOR_YES.search(text):
        return "Yes"
    return "Unknown"


def extract_remote_type(title: str, text: str, remote_hint: str = "Unknown") -> str:
    """Classify work model as Remote, Hybrid, On-site, or Unknown."""
    combined = f"{title} {text}".strip()
    if remote_hint == "Remote":
        return "Remote"
    if REMOTE_PATTERNS.search(combined):
        return "Remote"
    if HYBRID_PATTERNS.search(combined):
        return "Hybrid"
    if remote_hint == "Remote / Hybrid (mentioned)":
        return "Hybrid"
    if ONSITE_PATTERNS.search(combined):
        return "On-site"
    return "Unknown"


def extract_experience_years(text: str) -> float | None:
    """Extract plausible minimum required years of experience (0-15), or None."""
    if not text:
        return None
    for pat in EXP_YEARS_PATTERNS:
        match = pat.search(text)
        if match:
            try:
                val = int(match.group(1))
                if 0 <= val <= 15:
                    return float(val)
            except (ValueError, IndexError):
                continue
    return None


def extract_experience_level(title: str, emp_type: str, text: str, exp_years: float | None) -> str:
    """Classify seniority using title, contract type, and explicit years."""
    t_low = (title or "").lower()
    e_low = (emp_type or "").lower()
    combined = f"{t_low} {text.lower()[:600]}" if text else t_low

    if "werkstudent" in t_low or "working student" in t_low or "student" in e_low:
        return "Working Student"
    if "praktik" in t_low or "intern" in t_low or "intern" in e_low:
        return "Internship"
    if re.search(r"\b(lead|principal|staff|head\s+of|director|vp|teamlead|team\s+lead|architect)\b", t_low):
        return "Lead / Principal"
    if re.search(r"\b(senior|sr\.?|experienced)\b", t_low):
        return "Senior"
    if re.search(r"\b(junior|jr\.?|entry[- ]level|berufseinst|absolvent|graduate|trainee|associate)\b", t_low):
        return "Entry-Level"
    if re.search(r"\b(mid[- ]level|intermediate|professional|regular)\b", combined):
        return "Mid-Level"

    if exp_years is not None:
        if exp_years <= 1:
            return "Entry-Level"
        if exp_years <= 4:
            return "Mid-Level"
        if exp_years <= 7:
            return "Senior"
        return "Lead / Principal"
    return "Unknown"


def extract_education_level(text: str) -> str:
    """Identify highest/explicit degree requirement mentioned, else 'Unknown'."""
    if not text:
        return "Unknown"
    if re.search(r"\b(ph\.?d|doctorate|promotion|doktor)\b", text, re.I):
        return "PhD / Doctorate"
    if re.search(r"\b(master(?:'s)?|m\.?\s*sc\.?|diplom|magister)\b", text, re.I):
        return "Master's Degree"
    if re.search(r"\b(bachelor(?:'s)?|b\.?\s*sc\.?|studium|university\s+degree|hochschulabschluss|akademischer\s+abschluss)\b", text, re.I):
        return "Bachelor's Degree"
    if re.search(r"\b(ausbildung|vocational\s+training|fachinformatiker)\b", text, re.I):
        return "Vocational / Ausbildung"
    return "Unknown"


def parse_salary_from_text(text: str) -> tuple[float | None, float | None, str]:
    """Parse explicit annual EUR salary ranges from text. Returns (min, max, period)."""
    if not text:
        return None, None, "Unknown"
    # Check 'k' notation first (e.g., 55k - 70k EUR)
    m_k = SALARY_ANNUAL_PATTERNS[2].search(text)
    if m_k:
        lo = float(m_k.group(1)) * 1000
        hi = float(m_k.group(2)) * 1000
        if 15000 <= lo <= hi <= 250000:
            return lo, hi, "Annual"

    for pat in SALARY_ANNUAL_PATTERNS[:2]:
        m = pat.search(text)
        if not m:
            continue
        g1, g2, g3, g4 = m.groups()
        lo_str = f"{g1}{g2 or ''}"
        hi_str = f"{g3}{g4 or ''}"
        try:
            lo = float(lo_str)
            hi = float(hi_str)
        except ValueError:
            continue
        # Only treat plausible annual EUR values here; monthly ranges get flagged separately
        if 18000 <= lo <= hi <= 250000:
            return lo, hi, "Annual"
        if 1500 <= lo <= hi <= 15000:
            # Verify nearby monthly indicator
            snippet = text[max(0, m.start() - 15) : min(len(text), m.end() + 25)].lower()
            if any(tok in snippet for tok in ("monat", "month", "/m", "mtl")):
                return round(lo * 12, 2), round(hi * 12, 2), "Annual (from Monthly)"
    return None, None, "Unknown"


def enrich_row_from_text(row: dict[str, Any]) -> dict[str, Any]:
    """Convenience helper for extracting all text-derived fields on a single record."""
    title = str(row.get("job_title") or "")
    desc = str(row.get("job_description") or "")
    combined = f"{title} {desc}".strip()

    skills, langs = extract_skills(combined)
    german_req = extract_german_requirement(combined)
    english_req = extract_english_requirement(combined)
    exp_years = extract_experience_years(combined)

    return {
        "required_skills": ", ".join(skills) if skills else "Unknown",
        "programming_languages": ", ".join(langs) if langs else "Unknown",
        "german_language_requirement": german_req,
        "english_language_requirement": english_req,
        "explicit_english_friendly": accepts_english_only(combined, german_req),
        "visa_sponsorship": extract_visa_sponsorship(combined),
        "remote_work_type": extract_remote_type(title, desc, str(row.get("remote_hint") or "Unknown")),
        "required_experience_years": exp_years,
        "experience_level": extract_experience_level(
            title, str(row.get("employment_type") or ""), desc, exp_years
        ),
        "education_level": extract_education_level(combined),
    }
