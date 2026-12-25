"""Data validation and automated data-quality reporting."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.config import REPORTS_DIR


def _count_unknown_or_null(series: pd.Series) -> int:
    if series.dtype == bool:
        return 0
    nulls = int(series.isna().sum())
    if series.dtype == object or str(series.dtype).startswith("str"):
        unknowns = int(
            series.dropna().astype(str).str.strip().str.lower().isin({"", "unknown", "none", "nan"}).sum()
        )
        return nulls + unknowns
    return nulls


def build_quality_report(
    clean_df: pd.DataFrame,
    cleaning_metrics: dict[str, Any],
    output_dir: Path = REPORTS_DIR,
) -> dict[str, Any]:
    """Compute column completeness, consistency checks, and write JSON + Markdown reports."""
    output_dir.mkdir(parents=True, exist_ok=True)
    total = len(clean_df)

    missing_summary: list[dict[str, Any]] = []
    for col in clean_df.columns:
        miss = _count_unknown_or_null(clean_df[col])
        pct = round((miss / total * 100.0) if total else 0.0, 2)
        missing_summary.append({"column": col, "missing_or_unknown": miss, "pct": pct})

    # Consistency / validation checks
    checks = {
        "duplicate_job_ids": int(clean_df["job_id"].duplicated().sum()) if "job_id" in clean_df else 0,
        "negative_salaries": int((clean_df["salary_average"].dropna() < 0).sum()) if "salary_average" in clean_df else 0,
        "salary_min_gt_max": int(
            (
                clean_df["salary_min"].notna()
                & clean_df["salary_max"].notna()
                & (clean_df["salary_min"] > clean_df["salary_max"])
            ).sum()
        )
        if {"salary_min", "salary_max"}.issubset(clean_df.columns)
        else 0,
        "invalid_coords_outside_de": int(
            (
                clean_df["latitude"].notna()
                & ((clean_df["latitude"] < 47.2) | (clean_df["latitude"] > 55.2))
            ).sum()
        )
        if "latitude" in clean_df
        else 0,
        "contains_sample_rows": bool(clean_df["is_sample_data"].any()) if "is_sample_data" in clean_df else False,
    }

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "cleaning_metrics": cleaning_metrics,
        "validation_checks": checks,
        "column_missingness": sorted(missing_summary, key=lambda x: x["pct"], reverse=True),
        "source_breakdown": clean_df["data_source"].value_counts().to_dict() if total else {},
        "states_present": sorted(
            s for s in clean_df["federal_state"].dropna().unique().tolist() if s != "Unknown"
        )
        if total
        else [],
    }

    json_path = output_dir / "data_quality_report.json"
    json_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    # Friendly human-readable Markdown summary
    lines = [
        "# Data Quality Report",
        "",
        f"Generated: `{report['generated_at_utc']}`",
        "",
        "## Pipeline Summary",
        "",
        f"- Raw records collected: **{cleaning_metrics.get('raw_count', 0):,}**",
        f"- Unique clean records retained: **{cleaning_metrics.get('clean_count', 0):,}**",
        f"- Exact duplicates removed (`job_id`): **{cleaning_metrics.get('exact_duplicates_removed', 0):,}**",
        f"- Fuzzy duplicates removed (`company + title + city`): **{cleaning_metrics.get('fuzzy_duplicates_removed', 0):,}**",
        f"- Invalid records dropped: **{cleaning_metrics.get('invalid_removed', 0):,}**",
        f"- Salary disclosure rate: **{cleaning_metrics.get('salary_disclosure_rate_pct', 0.0):.2f}%**",
        f"- Unique companies: **{cleaning_metrics.get('unique_companies', 0):,}**",
        f"- Unique German cities: **{cleaning_metrics.get('unique_cities', 0):,}**",
        f"- Federal states covered: **{cleaning_metrics.get('states_covered', 0)} / 16**",
        "",
    ]

    if checks["contains_sample_rows"]:
        lines.extend(
            [
                "> **Warning:** This dataset contains synthetic sample rows generated for offline testing. "
                "Do not present those rows as real market findings.",
                "",
            ]
        )

    bench = cleaning_metrics.get("benchmark_pandas_vs_polars") or {}
    if bench:
        lines.extend(
            [
                "## Processing Benchmark (Group-By Aggregation)",
                "",
                f"- Pandas: `{bench.get('pandas_ms', 0):.3f} ms`",
                f"- Polars: `{bench.get('polars_ms', 0):.3f} ms`",
                f"- Relative speed: Polars is **{bench.get('speedup', 1):.2f}x** vs Pandas on this run.",
                "",
            ]
        )

    lines.extend(
        [
            "## Source Breakdown",
            "",
            "| Source | Postings |",
            "|---|---:|",
        ]
    )
    for src, cnt in report["source_breakdown"].items():
        lines.append(f"| {src} | {cnt:,} |")

    lines.extend(
        [
            "",
            "## Validation Checks",
            "",
            f"- Duplicate `job_id`s remaining: **{checks['duplicate_job_ids']}**",
            f"- Negative salaries: **{checks['negative_salaries']}**",
            f"- `salary_min > salary_max` rows: **{checks['salary_min_gt_max']}**",
            f"- Coordinates outside Germany bounding box: **{checks['invalid_coords_outside_de']}**",
            "",
            "## Missing / Unknown Values by Column",
            "",
            "| Column | Missing / Unknown | % of Dataset |",
            "|---|---:|---:|",
        ]
    )
    for row in report["column_missingness"]:
        lines.append(f"| `{row['column']}` | {row['missing_or_unknown']:,} | {row['pct']:.2f}% |")

    lines.extend(
        [
            "",
            "## Interpretation Note",
            "",
            "Missing salary figures, language requirements, and visa sponsorship fields are intentionally "
            "left as `NULL` / `Unknown`. In particular, an `Unknown` German requirement does **not** mean "
            "the role is English-only — only explicitly stated mentions are counted as English-friendly.",
            "",
        ]
    )

    md_path = output_dir / "data_quality_report.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return report
