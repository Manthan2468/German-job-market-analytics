# German Job Market Analytics – Analytical Report

**Collection snapshot:** December 25, 2026  
**Dataset:** 4,543 raw listings collected → **4,395 unique clean postings** (0 synthetic rows)  
**Sources:** Bundesagentur für Arbeit Jobsuche API (`pc/v6/jobs` + 350 full descriptions from `pc/v4/jobdetails`) and Arbeitnow Public Job Board API  

---

## Executive Summary

Between active public listings pulled on December 25, 2026, Germany's data and analytics job market looks strongly concentrated in a handful of industrial and tech hubs — **Bavaria (905 postings)**, **North Rhine-Westphalia (812)**, and **Baden-Württemberg (779)** together account for more than half (**56.8%**) of all collected openings. At the city level, **Munich (309)** leads ahead of **Berlin (259)**, **Hamburg (183)**, **Frankfurt am Main (182)**, and **Stuttgart (137)**.

For students and early-career analysts, there is real volume: **263 working student positions (Werkstudent)** and **342 internships (Praktikum)** appeared in the snapshot, led by Munich (90), Stuttgart (54), and Hamburg (29). Across the **910 postings** that carried rich job descriptions, **SQL (279 mentions)** and **Python (270)** remain the core foundation, followed by **SAP (153)**, **Data Modeling (148)**, **R (147)**, **LLMs / GenAI (144)**, and **Power BI (144)**.

The biggest transparency gap in the German public market is **pay disclosure and language clarity**: only **13 postings (0.3%)** published an explicit annual gross EUR salary band in the collected text, and over **96%** did not specify a German CEFR level or visa sponsorship policy in the scraped text. Those missing fields are deliberately left as `Unknown` rather than guessed.

---

## 1. Objectives & Methodology

The goal was straightforward: build a repeatable analytics pipeline that answers the questions a data analyst job seeker in Germany actually asks — *where are the roles, which skills keep repeating, how friendly is the market to students and English speakers, and how realistic is salary benchmarking from public job ads?*

### Pipeline Overview
1. **Collection:** Polite, rate-limited requests to Bundesagentur für Arbeit (`pc/v6/jobs`, 21 German and English search terms) and Arbeitnow (`?page=1..12`, scanning 3,020 postings and keeping 199 data/analytics roles). Optional Adzuna and Destatis hooks are built in and activate automatically when configured.
2. **Cleaning & Deduplication (`src/data_cleaning.py`):** Removed **144 fuzzy duplicates** (`company + normalized title + city`) and **4 invalid blank rows**. Standardized German/English city aliases (e.g., `München → Munich`, `BAYERN → Bavaria`), verified coordinates against Germany's bounding box, and benchmarked group-by aggregation speed (**Polars ran 3.26x faster than Pandas** — 2.01 ms vs. 6.56 ms on this run).
3. **Bilingual Text Extraction (`src/skill_extraction.py`):** Extracted skills, programming languages, CEFR German/English levels, remote/hybrid hints, education requirements, and visa mentions from German and English text. Every `"R"` regex match was spot-checked against real postings (e.g., *"Python oder R"*, *"SPSS und R"*) to verify precision.
4. **Warehousing (`src/database.py` & `sql/`):** Loaded into a normalized 8-table star schema (`fact_job_postings`, 6 dimensions, `bridge_job_skills`) with an `etl_runs` audit log. PostgreSQL 16 is the primary production target; SQLite served as the local run target for this snapshot.

---

## 2. Key Performance Indicators

