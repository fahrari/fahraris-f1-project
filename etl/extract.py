"""Extract: fetch session data from the OpenF1 API (no login required)."""
import httpx
import pandas as pd
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential

BASE = "https://api.openf1.org/v1"
TIMEOUT = 30


@retry(stop=stop_after_attempt(3), wait=wait_exponential(min=4, max=20))
def _get(endpoint: str, params: dict) -> list:
    url = f"{BASE}/{endpoint}"
    resp = httpx.get(url, params=params, timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def _get_session_key(year: int, round_num: int, session_type: str) -> tuple[int | None, dict]:
    """Resolve OpenF1 session_key from year + round + session type. Returns (session_key, meeting)."""
    type_map = {"R": "Race", "Q": "Qualifying", "S": "Sprint", "SQ": "Sprint Qualifying"}
    session_name = type_map.get(session_type, session_type)

    # Get all race meetings for the year (exclude testing)
    meetings = _get("meetings", {"year": year})
    race_meetings = [
        m for m in meetings
        if "testing" not in m.get("meeting_name", "").lower()
        and "pre-season" not in m.get("meeting_name", "").lower()
    ]
    race_meetings.sort(key=lambda m: m.get("date_start", ""))
    if round_num < 1 or round_num > len(race_meetings):
        logger.warning(f"No meeting found for {year} R{round_num} (only {len(race_meetings)} meetings)")
        return None, {}
    meeting = race_meetings[round_num - 1]
    mkey = meeting["meeting_key"]
    logger.info(f"Matched {year} R{round_num} → {meeting['meeting_name']} (key={mkey})")

    # Get sessions for that meeting
    sessions = _get("sessions", {"meeting_key": mkey, "session_name": session_name})
    if not sessions:
        logger.warning(f"No session found for {year} R{round_num} {session_type}")
        return None, meeting
    return sessions[0]["session_key"], meeting


def extract_session(year: int, round_num: int, session_type: str) -> pd.DataFrame:
    logger.info(f"Extracting {year} R{round_num} {session_type} via OpenF1")

    session_key, meeting = _get_session_key(year, round_num, session_type)
    if session_key is None:
        return pd.DataFrame()

    # Fetch laps
    laps_raw = _get("laps", {"session_key": session_key})
    if not laps_raw:
        logger.warning(f"No lap data for session_key={session_key}")
        return pd.DataFrame()

    df = pd.DataFrame(laps_raw)

    # Fetch drivers to get team names
    drivers_raw = _get("drivers", {"session_key": session_key})
    drivers_df = pd.DataFrame(drivers_raw) if drivers_raw else pd.DataFrame()

    if not drivers_df.empty and "driver_number" in drivers_df.columns:
        driver_map = drivers_df.set_index("driver_number")[["full_name", "team_name", "name_acronym"]].to_dict("index")
        df["Driver"] = df["driver_number"].map(lambda x: driver_map.get(x, {}).get("name_acronym", str(x)))
        df["DriverNumber"] = df["driver_number"].astype(str)
        df["Team"] = df["driver_number"].map(lambda x: driver_map.get(x, {}).get("team_name", ""))
        df["_full_name"] = df["driver_number"].map(lambda x: driver_map.get(x, {}).get("full_name", ""))
    else:
        df["Driver"] = df["driver_number"].astype(str)
        df["DriverNumber"] = df["driver_number"].astype(str)
        df["Team"] = ""

    # Fetch stints to get compound + stint number (not in /laps endpoint)
    stints_raw = _get("stints", {"session_key": session_key})
    if stints_raw:
        stints_df = pd.DataFrame(stints_raw)
        # Build lookup: (driver_number, lap_number) → (compound, stint_number, tyre_age_at_start)
        stint_map: dict[tuple, dict] = {}
        for _, s in stints_df.iterrows():
            dnum = s.get("driver_number")
            lap_start = int(s.get("lap_start") or 0)
            lap_end = int(s.get("lap_end") or 0)
            compound = s.get("compound", "")
            stint_num = s.get("stint_number")
            tyre_age = s.get("tyre_age_at_start")
            for lap in range(lap_start, lap_end + 1):
                stint_map[(dnum, lap)] = {
                    "compound": compound,
                    "stint_number": stint_num,
                    "tyre_age_at_start": tyre_age,
                }
        if "driver_number" in df.columns and "lap_number" in df.columns:
            df["compound"] = df.apply(
                lambda r: stint_map.get((r["driver_number"], r["lap_number"]), {}).get("compound"), axis=1
            )
            df["stint_number"] = df.apply(
                lambda r: stint_map.get((r["driver_number"], r["lap_number"]), {}).get("stint_number"), axis=1
            )
            df["tyre_age_at_start"] = df.apply(
                lambda r: stint_map.get((r["driver_number"], r["lap_number"]), {}).get("tyre_age_at_start"), axis=1
            )

    # Enrich event name and circuit from meeting
    df["_event_name"] = meeting.get("meeting_name", f"Round {round_num}")
    df["_circuit"] = meeting.get("location", "")

    df["_session_key"] = session_key
    logger.success(f"Extracted {len(df)} laps for {year} R{round_num} {session_type}")
    return df


def get_schedule(year: int) -> pd.DataFrame:
    """Return race schedule for a year from OpenF1."""
    meetings = _get("meetings", {"year": year})
    race_meetings = [
        m for m in meetings
        if "testing" not in m.get("meeting_name", "").lower()
        and "pre-season" not in m.get("meeting_name", "").lower()
    ]
    race_meetings.sort(key=lambda m: m.get("date_start", ""))
    df = pd.DataFrame(race_meetings)
    if df.empty:
        return df
    df["RoundNumber"] = range(1, len(df) + 1)
    df = df.rename(columns={"meeting_name": "EventName", "location": "Location", "country_name": "Country"})
    return df
