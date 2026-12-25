"""Database engine management and incremental star-schema loader.

Primary target: PostgreSQL 16 via SQLAlchemy + psycopg 3.
Local fallback: SQLite (`data/german_jobs.db`) when PostgreSQL isn't reachable
and `USE_SQLITE_FALLBACK=true`.
"""

from __future__ import annotations

import logging
from datetime import date, datetime, timezone
from typing import Any

import pandas as pd
from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    create_engine,
    select,
    text,
)
from sqlalchemy.engine import Engine

from src.config import DATABASE_URL, SQL_DIR, SQLITE_PATH, USE_SQLITE_FALLBACK
from src.skill_extraction import extract_skill_category

metadata = MetaData()

dim_companies = Table(
    "dim_companies",
    metadata,
    Column("company_id", Integer, primary_key=True, autoincrement=True),
    Column("company_name", String(255), nullable=False, unique=True),
    Column("industry", String(150), nullable=False, default="Unknown"),
    Column("created_at", DateTime, default=lambda: datetime.now(timezone.utc)),
)

dim_locations = Table(
    "dim_locations",
    metadata,
    Column("location_id", Integer, primary_key=True, autoincrement=True),
    Column("city", String(150), nullable=False),
    Column("federal_state", String(100), nullable=False),
    Column("country", String(60), nullable=False, default="Germany"),
    Column("latitude", Float, nullable=True),
    Column("longitude", Float, nullable=True),
    UniqueConstraint("city", "federal_state", "country", name="uq_location_city_state_country"),
)

dim_job_roles = Table(
    "dim_job_roles",
    metadata,
    Column("role_id", Integer, primary_key=True, autoincrement=True),
    Column("normalized_role", String(150), nullable=False, unique=True),
    Column("role_family", String(80), nullable=False, default="Analytics"),
)

dim_employment_types = Table(
    "dim_employment_types",
    metadata,
    Column("employment_type_id", Integer, primary_key=True, autoincrement=True),
    Column("employment_type", String(100), nullable=False, unique=True),
)

dim_date = Table(
    "dim_date",
    metadata,
    Column("date_key", Integer, primary_key=True),
    Column("full_date", Date, nullable=False, unique=True),
    Column("year", Integer, nullable=False),
    Column("quarter", Integer, nullable=False),
    Column("month", Integer, nullable=False),
    Column("month_name", String(20), nullable=False),
    Column("week_of_year", Integer, nullable=False),
    Column("day_of_week", Integer, nullable=False),
    Column("day_name", String(20), nullable=False),
    Column("is_weekend", Boolean, nullable=False, default=False),
)

dim_skills = Table(
    "dim_skills",
    metadata,
    Column("skill_id", Integer, primary_key=True, autoincrement=True),
    Column("skill_name", String(100), nullable=False, unique=True),
    Column("skill_category", String(80), nullable=False),
)

fact_job_postings = Table(
    "fact_job_postings",
    metadata,
    Column("posting_key", Integer, primary_key=True, autoincrement=True),
    Column("job_id", String(255), nullable=False, unique=True),
    Column("job_title", String(300), nullable=False),
    Column("company_id", Integer, ForeignKey("dim_companies.company_id"), nullable=False),
    Column("location_id", Integer, ForeignKey("dim_locations.location_id"), nullable=False),
    Column("role_id", Integer, ForeignKey("dim_job_roles.role_id"), nullable=False),
    Column("employment_type_id", Integer, ForeignKey("dim_employment_types.employment_type_id"), nullable=False),
    Column("posting_date_key", Integer, ForeignKey("dim_date.date_key"), nullable=True),
    Column("collection_date_key", Integer, ForeignKey("dim_date.date_key"), nullable=False),
    Column("salary_min", Float, nullable=True),
    Column("salary_max", Float, nullable=True),
    Column("salary_average", Float, nullable=True),
    Column("salary_currency", String(10), nullable=False, default="EUR"),
    Column("salary_period", String(40), nullable=False, default="Unknown"),
    Column("salary_disclosed", Boolean, nullable=False, default=False),
    Column("experience_level", String(60), nullable=False, default="Unknown"),
    Column("required_experience_years", Float, nullable=True),
    Column("education_level", String(80), nullable=False, default="Unknown"),
    Column("german_language_requirement", String(60), nullable=False, default="Unknown"),
    Column("english_language_requirement", String(60), nullable=False, default="Unknown"),
    Column("explicit_english_friendly", Boolean, nullable=False, default=False),
    Column("remote_work_type", String(40), nullable=False, default="Unknown"),
    Column("visa_sponsorship", String(30), nullable=False, default="Unknown"),
    Column("required_skills_text", Text, nullable=True),
    Column("programming_languages_text", Text, nullable=True),
    Column("job_description", Text, nullable=True),
    Column("job_url", Text, nullable=True),
    Column("data_source", String(100), nullable=False),
    Column("is_sample_data", Boolean, nullable=False, default=False),
    Column("loaded_at", DateTime, default=lambda: datetime.now(timezone.utc)),
)

