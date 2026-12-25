"""Analytical query helpers and transparent rule-based Skill Gap Analyzer.

All metrics are computed strictly from records stored in the warehouse
(PostgreSQL or SQLite fallback). Never imputes missing salaries or treats
unknown language requirements as English-only.
"""

from __future__ import annotations

from collections import Counter
from itertools import combinations
from typing import Any

import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine


def load_jobs_flat(engine: Engine) -> pd.DataFrame:
    """Load joined fact + dimension snapshot suitable for interactive analytics."""
    query = text(
        """
        SELECT
            f.posting_key,
            f.job_id,
            f.job_title,
            r.normalized_role,
            r.role_family,
            c.company_name,
            c.industry,
            l.city,
            l.federal_state,
            l.country,
            l.latitude,
            l.longitude,
            e.employment_type,
            d.full_date AS job_posting_date,
            dc.full_date AS collection_date,
            f.salary_min,
            f.salary_max,
            f.salary_average,
            f.salary_currency,
            f.salary_period,
            f.salary_disclosed,
            f.experience_level,
            f.required_experience_years,
            f.education_level,
            f.german_language_requirement,
            f.english_language_requirement,
            f.explicit_english_friendly,
            f.remote_work_type,
            f.visa_sponsorship,
            f.required_skills_text AS required_skills,
            f.programming_languages_text AS programming_languages,
            f.job_url,
            f.data_source,
            f.is_sample_data,
            f.loaded_at
        FROM fact_job_postings f
        JOIN dim_companies c ON f.company_id = c.company_id
        JOIN dim_locations l ON f.location_id = l.location_id
        JOIN dim_job_roles r ON f.role_id = r.role_id
        JOIN dim_employment_types e ON f.employment_type_id = e.employment_type_id
        LEFT JOIN dim_date d ON f.posting_date_key = d.date_key
        LEFT JOIN dim_date dc ON f.collection_date_key = dc.date_key
        """
    )
    with engine.connect() as conn:
        df = pd.read_sql(query, conn)
    if not df.empty:
        for bcol in ("salary_disclosed", "explicit_english_friendly", "is_sample_data"):
            if bcol in df.columns:
                df[bcol] = df[bcol].fillna(False).astype(bool)
        df["job_posting_date"] = pd.to_datetime(df["job_posting_date"], errors="coerce")
        df["collection_date"] = pd.to_datetime(df["collection_date"], errors="coerce")
        df["loaded_at"] = pd.to_datetime(df["loaded_at"], errors="coerce")
        df["posting_month"] = df["job_posting_date"].dt.to_period("M").astype(str)
        df.loc[df["job_posting_date"].isna(), "posting_month"] = None
    return df


def load_skill_links(engine: Engine) -> pd.DataFrame:
    """Load normalized job-to-skill bridge rows joined with skill metadata."""
    query = text(
        """
        SELECT
            b.posting_key,
            s.skill_name,
            s.skill_category
        FROM bridge_job_skills b
        JOIN dim_skills s ON b.skill_id = s.skill_id
        """
    )
    with engine.connect() as conn:
        return pd.read_sql(query, conn)


