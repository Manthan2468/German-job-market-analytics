-- =============================================================================
-- German Job Market Analytics - 45 Business Analysis Queries (PostgreSQL)
--
-- Notes on interpretation:
-- * Missing salaries are excluded from averages/medians via NULL handling.
-- * Unknown German/visa fields are kept distinct from negative requirements.
--   "Unknown" NEVER means English-only or visa-sponsored.
-- =============================================================================

-- Q01: Which German cities have the most job opportunities?
SELECT city, federal_state, COUNT(*) AS job_count,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM vw_job_postings_enriched
WHERE city <> 'Unknown'
GROUP BY city, federal_state
ORDER BY job_count DESC
LIMIT 20;

-- Q02: Which federal states have the highest job demand?
SELECT federal_state, COUNT(*) AS job_count,
       DENSE_RANK() OVER (ORDER BY COUNT(*) DESC) AS demand_rank,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM vw_job_postings_enriched
WHERE federal_state <> 'Unknown'
GROUP BY federal_state
ORDER BY job_count DESC;

-- Q03: Which data-related job roles are most popular?
SELECT normalized_role, role_family, COUNT(*) AS postings,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM vw_job_postings_enriched
GROUP BY normalized_role, role_family
ORDER BY postings DESC;

-- Q04: Which companies are hiring the most?
SELECT company_name, industry, COUNT(*) AS open_postings,
       COUNT(DISTINCT city) AS active_cities
FROM vw_job_postings_enriched
WHERE company_name <> 'Unknown'
GROUP BY company_name, industry
ORDER BY open_postings DESC
LIMIT 25;

-- Q05: Which industries have the highest demand?
SELECT industry, COUNT(*) AS postings,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS share_pct
FROM vw_job_postings_enriched
WHERE industry <> 'Unknown'
GROUP BY industry
ORDER BY postings DESC
LIMIT 20;

-- Q06: What is the median salary for each job role (with IQR)?
SELECT normalized_role,
       salary_n,
       p25_salary_eur,
       median_salary_eur,
       p75_salary_eur
FROM vw_role_salary_summary
WHERE salary_n >= 5
ORDER BY median_salary_eur DESC;

-- Q07: Which cities offer the highest median advertised salaries (min 5 disclosed)?
SELECT city, federal_state, COUNT(salary_average) AS salary_n,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary_average)::NUMERIC, 0) AS median_salary_eur
FROM vw_job_postings_enriched
WHERE city <> 'Unknown' AND salary_average IS NOT NULL
GROUP BY city, federal_state
HAVING COUNT(salary_average) >= 5
ORDER BY median_salary_eur DESC
LIMIT 20;

-- Q08: Which technical skills are most demanded?
SELECT skill_name, skill_category, job_count, pct_of_jobs
FROM mv_skill_demand_summary
ORDER BY job_count DESC
LIMIT 25;

-- Q09: What percentage of jobs require Python?
WITH base AS (SELECT COUNT(*)::NUMERIC AS total_jobs FROM fact_job_postings),
py AS (
    SELECT COUNT(DISTINCT b.posting_key)::NUMERIC AS py_jobs
    FROM bridge_job_skills b
    JOIN dim_skills s ON b.skill_id = s.skill_id
    WHERE s.skill_name = 'Python'
)
SELECT py.py_jobs, base.total_jobs,
       ROUND(py.py_jobs * 100.0 / NULLIF(base.total_jobs, 0), 2) AS python_pct
FROM py CROSS JOIN base;

-- Q10: What percentage of jobs require SQL?
WITH base AS (SELECT COUNT(*)::NUMERIC AS total_jobs FROM fact_job_postings),
sql_cte AS (
    SELECT COUNT(DISTINCT b.posting_key)::NUMERIC AS sql_jobs
    FROM bridge_job_skills b
    JOIN dim_skills s ON b.skill_id = s.skill_id
    WHERE s.skill_name = 'SQL'
)
SELECT sql_cte.sql_jobs, base.total_jobs,
       ROUND(sql_cte.sql_jobs * 100.0 / NULLIF(base.total_jobs, 0), 2) AS sql_pct
