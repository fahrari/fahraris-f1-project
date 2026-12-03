from pathlib import Path

ROOT = Path(__file__).parent.parent
DATA_DIR = ROOT / "data"
PARQUET_DIR = DATA_DIR / "parquet"
CACHE_DIR = DATA_DIR / "cache"  # kept for legacy; not used by OpenF1
MANIFEST_PATH = DATA_DIR / "manifest" / "runs.json"
LOG_DIR = ROOT / "logs"

# Sessions to ingest per race weekend
SESSION_TYPES = ["Q", "R"]  # Qualifying + Race

# Seasons to backfill on first run
BACKFILL_YEARS = list(range(2018, 2025))

# Lap columns to keep (normalized names across all seasons)
LAP_COLUMNS = [
    "Driver", "DriverNumber", "Team",
    "LapNumber", "LapTime_s",
    "Sector1Time_s", "Sector2Time_s", "Sector3Time_s",
    "Compound", "TyreLife", "Stint",
    "SpeedI1", "SpeedI2", "SpeedFL", "SpeedST",
    "IsPersonalBest",
    "year", "round", "session",
]

# Schema dtypes used by Pandera
EXPECTED_DTYPES = {
    "Driver": "object",
    "DriverNumber": "object",
    "Team": "object",
    "LapNumber": "int64",
    "LapTime_s": "float64",
    "Compound": "object",
    "TyreLife": "float64",
    "Stint": "float64",
    "year": "int64",
    "round": "int64",
    "session": "object",
}
