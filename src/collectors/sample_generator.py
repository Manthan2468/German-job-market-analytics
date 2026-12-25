"""Deterministic synthetic dataset generator strictly for offline testing and CI.

Every generated row is clearly flagged with:
    data_source = "Synthetic Sample (Demo Only)"
    is_sample_data = True
Never mix or present this output as real German job market evidence.
"""

from __future__ import annotations

import random
from datetime import date, timedelta
from typing import Any

from src.config import TARGET_JOB_ROLES

_SAMPLE_COMPANIES: list[tuple[str, str]] = [
    ("SAP SE", "Software & IT"),
    ("Siemens AG", "Industrial Engineering"),
    ("BMW Group", "Automotive"),
    ("Mercedes-Benz Group", "Automotive"),
    ("Robert Bosch GmbH", "Industrial Engineering"),
    ("Allianz SE", "Insurance & Finance"),
    ("Deutsche Bank AG", "Banking & Finance"),
    ("Deutsche Telekom AG", "Telecommunications"),
    ("Zalando SE", "E-Commerce"),
    ("Delivery Hero SE", "E-Commerce"),
    ("N26 Bank GmbH", "FinTech"),
    ("Flix SE", "Mobility & Travel"),
    ("Mercedes-Benz Tech Innovation", "Automotive"),
    ("Continental AG", "Automotive"),
    ("Bayer AG", "Healthcare & Pharma"),
    ("Merck KGaA", "Healthcare & Pharma"),
    ("DHL Group", "Logistics"),
    ("Lufthansa Group", "Aviation & Travel"),
    ("METRO AG", "Retail & Wholesale"),
    ("Otto Group", "E-Commerce"),
    ("HelloFresh SE", "FoodTech & E-Commerce"),
    ("Celonis SE", "Software & IT"),
    ("Personio SE", "Software & IT"),
    ("Scalable Capital", "FinTech"),
    ("CHECK24", "E-Commerce"),
    ("Auto1 Group", "E-Commerce"),
    ("Infineon Technologies", "Semiconductors"),
    ("E.ON SE", "Energy"),
    ("RWE AG", "Energy"),
    ("ZEISS Group", "Optics & Industrial"),
    ("Festo SE", "Industrial Engineering"),
    ("Schaeffler AG", "Automotive"),
    ("Adidas AG", "Retail & Consumer"),
    ("Commerzbank AG", "Banking & Finance"),
    ("Bain & Company Germany", "Consulting"),
    ("Accenture GmbH", "Consulting"),
    ("Capgemini Deutschland", "Consulting"),
    ("Deloitte GmbH", "Consulting"),
    ("PwC Deutschland", "Consulting"),
    ("Fraunhofer-Gesellschaft", "Research & Academia"),
]

_SAMPLE_CITIES: list[tuple[str, str, float, float, float]] = [
    ("Berlin", "Berlin", 52.5200, 13.4050, 0.19),
    ("Munich", "Bavaria", 48.1351, 11.5820, 0.17),
    ("Hamburg", "Hamburg", 53.5511, 9.9937, 0.10),
    ("Frankfurt am Main", "Hesse", 50.1109, 8.6821, 0.09),
    ("Stuttgart", "Baden-Württemberg", 48.7758, 9.1829, 0.07),
    ("Cologne", "North Rhine-Westphalia", 50.9375, 6.9603, 0.06),
    ("Düsseldorf", "North Rhine-Westphalia", 51.2277, 6.7735, 0.05),
    ("Leipzig", "Saxony", 51.3397, 12.3731, 0.03),
    ("Dresden", "Saxony", 51.0504, 13.7373, 0.03),
    ("Hanover", "Lower Saxony", 52.3759, 9.7320, 0.03),
    ("Nuremberg", "Bavaria", 49.4521, 11.0767, 0.03),
    ("Karlsruhe", "Baden-Württemberg", 49.0069, 8.4037, 0.02),
    ("Bremen", "Bremen", 53.0793, 8.8017, 0.02),
    ("Bonn", "North Rhine-Westphalia", 50.7374, 7.0982, 0.02),
    ("Essen", "North Rhine-Westphalia", 51.4556, 7.0116, 0.02),
    ("Dortmund", "North Rhine-Westphalia", 51.5136, 7.4653, 0.015),
    ("Mainz", "Rhineland-Palatinate", 49.9929, 8.2473, 0.01),
    ("Kiel", "Schleswig-Holstein", 54.3233, 10.1228, 0.01),
    ("Magdeburg", "Saxony-Anhalt", 52.1205, 11.6276, 0.008),
    ("Erfurt", "Thuringia", 50.9848, 11.0299, 0.008),
    ("Potsdam", "Brandenburg", 52.3906, 13.0645, 0.008),
    ("Rostock", "Mecklenburg-Western Pomerania", 54.0924, 12.0991, 0.006),
    ("Saarbrücken", "Saarland", 49.2402, 6.9969, 0.005),
]