bridge_job_skills = Table(
    "bridge_job_skills",
    metadata,
    Column("posting_key", Integer, ForeignKey("fact_job_postings.posting_key", ondelete="CASCADE"), primary_key=True),
    Column("skill_id", Integer, ForeignKey("dim_skills.skill_id", ondelete="CASCADE"), primary_key=True),
)

etl_runs = Table(
    "etl_runs",
    metadata,
    Column("run_id", Integer, primary_key=True, autoincrement=True),
    Column("run_started_at", DateTime, nullable=False),
    Column("run_finished_at", DateTime, nullable=True),
    Column("mode", String(40), nullable=False),
    Column("raw_count", Integer, nullable=False, default=0),
    Column("clean_count", Integer, nullable=False, default=0),
    Column("inserted_count", Integer, nullable=False, default=0),
    Column("updated_count", Integer, nullable=False, default=0),
    Column("status", String(30), nullable=False),
    Column("notes", Text, nullable=True),
)


def _role_family(role_name: str) -> str:
    r = role_name.lower()
    if "working student" in r or "internship" in r:
        return "Student / Early Career"
    if "engineer" in r:
        return "Data & AI Engineering"
    if "scientist" in r:
        return "Data Science"
    if "power bi" in r or "sql" in r or "intelligence" in r:
        return "BI & Databases"
    return "Analytics & Business"


def _date_to_key(value: Any) -> int | None:
    if value is None or pd.isna(value):
        return None
    d = value if isinstance(value, date) else pd.to_datetime(value, errors="coerce").date()
    return d.year * 10000 + d.month * 100 + d.day


def _build_date_row(d: date) -> dict[str, Any]:
    return {
        "date_key": d.year * 10000 + d.month * 100 + d.day,
        "full_date": d,
        "year": d.year,
        "quarter": (d.month - 1) // 3 + 1,
        "month": d.month,
        "month_name": d.strftime("%B"),
        "week_of_year": int(d.isocalendar().week),
        "day_of_week": d.isoweekday(),
        "day_name": d.strftime("%A"),
        "is_weekend": d.isoweekday() >= 6,
    }


def get_engine(
    database_url: str | None = None,
    allow_sqlite_fallback: bool | None = None,
    logger: logging.Logger | None = None,
) -> tuple[Engine, str]:
    """Return (engine, backend_name) connecting to PostgreSQL first with optional SQLite fallback."""
    log = logger or logging.getLogger(__name__)
    url = database_url or DATABASE_URL
    fallback = USE_SQLITE_FALLBACK if allow_sqlite_fallback is None else allow_sqlite_fallback

    if url.startswith("sqlite"):
        eng = create_engine(url, future=True)
        return eng, "sqlite"

    try:
        eng = create_engine(url, pool_pre_ping=True, future=True)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        return eng, "postgresql"
    except Exception as exc:  # noqa: BLE001
        if not fallback:
            raise RuntimeError(f"Could not connect to PostgreSQL ({url}): {exc}") from exc
        log.warning("PostgreSQL unreachable (%s). Falling back to SQLite at %s", exc, SQLITE_PATH)
        SQLITE_PATH.parent.mkdir(parents=True, exist_ok=True)
        eng = create_engine(f"sqlite:///{SQLITE_PATH.as_posix()}", future=True)
        return eng, "sqlite"