FROM sql_cte CROSS JOIN base;

-- Q11: How frequently is Power BI requested overall and by role?
SELECT r.normalized_role,
       COUNT(DISTINCT f.posting_key) AS total_role_jobs,
       COUNT(DISTINCT CASE WHEN s.skill_name = 'Power BI' THEN f.posting_key END) AS power_bi_jobs,
       ROUND(
           COUNT(DISTINCT CASE WHEN s.skill_name = 'Power BI' THEN f.posting_key END) * 100.0
           / NULLIF(COUNT(DISTINCT f.posting_key), 0), 2
       ) AS power_bi_pct
FROM fact_job_postings f
JOIN dim_job_roles r ON f.role_id = r.role_id
LEFT JOIN bridge_job_skills b ON f.posting_key = b.posting_key
LEFT JOIN dim_skills s ON b.skill_id = s.skill_id
GROUP BY r.normalized_role
ORDER BY power_bi_pct DESC;

-- Q12: Which skills frequently appear together?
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
LIMIT 25;

-- Q13: Which skills are associated with higher advertised salaries (descriptive, not causal)?
SELECT skill_name, skill_category, salary_n, median_salary_eur
FROM mv_skill_demand_summary
WHERE salary_n >= 10
ORDER BY median_salary_eur DESC
LIMIT 20;

-- Q14: How many entry-level jobs are available?
SELECT COUNT(*) AS entry_level_jobs,
       ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM fact_job_postings), 2) AS share_pct
FROM fact_job_postings
WHERE experience_level = 'Entry-Level';

-- Q15: How many working student jobs are available?
SELECT COUNT(*) AS working_student_jobs,
       ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM fact_job_postings), 2) AS share_pct
FROM vw_job_postings_enriched
WHERE employment_type = 'Working Student';

-- Q16: How many internships are available?
SELECT COUNT(*) AS internship_jobs,
       ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM fact_job_postings), 2) AS share_pct
FROM vw_job_postings_enriched
WHERE employment_type = 'Internship';

-- Q17: Which cities are best for fresh graduates (Entry-Level + Student + Internship)?
SELECT city, federal_state,
       COUNT(*) AS early_career_jobs,
       COUNT(*) FILTER (WHERE experience_level = 'Entry-Level') AS entry_level_cnt,
       COUNT(*) FILTER (WHERE employment_type = 'Working Student') AS working_student_cnt,
       COUNT(*) FILTER (WHERE employment_type = 'Internship') AS internship_cnt
FROM vw_job_postings_enriched
WHERE city <> 'Unknown'
  AND (experience_level = 'Entry-Level' OR employment_type IN ('Working Student', 'Internship'))
GROUP BY city, federal_state
ORDER BY early_career_jobs DESC
LIMIT 15;

-- Q18: How many jobs EXPLICITLY accept English-speaking candidates (excluding Unknown)?
SELECT
    CASE
        WHEN explicit_english_friendly THEN 'Explicitly English-Friendly'
        WHEN german_language_requirement = 'Unknown' THEN 'Unknown (Not Stated)'
        ELSE 'German Required / Stated'
    END AS language_policy,
    COUNT(*) AS postings,
    ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct
FROM fact_job_postings
GROUP BY 1
ORDER BY postings DESC;

-- Q19: What German language levels are required (A1-C2 vs Optional vs Unknown)?
SELECT german_language_requirement,
       COUNT(*) AS postings,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct
FROM fact_job_postings
GROUP BY german_language_requirement
ORDER BY postings DESC;

-- Q20: How many jobs explicitly mention visa sponsorship (Yes vs No vs Unknown)?
SELECT visa_sponsorship,
       COUNT(*) AS postings,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct
FROM fact_job_postings
GROUP BY visa_sponsorship
ORDER BY postings DESC;

-- Q21: What percentage of jobs are remote, hybrid, on-site, or unknown?
SELECT remote_work_type,
       COUNT(*) AS postings,
       ROUND(COUNT(*) * 100.0 / SUM(COUNT(*)) OVER (), 2) AS pct
