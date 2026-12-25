"""Unit tests for data cleaning, standardization, deduplication, and validation."""

from src.collectors.sample_generator import generate_sample_jobs
from src.data_cleaning import (
    clean_job_dataframe,
    normalize_job_title,
    standardize_employment_type,
    standardize_location,
)
from src.data_validation import build_quality_report


def test_normalize_job_title_bilingual():
    assert normalize_job_title("Werkstudent Data Analytics (m/w/d)") == "Working Student - Data Analytics"
    assert normalize_job_title("Praktikum Business Intelligence") == "Internship - Data Analytics"
    assert normalize_job_title("Datenanalyst (m/w/d)") == "Data Analyst"
    assert normalize_job_title("Senior Power BI Entwickler") == "Power BI Developer"


def test_standardize_location_aliases_and_bounds():
    city, state, lat, lon = standardize_location("München", "BAYERN", None, None)
    assert city == "Munich"
    assert state == "Bavaria"
    assert lat is not None and 47.2 <= lat <= 55.2
    assert lon is not None and 5.8 <= lon <= 15.2

    # Out-of-country coordinates should be nulled out rather than kept corrupt
    _, _, bad_lat, bad_lon = standardize_location("UnknownTown", "Unknown", 10.0, 99.0)
    assert bad_lat is None and bad_lon is None


def test_standardize_employment_type():
    assert standardize_employment_type("Vollzeit", "Data Analyst", "Data Analyst") == "Full-time"
    assert standardize_employment_type("", "Werkstudent BI", "Working Student - Data Analytics") == "Working Student"


def test_clean_pipeline_deduplicates_and_validates(tmp_path):
    raw = generate_sample_jobs(n_jobs=60, seed=7)
    # Inject exact duplicate and fuzzy duplicate + invalid blank row
    raw.append(dict(raw[0]))
    dup_fuzzy = dict(raw[1])
    dup_fuzzy["job_id"] = "DUPE_FUZZY_001"
    raw.append(dup_fuzzy)
    raw.append({"job_id": "", "job_title": ""})

    clean_df, metrics = clean_job_dataframe(raw)
    assert metrics["exact_duplicates_removed"] >= 1
    assert metrics["fuzzy_duplicates_removed"] >= 1
    assert metrics["invalid_removed"] == 1
    assert clean_df["job_id"].duplicated().sum() == 0

    report = build_quality_report(clean_df, metrics, output_dir=tmp_path)
    assert report["validation_checks"]["duplicate_job_ids"] == 0
    assert (tmp_path / "data_quality_report.md").exists()
    assert (tmp_path / "data_quality_report.json").exists()
