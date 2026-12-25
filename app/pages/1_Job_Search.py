"""Job Search, Filtering, Pagination, and Export page."""

from __future__ import annotations

import math

import streamlit as st

from components.ui import (
    get_cached_data,
    render_data_banner,
    render_sidebar_filters,
    render_theme_toggle,
    to_csv_bytes,
    to_excel_bytes,
)

st.set_page_config(page_title="Job Search | German Jobs", page_icon="🔎", layout="wide")
render_theme_toggle()

jobs_df, _, backend = get_cached_data()
st.title("Job Search & Export")
filtered = render_sidebar_filters(jobs_df)
render_data_banner(filtered, backend)

if filtered.empty:
    st.stop()

col_q, col_sort, col_page_sz = st.columns([3, 1.5, 1])
with col_q:
    keyword = st.text_input("Search title, company, city, or skill", placeholder="e.g., Power BI, Berlin, Python...")
with col_sort:
    sort_by = st.selectbox("Sort by", ["Newest first", "Highest salary", "Company (A-Z)"])
with col_page_sz:
    page_size = st.selectbox("Rows per page", [25, 50, 100], index=0)

results = filtered.copy()
if keyword.strip():
    kw = keyword.strip().lower()
    mask = (
        results["job_title"].fillna("").str.lower().str.contains(kw, regex=False)
        | results["company_name"].fillna("").str.lower().str.contains(kw, regex=False)
        | results["city"].fillna("").str.lower().str.contains(kw, regex=False)
        | results["required_skills"].fillna("").str.lower().str.contains(kw, regex=False)
    )
    results = results[mask]

if sort_by == "Newest first":
    results = results.sort_values("job_posting_date", ascending=False, na_position="last")
elif sort_by == "Highest salary":
    results = results.sort_values("salary_average", ascending=False, na_position="last")
else:
    results = results.sort_values("company_name", ascending=True)

st.write(f"Found **{len(results):,}** matching job postings.")

display_cols = [
    "job_title",
    "normalized_role",
    "company_name",
    "city",
    "federal_state",
    "employment_type",
    "remote_work_type",
    "german_language_requirement",
    "salary_average",
    "required_skills",
    "job_posting_date",
    "data_source",
    "job_url",
]
export_df = results[[c for c in display_cols if c in results.columns]].copy()

# Export buttons
dl1, dl2, _ = st.columns([1.2, 1.2, 4])
with dl1:
    st.download_button(
        "Download CSV",
        data=to_csv_bytes(export_df),
        file_name="german_jobs_filtered.csv",
        mime="text/csv",
    )
with dl2:
    st.download_button(
        "Download Excel",
        data=to_excel_bytes(export_df.head(5000)),
        file_name="german_jobs_filtered.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )

total_pages = max(1, math.ceil(len(export_df) / page_size))
page = st.number_input("Page", min_value=1, max_value=total_pages, value=1, step=1)
start = (page - 1) * page_size
end = start + page_size

st.caption(f"Page {page} of {total_pages}")
st.dataframe(
    export_df.iloc[start:end],
    width='stretch',
    hide_index=True,
    column_config={
        "job_url": st.column_config.LinkColumn("Original Listing", display_text="Open"),
        "salary_average": st.column_config.NumberColumn("Avg Salary (EUR/yr)", format="€%.0f"),
        "job_posting_date": st.column_config.DateColumn("Posted"),
    },
)
