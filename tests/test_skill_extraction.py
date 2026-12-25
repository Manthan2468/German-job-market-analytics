"""Unit tests for bilingual skill, language, remote, and salary extraction."""

from src.skill_extraction import (
    accepts_english_only,
    extract_education_level,
    extract_experience_level,
    extract_experience_years,
    extract_german_requirement,
    extract_remote_type,
    extract_skills,
    extract_visa_sponsorship,
    parse_salary_from_text,
)


def test_extract_skills_bilingual():
    text = "Experience with Python, PostgreSQL, Power BI, DAX, AWS, and Docker is required."
    skills, langs = extract_skills(text)
    assert "Python" in skills
    assert "SQL" in skills
    assert "PostgreSQL" in skills
    assert "Power BI" in skills
    assert "DAX" in skills
    assert "AWS" in skills
    assert "Docker" in skills
    assert "Python" in langs
    assert "SQL" in langs
    assert "Power BI" not in langs


def test_german_language_levels_and_unknown():
    assert extract_german_requirement("Sehr gute Deutschkenntnisse (C1) erforderlich.") == "C1"
    assert extract_german_requirement("German B2 level is mandatory.") == "B2"
    assert extract_german_requirement("No German required. Working language is English.") == "Not Required / Optional"
    assert extract_german_requirement("Looking for a SQL analyst.") == "Unknown"


def test_unknown_german_is_not_english_only():
    assert accepts_english_only("Looking for a Data Analyst with Python.", "Unknown") is False
    assert accepts_english_only("Working language is English. German is a plus.", "Not Required / Optional") is True


def test_visa_sponsorship_distinguishes_unknown():
    assert extract_visa_sponsorship("Visa sponsorship and relocation support available.") == "Yes"
    assert extract_visa_sponsorship("No visa sponsorship offered.") == "No"
    assert extract_visa_sponsorship("Join our Berlin data team.") == "Unknown"


def test_remote_classification():
    assert extract_remote_type("Data Analyst (100% remote)", "") == "Remote"
    assert extract_remote_type("Data Engineer", "Hybrid working with home office option.") == "Hybrid"
    assert extract_remote_type("BI Analyst", "Vor Ort in München.") == "On-site"
    assert extract_remote_type("SQL Developer", "Join our team.") == "Unknown"


def test_experience_and_education():
    assert extract_experience_years("At least 3 years of experience in analytics.") == 3.0
    assert extract_experience_level("Werkstudent Data Analytics (m/w/d)", "Working Student", "", None) == "Working Student"
    assert extract_experience_level("Senior Data Engineer", "Full-time", "", 5.0) == "Senior"
    assert extract_education_level("Master's degree (M.Sc.) in Statistics or Computer Science.") == "Master's Degree"
    assert extract_education_level("No degree mentioned.") == "Unknown"


def test_salary_parsing_annual_and_monthly():
    lo, hi, period = parse_salary_from_text("We offer 55.000 - 70.000 EUR per year.")
    assert (lo, hi, period) == (55000.0, 70000.0, "Annual")

    lo_k, hi_k, period_k = parse_salary_from_text("Salary: 60k-75k EUR")
    assert (lo_k, hi_k, period_k) == (60000.0, 75000.0, "Annual")

    lo_m, hi_m, period_m = parse_salary_from_text("4.000 - 5.000 EUR pro Monat")
    assert lo_m == 48000.0 and hi_m == 60000.0 and "Monthly" in period_m

    assert parse_salary_from_text("Competitive salary.") == (None, None, "Unknown")
