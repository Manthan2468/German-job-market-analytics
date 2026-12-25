"""Automated cleaning, standardization, deduplication, and benchmarking pipeline.

Uses Pandas for rich row/regex transformations and includes a Polars benchmark
for aggregation speed comparisons so both libraries pull their weight meaningfully.
Missing salaries, language requirements, and visa fields are kept as Unknown / NULL
rather than imputed or fabricated.
"""

from __future__ import annotations

import logging
import re
import time
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd
import polars as pl

from src.config import CITY_LOOKUP, DATASET_COLUMNS, GERMAN_STATES, STATE_ALIASES
from src.skill_extraction import (
    enrich_row_from_text,
    parse_salary_from_text,
)

# Ordered rules to map noisy bilingual titles to canonical job categories
_ROLE_NORMALIZATION_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(werkstudent\w*|working\s*student)\b", re.I), "Working Student - Data Analytics"),
    (re.compile(r"\b(praktik\w*|intern(?:ship)?)\b", re.I), "Internship - Data Analytics"),
    (re.compile(r"\bpower\s*bi\b|\bbi\s*developer\b|\bbi[- ]entwickler\b", re.I), "Power BI Developer"),
    (re.compile(r"\bsql\s*(?:developer|entwickler)\b|\bdatenbankentwickler\b|\bdatabase\s*developer\b", re.I), "SQL Developer"),
    (re.compile(r"\b(machine\s*learning|ml\s*engineer|mlops)\b", re.I), "Machine Learning Engineer"),
    (re.compile(r"\b(ai\s*engineer|artificial\s*intelligence|künstliche\s*intelligenz|genai|llm\s*engineer)\b", re.I), "AI Engineer"),
    (re.compile(r"\b(data\s*engineer|daten[- ]?ingenieur|analytics\s*engineer|etl\s*developer)\b", re.I), "Data Engineer"),
    (re.compile(r"\b(business\s*intelligence|\bbi\s*analyst\b|\bbi\s*consultant\b|\bbi\s*specialist\b)\b", re.I), "Business Intelligence Analyst"),
    (re.compile(r"\b(data\s*scientist|datenwissenschaftler|applied\s*scientist)\b", re.I), "Data Scientist"),
    (re.compile(r"\b(business\s*analyst|it[- ]business\s*analyst|prozessanalyst)\b", re.I), "Business Analyst"),
    (re.compile(r"\b(data\s*analyst|daten[- ]?analyst|product\s*analyst|marketing\s*analyst|pricing\s*analyst|bi\b)\b", re.I), "Data Analyst"),
]

_GERMANY_LAT_BOUNDS = (47.2, 55.2)
_GERMANY_LON_BOUNDS = (5.8, 15.2)


def normalize_job_title(title: str, role_hint: str | None = None) -> str:
    """Map raw German/English job titles into one of the target role categories."""
    cleaned = str(title or "").strip()
    for pattern, canonical in _ROLE_NORMALIZATION_RULES:
        if pattern.search(cleaned):
            return canonical
    if role_hint is not None and not (isinstance(role_hint, float) and np.isnan(role_hint)):
        hint_str = str(role_hint).strip()
        if hint_str and hint_str.lower() not in {"nan", "none", "unknown"}:
            return hint_str
    return "Data Analyst"


