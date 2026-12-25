"""German Job Market Intelligence - Home Dashboard."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from components.ui import (
    format_eur,
    get_cached_data,
    plotly_template,
    render_data_banner,
    render_kpi_card,
    render_sidebar_filters,
    render_theme_toggle,
)
from src.analytics import compute_kpis

st.set_page_config(
    page_title="German Job Market Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

dark_mode = render_theme_toggle()
jobs_df, skills_df, backend = get_cached_data()

st.title("German Job Market Intelligence")
st.write(
    "A practical look at data, BI, and AI job postings across Germany — built to track "
    "which skills keep showing up, where employers are hiring, and what language or salary "
    "details are actually disclosed."
)

if st.sidebar.button("Refresh data cache"):
    st.cache_data.clear()
    st.rerun()

filtered_df = render_sidebar_filters(jobs_df)
render_data_banner(filtered_df, backend)

if filtered_df.empty:
    st.stop()

kpis = compute_kpis(filtered_df)

# Row 1: Core KPIs
c1, c2, c3, c4 = st.columns(4)
with c1:
    render_kpi_card("Unique Postings", f"{kpis['total_jobs']:,}", f"{kpis['states_covered']} / 16 federal states")
with c2:
    render_kpi_card("Hiring Companies", f"{kpis['total_companies']:,}", f"{kpis['total_cities']:,} cities covered")
with c3:
    med_label = format_eur(kpis["median_salary"]) if kpis["median_salary"] else "Not disclosed"
    render_kpi_card(
        "Median Advertised Salary",
        med_label,
        f"Disclosed in {kpis['salary_disclosure_pct']:.1f}% ({kpis['salary_disclosure_count']:,} rows)",
    )
with c4:
    render_kpi_card(
        "Remote / Hybrid",
        f"{kpis['remote_pct']:.1f}% / {kpis['hybrid_pct']:.1f}%",
        f"Entry-level share: {kpis['entry_level_pct']:.1f}%",
    )

# Row 2: Early career & international
c5, c6, c7, c8 = st.columns(4)
with c5:
    render_kpi_card("Working Student Roles", f"{kpis['student_jobs']:,}", "Werkstudent positions")
with c6:
    render_kpi_card("Internships", f"{kpis['internships']:,}", "Praktikum listings")
with c7:
    render_kpi_card(
        "Explicitly English-Friendly",
        f"{kpis['explicit_english_friendly']:,}",
        "Stated in text (excludes Unknown)",
    )
with c8:
    render_kpi_card(
        "Visa Sponsorship Mentioned",
        f"{kpis['visa_sponsorship_yes']:,}",
        "Explicit 'Yes' mentions only",
    )

st.divider()

col_left, col_right = st.columns(2)
tpl = plotly_template(dark_mode)

with col_left:
    role_counts = (
        filtered_df["normalized_role"]
        .value_counts()
        .reset_index(name="postings")
        .rename(columns={"normalized_role": "role"})
        .sort_values("postings", ascending=True)
    )
    fig_roles = px.bar(
        role_counts,
        x="postings",
        y="role",
        orientation="h",
        title="Postings by Job Role",
        template=tpl,
        color_discrete_sequence=["#0284c7"],
    )
    fig_roles.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10), yaxis_title="")
    st.plotly_chart(fig_roles, width='stretch')

with col_right:
    monthly = (
        filtered_df.dropna(subset=["posting_month"])
        .groupby("posting_month", as_index=False)
        .size()
        .rename(columns={"size": "postings"})
        .sort_values("posting_month")
    )
    if not monthly.empty:
        fig_trend = px.line(
            monthly,
            x="posting_month",
            y="postings",
            markers=True,
            title="Observed Monthly Posting Activity",
            template=tpl,
            color_discrete_sequence=["#0f766e"],
        )
        fig_trend.update_layout(
            height=400,
            margin=dict(l=10, r=10, t=40, b=10),
            xaxis_title="Month",
            yaxis_title="Postings",
        )
        st.plotly_chart(fig_trend, width='stretch')
    else:
        st.info("No posting dates available in the current selection.")

st.markdown("#### Top 10 German Cities in Current Filter")
city_counts = (
    filtered_df[filtered_df["city"] != "Unknown"]
    .groupby(["city", "federal_state"], as_index=False)
    .size()
    .rename(columns={"size": "postings"})
    .sort_values("postings", ascending=False)
    .head(10)
)
st.dataframe(city_counts, width='stretch', hide_index=True)

st.caption(
    "Attribution: Live listings may include data from Bundesagentur für Arbeit and Arbeitnow. "
    "Use the sidebar pages to search jobs, explore salaries, inspect skills, map regional hubs, "
    "and run the Skill Gap Analyzer."
)
