"""Shared caching, theming, filtering, and export helpers for Streamlit."""

from __future__ import annotations

import io
import sys
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.analytics import load_jobs_flat, load_skill_links  # noqa: E402
from src.database import get_engine, init_schema  # noqa: E402


def apply_theme(dark_mode: bool) -> None:
    """Inject clean Light or Dark CSS aligned with Streamlit's base theme."""
    if dark_mode:
        bg = "#0f172a"
        sidebar_bg = "#1e293b"
        card_bg = "#1e293b"
        text_color = "#f1f5f9"
        muted = "#94a3b8"
        border = "#334155"
        accent = "#38bdf8"
    else:
        bg = "#f8fafc"
        sidebar_bg = "#ffffff"
        card_bg = "#ffffff"
        text_color = "#0f172a"
        muted = "#475569"
        border = "#e2e8f0"
        accent = "#0369a1"

    st.markdown(
        f"""
        <style>
        .stApp {{
            background-color: {bg};
            color: {text_color};
        }}
        [data-testid="stSidebar"] {{
            background-color: {sidebar_bg};
            border-right: 1px solid {border};
        }}
        .kpi-card {{
            background-color: {card_bg};
            border: 1px solid {border};
            border-radius: 10px;
            padding: 14px 16px;
            margin-bottom: 10px;
        }}
        .kpi-label {{
            font-size: 0.78rem;
            color: {muted};
            text-transform: uppercase;
            letter-spacing: 0.04em;
            margin-bottom: 4px;
        }}
        .kpi-value {{
            font-size: 1.45rem;
            font-weight: 700;
            color: {accent};
            line-height: 1.2;
        }}
        .kpi-sub {{
            font-size: 0.75rem;
            color: {muted};
            margin-top: 3px;
        }}
        .source-note {{
            font-size: 0.82rem;
            color: {muted};
            border-left: 3px solid {accent};
            padding: 6px 12px;
            background-color: {card_bg};
            border-radius: 0 6px 6px 0;
            margin: 8px 0 16px 0;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_theme_toggle() -> bool:
    """Persist Light/Dark theme selection across multipage navigation."""
    if "dark_mode" not in st.session_state:
        st.session_state["dark_mode"] = False
    dark = st.sidebar.toggle("Dark theme", value=st.session_state["dark_mode"], key="theme_toggle_widget")
    st.session_state["dark_mode"] = dark
    apply_theme(dark)
    return dark


@st.cache_data(ttl=300, show_spinner="Loading job market data from warehouse...")
def get_cached_data() -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Load joined job postings and skill bridge table with a 5-minute cache."""
    engine, backend = get_engine(allow_sqlite_fallback=True)
    init_schema(engine, backend=backend)
    jobs_df = load_jobs_flat(engine)
    skills_df = load_skill_links(engine)
    return jobs_df, skills_df, backend


def render_kpi_card(label: str, value: str, subtitle: str = "") -> None:
    sub_html = f'<div class="kpi-sub">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Global sidebar filters reused cleanly across dashboard pages."""
    st.sidebar.markdown("### Filters")
    if df.empty:
        return df

    roles = sorted(df["normalized_role"].dropna().unique().tolist())
    selected_roles = st.sidebar.multiselect("Job role", roles)

    states = sorted(s for s in df["federal_state"].dropna().unique().tolist() if s != "Unknown")
    selected_states = st.sidebar.multiselect("Federal state", states)

    exp_levels = sorted(df["experience_level"].dropna().unique().tolist())
    selected_exp = st.sidebar.multiselect("Experience level", exp_levels)

    remote_opts = sorted(df["remote_work_type"].dropna().unique().tolist())
    selected_remote = st.sidebar.multiselect("Work model", remote_opts)

    emp_opts = sorted(df["employment_type"].dropna().unique().tolist())
    selected_emp = st.sidebar.multiselect("Employment type", emp_opts)

    only_english = st.sidebar.checkbox("Explicitly English-friendly only", value=False)
    only_disclosed_sal = st.sidebar.checkbox("Disclosed salary only", value=False)

    filtered = df.copy()
    if selected_roles:
        filtered = filtered[filtered["normalized_role"].isin(selected_roles)]
    if selected_states:
        filtered = filtered[filtered["federal_state"].isin(selected_states)]
    if selected_exp:
        filtered = filtered[filtered["experience_level"].isin(selected_exp)]
    if selected_remote:
        filtered = filtered[filtered["remote_work_type"].isin(selected_remote)]
    if selected_emp:
        filtered = filtered[filtered["employment_type"].isin(selected_emp)]
    if only_english:
        filtered = filtered[filtered["explicit_english_friendly"].fillna(False).astype(bool)]
    if only_disclosed_sal:
        filtered = filtered[filtered["salary_average"].notna()]

    st.sidebar.caption(f"Showing **{len(filtered):,}** of **{len(df):,}** postings")
    return filtered


def plotly_template(dark_mode: bool) -> str:
    return "plotly_dark" if dark_mode else "plotly_white"


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")


def to_excel_bytes(df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    export_df = df.copy()
    # Excel doesn't accept timezone-aware datetimes
    for col in export_df.select_dtypes(include=["datetimetz"]).columns:
        export_df[col] = export_df[col].dt.tz_localize(None)
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name="GermanJobs")
    return buf.getvalue()


def render_data_banner(df: pd.DataFrame, backend: str) -> None:
    if df.empty:
        st.warning("No records found in the warehouse yet. Run `python -m src.etl_pipeline --mode live`.")
        return
    if df["is_sample_data"].fillna(False).any():
        st.warning(
            "**Heads up:** This warehouse currently contains synthetic sample rows for offline testing. "
            "Run `python -m src.etl_pipeline --mode live` for real German job postings."
        )
    sources = ", ".join(sorted(df["data_source"].dropna().unique().tolist()))
    last_ts = df["loaded_at"].max()
    ts_str = last_ts.strftime("%Y-%m-%d %H:%M UTC") if pd.notna(last_ts) else "Unknown"
    st.markdown(
        f'<div class="source-note">'
        f'<strong>Database:</strong> {backend.upper()} &nbsp;|&nbsp; '
        f'<strong>Sources:</strong> {sources} &nbsp;|&nbsp; '
        f'<strong>Last updated:</strong> {ts_str} &nbsp;|&nbsp; '
        f'Listings reflect collected sources only, not the entire German job market.'
        f"</div>",
        unsafe_allow_html=True,
    )


def format_eur(value: Any) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"€{float(value):,.0f}"