def standardize_location(
    raw_city: Any,
    raw_state: Any,
    lat: Any,
    lon: Any,
) -> tuple[str, str, float | None, float | None]:
    """Standardize German city/state names and backfill coordinates from CITY_LOOKUP."""
    city_txt = re.sub(r"\s*\([^)]*\)\s*", " ", str(raw_city or "")).strip()
    city_txt = re.sub(r",?\s*germany$|,?\s*deutschland$", "", city_txt, flags=re.I).strip()
    city_txt = re.split(r"[/,;]", city_txt)[0].strip()
    city_key = city_txt.lower()

    state_txt = str(raw_state or "").strip()
    state_key = state_txt.lower()

    canonical_city = city_txt if city_txt and city_key not in {"nan", "none", "unknown"} else "Unknown"
    canonical_state = STATE_ALIASES.get(state_key, "Unknown")
    out_lat: float | None = _safe_float(lat)
    out_lon: float | None = _safe_float(lon)

    if city_key in CITY_LOOKUP:
        c_name, s_name, c_lat, c_lon = CITY_LOOKUP[city_key]
        canonical_city = c_name
        canonical_state = s_name
        if out_lat is None or out_lon is None:
            out_lat, out_lon = c_lat, c_lon
    else:
        # Substring fallback for strings like "Berlin Metropolitan Area"
        for key, (c_name, s_name, c_lat, c_lon) in CITY_LOOKUP.items():
            if len(key) >= 4 and re.search(rf"\b{re.escape(key)}\b", city_key):
                canonical_city = c_name
                canonical_state = s_name
                if out_lat is None or out_lon is None:
                    out_lat, out_lon = c_lat, c_lon
                break

    # Validate coordinates lie inside Germany
    if out_lat is not None and out_lon is not None:
        if not (
            _GERMANY_LAT_BOUNDS[0] <= out_lat <= _GERMANY_LAT_BOUNDS[1]
            and _GERMANY_LON_BOUNDS[0] <= out_lon <= _GERMANY_LON_BOUNDS[1]
        ):
            out_lat, out_lon = None, None
    else:
        out_lat, out_lon = None, None

    if canonical_state == "Unknown" and state_txt.title() in GERMAN_STATES:
        canonical_state = state_txt.title()

    return canonical_city, canonical_state, out_lat, out_lon


def _safe_float(value: Any) -> float | None:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def standardize_employment_type(raw_type: Any, title: str, role: str) -> str:
    """Normalize employment types across bilingual sources."""
    t_low = f"{title} {raw_type or ''}".lower()
    if role == "Working Student - Data Analytics" or "werkstudent" in t_low or "working student" in t_low:
        return "Working Student"
    if role == "Internship - Data Analytics" or "praktik" in t_low or "intern" in t_low:
        return "Internship"
    if "apprentice" in t_low or "ausbildung" in t_low:
        return "Apprenticeship"
    if "mini-job" in t_low or "minijob" in t_low:
        return "Mini-Job"
    if "freelance" in t_low or "contract" in t_low or "freiberuf" in t_low:
        return "Contract"
    if "full-time / part-time" in t_low:
        return "Full-time / Part-time"
    if "full-time" in t_low or "full time" in t_low or "vollzeit" in t_low:
        return "Full-time"
    if "part-time" in t_low or "part time" in t_low or "teilzeit" in t_low:
        return "Part-time"
    return "Unknown"


def _normalize_salary_row(row: pd.Series) -> tuple[float | None, float | None, float | None, str]:
    s_min = _safe_float(row.get("salary_min"))
    s_max = _safe_float(row.get("salary_max"))
    s_avg = _safe_float(row.get("salary_average"))
    period = str(row.get("salary_period") or "Unknown")

    if s_min is None and s_max is None:
        raw_text = f"{row.get('salary_raw_text') or ''} {row.get('job_description') or ''}"
        s_min, s_max, parsed_period = parse_salary_from_text(raw_text)
        if s_min is not None:
            period = parsed_period

    # Convert hourly/monthly to annual gross EUR if clearly labeled
    p_low = period.lower()
    if s_min is not None and "month" in p_low and "from monthly" not in p_low:
        s_min *= 12
        s_max = s_max * 12 if s_max is not None else s_min
        period = "Annual (from Monthly)"
    elif s_min is not None and "hour" in p_low:
        s_min *= 2080
        s_max = s_max * 2080 if s_max is not None else s_min
        period = "Annual (from Hourly)"

    if s_min is not None and s_max is not None and s_min > s_max:
        s_min, s_max = s_max, s_min

    if s_avg is None and (s_min is not None or s_max is not None):
        if s_min is not None and s_max is not None:
            s_avg = round((s_min + s_max) / 2.0, 2)
        else:
            s_avg = s_min if s_min is not None else s_max

    # Guard against implausible salary outliers (< €10k or > €250k annual gross for non-exec postings)
    if s_avg is not None and not (10000 <= s_avg <= 250000):
        return None, None, None, "Unknown"

    if s_avg is None:
        return None, None, None, "Unknown"

    return (
        round(s_min, 2) if s_min is not None else None,
        round(s_max, 2) if s_max is not None else None,
        round(s_avg, 2),
        "Annual" if "Annual" not in period else period,
    )