FROM fact_job_postings
GROUP BY remote_work_type
ORDER BY postings DESC;

-- Q22: How does advertised salary vary by experience level?
SELECT experience_level,
       COUNT(*) AS total_jobs,
       COUNT(salary_average) AS salary_n,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary_average)::NUMERIC, 0) AS median_salary_eur
FROM fact_job_postings
GROUP BY experience_level
ORDER BY median_salary_eur DESC NULLS LAST;

-- Q23: How does advertised salary vary by industry (min 5 disclosed)?
SELECT industry,
       COUNT(*) AS total_jobs,
       COUNT(salary_average) AS salary_n,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary_average)::NUMERIC, 0) AS median_salary_eur
FROM vw_job_postings_enriched
WHERE industry <> 'Unknown'
GROUP BY industry
HAVING COUNT(salary_average) >= 5
ORDER BY median_salary_eur DESC;

-- Q24: Which months have the highest observed hiring activity?
SELECT month_start, postings,
       DENSE_RANK() OVER (ORDER BY postings DESC) AS activity_rank
FROM mv_monthly_trends
ORDER BY postings DESC;

-- Q25: Month-over-month job posting trends using LAG()?
SELECT month_start,
       postings,
       LAG(postings) OVER (ORDER BY month_start) AS prev_month_postings,
       ROUND(
           (postings - LAG(postings) OVER (ORDER BY month_start)) * 100.0
           / NULLIF(LAG(postings) OVER (ORDER BY month_start), 0), 2
       ) AS mom_change_pct
FROM mv_monthly_trends
ORDER BY month_start;

-- Q26: Which skills are trending up over time (monthly mentions for top 10 skills)?
WITH top_skills AS (
    SELECT skill_name FROM mv_skill_demand_summary ORDER BY job_count DESC LIMIT 10
)
SELECT DATE_TRUNC('month', d.full_date)::DATE AS month_start,
       s.skill_name,
       COUNT(*) AS mentions
FROM bridge_job_skills b
JOIN dim_skills s        ON b.skill_id = s.skill_id
JOIN fact_job_postings f ON b.posting_key = f.posting_key
JOIN dim_date d          ON f.posting_date_key = d.date_key
WHERE s.skill_name IN (SELECT skill_name FROM top_skills)
GROUP BY month_start, s.skill_name
ORDER BY month_start, mentions DESC;

-- Q27: Which roles most frequently require a Master's degree or PhD?
SELECT normalized_role,
       COUNT(*) AS total_jobs,
       COUNT(*) FILTER (WHERE education_level IN ('Master''s Degree', 'PhD / Doctorate')) AS grad_degree_cnt,
       ROUND(
           COUNT(*) FILTER (WHERE education_level IN ('Master''s Degree', 'PhD / Doctorate')) * 100.0
           / NULLIF(COUNT(*), 0), 2
       ) AS grad_degree_pct
FROM vw_job_postings_enriched
GROUP BY normalized_role
ORDER BY grad_degree_pct DESC;

-- Q28: Which companies offer the most working student positions?
SELECT company_name, city, COUNT(*) AS ws_postings
FROM vw_job_postings_enriched
WHERE employment_type = 'Working Student' AND company_name <> 'Unknown'
GROUP BY company_name, city
ORDER BY ws_postings DESC
LIMIT 20;

-- Q29: Which locations offer the most entry-level opportunities?
SELECT city, federal_state, COUNT(*) AS entry_jobs
FROM vw_job_postings_enriched
WHERE experience_level = 'Entry-Level' AND city <> 'Unknown'
GROUP BY city, federal_state
ORDER BY entry_jobs DESC
LIMIT 15;

-- Q30: Which 2-skill combinations are associated with the highest median salaries?
SELECT s1.skill_name AS skill_a,
       s2.skill_name AS skill_b,
       COUNT(*) AS pair_n,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY f.salary_average)::NUMERIC, 0) AS median_salary_eur
FROM bridge_job_skills b1
JOIN bridge_job_skills b2
  ON b1.posting_key = b2.posting_key AND b1.skill_id < b2.skill_id
