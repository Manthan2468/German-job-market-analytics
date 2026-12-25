"""Companies & Student Opportunities page."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from components.ui import (
    get_cached_data,
    plotly_template,
    render_data_banner,
    render_kpi_card,
    render_sidebar_filters,
    render_theme_toggle,
)

st.set_page_config(page_title="Companies & Students | German Jobs", page_icon="🎓", layout="wide")
dark_mode = render_theme_toggle()
tpl = plotly_template(dark_mode)

jobs_df, _, backend = get_cached_data()
st.title("Companies & Student / Graduate Opportunities")
filtered = render_sidebar_filters(jobs_df)
render_data_banner(filtered, backend)

tab_comp, tab_student = st.tabs(["Companies & Industries", "Working Students & Interns"])

with tab_comp:
    c1, c2 = st.columns(2)
    with c1:
        top_companies = (
            filtered[filtered["company_name"] != "Unknown"]
            .groupby("company_name", as_index=False)
            .size()
            .rename(columns={"size": "postings"})
            .sort_values("postings", ascending=False)
            .head(20)
            .sort_values("postings", ascending=True)
        )
        fig_c = px.bar(
            top_companies,
            x="postings",
            y="company_name",
            orientation="h",
            title="Top 20 Hiring Companies",
            template=tpl,
            color_discrete_sequence=["#0284c7"],
        )
        fig_c.update_layout(height=520, yaxis_title="")
        st.plotly_chart(fig_c, width='stretch')

    with c2:
        ind_counts = (
            filtered[filtered["industry"] != "Unknown"]
            .groupby("industry", as_index=False)
            .size()
            .rename(columns={"size": "postings"})
            .sort_values("postings", ascending=False)
            .head(15)
            .sort_values("postings", ascending=True)
        )
        if not ind_counts.empty:
            fig_i = px.bar(
                ind_counts,
                x="postings",
                y="industry",
                orientation="h",
                title="Top Industries / Tags",
                template=tpl,
                color_discrete_sequence=["#0f766e"],
            )
            fig_i.update_layout(height=520, yaxis_title="")
            st.plotly_chart(fig_i, width='stretch')
        else:
            st.info("Industry labels are mostly unavailable from public sources in the current filter.")

    st.markdown("#### Side-by-Side Company Comparison")
    known_companies = sorted(filtered.loc[filtered["company_name"] != "Unknown", "company_name"].unique().tolist())
    picked = st.multiselect("Pick up to 5 companies to compare", known_companies, max_selections=5)
    if picked:
        comp_df = (
            filtered[filtered["company_name"].isin(picked)]
            .groupby("company_name", as_index=False)
            .agg(
                postings=("job_id", "count"),
                cities=("city", "nunique"),
                remote_pct=("remote_work_type", lambda s: round((s == "Remote").mean() * 100, 1)),
                student_roles=("employment_type", lambda s: int(s.isin(["Working Student", "Internship"]).sum())),
                median_salary=("salary_average", "median"),
            )
        )
        st.dataframe(comp_df, width='stretch', hide_index=True)

with tab_student:
    ws_df = filtered[filtered["employment_type"] == "Working Student"]
    int_df = filtered[filtered["employment_type"] == "Internship"]
    entry_df = filtered[filtered["experience_level"] == "Entry-Level"]

    s1, s2, s3 = st.columns(3)
    with s1:
        render_kpi_card("Working Student", f"{len(ws_df):,}", "Werkstudent positions")
    with s2:
        render_kpi_card("Internships", f"{len(int_df):,}", "Praktikum postings")
    with s3:
        render_kpi_card("Entry-Level", f"{len(entry_df):,}", "Junior / Graduate roles")

    early_df = filtered[
        filtered["employment_type"].isin(["Working Student", "Internship"])
        | (filtered["experience_level"] == "Entry-Level")
    ]
    if early_df.empty:
        st.info("No student or entry-level postings match the current filter.")
    else:
        ec1, ec2 = st.columns(2)
        with ec1:
            city_early = (
                early_df[early_df["city"] != "Unknown"]
                .groupby("city", as_index=False)
                .size()
                .rename(columns={"size": "postings"})
                .sort_values("postings", ascending=False)
                .head(12)
                .sort_values("postings", ascending=True)
            )
            fig_ec = px.bar(
                city_early,
                x="postings",
                y="city",
                orientation="h",
                title="Top Cities for Students & Graduates",
                template=tpl,
                color_discrete_sequence=["#2563eb"],
            )
            st.plotly_chart(fig_ec, width='stretch')

        with ec2:
            comp_early = (
                early_df[early_df["company_name"] != "Unknown"]
                .groupby("company_name", as_index=False)
                .size()
                .rename(columns={"size": "postings"})
                .sort_values("postings", ascending=False)
                .head(12)
                .sort_values("postings", ascending=True)
            )
            fig_ce = px.bar(
                comp_early,
                x="postings",
                y="company_name",
                orientation="h",
                title="Companies Hiring Students & Fresh Graduates",
                template=tpl,
                color_discrete_sequence=["#0d9488"],
            )
            st.plotly_chart(fig_ce, width='stretch')

        st.dataframe(
            early_df[
                ["job_title", "company_name", "city", "employment_type", "experience_level", "german_language_requirement", "job_url"]
            ].head(40),
            width='stretch',
            hide_index=True,
            column_config={"job_url": st.column_config.LinkColumn("Listing", display_text="Open")},
        )
