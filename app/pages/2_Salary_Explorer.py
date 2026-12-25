"""Salary Explorer page."""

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

st.set_page_config(page_title="Salary Explorer | German Jobs", page_icon="💶", layout="wide")
dark_mode = render_theme_toggle()
tpl = plotly_template(dark_mode)

jobs_df, _, backend = get_cached_data()
st.title("Salary Explorer (Annual Gross EUR)")
filtered = render_sidebar_filters(jobs_df)
render_data_banner(filtered, backend)

sal_df = filtered[filtered["salary_average"].notna()].copy()
disclosure_pct = (len(sal_df) / len(filtered) * 100.0) if len(filtered) else 0.0

if len(sal_df) < 5:
    st.info(
        f"Only **{len(sal_df)}** postings in the current filter disclose an annual EUR salary "
        f"({disclosure_pct:.1f}% disclosure rate). Most German employers on public job boards do not "
        "publish salary bands. To avoid misleading estimates, missing salaries are never imputed. "
        "Try widening your filters or adding an Adzuna API key for broader salary coverage."
    )
    if not sal_df.empty:
        st.dataframe(
            sal_df[["job_title", "company_name", "city", "salary_min", "salary_max", "salary_average", "data_source"]],
            width='stretch',
            hide_index=True,
        )
    st.stop()

k1, k2, k3, k4 = st.columns(4)
with k1:
    render_kpi_card("Disclosed Postings", f"{len(sal_df):,}", f"{disclosure_pct:.1f}% of filtered jobs")
with k2:
    render_kpi_card("Median Salary", format_eur(sal_df["salary_average"].median()))
with k3:
    render_kpi_card("25th Percentile", format_eur(sal_df["salary_average"].quantile(0.25)))
with k4:
    render_kpi_card("75th Percentile", format_eur(sal_df["salary_average"].quantile(0.75)))

st.caption("Note: Advertised salaries reflect only the subset of postings that publish pay ranges; results are descriptive, not causal.")

c1, c2 = st.columns(2)
with c1:
    fig_hist = px.histogram(
        sal_df,
        x="salary_average",
        nbins=30,
        title="Distribution of Advertised Annual Salaries (EUR)",
        template=tpl,
        color_discrete_sequence=["#0284c7"],
    )
    fig_hist.update_layout(xaxis_title="Annual Gross EUR", yaxis_title="Postings")
    st.plotly_chart(fig_hist, width='stretch')

with c2:
    fig_box = px.box(
        sal_df,
        x="salary_average",
        y="normalized_role",
        title="Salary Range by Job Role",
        template=tpl,
        color_discrete_sequence=["#0f766e"],
    )
    fig_box.update_layout(xaxis_title="Annual Gross EUR", yaxis_title="")
    st.plotly_chart(fig_box, width='stretch')

c3, c4 = st.columns(2)
with c3:
    city_sal = (
        sal_df[sal_df["city"] != "Unknown"]
        .groupby("city", as_index=False)
        .agg(median_salary=("salary_average", "median"), n=("salary_average", "count"))
        .query("n >= 3")
        .sort_values("median_salary", ascending=True)
        .tail(12)
    )
    if not city_sal.empty:
        fig_city = px.bar(
            city_sal,
            x="median_salary",
            y="city",
            orientation="h",
            text="n",
            title="Median Salary by City (min 3 disclosed postings)",
            template=tpl,
            color_discrete_sequence=["#2563eb"],
        )
        fig_city.update_traces(texttemplate="n=%{text}", textposition="outside")
        st.plotly_chart(fig_city, width='stretch')

with c4:
    exp_sal = (
        sal_df.groupby("experience_level", as_index=False)
        .agg(median_salary=("salary_average", "median"), n=("salary_average", "count"))
        .sort_values("median_salary", ascending=False)
    )
    fig_exp = px.bar(
        exp_sal,
        x="experience_level",
        y="median_salary",
        text="n",
        title="Median Salary by Experience Level",
        template=tpl,
        color_discrete_sequence=["#0d9488"],
    )
    fig_exp.update_traces(texttemplate="n=%{text}", textposition="outside")
    st.plotly_chart(fig_exp, width='stretch')
