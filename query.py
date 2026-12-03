"""
DuckDB query helper — run SQL directly against the Parquet store.

Usage:
  python query.py                          # interactive prompt
  python query.py --sql "SELECT ..."       # one-shot query
  python query.py --example lap_times      # run a built-in example

The Parquet store is registered as the virtual table `laps`.
Hive partition columns (session, year, round) are auto-inferred.
"""
import argparse
import duckdb
from pathlib import Path

PARQUET_DIR = Path(__file__).parent / "data" / "parquet"
GLOB = str(PARQUET_DIR / "**" / "*.parquet")

EXAMPLES = {
    "lap_times": """
        -- Fastest race lap per driver, 2024 season
        SELECT Driver, Team, round,
               MIN(LapTime_s) AS best_lap_s,
               ROUND(MIN(LapTime_s) / 60, 3) AS best_lap_min
        FROM laps
        WHERE year = 2024 AND session = 'R'
        GROUP BY Driver, Team, round
        ORDER BY round, best_lap_s
    """,
    "tyre_strategy": """
        -- Average tyre life per compound, all races 2023–2024
        SELECT year, Compound,
               ROUND(AVG(TyreLife), 1) AS avg_tyre_life,
               COUNT(*) AS lap_count
        FROM laps
        WHERE session = 'R' AND Compound != 'UNKNOWN'
          AND year >= 2023
        GROUP BY year, Compound
        ORDER BY year, avg_tyre_life DESC
    """,
    "gap_distribution": """
        -- Distribution of gap to leader by compound, 2024 races
        SELECT Compound,
               ROUND(AVG(gap_to_leader_s), 2) AS avg_gap_s,
               ROUND(STDDEV(gap_to_leader_s), 2) AS stddev_gap_s,
               COUNT(*) AS laps
        FROM laps
        WHERE year = 2024 AND session = 'R'
          AND gap_to_leader_s IS NOT NULL
          AND Compound != 'UNKNOWN'
        GROUP BY Compound
        ORDER BY avg_gap_s
    """,
    "sector_pace": """
        -- Average sector times per team, 2024 qualifying
        SELECT Team,
               ROUND(AVG(Sector1Time_s), 3) AS s1,
               ROUND(AVG(Sector2Time_s), 3) AS s2,
               ROUND(AVG(Sector3Time_s), 3) AS s3,
               ROUND(AVG(LapTime_s), 3) AS lap
        FROM laps
        WHERE year = 2024 AND session = 'Q'
        GROUP BY Team
        ORDER BY lap
    """,
    "driver_consistency": """
        -- Lap time std-dev per driver in race (consistency metric), 2024
        SELECT Driver, Team,
               COUNT(*) AS clean_laps,
               ROUND(AVG(LapTime_s), 3) AS avg_lap_s,
               ROUND(STDDEV(LapTime_s), 3) AS stddev_s
        FROM laps
        WHERE year = 2024 AND session = 'R'
        GROUP BY Driver, Team
        HAVING COUNT(*) > 20
        ORDER BY stddev_s
    """,
}


def get_conn():
    con = duckdb.connect()
    # Register partitioned Parquet as a virtual table with Hive partition inference
    con.execute(f"""
        CREATE VIEW laps AS
        SELECT * FROM read_parquet(
            '{GLOB}',
            hive_partitioning = true,
            hive_types = {{'year': INTEGER, 'round': INTEGER, 'session': VARCHAR}}
        )
    """)
    return con


def run_query(sql: str):
    con = get_conn()
    result = con.execute(sql.strip()).df()
    print(result.to_string(index=False))
    con.close()
    return result


def interactive(con):
    print("F1 DuckDB REPL — type SQL, 'examples' to list built-ins, or 'exit' to quit.")
    print(f"Table: laps  |  Parquet: {PARQUET_DIR}\n")
    while True:
        try:
            sql = input("sql> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not sql:
            continue
        if sql.lower() == "exit":
            break
        if sql.lower() == "examples":
            for name, q in EXAMPLES.items():
                print(f"  --example {name}")
            continue
        try:
            result = con.execute(sql).df()
            print(result.to_string(index=False))
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Query F1 Parquet store with DuckDB")
    parser.add_argument("--sql", type=str, help="SQL query to run")
    parser.add_argument("--example", type=str, choices=list(EXAMPLES), help="Run a built-in example query")
    args = parser.parse_args()

    if not any(f.suffix == ".parquet" for f in PARQUET_DIR.rglob("*.parquet")):
        print("No Parquet files found. Run the pipeline first:")
        print("  python -m etl.pipeline --year 2024 --round 1")
        raise SystemExit(1)

    if args.example:
        print(f"\n── Example: {args.example} ──")
        print(EXAMPLES[args.example])
        run_query(EXAMPLES[args.example])
    elif args.sql:
        run_query(args.sql)
    else:
        con = get_conn()
        interactive(con)
        con.close()