_ROLE_BASE_SALARY: dict[str, tuple[int, int]] = {
    "Data Analyst": (48000, 68000),
    "Data Scientist": (60000, 88000),
    "Business Analyst": (50000, 72000),
    "Business Intelligence Analyst": (50000, 70000),
    "Data Engineer": (60000, 86000),
    "Machine Learning Engineer": (68000, 96000),
    "AI Engineer": (70000, 102000),
    "Power BI Developer": (50000, 70000),
    "SQL Developer": (48000, 68000),
    "Working Student - Data Analytics": (15000, 21000),
    "Internship - Data Analytics": (18000, 26000),
}

_ROLE_SKILLS: dict[str, list[str]] = {
    "Data Analyst": ["SQL", "Python", "Excel", "Power BI", "Tableau", "Statistics", "Git", "Pandas", "Looker"],
    "Data Scientist": ["Python", "SQL", "Scikit-learn", "Statistics", "Pandas", "NumPy", "PyTorch", "AWS", "Docker"],
    "Business Analyst": ["SQL", "Excel", "Power BI", "Jira", "Confluence", "Agile / Scrum", "Tableau", "SAP"],
    "Business Intelligence Analyst": ["SQL", "Power BI", "DAX", "Power Query", "Tableau", "Data Modeling", "Excel", "Snowflake"],
    "Data Engineer": ["Python", "SQL", "Apache Spark", "Apache Airflow", "dbt", "AWS", "Azure", "Docker", "PostgreSQL", "Kafka"],
    "Machine Learning Engineer": ["Python", "PyTorch", "TensorFlow", "Docker", "Kubernetes", "MLflow", "AWS", "CI/CD", "SQL"],
    "AI Engineer": ["Python", "LLMs / GenAI", "PyTorch", "REST API", "Docker", "AWS", "Azure", "NLP", "Git"],
    "Power BI Developer": ["Power BI", "DAX", "Power Query", "SQL", "SQL Server", "Azure", "Data Modeling", "Excel"],
    "SQL Developer": ["SQL", "PostgreSQL", "SQL Server", "Oracle", "ETL / ELT", "Data Modeling", "Python", "Git"],
    "Working Student - Data Analytics": ["Excel", "SQL", "Python", "Power BI", "Tableau", "Pandas"],
    "Internship - Data Analytics": ["Excel", "SQL", "Python", "Power BI", "Statistics"],
}

_ROLE_WEIGHTS = [0.16, 0.11, 0.11, 0.08, 0.13, 0.08, 0.07, 0.06, 0.05, 0.09, 0.06]


