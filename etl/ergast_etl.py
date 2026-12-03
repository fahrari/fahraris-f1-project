"""Download F1 historical data from Ergast/Jolpi into a local SQLite database."""
import sqlite3
import time
import httpx
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "f1_history.db"
BASE = "https://api.jolpi.ca/ergast/f1"


def _get(url: str, retries: int = 5) -> dict:
    for attempt in range(retries):
        resp = httpx.get(url, timeout=15)
        if resp.status_code == 429:
            wait = 2 ** attempt  # 1, 2, 4, 8, 16s
            time.sleep(wait)
            continue
        resp.raise_for_status()
        return resp.json()["MRData"]
    resp.raise_for_status()  # raise after all retries exhausted


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    con = _connect()
    con.executescript("""
        CREATE TABLE IF NOT EXISTS races (
            year INTEGER, round INTEGER, name TEXT,
            circuit TEXT, city TEXT, country TEXT, date TEXT,
            PRIMARY KEY (year, round)
        );
        CREATE TABLE IF NOT EXISTS results (
            year INTEGER, round INTEGER, position INTEGER,
            driver TEXT, constructor TEXT, grid INTEGER,
            points REAL, status TEXT, laps INTEGER,
            PRIMARY KEY (year, round, position)
        );
        CREATE TABLE IF NOT EXISTS qualifying (
            year INTEGER, round INTEGER, position INTEGER,
            driver TEXT, constructor TEXT,
            q1 TEXT, q2 TEXT, q3 TEXT,
            PRIMARY KEY (year, round, position)
        );
        CREATE TABLE IF NOT EXISTS driver_standings (
            year INTEGER, round INTEGER, position INTEGER,
            driver TEXT, constructor TEXT, points REAL, wins INTEGER,
            PRIMARY KEY (year, round, position)
        );
        CREATE TABLE IF NOT EXISTS pitstops (
            year INTEGER, round INTEGER, driver TEXT,
            stop INTEGER, lap INTEGER, duration TEXT,
            PRIMARY KEY (year, round, driver, stop)
        );
        CREATE TABLE IF NOT EXISTS downloaded_seasons (
            year INTEGER PRIMARY KEY, rounds INTEGER
        );
    """)
    con.commit()
    con.close()


def downloaded_years() -> list[int]:
    """Return all years that have been downloaded into the local SQLite DB."""
    if not DB_PATH.exists():
        return []
    try:
        con = _connect()
        rows = con.execute(
            "SELECT year FROM downloaded_seasons ORDER BY year DESC"
        ).fetchall()
        con.close()
        return [r[0] for r in rows]
    except Exception:
        return []


def years_with_pitstop_data() -> list[int]:
    """Return years that have at least one pit stop row in the local DB."""
    if not DB_PATH.exists():
        return []
    try:
        con = _connect()
        rows = con.execute(
            "SELECT DISTINCT year FROM pitstops ORDER BY year DESC"
        ).fetchall()
        con.close()
        return [r[0] for r in rows]
    except Exception:
        return []


def season_downloaded(year: int) -> bool:
    con = _connect()
    row = con.execute(
        "SELECT year FROM downloaded_seasons WHERE year=?", (year,)
    ).fetchone()
    con.close()
    return row is not None


