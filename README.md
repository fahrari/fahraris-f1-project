**🚧 This project is still a work in progress. 🚧**

# F1 Telemetry ETL Pipeline

Automated pipeline that ingests Formula 1 session data via FastF1, cleans anomalies, enforces cross-season schema validation, and writes partitioned Parquet files queryable with DuckDB.

## Architecture

```
FastF1 API
    │
    ▼
[Extract]  extract.py      — load session laps, retry on network failure
    │
    ▼
[Transform] transform.py   — pick_quicklaps() filter, timedelta→float,
    │                         compound normalisation, gap_to_leader derived col
    ▼
[Validate]  schema.py      — Pandera schema check (logs failures, non-fatal)
    │
    ▼
[Load]      load.py        — write Hive-partitioned Parquet (snappy compressed)
                             update manifest/runs.json

data/parquet/
  session=R/
    year=2024/
      round=1/laps.parquet
      round=2/laps.parquet
      ...
  session=Q/
    year=2024/
      round=1/laps.parquet
```

Orchestration: **Prefect** (local) + **GitHub Actions** (automated post-race trigger)

## Setup

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

## Running the pipeline

```bash
# Single race weekend (fastest way to test)
python -m etl.pipeline --year 2024 --round 1

# Full season
python -m etl.pipeline --year 2024

# Backfill all seasons (2018–2024) — takes a while, downloads ~10 GB
python -m etl.pipeline --backfill

# Force re-ingest (overwrite existing Parquet)
python -m etl.pipeline --year 2024 --round 5 --force
```

## Querying with DuckDB

```bash
# Interactive SQL REPL
python query.py

# One-shot query
python query.py --sql "SELECT Driver, MIN(LapTime_s) FROM laps WHERE year=2024 AND session='R' GROUP BY Driver ORDER BY 2"

# Built-in example queries
python query.py --example lap_times
python query.py --example tyre_strategy
python query.py --example gap_distribution
python query.py --example sector_pace
python query.py --example driver_consistency
```

## GitHub Actions

The workflow (`.github/workflows/f1_etl.yml`) triggers automatically every Sunday at 22:00 UTC (after race day) to ingest the latest completed round. It can also be triggered manually via the Actions tab with custom year/round/session inputs.

## Cleaning logic

| Issue | Solution |
|---|---|
| Safety car laps | `pick_quicklaps(quantile=0.07)` removes laps >7% slower than representative pace |
| Out-laps / in-laps | Same filter — timed laps only |
| Inaccurate laps | FastF1 `IsAccurate=False` rows dropped by pick_quicklaps |
| Cross-season compound names | Uppercased + validated against allowed set, unknown → `"UNKNOWN"` |
| Timedelta columns | Converted to float seconds for Parquet compatibility |

## Manifest

Every pipeline run appends to `data/manifest/runs.json`:
```json
{
  "runs": [
    { "year": 2024, "round": 1, "session": "R", "rows": 847, "status": "success", "timestamp": "..." }
  ]
}
```