def init_schema(engine: Engine, backend: str = "sqlite", logger: logging.Logger | None = None) -> None:
    """Create star-schema tables (uses PostgreSQL DDL files when on Postgres if needed)."""
    log = logger or logging.getLogger(__name__)
    if backend == "postgresql" and (SQL_DIR / "schema.sql").exists():
        # Create tables through SQLAlchemy metadata so ORM types always align,
        # then apply indexes and analytical views safely.
        metadata.create_all(engine)
        for sql_file in ("indexes.sql", "views.sql"):
            path = SQL_DIR / sql_file
            if path.exists():
                with engine.begin() as conn:
                    raw_sql = path.read_text(encoding="utf-8")
                    for stmt in [s.strip() for s in raw_sql.split(";") if s.strip()]:
                        try:
                            conn.execute(text(stmt))
                        except Exception as exc:  # noqa: BLE001
                            log.debug("Skipping SQL statement in %s: %s", sql_file, exc)
    else:
        metadata.create_all(engine)
    log.info("Database schema ready (%s).", backend)


def load_dataframe_to_warehouse(
    clean_df: pd.DataFrame,
    engine: Engine,
    mode: str = "live",
    raw_count: int = 0,
    logger: logging.Logger | None = None,
) -> dict[str, int]:
    """Incrementally load cleaned postings into the star schema without duplicates."""
    log = logger or logging.getLogger(__name__)
    started_at = datetime.now(timezone.utc)
    if clean_df.empty:
        return {"inserted": 0, "updated": 0, "skills_linked": 0}

    inserted = 0
    updated = 0
    skills_linked = 0

    with engine.begin() as conn:
        # 1. Upsert dimensions in batches
        existing_companies = {
            row.company_name: row.company_id
            for row in conn.execute(select(dim_companies.c.company_id, dim_companies.c.company_name))
        }
        new_companies = []
        for comp, ind in (
            clean_df[["company_name", "industry"]]
            .drop_duplicates(subset=["company_name"], keep="first")
            .itertuples(index=False, name=None)
        ):
            if comp not in existing_companies:
                new_companies.append({"company_name": str(comp)[:255], "industry": str(ind or "Unknown")[:150]})
        if new_companies:
            conn.execute(dim_companies.insert(), new_companies)
            existing_companies = {
                row.company_name: row.company_id
                for row in conn.execute(select(dim_companies.c.company_id, dim_companies.c.company_name))
            }

        existing_locs = {
            (row.city, row.federal_state, row.country): row.location_id
            for row in conn.execute(
                select(dim_locations.c.location_id, dim_locations.c.city, dim_locations.c.federal_state, dim_locations.c.country)
            )
        }
        new_locs = []
        for city, state, country, lat, lon in (
            clean_df[["city", "federal_state", "country", "latitude", "longitude"]]
            .drop_duplicates(subset=["city", "federal_state", "country"], keep="first")
            .itertuples(index=False, name=None)
        ):
            key = (str(city)[:150], str(state)[:100], str(country)[:60])
            if key not in existing_locs:
                new_locs.append(
                    {
                        "city": key[0],
                        "federal_state": key[1],
                        "country": key[2],
                        "latitude": float(lat) if pd.notna(lat) else None,
                        "longitude": float(lon) if pd.notna(lon) else None,
                    }
                )
        if new_locs:
            conn.execute(dim_locations.insert(), new_locs)
            existing_locs = {
                (row.city, row.federal_state, row.country): row.location_id
                for row in conn.execute(
                    select(dim_locations.c.location_id, dim_locations.c.city, dim_locations.c.federal_state, dim_locations.c.country)
                )
            }

        existing_roles = {
            row.normalized_role: row.role_id
            for row in conn.execute(select(dim_job_roles.c.role_id, dim_job_roles.c.normalized_role))
        }
        new_roles = [
            {"normalized_role": str(r)[:150], "role_family": _role_family(str(r))}
            for r in clean_df["normalized_role"].fillna("Data Analyst").unique()
            if str(r) not in existing_roles
        ]
        if new_roles:
            conn.execute(dim_job_roles.insert(), new_roles)
            existing_roles = {
                row.normalized_role: row.role_id
                for row in conn.execute(select(dim_job_roles.c.role_id, dim_job_roles.c.normalized_role))
            }

        existing_emp = {
            row.employment_type: row.employment_type_id
            for row in conn.execute(select(dim_employment_types.c.employment_type_id, dim_employment_types.c.employment_type))
        }
        new_emp = [
            {"employment_type": str(e)[:100]}
            for e in clean_df["employment_type"].dropna().unique()
            if str(e) not in existing_emp
        ]
        if new_emp:
            conn.execute(dim_employment_types.insert(), new_emp)
            existing_emp = {
                row.employment_type: row.employment_type_id
                for row in conn.execute(select(dim_employment_types.c.employment_type_id, dim_employment_types.c.employment_type))
            }

        existing_dates = {
            row.date_key for row in conn.execute(select(dim_date.c.date_key))
        }
        date_candidates: set[date] = set()
        for col in ("job_posting_date", "collection_date"):
            for val in clean_df[col].dropna().unique():
                d = val if isinstance(val, date) else pd.to_datetime(val, errors="coerce").date()
                if d is not None:
                    date_candidates.add(d)
        new_dates = [
            _build_date_row(d)
            for d in sorted(date_candidates)
            if (d.year * 10000 + d.month * 100 + d.day) not in existing_dates
        ]
        if new_dates:
            conn.execute(dim_date.insert(), new_dates)

        existing_skills = {
            row.skill_name: row.skill_id
            for row in conn.execute(select(dim_skills.c.skill_id, dim_skills.c.skill_name))
        }
        skill_set: set[str] = set()
        for raw_skills in clean_df["required_skills"].dropna().astype(str):
            if raw_skills.strip().lower() in {"", "unknown"}:
                continue
            for s in raw_skills.split(","):
                s_clean = s.strip()
                if s_clean:
                    skill_set.add(s_clean)
        new_skills = [
            {"skill_name": s[:100], "skill_category": extract_skill_category(s)[:80]}
            for s in sorted(skill_set)
            if s not in existing_skills
        ]
        if new_skills:
            conn.execute(dim_skills.insert(), new_skills)
            existing_skills = {
                row.skill_name: row.skill_id
                for row in conn.execute(select(dim_skills.c.skill_id, dim_skills.c.skill_name))
            }

        # 2. Load facts (insert new, update existing by job_id)
        existing_facts = {
            row.job_id: row.posting_key
            for row in conn.execute(select(fact_job_postings.c.job_id, fact_job_postings.c.posting_key))
        }

        to_insert: list[dict[str, Any]] = []
        to_update: list[tuple[int, dict[str, Any]]] = []
        skills_by_job_id: dict[str, list[str]] = {}

        for rec in clean_df.to_dict(orient="records"):
            jid = str(rec["job_id"])[:255]
            role_val = str(rec["normalized_role"])[:150] if pd.notna(rec.get("normalized_role")) else "Data Analyst"
            emp_val = str(rec["employment_type"])[:100] if pd.notna(rec.get("employment_type")) else "Unknown"
            payload = {
                "job_id": jid,
                "job_title": str(rec["job_title"])[:300],
                "company_id": existing_companies[str(rec["company_name"])[:255]],
                "location_id": existing_locs[(str(rec["city"])[:150], str(rec["federal_state"])[:100], str(rec["country"])[:60])],
                "role_id": existing_roles[role_val],
                "employment_type_id": existing_emp[emp_val],
                "posting_date_key": _date_to_key(rec.get("job_posting_date")),
                "collection_date_key": _date_to_key(rec.get("collection_date")),
                "salary_min": float(rec["salary_min"]) if pd.notna(rec.get("salary_min")) else None,
                "salary_max": float(rec["salary_max"]) if pd.notna(rec.get("salary_max")) else None,
                "salary_average": float(rec["salary_average"]) if pd.notna(rec.get("salary_average")) else None,
                "salary_currency": "EUR",
                "salary_period": str(rec.get("salary_period") or "Unknown")[:40],
                "salary_disclosed": bool(rec.get("salary_disclosed", False)),
                "experience_level": str(rec.get("experience_level") or "Unknown")[:60],
                "required_experience_years": (
                    float(rec["required_experience_years"]) if pd.notna(rec.get("required_experience_years")) else None
                ),
                "education_level": str(rec.get("education_level") or "Unknown")[:80],
                "german_language_requirement": str(rec.get("german_language_requirement") or "Unknown")[:60],
                "english_language_requirement": str(rec.get("english_language_requirement") or "Unknown")[:60],
                "explicit_english_friendly": bool(rec.get("explicit_english_friendly", False)),
                "remote_work_type": str(rec.get("remote_work_type") or "Unknown")[:40],
                "visa_sponsorship": str(rec.get("visa_sponsorship") or "Unknown")[:30],
                "required_skills_text": str(rec.get("required_skills") or "Unknown"),
                "programming_languages_text": str(rec.get("programming_languages") or "Unknown"),
                "job_description": str(rec.get("job_description") or ""),
                "job_url": str(rec["job_url"]) if rec.get("job_url") else None,
                "data_source": str(rec.get("data_source") or "Unknown")[:100],
                "is_sample_data": bool(rec.get("is_sample_data", False)),
                "loaded_at": datetime.now(timezone.utc),
            }

            raw_s = str(rec.get("required_skills") or "")
            if raw_s and raw_s.strip().lower() != "unknown":
                skills_by_job_id[jid] = [s.strip() for s in raw_s.split(",") if s.strip() in existing_skills]

            if jid in existing_facts:
                to_update.append((existing_facts[jid], payload))
            else:
                to_insert.append(payload)

        if to_insert:
            # Chunk inserts to keep SQL parameter counts safe
            for i in range(0, len(to_insert), 500):
                conn.execute(fact_job_postings.insert(), to_insert[i : i + 500])
            inserted = len(to_insert)

        for p_key, payload in to_update:
            upd = dict(payload)
            upd.pop("job_id", None)
            conn.execute(
                fact_job_postings.update().where(fact_job_postings.c.posting_key == p_key).values(**upd)
            )
        updated = len(to_update)

        # Refresh posting_key lookup and rebuild bridge rows for touched jobs
        all_keys = {
            row.job_id: row.posting_key
            for row in conn.execute(select(fact_job_postings.c.job_id, fact_job_postings.c.posting_key))
        }
        touched_pkeys = [all_keys[jid] for jid in skills_by_job_id if jid in all_keys]
        if touched_pkeys:
            for i in range(0, len(touched_pkeys), 500):
                conn.execute(
                    bridge_job_skills.delete().where(
                        bridge_job_skills.c.posting_key.in_(touched_pkeys[i : i + 500])
                    )
                )

        bridge_rows: list[dict[str, int]] = []
        for jid, s_list in skills_by_job_id.items():
            p_key = all_keys.get(jid)
            if p_key is None:
                continue
            for s_name in set(s_list):
                bridge_rows.append({"posting_key": p_key, "skill_id": existing_skills[s_name]})
        if bridge_rows:
            for i in range(0, len(bridge_rows), 1000):
                conn.execute(bridge_job_skills.insert(), bridge_rows[i : i + 1000])
            skills_linked = len(bridge_rows)

        # Record ETL run audit log
        conn.execute(
            etl_runs.insert().values(
                run_started_at=started_at,
                run_finished_at=datetime.now(timezone.utc),
                mode=mode,
                raw_count=raw_count,
                clean_count=len(clean_df),
                inserted_count=inserted,
                updated_count=updated,
                status="success",
                notes=f"Linked {skills_linked} job-skill bridge rows.",
            )
        )

    log.info(
        "Warehouse load finished: inserted=%d, updated=%d, skill_links=%d",
        inserted,
        updated,
        skills_linked,
    )
    return {"inserted": inserted, "updated": updated, "skills_linked": skills_linked}
