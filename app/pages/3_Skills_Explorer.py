"""Skills Explorer page."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from components.ui import (
    get_cached_data,
    plotly_template,
    render_data_banner,
    render_sidebar_filters,
    render_theme_toggle,
)
from src.analytics import compute_skill_demand, compute_skill_pairs

st.set_page_config(page_title="Skills Explorer | German Jobs", page_icon="🧰", layout="wide")
dark_mode = render_theme_toggle()
tpl = plotly_template(dark_mode)

jobs_df, skills_df, backend = get_cached_data()
st.title("Skills Explorer")
filtered = render_sidebar_filters(jobs_df)
render_data_banner(filtered, backend)

top_n = st.slider("Number of skills to show", min_value=10, max_value=35, value=20, step=5)
demand = compute_skill_demand(filtered, skills_df, top_n=top_n)

if demand.empty:
    st.info("No extracted technical skills found in the current filter selection.")
    st.stop()

col1, col2 = st.columns([1.4, 1])
with col1:
    ordered_skills = demand.sort_values("job_count", ascending=False)["skill_name"].tolist()
    fig = px.bar(
        demand.sort_values("job_count", ascending=True),
        x="job_count",
        y="skill_name",
        color="skill_category",
        orientation="h",
        category_orders={"skill_name": ordered_skills},
        hover_data=["pct_of_jobs", "median_salary"],
        title=f"Top {len(demand)} Mentioned Technical Skills",
        template=tpl,
    )
    fig.update_layout(height=540, yaxis_title="", xaxis_title="Postings mentioning skill")
    st.plotly_chart(fig, width='stretch')

with col2:
    cat_summary = (
        demand.groupby("skill_category", as_index=False)["job_count"]
        .sum()
        .sort_values("job_count", ascending=False)
    )
    fig_cat = px.pie(
        cat_summary,
        values="job_count",
        names="skill_category",
        hole=0.45,
        title="Skill Mentions by Category",
        template=tpl,
    )
    fig_cat.update_layout(height=360)
    st.plotly_chart(fig_cat, width='stretch')

    st.caption(
        "Reminder: Skills are extracted from available posting text. Listings without full "
        "descriptions won't show up in skill counts, so treat percentages as shares of collected postings."
    )

st.markdown("#### Skill Breakdown Table")
st.dataframe(demand, width='stretch', hide_index=True)

st.markdown("#### Frequently Co-occurring Skill Pairs")
pairs = compute_skill_pairs(filtered, skills_df, top_n=15)
if not pairs.empty:
    pairs["pair"] = pairs["skill_a"] + " + " + pairs["skill_b"]
    fig_pairs = px.bar(
        pairs.sort_values("pair_count", ascending=True),
        x="pair_count",
        y="pair",
        orientation="h",
        title="Top 15 Skill Combinations",
        template=tpl,
        color_discrete_sequence=["#0f766e"],
    )
    fig_pairs.update_layout(height=420, yaxis_title="", xaxis_title="Postings with both skills")
    st.plotly_chart(fig_pairs, width='stretch')
else:
    st.info("Not enough multi-skill descriptions in this filter to compute pairs.")