JOIN fact_job_postings f ON b1.posting_key = f.posting_key
JOIN dim_skills s1 ON b1.skill_id = s1.skill_id
JOIN dim_skills s2 ON b2.skill_id = s2.skill_id
WHERE f.salary_average IS NOT NULL
GROUP BY s1.skill_name, s2.skill_name
HAVING COUNT(*) >= 8
ORDER BY median_salary_eur DESC
LIMIT 20;

-- Q31: Salary disclosure rate by data source
SELECT data_source,
       COUNT(*) AS postings,
       COUNT(*) FILTER (WHERE salary_disclosed) AS disclosed_cnt,
       ROUND(COUNT(*) FILTER (WHERE salary_disclosed) * 100.0 / NULLIF(COUNT(*), 0), 2) AS disclosure_pct
FROM fact_job_postings
GROUP BY data_source
ORDER BY postings DESC;

-- Q32: Remote work share by federal state
SELECT federal_state,
       COUNT(*) AS postings,
       ROUND(COUNT(*) FILTER (WHERE remote_work_type = 'Remote') * 100.0 / NULLIF(COUNT(*), 0), 1) AS remote_pct,
       ROUND(COUNT(*) FILTER (WHERE remote_work_type = 'Hybrid') * 100.0 / NULLIF(COUNT(*), 0), 1) AS hybrid_pct
FROM vw_job_postings_enriched
WHERE federal_state <> 'Unknown'
GROUP BY federal_state
ORDER BY remote_pct DESC;

-- Q33: Top 3 cities per federal state using window ranking
WITH ranked AS (
    SELECT federal_state, city, COUNT(*) AS postings,
           ROW_NUMBER() OVER (PARTITION BY federal_state ORDER BY COUNT(*) DESC) AS rn
    FROM vw_job_postings_enriched
    WHERE federal_state <> 'Unknown' AND city <> 'Unknown'
    GROUP BY federal_state, city
)
SELECT federal_state, city, postings
FROM ranked
WHERE rn <= 3
ORDER BY federal_state, postings DESC;

-- Q34: Cloud platform comparison (AWS vs Azure vs GCP)
SELECT s.skill_name,
       COUNT(DISTINCT b.posting_key) AS mentions,
       ROUND(COUNT(DISTINCT b.posting_key) * 100.0 / (SELECT COUNT(*) FROM fact_job_postings), 2) AS pct_of_jobs
FROM bridge_job_skills b
JOIN dim_skills s ON b.skill_id = s.skill_id
WHERE s.skill_category = 'Cloud'
GROUP BY s.skill_name
ORDER BY mentions DESC;

-- Q35: BI tool demand comparison (Power BI vs Tableau vs Looker vs Qlik)
SELECT s.skill_name,
       COUNT(DISTINCT b.posting_key) AS mentions,
       ROUND(COUNT(DISTINCT b.posting_key) * 100.0 / (SELECT COUNT(*) FROM fact_job_postings), 2) AS pct_of_jobs
FROM bridge_job_skills b
JOIN dim_skills s ON b.skill_id = s.skill_id
WHERE s.skill_category = 'BI & Visualization'
GROUP BY s.skill_name
ORDER BY mentions DESC;

-- Q36: Database technology demand ranking
SELECT s.skill_name,
       COUNT(DISTINCT b.posting_key) AS mentions
FROM bridge_job_skills b
JOIN dim_skills s ON b.skill_id = s.skill_id
WHERE s.skill_category = 'Database'
GROUP BY s.skill_name
ORDER BY mentions DESC;

-- Q37: Companies offering BOTH working student roles and full-time data roles
SELECT company_name,
       COUNT(*) FILTER (WHERE employment_type = 'Working Student') AS ws_cnt,
       COUNT(*) FILTER (WHERE employment_type = 'Full-time') AS ft_cnt
FROM vw_job_postings_enriched
WHERE company_name <> 'Unknown'
GROUP BY company_name
HAVING COUNT(*) FILTER (WHERE employment_type = 'Working Student') >= 1
   AND COUNT(*) FILTER (WHERE employment_type = 'Full-time') >= 1
