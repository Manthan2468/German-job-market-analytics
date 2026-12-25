-- =============================================================================
-- German Job Market Analytics - Analytical Views & Materialized Views
-- =============================================================================

CREATE OR REPLACE VIEW vw_job_postings_enriched AS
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
    d.year      AS posting_year,
    d.month     AS posting_month,
    d.month_name AS posting_month_name,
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
    f.required_skills_text,
    f.programming_languages_text,
    f.job_url,
    f.data_source,
    f.is_sample_data,
    f.loaded_at
FROM fact_job_postings f
JOIN dim_companies c        ON f.company_id = c.company_id
JOIN dim_locations l        ON f.location_id = l.location_id
JOIN dim_job_roles r        ON f.role_id = r.role_id
JOIN dim_employment_types e ON f.employment_type_id = e.employment_type_id
LEFT JOIN dim_date d        ON f.posting_date_key = d.date_key
LEFT JOIN dim_date dc       ON f.collection_date_key = dc.date_key;

CREATE OR REPLACE VIEW vw_city_market_summary AS
SELECT
    l.city,
    l.federal_state,
    l.latitude,
    l.longitude,
    COUNT(*)                                                                  AS total_postings,
    COUNT(*) FILTER (WHERE f.salary_disclosed)                                AS salary_disclosed_cnt,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.salary_average)::NUMERIC, 0) AS median_salary_eur,
    ROUND(AVG(CASE WHEN f.remote_work_type = 'Remote' THEN 100.0 ELSE 0.0 END), 1)   AS remote_pct,
    COUNT(*) FILTER (WHERE e.employment_type = 'Working Student')             AS working_student_cnt,
    COUNT(*) FILTER (WHERE e.employment_type = 'Internship')                  AS internship_cnt,
    COUNT(*) FILTER (WHERE f.experience_level = 'Entry-Level')                AS entry_level_cnt
FROM fact_job_postings f
JOIN dim_locations l        ON f.location_id = l.location_id
JOIN dim_employment_types e ON f.employment_type_id = e.employment_type_id
WHERE l.city <> 'Unknown'
GROUP BY l.city, l.federal_state, l.latitude, l.longitude;

CREATE OR REPLACE VIEW vw_role_salary_summary AS
SELECT
    r.normalized_role,
    r.role_family,
    COUNT(*)                                                                          AS total_postings,
    COUNT(f.salary_average)                                                           AS salary_n,
    ROUND(PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY f.salary_average)::NUMERIC, 0) AS p25_salary_eur,
    ROUND(PERCENTILE_CONT(0.50) WITHIN GROUP (ORDER BY f.salary_average)::NUMERIC, 0) AS median_salary_eur,
    ROUND(PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY f.salary_average)::NUMERIC, 0) AS p75_salary_eur
FROM fact_job_postings f
JOIN dim_job_roles r ON f.role_id = r.role_id
GROUP BY r.normalized_role, r.role_family;

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_skill_demand_summary AS
WITH total_cte AS (
    SELECT COUNT(*)::NUMERIC AS total_jobs FROM fact_job_postings
)
SELECT
    s.skill_name,
    s.skill_category,
    COUNT(DISTINCT b.posting_key)                                                     AS job_count,
    ROUND(COUNT(DISTINCT b.posting_key) * 100.0 / NULLIF(t.total_jobs, 0), 2)         AS pct_of_jobs,
    COUNT(f.salary_average)                                                           AS salary_n,
    ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.salary_average)::NUMERIC, 0)  AS median_salary_eur
FROM bridge_job_skills b
JOIN dim_skills s        ON b.skill_id = s.skill_id
JOIN fact_job_postings f ON b.posting_key = f.posting_key
CROSS JOIN total_cte t
GROUP BY s.skill_name, s.skill_category, t.total_jobs
WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_skill_demand_name
    ON mv_skill_demand_summary (skill_name);

CREATE MATERIALIZED VIEW IF NOT EXISTS mv_monthly_trends AS
SELECT
    DATE_TRUNC('month', d.full_date)::DATE AS month_start,
    COUNT(*)                               AS postings,
    COUNT(*) FILTER (WHERE f.salary_disclosed) AS salary_disclosed_cnt,
    COUNT(*) FILTER (WHERE f.remote_work_type = 'Remote') AS remote_cnt,
    COUNT(*) FILTER (WHERE f.explicit_english_friendly)   AS english_friendly_cnt
FROM fact_job_postings f
JOIN dim_date d ON f.posting_date_key = d.date_key
GROUP BY DATE_TRUNC('month', d.full_date)::DATE
ORDER BY month_start
WITH DATA;

CREATE UNIQUE INDEX IF NOT EXISTS idx_mv_monthly_trends_month
    ON mv_monthly_trends (month_start);

-- Refresh helper (run after each ETL load on PostgreSQL):
-- REFRESH MATERIALIZED VIEW CONCURRENTLY mv_skill_demand_summary;
-- REFRESH MATERIALIZED VIEW CONCURRENTLY mv_monthly_trends;
