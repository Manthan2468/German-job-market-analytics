"""Integration tests for star-schema loading, idempotency, analytics, and Skill Gap Analyzer."""

from src.analytics import analyze_skill_gap, compute_kpis, compute_skill_demand, load_jobs_flat, load_skill_links
from src.collectors.sample_generator import generate_sample_jobs
from src.data_cleaning import clean_job_dataframe
from src.database import get_engine, init_schema, load_dataframe_to_warehouse


def test_warehouse_incremental_load_and_analytics(tmp_path):
    db_file = tmp_path / "test_jobs.db"
    engine, backend = get_engine(database_url=f"sqlite:///{db_file.as_posix()}", allow_sqlite_fallback=False)
    assert backend == "sqlite"
    init_schema(engine, backend=backend)

    raw = generate_sample_jobs(n_jobs=80, seed=123)
    clean_df, _ = clean_job_dataframe(raw)

    # First load inserts all clean rows
    res1 = load_dataframe_to_warehouse(clean_df, engine, mode="sample", raw_count=len(raw))
    assert res1["inserted"] == len(clean_df)
    assert res1["updated"] == 0

    # Second load updates existing rows without creating duplicates
    res2 = load_dataframe_to_warehouse(clean_df, engine, mode="sample", raw_count=len(raw))
    assert res2["inserted"] == 0
    assert res2["updated"] == len(clean_df)

    jobs_df = load_jobs_flat(engine)
    skills_df = load_skill_links(engine)
    assert len(jobs_df) == len(clean_df)
    assert not skills_df.empty

    kpis = compute_kpis(jobs_df)
    assert kpis["total_jobs"] == len(clean_df)
    assert kpis["has_sample_data"] is True

    demand = compute_skill_demand(jobs_df, skills_df, top_n=10)
    assert not demand.empty
    assert (demand["job_count"] > 0).all()

    gap = analyze_skill_gap(
        jobs_df,
        skills_df,
        user_skills=["SQL", "Python"],
        target_role="Data Analyst",
        top_n_role_skills=8,
    )
    assert 0.0 <= gap["weighted_match_pct"] <= 100.0
    assert "Weighted Match =" in gap["formula_explanation"]
