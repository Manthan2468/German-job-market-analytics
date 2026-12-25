-- =============================================================================
-- German Job Market Analytics - Performance Indexes (PostgreSQL)
-- =============================================================================

CREATE INDEX IF NOT EXISTS idx_fact_company_id         ON fact_job_postings (company_id);
CREATE INDEX IF NOT EXISTS idx_fact_location_id        ON fact_job_postings (location_id);
CREATE INDEX IF NOT EXISTS idx_fact_role_id            ON fact_job_postings (role_id);
CREATE INDEX IF NOT EXISTS idx_fact_emp_type_id        ON fact_job_postings (employment_type_id);
CREATE INDEX IF NOT EXISTS idx_fact_posting_date_key   ON fact_job_postings (posting_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_collection_date    ON fact_job_postings (collection_date_key);
CREATE INDEX IF NOT EXISTS idx_fact_experience_level   ON fact_job_postings (experience_level);
CREATE INDEX IF NOT EXISTS idx_fact_remote_work_type   ON fact_job_postings (remote_work_type);
CREATE INDEX IF NOT EXISTS idx_fact_german_req         ON fact_job_postings (german_language_requirement);
CREATE INDEX IF NOT EXISTS idx_fact_visa_sponsorship   ON fact_job_postings (visa_sponsorship);
CREATE INDEX IF NOT EXISTS idx_fact_data_source        ON fact_job_postings (data_source);

-- Partial index speeds up salary explorer & median calculations
CREATE INDEX IF NOT EXISTS idx_fact_disclosed_salary
    ON fact_job_postings (role_id, location_id, salary_average)
    WHERE salary_disclosed = TRUE AND salary_average IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_dim_locations_state     ON dim_locations (federal_state);
CREATE INDEX IF NOT EXISTS idx_dim_locations_city      ON dim_locations (city);
CREATE INDEX IF NOT EXISTS idx_dim_companies_industry  ON dim_companies (industry);
CREATE INDEX IF NOT EXISTS idx_dim_skills_category     ON dim_skills (skill_category);
CREATE INDEX IF NOT EXISTS idx_bridge_skill_id         ON bridge_job_skills (skill_id);
CREATE INDEX IF NOT EXISTS idx_dim_date_year_month     ON dim_date (year, month);
