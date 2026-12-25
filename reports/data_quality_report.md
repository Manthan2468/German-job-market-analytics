# Data Quality Report

Generated: `2026-12-25T13:01:32.339917+00:00`

## Pipeline Summary

- Raw records collected: **4,543**
- Unique clean records retained: **4,395**
- Exact duplicates removed (`job_id`): **0**
- Fuzzy duplicates removed (`company + title + city`): **144**
- Invalid records dropped: **4**
- Salary disclosure rate: **0.30%**
- Unique companies: **2,046**
- Unique German cities: **784**
- Federal states covered: **16 / 16**

## Processing Benchmark (Group-By Aggregation)

- Pandas: `6.556 ms`
- Polars: `2.010 ms`
- Relative speed: Polars is **3.26x** vs Pandas on this run.

## Source Breakdown

| Source | Postings |
|---|---:|
| Bundesagentur für Arbeit | 4,204 |
| Arbeitnow | 191 |

## Validation Checks

- Duplicate `job_id`s remaining: **0**
- Negative salaries: **0**
- `salary_min > salary_max` rows: **0**
- Coordinates outside Germany bounding box: **0**

## Missing / Unknown Values by Column

| Column | Missing / Unknown | % of Dataset |
|---|---:|---:|
| `visa_sponsorship` | 4,386 | 99.80% |
| `salary_min` | 4,382 | 99.70% |
| `salary_max` | 4,382 | 99.70% |
| `salary_average` | 4,382 | 99.70% |
| `salary_period` | 4,382 | 99.70% |
| `required_experience_years` | 4,267 | 97.09% |
| `german_language_requirement` | 4,250 | 96.70% |
| `english_language_requirement` | 4,240 | 96.47% |
| `industry` | 4,206 | 95.70% |
| `programming_languages` | 3,852 | 87.65% |
| `education_level` | 3,511 | 79.89% |
| `required_skills` | 3,485 | 79.29% |
| `remote_work_type` | 3,335 | 75.88% |
| `experience_level` | 2,762 | 62.84% |
| `employment_type` | 480 | 10.92% |
| `latitude` | 330 | 7.51% |
| `longitude` | 330 | 7.51% |
| `federal_state` | 309 | 7.03% |
| `city` | 93 | 2.12% |
| `company_name` | 1 | 0.02% |
| `job_id` | 0 | 0.00% |
| `job_title` | 0 | 0.00% |
| `normalized_role` | 0 | 0.00% |
| `country` | 0 | 0.00% |
| `salary_currency` | 0 | 0.00% |
| `salary_disclosed` | 0 | 0.00% |
| `job_description` | 0 | 0.00% |
| `job_posting_date` | 0 | 0.00% |
| `collection_date` | 0 | 0.00% |
| `job_url` | 0 | 0.00% |
| `data_source` | 0 | 0.00% |
| `is_sample_data` | 0 | 0.00% |
| `explicit_english_friendly` | 0 | 0.00% |

## Interpretation Note

Missing salary figures, language requirements, and visa sponsorship fields are intentionally left as `NULL` / `Unknown`. In particular, an `Unknown` German requirement does **not** mean the role is English-only — only explicitly stated mentions are counted as English-friendly.
