"""
Transform: clean and normalize OpenF1 lap data.

OpenF1 column names differ from FastF1:
  lap_duration        → LapTime_s
  duration_sector_1/2/3 → Sector1/2/3Time_s
  lap_number          → LapNumber
  compound            → Compound
  tyre_age_at_start   → TyreLife (approximate)
  stint_number        → Stint
  i1_speed/i2_speed/finish_line_speed/st_speed → SpeedI1/I2/FL/ST
  is_pit_out_lap      → used to filter out-laps
"""
import pandas as pd
from loguru import logger

from etl.config import LAP_COLUMNS

COMPOUND_VALID = {"SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET", "UNKNOWN", "TEST_UNKNOWN"}

# OpenF1 → normalized column map
COLUMN_MAP = {
    "lap_number":           "LapNumber",
    "lap_duration":         "LapTime_s",
    "duration_sector_1":    "Sector1Time_s",
    "duration_sector_2":    "Sector2Time_s",
    "duration_sector_3":    "Sector3Time_s",
    "compound":             "Compound",
    "tyre_age_at_start":    "TyreLife",
    "stint_number":         "Stint",
    "i1_speed":             "SpeedI1",
    "i2_speed":             "SpeedI2",
    "finish_line_speed":    "SpeedFL",
    "st_speed":             "SpeedST",
    "is_pit_out_lap":       "_is_pit_out_lap",
}


def _normalize_compound(series: pd.Series) -> pd.Series:
    s = series.fillna("UNKNOWN").str.upper().str.strip()
    return s.where(s.isin(COMPOUND_VALID), other="UNKNOWN")


def _add_gap_to_leader(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty or "LapTime_s" not in df.columns:
        df["gap_to_leader_s"] = pd.Series(dtype=float)
        return df
    fastest = df.groupby("LapNumber")["LapTime_s"].transform("min")
    df["gap_to_leader_s"] = (df["LapTime_s"] - fastest).round(3)
    return df


def _add_cumulative_time(df: pd.DataFrame) -> pd.DataFrame:
    df = df.sort_values(["Driver", "LapNumber"])
    df["cumulative_time_s"] = df.groupby("Driver")["LapTime_s"].cumsum().round(3)
    return df


def transform_session(
    raw: pd.DataFrame,
    year: int,
    round_num: int,
    session_type: str,
) -> pd.DataFrame:
    logger.info(f"Transforming {year} R{round_num} {session_type} — {len(raw)} raw laps")

    if raw.empty:
        return pd.DataFrame(columns=LAP_COLUMNS)

    df = raw.copy()

    # Rename OpenF1 columns to normalized names
    df = df.rename(columns={k: v for k, v in COLUMN_MAP.items() if k in df.columns})

    # Drop pit-out laps (out-laps have no meaningful lap time)
    if "_is_pit_out_lap" in df.columns:
        before = len(df)
        df = df[df["_is_pit_out_lap"] != True].copy()
        logger.debug(f"Dropped {before - len(df)} pit-out laps")

    # Drop laps with no recorded time
    if "LapTime_s" in df.columns:
        before = len(df)
        df = df[df["LapTime_s"].notna() & (df["LapTime_s"] > 0)].copy()
        logger.debug(f"Dropped {before - len(df)} laps with no time")

    if df.empty:
        logger.warning(f"No clean laps for {year} R{round_num} {session_type}")
        return pd.DataFrame(columns=LAP_COLUMNS)

    # Filter anomalously slow laps (> 2× median = likely SC/red flag lap)
    if "LapTime_s" in df.columns:
        median = df["LapTime_s"].median()
        before = len(df)
        df = df[df["LapTime_s"] < median * 1.8].copy()
        logger.debug(f"Dropped {before - len(df)} anomalous laps (>{median*1.8:.1f}s)")

    # Normalize compound
    if "Compound" in df.columns:
        df["Compound"] = _normalize_compound(df["Compound"])

    # Coerce numerics
    for col in ["LapTime_s", "Sector1Time_s", "Sector2Time_s", "Sector3Time_s",
                "TyreLife", "Stint", "SpeedI1", "SpeedI2", "SpeedFL", "SpeedST"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # IsPersonalBest — not in OpenF1, default False
    df["IsPersonalBest"] = False

    # Partition columns
    df["year"] = int(year)
    df["round"] = int(round_num)
    df["session"] = str(session_type)
    df["_event_name"] = df.get("_event_name", f"Round {round_num}")
    df["_circuit"] = df.get("_circuit", "")

    # LapNumber must be int
    if "LapNumber" in df.columns:
        df["LapNumber"] = pd.to_numeric(df["LapNumber"], errors="coerce").dropna().astype("int64")
        df = df[df["LapNumber"].notna()]

    # Derived columns
    df = _add_gap_to_leader(df)
    df = _add_cumulative_time(df)

    logger.success(f"Transform complete: {len(df)} clean laps, {df['Driver'].nunique()} drivers")
    return df.reset_index(drop=True)
