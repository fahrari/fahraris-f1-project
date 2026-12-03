"""
Prefect pipeline: orchestrates Extract → Validate → Transform → Load
for one or many sessions.

Run modes:
  python -m etl.pipeline --backfill          # ingest all seasons in BACKFILL_YEARS
  python -m etl.pipeline --year 2024         # ingest a full season
  python -m etl.pipeline --year 2024 --round 5   # single race weekend
"""
import argparse
import sys
from typing import List, Optional
from loguru import logger

from prefect import flow, task

from etl.config import BACKFILL_YEARS, SESSION_TYPES
from etl.extract import extract_session, get_schedule
from etl.transform import transform_session
from etl.load import write_parquet, parquet_exists, update_manifest
from etl.schema import lap_schema
import pandera as pa


# ── Tasks ──────────────────────────────────────────────────────────────────────

@task(name="extract", retries=2, retry_delay_seconds=10)
def task_extract(year: int, round_num: int, session_type: str):
    return extract_session(year, round_num, session_type)


@task(name="validate")
def task_validate(df, year: int, round_num: int, session_type: str):
    """Run Pandera schema check on transformed data. Log failures but don't crash."""
    try:
        lap_schema.validate(df, lazy=True)
        logger.info(f"Schema validation passed — {year} R{round_num} {session_type}")
    except pa.errors.SchemaErrors as e:
        failures = len(e.failure_cases)
        logger.warning(f"Schema: {failures} failure case(s) for {year} R{round_num} {session_type}")
        logger.debug(e.failure_cases.to_string())
    return df


@task(name="transform")
def task_transform(raw, year: int, round_num: int, session_type: str):
    return transform_session(raw, year, round_num, session_type)


@task(name="load")
def task_load(df, year: int, round_num: int, session_type: str):
    path = write_parquet(df, year, round_num, session_type)
    update_manifest(year, round_num, session_type, rows=len(df), status="success")
    return path


# ── Session flow ───────────────────────────────────────────────────────────────

@flow(name="f1-session-etl", log_prints=True)
def session_flow(year: int, round_num: int, session_type: str, force: bool = False):
    """ETL flow for a single session. Skips if Parquet already exists (unless force=True)."""
    if not force and parquet_exists(year, round_num, session_type):
        logger.info(f"Already ingested {year} R{round_num} {session_type} — skipping (use --force to overwrite)")
        return

    try:
        raw = task_extract(year, round_num, session_type)
        transformed = task_transform(raw, year, round_num, session_type)
        validated = task_validate(transformed, year, round_num, session_type)
        task_load(validated, year, round_num, session_type)
    except Exception as e:
        logger.error(f"Failed {year} R{round_num} {session_type}: {e}")
        update_manifest(year, round_num, session_type, rows=0, status="error", error=str(e))
        raise


# ── Season / backfill flows ────────────────────────────────────────────────────

@flow(name="f1-season-etl")
def season_flow(year: int, force: bool = False):
    """Ingest all rounds in a season sequentially."""
    schedule = get_schedule(year)
    rounds = schedule["RoundNumber"].tolist()
    logger.info(f"Season {year}: {len(rounds)} rounds, sessions={SESSION_TYPES}")
    for round_num in rounds:
        for session_type in SESSION_TYPES:
            try:
                session_flow(year, int(round_num), session_type, force=force)
            except Exception:
                logger.warning(f"Skipping {year} R{round_num} {session_type} after failure")


@flow(name="f1-backfill-etl")
def backfill_flow(years: Optional[List[int]] = None, force: bool = False):
    """Backfill multiple seasons."""
    years = years or BACKFILL_YEARS
    logger.info(f"Backfilling seasons: {years}")
    for year in years:
        season_flow(year, force=force)


# ── CLI entrypoint ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="F1 ETL Pipeline")
    parser.add_argument("--backfill", action="store_true", help="Ingest all seasons in BACKFILL_YEARS")
    parser.add_argument("--year", type=int, help="Ingest a specific season")
    parser.add_argument("--round", type=int, help="Ingest a specific round (requires --year)")
    parser.add_argument("--session", type=str, default=None, help="Session type: Q or R")
    parser.add_argument("--force", action="store_true", help="Overwrite existing Parquet files")
    args = parser.parse_args()

    if args.backfill:
        backfill_flow(force=args.force)
    elif args.year and args.round:
        sessions = [args.session] if args.session else SESSION_TYPES
        for s in sessions:
            session_flow(args.year, args.round, s, force=args.force)
    elif args.year:
        season_flow(args.year, force=args.force)
    else:
        parser.print_help()
        sys.exit(1)