| Metric | Observed Value | Note |
|---|---:|---|
| Unique job postings | **4,395** | 4,204 BA + 191 Arbeitnow |
| Unique hiring companies | **2,045** | Excludes `Unknown` |
| Unique cities covered | **784** | Includes a small handful of DACH listings from Arbeitnow |
| German federal states covered | **16 / 16** | Complete national coverage |
| Working student roles | **263** | `employment_type = 'Working Student'` |
| Internships | **342** | `employment_type = 'Internship'` |
| Entry-level roles | **112 (2.5%)** | Junior / Graduate / Trainee mentions |
| Remote / Hybrid / On-site | **45 / 1,001 / 14** | 3,335 (75.9%) unstated (`Unknown`) |
| Disclosed annual EUR salaries | **13 (0.3%)** | Median €85,000 (IQR €68,250–€85,000) |
| Explicitly English-friendly | **8 (0.2%)** | Stated in text only; `Unknown` excluded |
| Visa sponsorship: `Yes` | **9 (0.2%)** | Explicit mentions only; 4,386 `Unknown` |
| Postings with >= 1 extracted skill | **910** | 2,852 total job-to-skill links |

---

## 3. Major Findings

### Role Distribution
After normalizing German and English titles into 11 target categories:
- **AI Engineer:** 1,001 (22.8%) — reflects strong volume from BA's broad *"Künstliche Intelligenz"* query
- **Data Engineer:** 665 (15.1%)
- **Power BI Developer:** 534 (12.2%)
- **Business Analyst:** 494 (11.2%)
- **SQL Developer:** 357 (8.1%)
- **Data Analyst:** 355 (8.1%)
- **Internship - Data Analytics:** 296 (6.7%)
- **Data Scientist:** 276 (6.3%)
- **Working Student - Data Analytics:** 263 (6.0%)
- **Machine Learning Engineer:** 97 (2.2%)
- **Business Intelligence Analyst:** 57 (1.3%)

*(Note: Total internship employment type is 342 because a few internships map to specialized roles or apprenticeships/student categories depending on title wording.)*

### Geographic Distribution (Top Hubs)
Every one of Germany's 16 federal states appears in the dataset, though demand clusters heavily in the south and west:
1. **Bavaria:** 905 | 2. **North Rhine-Westphalia:** 812 | 3. **Baden-Württemberg:** 779
4. **Hesse:** 385 | 5. **Berlin:** 259 | 6. **Lower Saxony:** 248
7. **Hamburg:** 186 | 8. **Saxony:** 140 | 9. **Rhineland-Palatinate:** 84
10. **Bremen:** 74 | 11. **Schleswig-Holstein:** 61 | 12. **Mecklenburg-Western Pomerania:** 35
13. **Thuringia:** 33 | 14. **Saxony-Anhalt:** 33 | 15. **Saarland:** 28 | 16. **Brandenburg:** 24

Top hiring cities: **Munich (309)**, **Berlin (259)**, **Hamburg (183)**, **Frankfurt am Main (182)**, **Stuttgart (137)**, **Düsseldorf (123)**, **Cologne (107)**, and **Hanover (85)**.

### Top Employers
The largest posting counts came from large industrial, consulting, and automotive employers:
**Robert Bosch GmbH (145)**, **PricewaterhouseCoopers GmbH WPG (129)**, **Akkodis Germany Tech Experts GmbH (89)**, **BMW AG (84)**, **Bechtle AG (69)**, **Finanz Informatik GmbH & Co. KG (68)**, and **Mercedes-Benz Group AG (65)**.

### Skill Demand & Common Combinations
Among postings with description text (910 postings, 2,852 skill links), the strongest core stack is clear:
- **SQL (279)** and **Python (270)** anchor the market and are the #1 co-occurring pair (**166 postings** mention both).
- **Power BI (144)** leads BI tools alongside **Excel (80)**, reflecting Germany's strong Microsoft/enterprise footprint.
- **SAP (153)** remains distinctly prominent in Germany compared with US/UK job boards.
- **Cloud platforms:** **Azure (102)** outpaces **AWS (55)** and **GCP (49)** in this sample — consistent with strong enterprise Power BI/Microsoft adoption.
- **Emerging AI demand:** **LLMs / GenAI (144)** shows up right alongside traditional analytics skills, pairing most frequently with **Python (71 postings)**.
- **Top skill pairs:** `Python + SQL` (166), `Data Modeling + SQL` (107), `Power BI + SQL` (91), `LLMs / GenAI + Python` (71), `Data Modeling + Python` (67), `Python + Statistics` (67), `Data Modeling + Power BI` (63).

