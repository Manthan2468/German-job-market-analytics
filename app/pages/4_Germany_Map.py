"""Interactive Germany Map page."""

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

st.set_page_config(page_title="Germany Map | German Jobs", page_icon="🗺️", layout="wide")
dark_mode = render_theme_toggle()
tpl = plotly_template(dark_mode)

jobs_df, _, backend = get_cached_data()
st.title("Geographical Distribution Across Germany")
filtered = render_sidebar_filters(jobs_df)
render_data_banner(filtered, backend)

map_df = (
    filtered[(filtered["city"] != "Unknown") & filtered["latitude"].notna() & filtered["longitude"].notna()]
    .groupby(["city", "federal_state"], as_index=False)
    .agg(
        postings=("job_id", "count"),
        latitude=("latitude", "mean"),
        longitude=("longitude", "mean"),
        median_salary=("salary_average", "median"),
        remote_pct=("remote_work_type", lambda s: round((s == "Remote").mean() * 100, 1)),
    )
    .sort_values("postings", ascending=False)
)

col_map, col_state = st.columns([1.3, 1])
with col_map:
    if not map_df.empty:
        fig_map = px.scatter_geo(
            map_df,
            lat="latitude",
            lon="longitude",
            size="postings",
            color="postings",
            hover_name="city",
            hover_data={"federal_state": True, "postings": True, "remote_pct": True, "latitude": False, "longitude": False},
            scope="europe",
            color_continuous_scale="Blues",
            size_max=34,
            title="Job Postings by City",
            template=tpl,
        )
        fig_map.update_geos(
            center=dict(lat=51.16, lon=10.45),
            projection_scale=6.2,
            showcountries=True,
            countrycolor="#94a3b8",
            showland=True,
            landcolor="#1e293b" if dark_mode else "#f1f5f9",
        )
        fig_map.update_layout(height=540, margin=dict(l=0, r=0, t=40, b=0))
        st.plotly_chart(fig_map, width='stretch')
    else:
        st.info("No geocoded city rows match the current filter.")

with col_state:
    state_counts = (
        filtered[filtered["federal_state"] != "Unknown"]
        .groupby("federal_state", as_index=False)
        .size()
        .rename(columns={"size": "postings"})
        .sort_values("postings", ascending=True)
    )
    fig_states = px.bar(
        state_counts,
        x="postings",
        y="federal_state",
        orientation="h",
        title="Postings by Federal State (Bundesland)",
        template=tpl,
        color_discrete_sequence=["#0284c7"],
    )
    fig_states.update_layout(height=540, yaxis_title="")
    st.plotly_chart(fig_states, width='stretch')

st.markdown("#### City Summary Table")
st.dataframe(map_df.head(30), width='stretch', hide_index=True)