def benchmark_pandas_vs_polars(df: pd.DataFrame) -> dict[str, float]:
    """Compare aggregation speed between Pandas and Polars on the cleaned dataset."""
    if df.empty:
        return {"pandas_ms": 0.0, "polars_ms": 0.0, "speedup": 1.0}

    t0 = time.perf_counter()
    _ = (
        df.groupby(["federal_state", "normalized_role"], dropna=False)
        .agg(
            job_count=("job_id", "count"),
            median_salary=("salary_average", "median"),
        )
        .reset_index()
    )
    pandas_ms = (time.perf_counter() - t0) * 1000.0

    pl_df = pl.from_pandas(
        df[["job_id", "federal_state", "normalized_role"]].assign(
            salary_average=pd.to_numeric(df["salary_average"], errors="coerce").astype("float64")
        )
    )
    t1 = time.perf_counter()
    _ = pl_df.group_by(["federal_state", "normalized_role"]).agg(
        [
            pl.col("job_id").count().alias("job_count"),
            pl.col("salary_average").cast(pl.Float64, strict=False).median().alias("median_salary"),
        ]
    )
    polars_ms = (time.perf_counter() - t1) * 1000.0

    return {
        "pandas_ms": round(pandas_ms, 3),
        "polars_ms": round(polars_ms, 3),
        "speedup": round(pandas_ms / max(polars_ms, 0.001), 2),
    }


