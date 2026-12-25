# German Job Market Analytics

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-App-FF4B4B?logo=streamlit&logoColor=white)
![Polars](https://img.shields.io/badge/Polars-Benchmark-CD792C)
![Tests](https://img.shields.io/badge/Pytest-12%20Passed-16A34A)
![License](https://img.shields.io/badge/License-MIT-blue)

An end-to-end data analytics and engineering project examining real data, BI, and AI job postings across Germany. Built to answer the practical questions analysts actually care about when job hunting in Germany: **where hiring is concentrated, which skills keep showing up together, how many student/entry-level roles exist, and what salary or German-language info employers actually disclose.**

---

## What This Project Does

- **Pulls live German job data** from free, legal public APIs: **Bundesagentur für Arbeit (`pc/v6/jobs` + `pc/v4/jobdetails`)** and **Arbeitnow**, with optional hooks for **Adzuna** (salary enrichment) and **Destatis GENESIS** (macro metadata).
- **Cleans and enriches bilingual text** (German & English) — removing fuzzy duplicates, normalizing job titles into 11 data/BI/AI roles, standardizing cities and all 16 German federal states, validating coordinates, parsing EUR salary bands (never imputing missing ones), and extracting skills, CEFR German/English levels, remote/hybrid work models, and visa mentions.
- **Loads a Power BI-ready star schema** (8 tables + `etl_runs` audit log) in PostgreSQL 16 (with a SQLite fallback for quick local runs without Docker).
- **Includes 45 PostgreSQL analytical queries**, 5 executed Jupyter notebooks, **Power BI** DAX measures & Power Query scripts, and an interactive **Streamlit** app featuring a **rule-based Skill Gap Analyzer**.

---

## Snapshot of Real Results (Dec 25, 2026)

From our live ETL run (`python -m src.etl_pipeline --mode live --fetch-details`):

| Metric | Value |
|---|---:|
| Raw live listings collected | **4,543** (4,344 BA + 199 Arbeitnow) |
| Unique clean postings retained | **4,395** (144 fuzzy dups, 4 invalid dropped) |
| Unique hiring companies | **2,045** |
| Cities / Federal states covered | **784 cities / all 16 federal states** |
| Working student & internship roles | **263 Werkstudent / 342 Praktikum** |
| Extracted job-to-skill links | **2,852** across 910 detailed postings |
| Top skills (detailed postings) | **SQL (279), Python (270), SAP (153), Data Modeling (148), R (147), LLMs/GenAI (144), Power BI (144)** |
| Top skill pairs | **Python + SQL (166), Data Modeling + SQL (107), Power BI + SQL (91)** |
| Disclosed annual EUR salaries | **13 (0.3%)** — intentionally **not** imputed |
| Polars vs Pandas benchmark | **Polars 3.26x faster** (2.01 ms vs 6.56 ms) |

Full analysis is in [`reports/business_report.md`](reports/business_report.md), with data checks in [`reports/data_quality_report.md`](reports/data_quality_report.md).

---

## System Architecture

```mermaid
flowchart LR
    A["Bundesagentur für Arbeit\n(pc/v6/jobs + v4 details)"] --> E["ETL Pipeline\nsrc/etl_pipeline.py"]
    B["Arbeitnow Public API"] --> E
    C["Adzuna API\n(Optional .env keys)"] -.-> E
    D["Destatis GENESIS\n(Optional macro context)"] -.-> E
    E --> F["data/raw/*.json"]
    E --> G["Cleaning & Bilingual Extraction\nPandas + Polars + Regex"]
    G --> H["Validation & Quality Report\nreports/data_quality_report.md"]
    G --> I["data/processed/\nCSV + Parquet"]
    G --> J["PostgreSQL 16 Star Schema\n(SQLite local fallback)"]
    J --> K["45 SQL Queries & Views\nsql/business_queries.sql"]
    J --> L["Streamlit Web App\n+ Skill Gap Analyzer"]
    J --> M["Power BI Desktop\n(DAX + Power Query)"]
    I --> N["5 Executed EDA Notebooks"]
```

### Database Star Schema

```mermaid
erDiagram
    fact_job_postings }o--|| dim_companies : company_id
    fact_job_postings }o--|| dim_locations : location_id
    fact_job_postings }o--|| dim_job_roles : role_id
    fact_job_postings }o--|| dim_employment_types : employment_type_id
    fact_job_postings }o--o| dim_date : posting_date_key
    fact_job_postings ||--o{ bridge_job_skills : posting_key
    bridge_job_skills }o--|| dim_skills : skill_id
```

---

## Tech Stack

- **Data & ETL:** Python 3.12+, Pandas, NumPy, Polars, PyArrow, Requests, BeautifulSoup4, ThreadPoolExecutor
- **Database:** PostgreSQL 16, SQLAlchemy 2.x, psycopg 3 (SQLite fallback for quick local demos)
- **Analysis & Viz:** Jupyter, Matplotlib, Seaborn, Plotly, OpenPyXL
- **BI & App:** Streamlit (Light/Dark theme, CSV/Excel export, pagination, caching), Power BI (DAX & Power Query guides)
- **Engineering:** Pytest + coverage, Docker & Docker Compose, GitHub Actions CI, `.env` secrets management

---

## Quick Start (Windows 11 / VS Code)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Copy environment template
Copy-Item .env.example .env

# 3. Start PostgreSQL via Docker (or skip and set USE_SQLITE_FALLBACK=true)
docker compose up -d postgres

# 4. Run the live ETL pipeline
python -m src.etl_pipeline --mode live --fetch-details --max-detail-fetches 350

# 5. Run the Streamlit app
streamlit run app/app.py
```

---

## Running Tests

```powershell
pytest -v --cov=src --cov-report=term-missing
```

All **12 unit and integration tests** pass locally, verifying bilingual skill extraction, German CEFR vs `Unknown` handling, salary parsing (annual/monthly/`k` notation), duplicate removal, Germany coordinate bounds, idempotent warehouse upserts, and the rule-based Skill Gap Analyzer.

---

## Example SQL Query (`sql/business_queries.sql`)

```sql
-- Q12: Most frequent skill combinations across postings
SELECT s1.skill_name AS skill_a,
       s2.skill_name AS skill_b,
       COUNT(*) AS co_occurrence_count
FROM bridge_job_skills b1
JOIN bridge_job_skills b2
  ON b1.posting_key = b2.posting_key AND b1.skill_id < b2.skill_id
JOIN dim_skills s1 ON b1.skill_id = s1.skill_id
JOIN dim_skills s2 ON b2.skill_id = s2.skill_id
GROUP BY s1.skill_name, s2.skill_name
ORDER BY co_occurrence_count DESC
LIMIT 15;
```

All 45 business queries (covering Q1–Q30 from the spec plus 15 extra deep-dives) live in [`sql/business_queries.sql`](sql/business_queries.sql).

---

## Project Structure

```text
german-job-market-analytics/
├── data/          # raw/, processed/, sample/ (synthetic demo only)
├── notebooks/     # 5 executed notebooks (collection, cleaning, EDA, salary, skills)
├── src/           # collectors/, cleaning, validation, skill extraction, db, analytics, ETL
├── sql/           # schema.sql, indexes.sql, views.sql, business_queries.sql (45 queries)
├── powerbi/       # dax_measures.md, power_query.md
├── app/           # Streamlit multipage app + Skill Gap Analyzer
├── tests/         # Pytest unit & integration tests
├── reports/       # business_report.md, data_quality_report.{md,json}
├── screenshots/   # App & Power BI screenshots
├── Dockerfile
├── docker-compose.yml
└── .github/workflows/ci.yml
```

---

## Data Limitations

- **Sample scope:** Collected postings reflect Bundesagentur für Arbeit and Arbeitnow listings open on Dec 25, 2026 — not the entire German job market.
- **Salary sparseness:** Only **0.3% (13/4,395)** of collected postings disclosed explicit annual EUR salary bands. Missing values are kept `NULL` rather than imputed; add Adzuna API keys if you want broader pay coverage.
- **`Unknown` ≠ negative:** Missing German-language or visa sponsorship text never means "English-only" or "no visa." Only explicit statements are flagged.
- **Description coverage:** For polite API usage, full descriptions were fetched for 350 of the 4,204 BA listings (plus all 191 Arbeitnow listings), so skill percentages across all 4,395 rows are conservative lower bounds.

## Future Improvements

- Cache fetched BA `referenznummer` details incrementally across weekly runs to reach higher full-description coverage.
- Add a strict German-only city/country check to filter out rare DACH spillover listings (e.g., Bern).
- Publish the built Power BI Desktop dashboard screenshots to `screenshots/`.

## Author

**Manthan Beladiya**  
- GitHub: [@Manthan2468](https://github.com/Manthan2468)
- Email: manthanbeladiya2468@gmail.com

## License & Attribution

MIT License — see [`LICENSE`](LICENSE). Live job links preserve attribution to **Bundesagentur für Arbeit** and **Arbeitnow** as required by their public API terms.