def generate_sample_jobs(n_jobs: int = 1200, seed: int = 42) -> list[dict[str, Any]]:
    """Generate a reproducible synthetic dataset for offline testing and CI."""
    rng = random.Random(seed)
    today = date.today()
    city_weights = [c[4] for c in _SAMPLE_CITIES]
    records: list[dict[str, Any]] = []

    for idx in range(1, n_jobs + 1):
        role = rng.choices(TARGET_JOB_ROLES, weights=_ROLE_WEIGHTS, k=1)[0]
        company, industry = rng.choice(_SAMPLE_COMPANIES)
        city, state, lat, lon, _ = rng.choices(_SAMPLE_CITIES, weights=city_weights, k=1)[0]

        is_student = role == "Working Student - Data Analytics"
        is_intern = role == "Internship - Data Analytics"

        if is_student:
            title = f"Werkstudent {rng.choice(['Data Analytics', 'Business Intelligence', 'Data Science'])} (m/w/d)"
            emp_type = "Working Student"
            exp_text = "Currently enrolled at a university."
            edu_text = "Bachelor's or Master's student"
        elif is_intern:
            title = f"Praktikum {rng.choice(['Data Analytics', 'BI & Reporting', 'Data Engineering'])} (m/w/d)"
            emp_type = "Internship"
            exp_text = "Enrolled student looking for a 4-6 month internship."
            edu_text = "Bachelor's degree in progress"
        else:
            prefix = rng.choices(["Junior ", "", "Senior ", "Lead "], weights=[0.20, 0.42, 0.30, 0.08], k=1)[0]
            title = f"{prefix}{role} (m/w/d)"
            emp_type = rng.choices(["Full-time", "Part-time"], weights=[0.90, 0.10], k=1)[0]
            yrs = 0 if prefix == "Junior " else (2 if prefix == "" else (5 if prefix == "Senior " else 8))
            exp_text = f"At least {yrs} years of experience." if yrs > 0 else "Entry-level friendly."
            edu_text = rng.choices(
                ["Bachelor's Degree", "Master's Degree", "PhD", ""],
                weights=[0.48, 0.32, 0.05, 0.15],
                k=1,
            )[0]

        # Only disclose salary for ~35% of synthetic postings (mirrors real market sparseness)
        salary_min = salary_max = salary_avg = None
        salary_period = "Unknown"
        salary_text = ""
        if rng.random() < 0.35:
            base_lo, base_hi = _ROLE_BASE_SALARY[role]
            mult = 1.0
            if "Junior" in title:
                mult = 0.85
            elif "Senior" in title:
                mult = 1.22
            elif "Lead" in title:
                mult = 1.40
            if city in {"Munich", "Frankfurt am Main"}:
                mult *= 1.08
            lo = round(rng.uniform(base_lo, (base_lo + base_hi) / 2) * mult / 500) * 500
            hi = round(lo + rng.uniform(6000, 16000) * (0.3 if is_student or is_intern else 1.0) / 500) * 500
            salary_min, salary_max = float(lo), float(hi)
            salary_avg = round((salary_min + salary_max) / 2, 2)
            salary_period = "Annual"
            salary_text = f"Salary range: {int(lo):,} - {int(hi):,} EUR per year.".replace(",", ".")

        pool = _ROLE_SKILLS[role]
        picked_skills = rng.sample(pool, k=min(len(pool), rng.randint(3, 6)))
        german_level = rng.choices(
            ["C1", "B2", "B1", "Not required", ""],
            weights=[0.24, 0.18, 0.08, 0.22, 0.28],
            k=1,
        )[0]
        if german_level == "Not required":
            lang_text = "Working language is English. No German required."
        elif german_level:
            lang_text = f"German {german_level} and English B2 required."
        else:
            lang_text = ""

        visa_text = rng.choices(
            ["Visa sponsorship and relocation support available.", "No visa sponsorship.", ""],
            weights=[0.12, 0.04, 0.84],
            k=1,
        )[0]
        remote_text = rng.choices(
            ["100% remote across Germany.", "Hybrid working model (home office option).", "On-site role.", ""],
            weights=[0.18, 0.50, 0.15, 0.17],
            k=1,
        )[0]

        posting_date = (today - timedelta(days=rng.randint(0, 180))).isoformat()
        desc = (
            f"We are looking for a {title} to join {company} in {city}. "
            f"Required skills: {', '.join(picked_skills)}. "
            f"{exp_text} {edu_text} {lang_text} {remote_text} {visa_text} {salary_text}"
        ).strip()

        records.append(
            {
                "job_id": f"SAMPLE_{idx:05d}",
                "job_title": title,
                "query_role_hint": role,
                "company_name": company,
                "industry": industry,
                "city": city,
                "federal_state": state,
                "country": "Germany",
                "latitude": round(lat + rng.uniform(-0.02, 0.02), 5),
                "longitude": round(lon + rng.uniform(-0.02, 0.02), 5),
                "salary_min": salary_min,
                "salary_max": salary_max,
                "salary_average": salary_avg,
                "salary_currency": "EUR",
                "salary_period": salary_period,
                "salary_raw_text": None,
                "employment_type": emp_type,
                "job_description": desc,
                "job_posting_date": posting_date,
                "collection_date": today.isoformat(),
                "job_url": None,
                "data_source": "Synthetic Sample (Demo Only)",
                "remote_hint": "Unknown",
                "contract_duration": "Unknown",
                "is_sample_data": True,
            }
        )

    return records
