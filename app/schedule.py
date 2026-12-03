"""Fetch race schedule (round number + city name) from Ergast/Jolpi."""
import httpx
from functools import lru_cache

@lru_cache(maxsize=8)
def fetch_schedule(year: int) -> list[tuple[int, str, str]]:
    """Return list of (round_num, race_name, city) for a season."""
    try:
        url = f"https://api.jolpi.ca/ergast/f1/{year}.json"
        resp = httpx.get(url, timeout=10)
        resp.raise_for_status()
        races = resp.json()["MRData"]["RaceTable"]["Races"]
        result = []
        for r in races:
            rnum = int(r["round"])
            name = r.get("raceName", f"Round {rnum}")
            city = r.get("Circuit", {}).get("Location", {}).get("locality", "")
            result.append((rnum, name, city))
        return result
    except Exception:
        return []
