"""Transparent, rule-based Skill Gap Analyzer."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from components.ui import (
    format_eur,
    get_cached_data,
    plotly_template,
    render_data_banner,
    render_kpi_card,
    render_theme_toggle,
)
from src.analytics import analyze_skill_gap
from src.skill_extraction import SKILL_TAXONOMY

st.set_page_config(page_title="Skill Gap Analyzer | German Jobs", page_icon="🎯", layout="wide")
dark_mode = render_theme_toggle()
tpl = plotly_template(dark_mode)

jobs_df, skills_df, backend = get_cached_data()
st.title("Skill Gap Analyzer")
st.write(
    "Select your target role and the skills you already have. We compare your profile against the "
    "most frequently requested skills in real postings using a transparent, rule-based score."
)
render_data_banner(jobs_df, backend)

if jobs_df.empty:
    st.stop()

roles = sorted(jobs_df["normalized_role"].dropna().unique().tolist())
all_skills = sorted(SKILL_TAXONOMY.keys())

col_r, col_s, col_k = st.columns([1.4, 2.2, 0.8])
with col_r:
    default_role_idx = roles.index("Data Analyst") if "Data Analyst" in roles else 0
    target_role = st.selectbox("Target job role", roles, index=default_role_idx)
with col_s:
    user_skills = st.multiselect(
        "Your current technical skills",
        all_skills,
        default=[s for s in ["SQL", "Excel", "Python", "Power BI"] if s in all_skills],
    )
with col_k:
    top_n = st.number_input("Benchmark top N skills", min_value=5, max_value=20, value=12, step=1)

extra_raw = st.text_input("Or paste comma-separated skills", placeholder="e.g., dbt, Snowflake, DAX")
combined_skills = list(user_skills)
if extra_raw.strip():
    combined_skills.extend([s.strip() for s in extra_raw.split(",") if s.strip()])

result = analyze_skill_gap(
    jobs_df,
    skills_df,
    user_skills=combined_skills,
    target_role=target_role,
    top_n_role_skills=int(top_n),
)

st.divider()
k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Weighted Skill Match", f"{result['weighted_match_pct']:.1f}%", "Weighted by posting demand")
with k2:
    render_kpi_card("Simple Coverage", f"{result['simple_match_pct']:.1f}%", f"{len(result['matching_skills'])} of top {int(top_n)} skills")
with k3:
    render_kpi_card("Postings Analyzed", f"{result['role_postings']:,}", target_role)
with k4:
    sal = result["salary_summary"]
    sal_txt = f"{format_eur(sal['p25'])} – {format_eur(sal['p75'])}" if sal else "Insufficient data"
    sal_sub = f"Median {format_eur(sal['median'])} (n={sal['n']})" if sal else "< 5 disclosed salaries"
    render_kpi_card("Advertised Salary IQR", sal_txt, sal_sub)

st.caption(f"**How this score is calculated:** {result['formula_explanation']}")

if result.get("top_role_skills"):
    top_df = pd.DataFrame(result["top_role_skills"])
    matched_names = {r["skill_name"] for r in result["matching_skills"]}
    top_df["status"] = top_df["skill_name"].apply(lambda s: "Matched" if s in matched_names else "Missing")
    fig = px.bar(
        top_df.sort_values("job_count", ascending=True),
        x="job_count",
        y="skill_name",
        color="status",
        color_discrete_map={"Matched": "#16a34a", "Missing": "#ef4444"},
        orientation="h",
        title=f"Skill Benchmark for {target_role}",
        template=tpl,
    )
    fig.update_layout(height=420, yaxis_title="", xaxis_title="Postings mentioning skill")
    st.plotly_chart(fig, width='stretch')

cm1, cm2 = st.columns(2)
with cm1:
    st.markdown("#### Matching Skills")
    if result["matching_skills"]:
        st.dataframe(pd.DataFrame(result["matching_skills"]), width='stretch', hide_index=True)
    else:
        st.write("No matches yet in the top benchmark skills.")

with cm2:
    st.markdown("#### Recommended Learning Priorities (Most Demanded Missing)")
    if result["learning_priorities"]:
        st.dataframe(pd.DataFrame(result["learning_priorities"]), width='stretch', hide_index=True)
    else:
        st.success("Nice — your profile covers all top benchmark skills for this role!")

st.markdown("#### Most Relevant Open Postings")
rel_jobs = result["relevant_jobs"]
if not rel_jobs.empty:
    show_cols = [
        "job_title",
        "company_name",
        "city",
        "user_matched_skills",
        "required_skills",
        "salary_average",
        "remote_work_type",
        "job_url",
    ]
    st.dataframe(
        rel_jobs[[c for c in show_cols if c in rel_jobs.columns]],
        width='stretch',
        hide_index=True,
        column_config={
            "job_url": st.column_config.LinkColumn("Listing", display_text="Open"),
            "salary_average": st.column_config.NumberColumn("Avg Salary (EUR/yr)", format="€%.0f"),
            "user_matched_skills": st.column_config.NumberColumn("Matched Skills"),
        },
    )
