"""Extract: fetch session data from FastF1 (2018–2022).

FastF1 pulls from F1's official timing feed and caches locally.
Outputs a DataFrame with the same column names as the OpenF1 pipeline
so transform_session and write_parquet work unchanged.
"""
import pandas as pd
from pathlib import Path
from loguru import logger

CACHE_DIR = Path(__file__).parent.parent / "data" / "cache" / "fastf1"


def _td_to_s(col: pd.Series) -> pd.Series:
    """Convert a timedelta Series to float seconds; non-timedelta passes through."""
    try:
        return col.dt.total_seconds()
    except AttributeError:
        return pd.to_numeric(col, errors="coerce")


def extract_session_fastf1(
    year: int, round_num: int, session_type: str, log=None
) -> pd.DataFrame:
    """Load a session via FastF1 and return a DataFrame matching the OpenF1 schema."""
    import fastf1

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE_DIR))

    def emit(msg: str):
        logger.info(msg)
        if log:
            log(msg)

    type_map = {"R": "Race", "Q": "Qualifying", "S": "Sprint", "SQ": "Sprint Qualifying"}
    session_name = type_map.get(session_type, session_type)

    emit(f"  FastF1: loading {year} R{round_num} {session_name}…")
    try:
        session = fastf1.get_session(year, round_num, session_name)
        session.load(telemetry=False, weather=False, messages=False, livedata=None)
    except Exception as exc:
        emit(f"  FastF1 load error: {exc}")
        return pd.DataFrame()

    laps = session.laps
    if laps is None or laps.empty:
        emit("  No lap data returned by FastF1")
        return pd.DataFrame()

    emit(f"  → {len(laps)} raw laps")

    df = pd.DataFrame()
    df["Driver"]       = laps.get("Driver", pd.Series(dtype=str))
    df["DriverNumber"] = laps.get("DriverNumber", pd.Series(dtype=str)).astype(str)
    df["Team"]         = laps.get("Team", pd.Series(dtype=str))
    df["LapNumber"]    = pd.to_numeric(laps.get("LapNumber"), errors="coerce")

    # Timedelta → seconds
    df["LapTime_s"]      = _td_to_s(laps["LapTime"])      if "LapTime"      in laps.columns else None
    df["Sector1Time_s"]  = _td_to_s(laps["Sector1Time"])  if "Sector1Time"  in laps.columns else None
    df["Sector2Time_s"]  = _td_to_s(laps["Sector2Time"])  if "Sector2Time"  in laps.columns else None
    df["Sector3Time_s"]  = _td_to_s(laps["Sector3Time"])  if "Sector3Time"  in laps.columns else None

    df["Compound"]  = laps.get("Compound",  pd.Series(dtype=str))
    df["TyreLife"]  = pd.to_numeric(laps.get("TyreLife"),  errors="coerce")
    df["Stint"]     = pd.to_numeric(laps.get("Stint"),     errors="coerce")
    df["SpeedI1"]   = pd.to_numeric(laps.get("SpeedI1"),   errors="coerce")
    df["SpeedI2"]   = pd.to_numeric(laps.get("SpeedI2"),   errors="coerce")
    df["SpeedFL"]   = pd.to_numeric(laps.get("SpeedFL"),   errors="coerce")
    df["SpeedST"]   = pd.to_numeric(laps.get("SpeedST"),   errors="coerce")
    df["IsPersonalBest"] = (
        laps["IsPersonalBest"].fillna(False).astype(bool)
        if "IsPersonalBest" in laps.columns else False
    )

    # Pit-out laps have no meaningful time — mark for the transform to drop
    if "IsOutLap" in laps.columns:
        df["_is_pit_out_lap"] = laps["IsOutLap"].fillna(False).astype(bool)
    elif "PitOutTime" in laps.columns:
        df["_is_pit_out_lap"] = laps["PitOutTime"].notna()
    else:
        df["_is_pit_out_lap"] = False

    # Event metadata
    try:
        event = session.event
        df["_event_name"] = str(event.get("EventName", f"Round {round_num}"))
        df["_circuit"]    = str(event.get("Location", ""))
    except Exception:
        df["_event_name"] = f"Round {round_num}"
        df["_circuit"]    = ""

    # Hive partition columns (written to directory path, not file — added for transform compat)
    df["year"]    = int(year)
    df["round"]   = int(round_num)
    df["session"] = str(session_type)

    return df.reset_index(drop=True)
