"""
Load: write cleaned DataFrames to Hive-partitioned Parquet.

Partition layout:
  data/parquet/session=R/year=2024/round=5/laps.parquet

Using pyarrow directly (not pandas to_parquet) for explicit schema
control and snappy compression.
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from loguru import logger

from etl.config import PARQUET_DIR, MANIFEST_PATH

# PyArrow schema — explicit types prevent silent coercion across seasons
ARROW_SCHEMA = pa.schema([
    pa.field("Driver",           pa.string()),
    pa.field("DriverNumber",     pa.string()),
    pa.field("Team",             pa.string()),
    pa.field("LapNumber",        pa.int64()),
    pa.field("LapTime_s",        pa.float64()),
    pa.field("Sector1Time_s",    pa.float64()),
    pa.field("Sector2Time_s",    pa.float64()),
    pa.field("Sector3Time_s",    pa.float64()),
    pa.field("Compound",         pa.string()),
    pa.field("TyreLife",         pa.float64()),
    pa.field("Stint",            pa.float64()),
    pa.field("SpeedI1",          pa.float64()),
    pa.field("SpeedI2",          pa.float64()),
    pa.field("SpeedFL",          pa.float64()),
    pa.field("SpeedST",          pa.float64()),
    pa.field("IsPersonalBest",   pa.bool_()),
    pa.field("gap_to_leader_s",  pa.float64()),
    pa.field("cumulative_time_s",pa.float64()),
    pa.field("_event_name",      pa.string()),
    pa.field("_circuit",         pa.string()),
    pa.field("year",             pa.int64()),
    pa.field("round",            pa.int64()),
    pa.field("session",          pa.string()),
])


def _parquet_path(year: int, round_num: int, session_type: str) -> Path:
    return PARQUET_DIR / f"session={session_type}" / f"year={year}" / f"round={round_num}" / "laps.parquet"


def write_parquet(df: pd.DataFrame, year: int, round_num: int, session_type: str) -> Path:
    """
    Write a cleaned lap DataFrame to a partitioned Parquet file.
    Overwrites any existing file for the same partition (idempotent).
    """
    if df.empty:
        logger.warning(f"Empty DataFrame for {year} R{round_num} {session_type} — skipping write")
        return None

    out_path = _parquet_path(year, round_num, session_type)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Align columns to schema; fill missing with null
    for field in ARROW_SCHEMA:
        if field.name not in df.columns:
            df[field.name] = None

    table = pa.Table.from_pandas(
        df[[f.name for f in ARROW_SCHEMA]],
        schema=ARROW_SCHEMA,
        preserve_index=False,
    )
    pq.write_table(table, out_path, compression="snappy")
    size_kb = out_path.stat().st_size // 1024
    logger.success(f"Wrote {out_path} ({size_kb} KB, {len(df)} rows)")
    return out_path


def parquet_exists(year: int, round_num: int, session_type: str) -> bool:
    return _parquet_path(year, round_num, session_type).exists()


def parquet_has_compound(year: int, round_num: int, session_type: str) -> bool:
    """Return True if the parquet file has at least one non-null Compound value."""
    path = _parquet_path(year, round_num, session_type)
    if not path.exists():
        return False
    try:
        tbl = pq.read_table(path, columns=["Compound"])
        col = tbl.column("Compound")
        return col.null_count < len(col)
    except Exception:
        return False


# ── Manifest tracking ──────────────────────────────────────────────────────────

def load_manifest() -> dict:
    if MANIFEST_PATH.exists():
        return json.loads(MANIFEST_PATH.read_text())
    return {"runs": []}


def update_manifest(year: int, round_num: int, session_type: str,
                    rows: int, status: str, error: str = None):
    manifest = load_manifest()
    manifest["runs"].append({
        "year": year,
        "round": round_num,
        "session": session_type,
        "rows": rows,
        "status": status,
        "error": error,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    })
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2))
