# Power Query (M) Transformations – German Job Market Analytics

## Option A: Connect Directly to PostgreSQL (Recommended)

In Power BI Desktop:
1. Go to **Home → Get Data → Database → PostgreSQL database**.
2. Server: `localhost:5432` (or your cloud Postgres host).
3. Database: `german_jobs`.
4. Select **Import** mode for fast DAX responsiveness and select all 8 star-schema tables:
   - `fact_job_postings`
   - `dim_companies`
   - `dim_locations`
   - `dim_job_roles`
   - `dim_employment_types`
   - `dim_date`
   - `dim_skills`
   - `bridge_job_skills`

### PostgreSQL M Template (`fact_job_postings`)

```powerquery
let
    Source = PostgreSQL.Database("localhost:5432", "german_jobs"),
    public_fact_job_postings = Source{[Schema="public", Item="fact_job_postings"]}[Data],
    ChangedTypes = Table.TransformColumnTypes(
        public_fact_job_postings,
        {
            {"posting_key", Int64.Type},
            {"job_id", type text},
            {"job_title", type text},
            {"salary_min", type number},
            {"salary_max", type number},
            {"salary_average", type number},
            {"salary_disclosed", type logical},
            {"required_experience_years", type number},
            {"explicit_english_friendly", type logical},
            {"is_sample_data", type logical},
            {"loaded_at", type datetimezone}
        }
    ),
    RemoveDescriptionForSize = Table.RemoveColumns(ChangedTypes, {"job_description"})
in
    RemoveDescriptionForSize
```

> Dropping `job_description` in Power BI keeps the `.pbix` file lean and speeds up refreshes — all skills, languages, visa mentions, and experience attributes are already extracted into clean columns and `bridge_job_skills`.

---

## Option B: Connect via Processed CSV (Quick Local Prototype)

If you don't have PostgreSQL running yet, point Power Query to `data/processed/german_jobs_clean.csv`:

```powerquery
let
    FilePath = "C:\path\to\german-job-market-analytics\data\processed\german_jobs_clean.csv",
    Source = Csv.Document(
        File.Contents(FilePath),
        [Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),
    ChangedTypes = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"job_id", type text},
            {"job_title", type text},
            {"normalized_role", type text},
            {"company_name", type text},
            {"industry", type text},
            {"city", type text},
            {"federal_state", type text},
            {"latitude", type number},
            {"longitude", type number},
            {"salary_min", type number},
            {"salary_max", type number},
            {"salary_average", type number},
            {"salary_disclosed", type logical},
            {"required_experience_years", type number},
            {"job_posting_date", type date},
            {"collection_date", type date},
            {"explicit_english_friendly", type logical},
            {"is_sample_data", type logical}
        },
        "en-US"
    ),
    TrimmedText = Table.TransformColumns(
        ChangedTypes,
        {
            {"company_name", Text.Trim, type text},
            {"city", Text.Trim, type text},
            {"federal_state", Text.Trim, type text}
        }
    )
in
    TrimmedText
```

---

## Star Schema Relationships (Model View)

Set these exact relationships in Power BI **Model View**:

| From Table (Many) | From Column | To Table (One) | To Column | Cross-Filter | Active |
|---|---|---|---|---|---|
| `fact_job_postings` | `company_id` | `dim_companies` | `company_id` | Single | Yes |
| `fact_job_postings` | `location_id` | `dim_locations` | `location_id` | Single | Yes |
| `fact_job_postings` | `role_id` | `dim_job_roles` | `role_id` | Single | Yes |
| `fact_job_postings` | `employment_type_id` | `dim_employment_types` | `employment_type_id` | Single | Yes |
| `fact_job_postings` | `posting_date_key` | `dim_date` | `date_key` | Single | Yes |
| `fact_job_postings` | `collection_date_key` | `dim_date` | `date_key` | Single | No (inactive) |
| `bridge_job_skills` | `posting_key` | `fact_job_postings` | `posting_key` | Single* | Yes |
| `bridge_job_skills` | `skill_id` | `dim_skills` | `skill_id` | Single | Yes |

\* Keep `bridge_job_skills` single-direction and let the DAX `CROSSFILTER(..., BOTH)` handle skill-to-fact slicing cleanly. Also mark `dim_date` as a **Date Table** (`dim_date[full_date]`) for time-intelligence functions (`DATEADD`, `DATESMTD`, etc.).

---

## Geographic Data Categories

In **Data View**, select `dim_locations` and assign:
- `city` → Data category: **City**
- `federal_state` → Data category: **State or Province**
- `country` → Data category: **Country**
- `latitude` → Data category: **Latitude** (Summarization: **Don't summarize**)
- `longitude` → Data category: **Longitude** (Summarization: **Don't summarize**)