def clean_job_dataframe(
    raw_records: list[dict[str, Any]] | pd.DataFrame,
    logger: logging.Logger | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Run the full cleaning & enrichment pipeline and return (clean_df, metrics)."""
    log = logger or logging.getLogger(__name__)
    start_ts = time.perf_counter()

    df = raw_records.copy() if isinstance(raw_records, pd.DataFrame) else pd.DataFrame(raw_records)
    raw_count = len(df)
    if df.empty:
        return pd.DataFrame(columns=DATASET_COLUMNS), {
            "raw_count": 0,
            "clean_count": 0,
            "duplicates_removed": 0,
            "invalid_removed": 0,
            "duration_seconds": 0.0,
        }

    # Standardize column names
    df.columns = [re.sub(r"[^a-z0-9]+", "_", str(c).strip().lower()).strip("_") for c in df.columns]

    # Ensure required raw fields exist
    defaults = {
        "job_id": "",
        "job_title": "",
        "query_role_hint": None,
        "company_name": "Unknown",
        "industry": "Unknown",
        "city": "Unknown",
        "federal_state": "Unknown",
        "country": "Germany",
        "latitude": None,
        "longitude": None,
        "salary_min": None,
        "salary_max": None,
        "salary_average": None,
        "salary_currency": "EUR",
        "salary_period": "Unknown",
        "salary_raw_text": None,
        "employment_type": "Unknown",
        "job_description": "",
        "job_posting_date": None,
        "collection_date": datetime.now(timezone.utc).date().isoformat(),
        "job_url": None,
        "data_source": "Unknown",
        "remote_hint": "Unknown",
        "is_sample_data": False,
    }
    for col, default in defaults.items():
        if col not in df.columns:
            df[col] = default

    # Drop invalid rows missing both title and ID
    df["job_title"] = df["job_title"].fillna("").astype(str).str.strip()
    df["job_id"] = df["job_id"].fillna("").astype(str).str.strip()
    valid_mask = (df["job_title"] != "") & (df["job_id"] != "")
    invalid_removed = int((~valid_mask).sum())
    df = df.loc[valid_mask].copy()

    # Exact duplicate removal on job_id
    before_dedup = len(df)
    df = df.drop_duplicates(subset=["job_id"], keep="first")
    exact_dups = before_dedup - len(df)

    # Clean text fields
    df["company_name"] = (
        df["company_name"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    )
    df["industry"] = df["industry"].fillna("Unknown").astype(str).str.strip().replace("", "Unknown")
    df["job_description"] = df["job_description"].fillna("").astype(str).str.strip()
    df["country"] = "Germany"

    # Role normalization
    df["normalized_role"] = [
        normalize_job_title(t, h)
        for t, h in zip(df["job_title"], df["query_role_hint"])
    ]

    # City & federal state standardization
    loc_results = [
        standardize_location(c, s, la, lo)
        for c, s, la, lo in zip(df["city"], df["federal_state"], df["latitude"], df["longitude"])
    ]
    df["city"] = [r[0] for r in loc_results]
    df["federal_state"] = [r[1] for r in loc_results]
    df["latitude"] = [r[2] for r in loc_results]
    df["longitude"] = [r[3] for r in loc_results]

    # Fuzzy duplicate removal on (company, simplified title, city)
    dedup_key = (
        df["company_name"].str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
        + "|"
        + df["job_title"].str.lower().str.replace(r"\(m/w/d\)|\(f/m/d\)|[^a-z0-9]", "", regex=True)
        + "|"
        + df["city"].str.lower()
    )
    before_fuzzy = len(df)
    df = df.loc[~dedup_key.duplicated(keep="first")].copy()
    fuzzy_dups = before_fuzzy - len(df)

    # Employment type standardization
    df["employment_type"] = [
        standardize_employment_type(et, t, r)
        for et, t, r in zip(df["employment_type"], df["job_title"], df["normalized_role"])
    ]

    # Salary normalization (annual gross EUR)
    sal_results = df.apply(_normalize_salary_row, axis=1)
    df["salary_min"] = [r[0] for r in sal_results]
    df["salary_max"] = [r[1] for r in sal_results]
    df["salary_average"] = [r[2] for r in sal_results]
    df["salary_period"] = [r[3] for r in sal_results]
    df["salary_currency"] = "EUR"
    df["salary_disclosed"] = df["salary_average"].notna()

    # Bilingual NLP-lite attribute extraction
    enriched = [enrich_row_from_text(rec) for rec in df.to_dict(orient="records")]
    enriched_df = pd.DataFrame(enriched, index=df.index)
    for col in enriched_df.columns:
        df[col] = enriched_df[col]

    # If experience_level is still Unknown, fall back cleanly for student/intern roles
    df["experience_level"] = np.where(
        (df["experience_level"] == "Unknown") & (df["employment_type"] == "Working Student"),
        "Working Student",
        np.where(
            (df["experience_level"] == "Unknown") & (df["employment_type"] == "Internship"),
            "Internship",
            df["experience_level"],
        ),
    )

    # Standardize dates
    df["job_posting_date"] = pd.to_datetime(df["job_posting_date"], errors="coerce").dt.date
    df["collection_date"] = pd.to_datetime(df["collection_date"], errors="coerce").dt.date
    today = datetime.now(timezone.utc).date()
    df["collection_date"] = df["collection_date"].fillna(today)

    # Guard against impossible future posting dates (> 7 days ahead)
    max_allowed = pd.Timestamp(today) + pd.Timedelta(days=7)
    future_mask = pd.to_datetime(df["job_posting_date"], errors="coerce") > max_allowed
    df.loc[future_mask, "job_posting_date"] = None

    df["is_sample_data"] = df["is_sample_data"].fillna(False).astype(bool)

    # Ensure final column order (keep explicit_english_friendly too for analytics)
    final_cols = DATASET_COLUMNS + ["explicit_english_friendly"]
    for col in final_cols:
        if col not in df.columns:
            df[col] = None
    clean_df = df[final_cols].reset_index(drop=True)

    duration = time.perf_counter() - start_ts
    bench = benchmark_pandas_vs_polars(clean_df)

    metrics = {
        "raw_count": raw_count,
        "clean_count": len(clean_df),
        "exact_duplicates_removed": exact_dups,
        "fuzzy_duplicates_removed": fuzzy_dups,
        "duplicates_removed": exact_dups + fuzzy_dups,
        "invalid_removed": invalid_removed,
        "salary_disclosed_count": int(clean_df["salary_disclosed"].sum()),
        "salary_disclosure_rate_pct": round(float(clean_df["salary_disclosed"].mean() * 100.0), 2),
        "unique_companies": int(clean_df["company_name"].nunique()),
        "unique_cities": int((clean_df["city"] != "Unknown").sum() and clean_df.loc[clean_df["city"] != "Unknown", "city"].nunique()),
        "states_covered": int(clean_df.loc[clean_df["federal_state"] != "Unknown", "federal_state"].nunique()),
        "duration_seconds": round(duration, 3),
        "benchmark_pandas_vs_polars": bench,
    }
    log.info(
        "Cleaned %d raw -> %d unique rows (dups=%d, invalid=%d, salary=%.1f%%, %.2fs; Polars %.2fx vs Pandas).",
        metrics["raw_count"],
        metrics["clean_count"],
        metrics["duplicates_removed"],
        metrics["invalid_removed"],
        metrics["salary_disclosure_rate_pct"],
        metrics["duration_seconds"],
        bench["speedup"],
    )
    return clean_df, metrics
