# Power BI DAX Measures – German Job Market Analytics

DAX measures for the star-schema model loaded from PostgreSQL (or `data/processed/german_jobs_clean.csv`). Create a dedicated `_Measures` table (**Home → Enter Data → Load**) and paste the measures below.

---

## 1. Core Volume & Coverage Measures

```dax
Total Job Postings =
DISTINCTCOUNT(fact_job_postings[job_id])

Total Companies =
CALCULATE(
    DISTINCTCOUNT(dim_companies[company_name]),
    dim_companies[company_name] <> "Unknown"
)

Total Cities =
CALCULATE(
    DISTINCTCOUNT(dim_locations[city]),
    dim_locations[city] <> "Unknown"
)

Federal States Covered =
CALCULATE(
    DISTINCTCOUNT(dim_locations[federal_state]),
    dim_locations[federal_state] <> "Unknown"
)

Active Postings MoM Change % =
VAR CurrentMonth = [Total Job Postings]
VAR PrevMonth =
    CALCULATE(
        [Total Job Postings],
        DATEADD(dim_date[full_date], -1, MONTH)
    )
RETURN
    DIVIDE(CurrentMonth - PrevMonth, PrevMonth, BLANK())
```

---

## 2. Salary Measures (Strict Non-Imputed)

```dax
Disclosed Salary Postings =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[salary_disclosed] = TRUE(),
    NOT ISBLANK(fact_job_postings[salary_average])
)

Salary Disclosure Rate % =
DIVIDE([Disclosed Salary Postings], [Total Job Postings], 0)

Median Advertised Salary EUR =
VAR DisclosedCount = [Disclosed Salary Postings]
RETURN
    IF(
        DisclosedCount >= 5,
        MEDIAN(fact_job_postings[salary_average]),
        BLANK()
    )

Salary P25 EUR =
IF(
    [Disclosed Salary Postings] >= 5,
    PERCENTILEX.INC(
        FILTER(fact_job_postings, NOT ISBLANK(fact_job_postings[salary_average])),
        fact_job_postings[salary_average],
        0.25
    ),
    BLANK()
)

Salary P75 EUR =
IF(
    [Disclosed Salary Postings] >= 5,
    PERCENTILEX.INC(
        FILTER(fact_job_postings, NOT ISBLANK(fact_job_postings[salary_average])),
        fact_job_postings[salary_average],
        0.75
    ),
    BLANK()
)

Average Salary Band Width EUR =
AVERAGEX(
    FILTER(
        fact_job_postings,
        NOT ISBLANK(fact_job_postings[salary_min])
            && NOT ISBLANK(fact_job_postings[salary_max])
    ),
    fact_job_postings[salary_max] - fact_job_postings[salary_min]
)
```

---

## 3. Work Model & Early-Career Measures

```dax
Remote Jobs =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[remote_work_type] = "Remote"
)

Remote Job % =
DIVIDE([Remote Jobs], [Total Job Postings], 0)

Hybrid Jobs =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[remote_work_type] = "Hybrid"
)

Hybrid Job % =
DIVIDE([Hybrid Jobs], [Total Job Postings], 0)

Entry-Level Jobs =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[experience_level] = "Entry-Level"
)

Entry-Level Job % =
DIVIDE([Entry-Level Jobs], [Total Job Postings], 0)

Working Student Jobs =
CALCULATE(
    [Total Job Postings],
    dim_employment_types[employment_type] = "Working Student"
)

Internship Jobs =
CALCULATE(
    [Total Job Postings],
    dim_employment_types[employment_type] = "Internship"
)

Early-Career Jobs Total =
CALCULATE(
    [Total Job Postings],
    dim_employment_types[employment_type] IN {"Working Student", "Internship"}
        || fact_job_postings[experience_level] = "Entry-Level"
)
```

---

## 4. Language & Visa Measures (Unknown Kept Separate)

```dax
Explicitly English-Friendly Jobs =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[explicit_english_friendly] = TRUE()
)

Explicitly English-Friendly % =
DIVIDE([Explicitly English-Friendly Jobs], [Total Job Postings], 0)

German Requirement Unknown Jobs =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[german_language_requirement] = "Unknown"
)

Visa Sponsorship Mentioned =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[visa_sponsorship] = "Yes"
)

Visa Sponsorship Unknown =
CALCULATE(
    [Total Job Postings],
    fact_job_postings[visa_sponsorship] = "Unknown"
)
```

---

## 5. Skills Measures (Using `bridge_job_skills`)

> Make sure the relationship between `fact_job_postings[posting_key]` and `bridge_job_skills[posting_key]` allows bi-directional cross-filtering **only** when slicing facts by skill, OR wrap skill-to-fact calculations explicitly via `CROSSFILTER` as shown below to avoid ambiguous paths.

```dax
Skill Mentions =
CALCULATE(
    DISTINCTCOUNT(bridge_job_skills[posting_key]),
    CROSSFILTER(bridge_job_skills[posting_key], fact_job_postings[posting_key], BOTH)
)

Skill Demand % =
VAR Mentions = [Skill Mentions]
VAR TotalAll =
    CALCULATE(
        [Total Job Postings],
        REMOVEFILTERS(dim_skills)
    )
RETURN
    DIVIDE(Mentions, TotalAll, 0)

Skill Median Salary EUR =
VAR MentionsWithSalary =
    CALCULATE(
        [Disclosed Salary Postings],
        CROSSFILTER(bridge_job_skills[posting_key], fact_job_postings[posting_key], BOTH)
    )
RETURN
    IF(
        MentionsWithSalary >= 5,
        CALCULATE(
            MEDIAN(fact_job_postings[salary_average]),
            CROSSFILTER(bridge_job_skills[posting_key], fact_job_postings[posting_key], BOTH)
        ),
        BLANK()
    )

Python Demand % =
CALCULATE([Skill Demand %], dim_skills[skill_name] = "Python")

SQL Demand % =
CALCULATE([Skill Demand %], dim_skills[skill_name] = "SQL")

Power BI Demand % =
CALCULATE([Skill Demand %], dim_skills[skill_name] = "Power BI")
```

---

## 6. Dynamic Title & Subtitle Measures

```dax
Dashboard Subtitle =
VAR JobsTxt = FORMAT([Total Job Postings], "#,##0")
VAR CitiesTxt = FORMAT([Total Cities], "#,##0")
VAR LastDate = FORMAT(MAX(fact_job_postings[loaded_at]), "yyyy-mm-dd")
RETURN
    JobsTxt & " unique postings | " & CitiesTxt & " German cities | Refreshed " & LastDate

Salary Caveat Label =
"Note: Salary stats use only the " &
FORMAT([Salary Disclosure Rate %], "0.0%") &
" of postings that explicitly publish pay ranges. Missing values are never imputed."
```
