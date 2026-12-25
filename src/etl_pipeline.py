"""End-to-end automated ETL pipeline for German Job Market Analytics.

Steps:
1. Extract raw job listings from authorized APIs (or clearly labeled sample data).
2. Persist raw JSON snapshot under `data/raw/`.
3. Clean, normalize, deduplicate, and extract bilingual skills/attributes.
4. Run validation checks and write `reports/data_quality_report.{json,md}`.
5. Save cleaned dataset to `data/processed/` (CSV + Parquet).
6. Incrementally upsert into PostgreSQL (or SQLite fallback for local dev).

Example usage:
    python -m src.etl_pipeline --mode live --fetch-details --max-detail-fetches 500
    python -m src.etl_pipeline --mode sample --sample-size 1200
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from src.collectors.adzuna import AdzunaCollector
from src.collectors.arbeitnow import ArbeitnowCollector
from src.collectors.arbeitsagentur import ArbeitsagenturCollector
from src.collectors.destatis import DestatisCollector
from src.collectors.sample_generator import generate_sample_jobs
from src.config import (
    ALLOW_SAMPLE_FALLBACK,
    ARBEITNOW_MAX_PAGES,
    BA_FETCH_DETAILS,
    BA_MAX_PAGES_PER_QUERY,
    PROCESSED_DIR,
    RAW_DIR,
    SAMPLE_DIR,
    TARGET_JOB_COUNT,
    setup_logging,
)
from src.data_cleaning import clean_job_dataframe
from src.data_validation import build_quality_report
from src.database import get_engine, init_schema, load_dataframe_to_warehouse


def extract_live_sources(
    ba_pages: int = BA_MAX_PAGES_PER_QUERY,
    arbeitnow_pages: int = ARBEITNOW_MAX_PAGES,
    fetch_details: bool = BA_FETCH_DETAILS,
    max_detail_fetches: int = 400,
    include_destatis: bool = True,
    target_count: int = TARGET_JOB_COUNT,
    logger=None,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Collect from all free/configured live sources and report counts per source."""
    log = logger or setup_logging()
    all_records: list[dict[str, Any]] = []
    source_counts: dict[str, int] = {}

    # 1. Bundesagentur für Arbeit (pc/v6/jobs)
    ba = ArbeitsagenturCollector(
        max_pages=ba_pages,
        fetch_details=fetch_details,
        max_detail_fetches=max_detail_fetches,
        logger=log,
    )
    try:
        ba_rows = ba.collect(target_count=target_count)
        all_records.extend(ba_rows)
        source_counts["Bundesagentur für Arbeit"] = len(ba_rows)
    except Exception as exc:  # noqa: BLE001
        log.error("BA collector failed: %s", exc)
        source_counts["Bundesagentur für Arbeit"] = 0
    finally:
        ba.close()

    # 2. Arbeitnow public API (includes full HTML job descriptions)
    an = ArbeitnowCollector(max_pages=arbeitnow_pages, logger=log)
    try:
        an_rows = an.collect(max_jobs=4000)
        all_records.extend(an_rows)
        source_counts["Arbeitnow"] = len(an_rows)
    except Exception as exc:  # noqa: BLE001
        log.error("Arbeitnow collector failed: %s", exc)
        source_counts["Arbeitnow"] = 0
    finally:
        an.close()

    # 3. Adzuna (optional — runs automatically if API keys are set in .env)
    az = AdzunaCollector(logger=log)
    try:
        az_rows = az.collect()
        if az_rows:
            all_records.extend(az_rows)
        source_counts["Adzuna"] = len(az_rows)
    except Exception as exc:  # noqa: BLE001
        log.error("Adzuna collector failed: %s", exc)
        source_counts["Adzuna"] = 0
    finally:
        az.close()

    # 4. Destatis macro context snapshot (optional, stored separately from job rows)
    if include_destatis:
        destatis = DestatisCollector(logger=log)
        try:
            destatis.fetch_employment_tables_catalogue()
        except Exception as exc:  # noqa: BLE001
            log.debug("Destatis metadata skipped: %s", exc)
        finally:
            destatis.close()

    return all_records, source_counts


def save_raw_snapshot(records: list[dict[str, Any]], label: str) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = RAW_DIR / f"jobs_raw_{label}_{stamp}.json"
    path.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def save_processed_outputs(clean_df: pd.DataFrame, is_sample: bool = False) -> tuple[Path, Path]:
    base_dir = SAMPLE_DIR if is_sample else PROCESSED_DIR
    prefix = "german_jobs_sample" if is_sample else "german_jobs_clean"
    csv_path = base_dir / f"{prefix}.csv"
    parquet_path = base_dir / f"{prefix}.parquet"
    clean_df.to_csv(csv_path, index=False, encoding="utf-8")
    clean_df.to_parquet(parquet_path, index=False)
    return csv_path, parquet_path