def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute core executive KPIs without fabricating missing metrics."""
    if df.empty:
        return {
            "total_jobs": 0,
            "total_companies": 0,
            "total_cities": 0,
            "states_covered": 0,
            "median_salary": None,
            "salary_disclosure_pct": 0.0,
            "remote_pct": 0.0,
            "hybrid_pct": 0.0,
            "entry_level_pct": 0.0,
            "student_jobs": 0,
            "internships": 0,
            "explicit_english_friendly": 0,
            "visa_sponsorship_yes": 0,
            "last_updated": None,
            "has_sample_data": False,
        }

    total = len(df)
    salaries = df["salary_average"].dropna()
    known_cities = df.loc[df["city"] != "Unknown", "city"].nunique()
    known_states = df.loc[df["federal_state"] != "Unknown", "federal_state"].nunique()

    return {
        "total_jobs": int(total),
        "total_companies": int(df.loc[df["company_name"] != "Unknown", "company_name"].nunique()),
        "total_cities": int(known_cities),
        "states_covered": int(known_states),
        "median_salary": round(float(salaries.median()), 0) if len(salaries) else None,
        "salary_disclosure_count": int(len(salaries)),
        "salary_disclosure_pct": round(float(len(salaries) / total * 100.0), 1),
        "remote_pct": round(float((df["remote_work_type"] == "Remote").mean() * 100.0), 1),
        "hybrid_pct": round(float((df["remote_work_type"] == "Hybrid").mean() * 100.0), 1),
        "entry_level_pct": round(float((df["experience_level"] == "Entry-Level").mean() * 100.0), 1),
        "student_jobs": int((df["employment_type"] == "Working Student").sum()),
        "internships": int((df["employment_type"] == "Internship").sum()),
        "explicit_english_friendly": int(df["explicit_english_friendly"].fillna(False).sum()),
        "visa_sponsorship_yes": int((df["visa_sponsorship"] == "Yes").sum()),
        "last_updated": str(df["loaded_at"].max()) if df["loaded_at"].notna().any() else None,
        "has_sample_data": bool(df["is_sample_data"].fillna(False).any()),
    }


def compute_skill_demand(df: pd.DataFrame, skills_df: pd.DataFrame, top_n: int = 20) -> pd.DataFrame:
    """Return skill counts, % of filtered jobs, and median salary (where n >= 5)."""
    if df.empty or skills_df.empty:
        return pd.DataFrame(
            columns=["skill_name", "skill_category", "job_count", "pct_of_jobs", "median_salary", "salary_n"]
        )

    valid_keys = set(df["posting_key"].tolist())
    sub = skills_df[skills_df["posting_key"].isin(valid_keys)]
    if sub.empty:
        return pd.DataFrame(
            columns=["skill_name", "skill_category", "job_count", "pct_of_jobs", "median_salary", "salary_n"]
        )

    merged = sub.merge(df[["posting_key", "salary_average"]], on="posting_key", how="left")
    total_jobs = len(df)
    grouped = (
        merged.groupby(["skill_name", "skill_category"], as_index=False)
        .agg(
            job_count=("posting_key", "nunique"),
            salary_n=("salary_average", "count"),
            raw_median=("salary_average", "median"),
        )
    )
    grouped["pct_of_jobs"] = (grouped["job_count"] / total_jobs * 100.0).round(2)
    grouped["median_salary"] = grouped.apply(
        lambda r: round(float(r["raw_median"]), 0) if r["salary_n"] >= 5 else None,
        axis=1,
    )
    grouped = grouped.drop(columns=["raw_median"]).sort_values("job_count", ascending=False)
    return grouped.head(top_n).reset_index(drop=True)


def compute_skill_pairs(df: pd.DataFrame, skills_df: pd.DataFrame, top_n: int = 20) -> pd.DataFrame:
    """Find the most frequent pairs of skills appearing together in postings."""
    if df.empty or skills_df.empty:
        return pd.DataFrame(columns=["skill_a", "skill_b", "pair_count"])
    valid_keys = set(df["posting_key"].tolist())
    sub = skills_df[skills_df["posting_key"].isin(valid_keys)]
    pair_counter: Counter[tuple[str, str]] = Counter()
    for _, grp in sub.groupby("posting_key"):
        unique_skills = sorted(set(grp["skill_name"].tolist()))
        if len(unique_skills) < 2:
            continue
        for a, b in combinations(unique_skills[:12], 2):
            pair_counter[(a, b)] += 1
    rows = [
        {"skill_a": a, "skill_b": b, "pair_count": c}
        for (a, b), c in pair_counter.most_common(top_n)
    ]
    return pd.DataFrame(rows)


def analyze_skill_gap(
    df: pd.DataFrame,
    skills_df: pd.DataFrame,
    user_skills: list[str],
    target_role: str,
    top_n_role_skills: int = 12,
) -> dict[str, Any]:
    """Transparent, weighted rule-based skill gap analyzer for a target job role.

    Match score formula:
        weighted_match = sum(demand_count of matched top-N role skills)
                         / sum(demand_count of all top-N role skills) * 100
    Simple coverage is also returned:
        simple_match = len(matched) / len(top_N_role_skills) * 100
    """
    role_df = df[df["normalized_role"] == target_role].copy()
    if role_df.empty or skills_df.empty:
        return {
            "target_role": target_role,
            "role_postings": int(len(role_df)),
            "matching_skills": [],
            "missing_skills": [],
            "weighted_match_pct": 0.0,
            "simple_match_pct": 0.0,
            "learning_priorities": [],
            "relevant_jobs": role_df.head(0),
            "salary_summary": None,
            "formula_explanation": "No skill mentions found for the selected role in the current dataset.",
        }

    demand = compute_skill_demand(role_df, skills_df, top_n=top_n_role_skills)
    if demand.empty:
        return {
            "target_role": target_role,
            "role_postings": int(len(role_df)),
            "matching_skills": [],
            "missing_skills": [],
            "weighted_match_pct": 0.0,
            "simple_match_pct": 0.0,
            "learning_priorities": [],
            "relevant_jobs": role_df.head(20),
            "salary_summary": None,
            "formula_explanation": "Selected role has postings, but none contain extracted technical skill keywords.",
        }

    user_norm = {s.strip().lower() for s in user_skills if s.strip()}
    matching_rows = []
    missing_rows = []
    total_weight = int(demand["job_count"].sum())
    matched_weight = 0

    for row in demand.to_dict(orient="records"):
        if row["skill_name"].lower() in user_norm:
            matching_rows.append(row)
            matched_weight += int(row["job_count"])
        else:
            missing_rows.append(row)

    weighted_pct = round(matched_weight / total_weight * 100.0, 1) if total_weight else 0.0
    simple_pct = round(len(matching_rows) / len(demand) * 100.0, 1) if len(demand) else 0.0

    # Rank relevant jobs by count of user's matching skills
    def _job_match_count(raw_skills: Any) -> int:
        if not raw_skills or str(raw_skills).lower() == "unknown":
            return 0
        s_set = {tok.strip().lower() for tok in str(raw_skills).split(",")}
        return len(s_set & user_norm)

    role_df["user_matched_skills"] = role_df["required_skills"].apply(_job_match_count)
    relevant_jobs = role_df.sort_values(
        ["user_matched_skills", "job_posting_date"],
        ascending=[False, False],
    ).head(20)

    salaries = role_df["salary_average"].dropna()
    salary_summary = None
    if len(salaries) >= 5:
        salary_summary = {
            "n": int(len(salaries)),
            "p25": round(float(salaries.quantile(0.25)), 0),
            "median": round(float(salaries.median()), 0),
            "p75": round(float(salaries.quantile(0.75)), 0),
        }

    return {
        "target_role": target_role,
        "role_postings": int(len(role_df)),
        "top_role_skills": demand.to_dict(orient="records"),
        "matching_skills": matching_rows,
        "missing_skills": missing_rows,
        "weighted_match_pct": weighted_pct,
        "simple_match_pct": simple_pct,
        "learning_priorities": missing_rows[:5],
        "relevant_jobs": relevant_jobs,
        "salary_summary": salary_summary,
        "formula_explanation": (
            f"Weighted Match = sum(posting counts of your matched top-{len(demand)} skills) "
            f"/ sum(posting counts of all top-{len(demand)} skills for {target_role}) "
            f"= {matched_weight} / {total_weight} = {weighted_pct:.1f}%. "
            "Missing skills are prioritized by how often they appear in real postings for this role."
        ),
    }
