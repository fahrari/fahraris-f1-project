"""Background thread for running the ETL pipeline without freezing the UI."""
import traceback
from PyQt6.QtCore import QThread, pyqtSignal


class ErgastWorker(QThread):
    """Downloads historical race data (1950–present) from Ergast into SQLite."""
    log = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def __init__(self, year: int):
        super().__init__()
        self.year = year

    def run(self):
        try:
            from etl.ergast_etl import fetch_season, season_downloaded, init_db
            init_db()
            if season_downloaded(self.year):
                self.log.emit(f"{self.year} already downloaded — skipping.")
                self.finished.emit(True)
                return
            rounds = fetch_season(self.year, log=self.log.emit)
            if rounds:
                self.log.emit(f"\nDone — {self.year} season saved ({rounds} rounds).")
                self.finished.emit(True)
            else:
                self.log.emit(f"No data returned for {self.year}.")
                self.finished.emit(False)
        except Exception as e:
            self.log.emit(f"Error: {e}")
            self.log.emit(traceback.format_exc())
            self.finished.emit(False)


class ETLWorker(QThread):
    log = pyqtSignal(str)
    finished = pyqtSignal(bool)

    def __init__(self, year: int, round_num: int = None):
        super().__init__()
        self.year = year
        self.round_num = round_num

    def run(self):
        if self.year < 2018:
            self.log.emit(
                f"Lap telemetry is available from 2018 onwards (FastF1) or 2023+ (OpenF1).\n"
                f"For pre-2018 seasons, use Race History — Ergast in the Race Stats tab."
            )
            self.finished.emit(False)
            return

        try:
            from etl.config import SESSION_TYPES
            from etl.extract import extract_session, get_schedule
            from etl.extract_fastf1 import extract_session_fastf1
            from etl.transform import transform_session
            from etl.load import write_parquet, parquet_exists, update_manifest, parquet_has_compound

            rounds = [self.round_num] if self.round_num else self._get_rounds()

            for rnum in rounds:
                for session_type in SESSION_TYPES:
                    if parquet_exists(self.year, rnum, session_type):
                        if parquet_has_compound(self.year, rnum, session_type):
                            self.log.emit(f"Already have {self.year} R{rnum} {session_type} — skipping")
                            continue
                        self.log.emit(f"Re-downloading {self.year} R{rnum} {session_type} (missing compound data)…")
                    try:
                        if self.year >= 2023:
                            self.log.emit(f"Extracting {self.year} R{rnum} {session_type} via OpenF1…")
                            raw = extract_session(self.year, rnum, session_type)
                        else:
                            self.log.emit(f"Extracting {self.year} R{rnum} {session_type} via FastF1…")
                            raw = extract_session_fastf1(
                                self.year, rnum, session_type, log=self.log.emit
                            )
                        if raw.empty:
                            self.log.emit(f"  No data returned — skipping")
                            continue
                        self.log.emit(f"  → {len(raw)} raw laps. Transforming…")
                        clean = transform_session(raw, self.year, rnum, session_type)
                        self.log.emit(f"  → {len(clean)} clean laps. Writing Parquet…")
                        write_parquet(clean, self.year, rnum, session_type)
                        update_manifest(self.year, rnum, session_type, len(clean), "success")
                        self.log.emit(f"  Done — {self.year} R{rnum} {session_type}")
                    except Exception as e:
                        msg = f"  Failed {self.year} R{rnum} {session_type}: {e}"
                        self.log.emit(msg)
                        update_manifest(self.year, rnum, session_type, 0, "error", str(e))

            self.finished.emit(True)

        except Exception as e:
            self.log.emit(f"ERROR: {e}")
            self.log.emit(traceback.format_exc())
            self.finished.emit(False)

    def _get_rounds(self):
        if self.year >= 2023:
            from etl.extract import get_schedule
            schedule = get_schedule(self.year)
            return schedule["RoundNumber"].tolist()
        else:
            import httpx
            try:
                resp = httpx.get(
                    f"https://api.jolpi.ca/ergast/f1/{self.year}.json", timeout=10
                )
                resp.raise_for_status()
                races = resp.json()["MRData"]["RaceTable"]["Races"]
                return [int(r["round"]) for r in races]
            except Exception:
                return list(range(1, 21))