def run_pipeline(
    mode: str = "live",
    ba_pages: int = BA_MAX_PAGES_PER_QUERY,
    arbeitnow_pages: int = ARBEITNOW_MAX_PAGES,
    fetch_details: bool = BA_FETCH_DETAILS,
    max_detail_fetches: int = 400,
    sample_size: int = 1200,
    allow_sample_fallback: bool = ALLOW_SAMPLE_FALLBACK,
    skip_db: bool = False,
) -> dict[str, Any]:
    """Run the full ETL workflow and return an execution summary dictionary."""
    logger = setup_logging("etl_pipeline")
    t0 = time.perf_counter()
    logger.info("Starting ETL pipeline (mode=%s)", mode)

    raw_records: list[dict[str, Any]] = []
    source_counts: dict[str, int] = {}
    used_sample = False

    if mode in {"live", "auto"}:
        raw_records, source_counts = extract_live_sources(
            ba_pages=ba_pages,
            arbeitnow_pages=arbeitnow_pages,
            fetch_details=fetch_details,
            max_detail_fetches=max_detail_fetches,
            logger=logger,
        )
        if not raw_records and (mode == "auto" or allow_sample_fallback):
            logger.warning(
                "No live job records retrieved. Generating clearly labeled synthetic sample dataset (%d rows).",
                sample_size,
            )
            raw_records = generate_sample_jobs(n_jobs=sample_size)
            source_counts["Synthetic Sample (Demo Only)"] = len(raw_records)
            used_sample = True
    elif mode == "sample":
        raw_records = generate_sample_jobs(n_jobs=sample_size)
        source_counts["Synthetic Sample (Demo Only)"] = len(raw_records)
        used_sample = True
    else:
        raise ValueError(f"Unsupported ETL mode: {mode!r}. Use 'live', 'auto', or 'sample'.")

    if not raw_records:
        raise RuntimeError("No records extracted and sample fallback is disabled.")

    raw_path = save_raw_snapshot(raw_records, "sample" if used_sample else "live")
    logger.info("Saved raw snapshot: %s (%d rows)", raw_path, len(raw_records))

    clean_df, cleaning_metrics = clean_job_dataframe(raw_records, logger=logger)
    csv_path, parquet_path = save_processed_outputs(clean_df, is_sample=used_sample)
    # Always mirror a small preview or latest CSV in processed/ for Power BI convenience
    if not used_sample:
        logger.info("Saved cleaned outputs: %s | %s", csv_path, parquet_path)
    else:
        logger.info("Saved synthetic sample outputs: %s | %s", csv_path, parquet_path)

    dq_report = build_quality_report(clean_df, cleaning_metrics)
    logger.info("Generated data quality report in reports/data_quality_report.md")

    db_summary = {"backend": "skipped", "inserted": 0, "updated": 0, "skills_linked": 0}
    if not skip_db:
        engine, backend = get_engine(logger=logger)
        init_schema(engine, backend=backend, logger=logger)
        load_res = load_dataframe_to_warehouse(
            clean_df,
            engine,
            mode="sample" if used_sample else "live",
            raw_count=len(raw_records),
            logger=logger,
        )
        db_summary = {"backend": backend, **load_res}

    elapsed = round(time.perf_counter() - t0, 2)
    summary = {
        "mode": mode,
        "used_sample_data": used_sample,
        "source_counts": source_counts,
        "raw_snapshot": str(raw_path),
        "clean_csv": str(csv_path),
        "clean_parquet": str(parquet_path),
        "cleaning_metrics": cleaning_metrics,
        "validation_checks": dq_report["validation_checks"],
        "database": db_summary,
        "elapsed_seconds": elapsed,
    }
    logger.info("ETL completed in %.2fs | summary=%s", elapsed, json.dumps(db_summary))
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the German Job Market Analytics ETL pipeline.")
    parser.add_argument("--mode", choices=["live", "auto", "sample"], default="live")
    parser.add_argument("--ba-pages", type=int, default=BA_MAX_PAGES_PER_QUERY)
    parser.add_argument("--arbeitnow-pages", type=int, default=ARBEITNOW_MAX_PAGES)
    parser.add_argument("--fetch-details", action="store_true", default=BA_FETCH_DETAILS)
    parser.add_argument("--max-detail-fetches", type=int, default=400)
    parser.add_argument("--sample-size", type=int, default=1200)
    parser.add_argument("--no-sample-fallback", action="store_true")
    parser.add_argument("--skip-db", action="store_true")
    args = parser.parse_args(argv)

    run_pipeline(
        mode=args.mode,
        ba_pages=args.ba_pages,
        arbeitnow_pages=args.arbeitnow_pages,
        fetch_details=args.fetch_details,
        max_detail_fetches=args.max_detail_fetches,
        sample_size=args.sample_size,
        allow_sample_fallback=not args.no_sample_fallback,
        skip_db=args.skip_db,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
