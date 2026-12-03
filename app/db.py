"""DuckDB connection + query helpers used by all tabs."""
import duckdb
import pandas as pd
from pathlib import Path

PARQUET_DIR = Path(__file__).parent.parent / "data" / "parquet"
GLOB = str(PARQUET_DIR / "**" / "*.parquet")


def has_data() -> bool:
    return any(PARQUET_DIR.rglob("*.parquet"))


def query(sql: str) -> pd.DataFrame:
    if not has_data():
        return pd.DataFrame()
    con = duckdb.connect()
    con.execute(f"""
        CREATE VIEW laps AS
        SELECT * FROM read_parquet(
            '{GLOB}',
            hive_partitioning = true,
            hive_types = {{'year': INTEGER, 'round': INTEGER, 'session': VARCHAR}}
        )
    """)
    result = con.execute(sql).df()
    con.close()
    return result


def available_years() -> list[int]:
    if not has_data():
        return []
    dirs = [d for d in PARQUET_DIR.glob("session=R/year=*") if d.is_dir()]
    years = sorted([int(d.name.split("=")[1]) for d in dirs], reverse=True)
    return years


def available_rounds(year: int) -> list[tuple[int, str]]:
    """Return list of (round_num, event_name) tuples for a year."""
    if not has_data():
        return []
    try:
        df = query(f"""
            SELECT DISTINCT round, _event_name
            FROM laps WHERE year = {year} AND session = 'R'
            ORDER BY round
        """)
        return list(zip(df["round"].tolist(), df["_event_name"].tolist()))
    except Exception:
        pass
    # Fallback: list rounds from directory structure
    dirs = sorted(
        (PARQUET_DIR / "session=R" / f"year={year}").glob("round=*"),
        key=lambda d: int(d.name.split("=")[1])
    )
    return [(int(d.name.split("=")[1]), f"Round {d.name.split('=')[1]}") for d in dirs]