def fetch_season(year: int, log=None) -> int:
    """Download all rounds for a season. Returns number of rounds fetched."""
    def emit(msg):
        if log:
            log(msg)

    init_db()
    con = _connect()

    # Schedule
    emit(f"Fetching {year} schedule…")
    data = _get(f"{BASE}/{year}.json")
    races = data["RaceTable"]["Races"]
    if not races:
        emit(f"No races found for {year}.")
        con.close()
        return 0

    for r in races:
        loc = r.get("Circuit", {}).get("Location", {})
        con.execute(
            "INSERT OR REPLACE INTO races VALUES (?,?,?,?,?,?,?)",
            (year, int(r["round"]), r["raceName"],
             r["Circuit"]["circuitName"],
             loc.get("locality", ""), loc.get("country", ""),
             r.get("date", ""))
        )
    con.commit()
    emit(f"  {len(races)} rounds found.")

    for r in races:
        rnum = int(r["round"])
        name = r["raceName"]

        # Race results
        try:
            emit(f"  R{rnum} {name} — results…")
            d = _get(f"{BASE}/{year}/{rnum}/results.json")
            rlist = d["RaceTable"]["Races"]
            if rlist:
                con.execute("DELETE FROM results WHERE year=? AND round=?", (year, rnum))
                for res in rlist[0]["Results"]:
                    driver = f"{res['Driver']['givenName']} {res['Driver']['familyName']}"
                    con.execute(
                        "INSERT OR REPLACE INTO results VALUES (?,?,?,?,?,?,?,?,?)",
                        (year, rnum, int(res.get("position", 0)), driver,
                         res["Constructor"]["name"],
                         int(res.get("grid", 0)), float(res.get("points", 0)),
                         res.get("status", ""), int(res.get("laps", 0)))
                    )
        except Exception as e:
            emit(f"    Results error: {e}")

        # Qualifying
        try:
            d = _get(f"{BASE}/{year}/{rnum}/qualifying.json")
            qlist = d["RaceTable"]["Races"]
            if qlist:
                con.execute("DELETE FROM qualifying WHERE year=? AND round=?", (year, rnum))
                for q in qlist[0]["QualifyingResults"]:
                    driver = f"{q['Driver']['givenName']} {q['Driver']['familyName']}"
                    con.execute(
                        "INSERT OR REPLACE INTO qualifying VALUES (?,?,?,?,?,?,?,?)",
                        (year, rnum, int(q.get("position", 0)), driver,
                         q["Constructor"]["name"],
                         q.get("Q1", ""), q.get("Q2", ""), q.get("Q3", ""))
                    )
        except Exception:
            pass  # qualifying not available for all historical seasons

        # Pit stops
        try:
            d = _get(f"{BASE}/{year}/{rnum}/pitstops.json")
            plist = d["RaceTable"]["Races"]
            if plist:
                con.execute("DELETE FROM pitstops WHERE year=? AND round=?", (year, rnum))
                for ps in plist[0].get("PitStops", []):
                    driver = ps.get("driverId", "")
                    con.execute(
                        "INSERT OR REPLACE INTO pitstops VALUES (?,?,?,?,?,?)",
                        (year, rnum, driver,
                         int(ps.get("stop", 0)), int(ps.get("lap", 0)),
                         ps.get("duration", ""))
                    )
        except Exception:
            pass  # pit stop data not available for all seasons

        # Driver standings after this round
        try:
            d = _get(f"{BASE}/{year}/{rnum}/driverStandings.json")
            slist = d["StandingsTable"]["StandingsLists"]
            if slist:
                con.execute(
                    "DELETE FROM driver_standings WHERE year=? AND round=?", (year, rnum)
                )
                for s in slist[0]["DriverStandings"]:
                    driver = f"{s['Driver']['givenName']} {s['Driver']['familyName']}"
                    constructor = s["Constructors"][0]["name"] if s["Constructors"] else ""
                    con.execute(
                        "INSERT OR REPLACE INTO driver_standings VALUES (?,?,?,?,?,?,?)",
                        (year, rnum,
                         int(s.get("position", s.get("positionText", 0))),
                         driver, constructor,
                         float(s["points"]), int(s["wins"]))
                    )
        except Exception as e:
            emit(f"    Standings error: {e}")

        con.commit()
        time.sleep(0.3)  # be polite to the API

    con.execute(
        "INSERT OR REPLACE INTO downloaded_seasons VALUES (?,?)", (year, len(races))
    )
    con.commit()
    con.close()
    return len(races)
