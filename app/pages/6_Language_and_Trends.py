"""Language Requirements, Visa Sponsorship & Market Trends page."""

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

st.set_page_config(page_title="Language & Trends | German Jobs", page_icon="🌍", layout="wide")
dark_mode = render_theme_toggle()
tpl = plotly_template(dark_mode)

jobs_df, _, backend = get_cached_data()
st.title("Language, Visa Sponsorship & Hiring Trends")
filtered = render_sidebar_filters(jobs_df)
render_data_banner(filtered, backend)

if filtered.empty:
    st.stop()

st.info(
    "**Important distinction:** Rows labeled `Unknown` mean the posting text didn't mention a language "
    "or visa policy. Never treat `Unknown` as English-only eligibility or visa sponsorship."
)

eng_cnt = int(filtered["explicit_english_friendly"].fillna(False).sum())
visa_yes = int((filtered["visa_sponsorship"] == "Yes").sum())
visa_unk = int((filtered["visa_sponsorship"] == "Unknown").sum())
de_unk = int((filtered["german_language_requirement"] == "Unknown").sum())

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Explicitly English-Friendly", f"{eng_cnt:,}", f"{eng_cnt / len(filtered) * 100:.1f}% of rows")
with k2:
    render_kpi_card("German Requirement Unknown", f"{de_unk:,}", f"{de_unk / len(filtered) * 100:.1f}% not stated")
with k3:
    render_kpi_card("Visa Sponsorship: Yes", f"{visa_yes:,}", "Explicit mentions only")
with k4:
    render_kpi_card("Visa Sponsorship: Unknown", f"{visa_unk:,}", f"{visa_unk / len(filtered) * 100:.1f}% not stated")

c1, c2 = st.columns(2)
with c1:
    de_df = (
        filtered["german_language_requirement"]
        .value_counts()
        .reset_index(name="postings")
        .rename(columns={"german_language_requirement": "level"})
    )
    fig_de = px.bar(
        de_df,
        x="level",
        y="postings",
        title="German Language Requirements (Explicit vs Unknown)",
        template=tpl,
        color_discrete_sequence=["#0284c7"],
    )
    st.plotly_chart(fig_de, width='stretch')

with c2:
    eng_df = (
        filtered["english_language_requirement"]
        .value_counts()
        .reset_index(name="postings")
        .rename(columns={"english_language_requirement": "level"})
    )
    fig_en = px.bar(
        eng_df,
        x="level",
        y="postings",
        title="English Language Requirements",
        template=tpl,
        color_discrete_sequence=["#0f766e"],
    )
    st.plotly_chart(fig_en, width='stretch')

c3, c4 = st.columns(2)
with c3:
    visa_df = (
        filtered["visa_sponsorship"]
        .value_counts()
        .reset_index(name="postings")
        .rename(columns={"visa_sponsorship": "status"})
    )
    fig_visa = px.pie(
        visa_df,
        values="postings",
        names="status",
        hole=0.45,
        title="Visa Sponsorship Mentions",
        template=tpl,
    )
    st.plotly_chart(fig_visa, width='stretch')

with c4:
    monthly = (
        filtered.dropna(subset=["posting_month"])
        .groupby(["posting_month", "data_source"], as_index=False)
        .size()
        .rename(columns={"size": "postings"})
        .sort_values("posting_month")
    )
    if not monthly.empty:
        fig_m = px.bar(
            monthly,
            x="posting_month",
            y="postings",
            color="data_source",
            title="Observed Monthly Postings by Source",
            template=tpl,
        )
        st.plotly_chart(fig_m, width='stretch')

st.markdown("#### Explicitly English-Friendly Postings")
eng_jobs = filtered[filtered["explicit_english_friendly"].fillna(False).astype(bool)]
if not eng_jobs.empty:
    st.dataframe(
        eng_jobs[["job_title", "company_name", "city", "remote_work_type", "german_language_requirement", "visa_sponsorship", "job_url"]].head(30),
        width='stretch',
        hide_index=True,
        column_config={"job_url": st.column_config.LinkColumn("Listing", display_text="Open")},
    )
else:
    st.info("No postings explicitly stated English-only / no German required in the current filter.")