### Salary Transparency (Why We Don't Guess)
Only **13 out of 4,395 postings (0.3%)** explicitly published an annual gross EUR salary band (ranging from **€24,000** to **€105,000**, median **€85,000**, mean **€77,019**). Because *n = 13* is far too small to generalize by city or role, we explicitly avoid projecting market-wide salary benchmarks from this snapshot — and recommend turning on the optional **Adzuna API** collector (or supplementing with Kununu/Stepstone salary reports legally) for deeper pay analysis.

### Language & International Accessibility
- **German requirements:** `Unknown` (4,250), `C1` (67), `Required (Level Unspecified)` (55), `Not Required / Optional` (8), `B2` (7), `C2` (5), `B1` (3).
- **English requirements:** `Unknown` (4,240), `Required (Level Unspecified)` (95), `C1` (48), `B2` (10), `C2` (1), `B1` (1).
- **Visa sponsorship:** `Unknown` (4,386), `Yes` (9).
- **Explicitly English-friendly:** 8 postings (4 in Berlin, 2 in Munich, 1 in Mainz, 1 in Bern via Arbeitnow).

Again, `Unknown` does **not** mean German isn't required — in fact, German-language postings on Bundesagentur für Arbeit often implicitly assume working German even without stating a CEFR code.

---

## 4. Practical Recommendations

1. **For Aspiring Data Analysts in Germany:** Prioritize **SQL + Python + Power BI + Data Modeling** first; that combination covers the highest-overlap skill pairs in our real snapshot. Add **Azure** or **SAP** fundamentals if targeting large German enterprises (Bosch, BMW, Mercedes-Benz, consulting firms).
2. **For International Candidates:** Focus searches in **Berlin** and **Munich** (where explicit English-friendly and visa-mentioned roles appeared most often) and target **B2/C1 German** in parallel — it dramatically opens up the much larger NRW, Bavaria, and Baden-Württemberg Mittelstand market.
3. **For Students:** Look at **Munich (90)**, **Stuttgart (54)**, **Hamburg (29)**, and **Düsseldorf (23)** for Werkstudent and Praktikum openings, especially around automotive and consulting employers.
4. **For Portfolio & Research Extensions:** Schedule weekly refreshes to turn this cross-sectional snapshot into a true multi-month time series, and configure **Adzuna API** keys to raise salary disclosure coverage.

---

## 5. Data Limitations

- **Not the entire German job market:** Listings reflect only what was publicly exposed by Bundesagentur für Arbeit and Arbeitnow on December 25, 2026. LinkedIn, StepStone, and direct corporate ATS portals are not scraped to respect terms of service.
- **Description depth mismatch:** For polite API usage, full job descriptions were fetched for 350 of the 4,204 BA listings (plus all 191 Arbeitnow listings). Skill, language, and visa percentages across the full 4,395-row table are therefore **lower bounds** of true market prevalence.
- **Posting recency skew:** The peak observed in November (891) and December 2026 (2,260) reflects *currently open* listings rather than historical hiring seasonality across the year.
- **Small salary sample (`n = 13`):** Do not treat the €85,000 median as representative of all German data roles; it skews toward senior/full-time ads that choose to publish pay bands.
- **Correlation ≠ causation:** Skill-salary or city-salary differences reflect seniority, company size, and role mix rather than a direct causal premium of any single tool.
- **Occasional DACH spillover:** One Arbeitnow listing mapped to `Bern` (Switzerland); the `country` field defaults to `Germany` on ingest and can be tightened with a strict country filter in a future update.

---

## 6. Next Steps

- Fetch full descriptions incrementally across remaining BA listings (caching already-fetched `referenznummer` values so daily runs only query new ads).
- Connect a free **Neon** or **Supabase** PostgreSQL database + **GitHub Actions** weekly schedule to accumulate longitudinal history.
- Build the Power BI Desktop `.pbix` report directly from the guides in `powerbi/` and save screenshots to `screenshots/`.
- Add a stricter German-only city check to filter out rare Swiss/Austrian listings from Arbeitnow.