ORDER BY (COUNT(*)) DESC
LIMIT 20;

-- Q38: Explicit English-friendly roles by city
SELECT city, federal_state,
       COUNT(*) AS english_friendly_jobs,
       ROUND(COUNT(*) * 100.0 / NULLIF(SUM(COUNT(*)) OVER (), 0), 2) AS share_pct
FROM vw_job_postings_enriched
WHERE explicit_english_friendly = TRUE AND city <> 'Unknown'
GROUP BY city, federal_state
ORDER BY english_friendly_jobs DESC
LIMIT 15;

-- Q39: Visa sponsorship mentions by job role
SELECT normalized_role,
       COUNT(*) AS total_jobs,
       COUNT(*) FILTER (WHERE visa_sponsorship = 'Yes') AS visa_yes,
       COUNT(*) FILTER (WHERE visa_sponsorship = 'No') AS visa_no,
       COUNT(*) FILTER (WHERE visa_sponsorship = 'Unknown') AS visa_unknown
FROM vw_job_postings_enriched
GROUP BY normalized_role
ORDER BY visa_yes DESC;

-- Q40: Average number of extracted skills per job role
WITH skill_counts AS (
    SELECT f.posting_key, r.normalized_role, COUNT(b.skill_id) AS n_skills
    FROM fact_job_postings f
    JOIN dim_job_roles r ON f.role_id = r.role_id
    LEFT JOIN bridge_job_skills b ON f.posting_key = b.posting_key
    GROUP BY f.posting_key, r.normalized_role
)
SELECT normalized_role,
       ROUND(AVG(n_skills), 2) AS avg_skills_mentioned,
       MAX(n_skills) AS max_skills_mentioned
FROM skill_counts
GROUP BY normalized_role
ORDER BY avg_skills_mentioned DESC;

-- Q41: Salary spread (max - min) by job role
SELECT normalized_role,
       COUNT(*) AS salary_range_n,
       ROUND(AVG(salary_max - salary_min), 0) AS avg_band_width_eur,
       ROUND(PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary_max - salary_min)::NUMERIC, 0) AS median_band_width_eur
FROM vw_job_postings_enriched
WHERE salary_min IS NOT NULL AND salary_max IS NOT NULL
GROUP BY normalized_role
HAVING COUNT(*) >= 5
ORDER BY median_band_width_eur DESC;

-- Q42: Day-of-week posting volume
SELECT d.day_of_week, d.day_name, COUNT(*) AS postings
FROM fact_job_postings f
JOIN dim_date d ON f.posting_date_key = d.date_key
GROUP BY d.day_of_week, d.day_name
ORDER BY d.day_of_week;

-- Q43: Data freshness & source audit
SELECT data_source,
       MIN(d.full_date) AS earliest_posting,
       MAX(d.full_date) AS latest_posting,
       COUNT(*) AS row_count,
       COUNT(*) FILTER (WHERE f.is_sample_data) AS sample_rows
FROM fact_job_postings f
LEFT JOIN dim_date d ON f.posting_date_key = d.date_key
GROUP BY data_source;

-- Q44: Postings with salary above overall role median
WITH role_medians AS (
    SELECT role_id,
           PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY salary_average) AS role_med
    FROM fact_job_postings
    WHERE salary_average IS NOT NULL
    GROUP BY role_id
)
SELECT r.normalized_role,
       COUNT(*) FILTER (WHERE f.salary_average > rm.role_med) AS above_median_cnt,
       COUNT(f.salary_average) AS total_disclosed
FROM fact_job_postings f
JOIN dim_job_roles r ON f.role_id = r.role_id
JOIN role_medians rm ON f.role_id = rm.role_id
GROUP BY r.normalized_role
ORDER BY above_median_cnt DESC;

-- Q45: Recent ETL pipeline audit history
SELECT run_id, run_started_at, run_finished_at, mode,
       raw_count, clean_count, inserted_count, updated_count, status
FROM etl_runs
ORDER BY run_started_at DESC
LIMIT 10;
