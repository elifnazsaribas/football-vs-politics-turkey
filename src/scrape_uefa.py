"""
Collect UEFA group stage and knockout matches of the four clubs during the 2022-23 season from the openfootball GitHub repository.
Convert kick-off times from CET/CEST to Turkey time.
Qualifying matches are collected separately from Wikipedia.
Downloaded files are saved locally and reused in later runs
Output: data/external/uefa_matches.csv
"""


import re
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "external" / "openfootball"
OUT_FILE = ROOT / "data" / "external" / "uefa_matches.csv"

BASE_URL = "https://raw.githubusercontent.com/openfootball/champions-league/master/2022-23/{}.txt"
FILES = {"cl": "UEFA Champions League", "el": "UEFA Europa League", "conf": "UEFA Europa Conference League"}
BIG_TEAMS = ["Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor"]

MONTHS = {m: i for i, m in enumerate(
    ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], start=1)}
DATE_LINE = re.compile(r"^\s+(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun) ([A-Z][a-z]{2}) (\d{1,2})(?: (\d{4}))?\s*$")
MATCH_LINE = re.compile(r"^\s+(?:(\d{1,2}:\d{2})\s+)?(.+?)\s+v\s+(.+?)\s{2,}\S")


def get_file(key):
    path = RAW_DIR / f"{key}.txt"
    if path.exists():
        return path.read_text(encoding="utf-8")
    response = requests.get(BASE_URL.format(key), timeout=30)
    response.raise_for_status()
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text, encoding="utf-8")
    return response.text


def clean_team(name):
    """'Fenerbahçe (TUR)' -> 'Fenerbahçe'"""
    return re.sub(r"\s*\([A-Z]{3}\)$", "", name.strip())


def parse(text, competition, key):
    rows, round_name, day, clock = [], "", None, None
    for line in text.splitlines():
        if line.startswith("▪"):
            round_name = line.lstrip("▪ ").strip().replace("Gruppe", "Group")
            continue
        date = DATE_LINE.match(line)
        if date:
            month = MONTHS[date.group(1)]
            year = int(date.group(3)) if date.group(3) else (2022 if month >= 7 else 2023)
            day, clock = f"{year}-{month:02d}-{int(date.group(2)):02d}", None
            continue
        match = MATCH_LINE.match(line)
        if match and day:
            clock = match.group(1) or clock  # a time applies to the following lines too
            home, away = clean_team(match.group(2)), clean_team(match.group(3))
            if home in BIG_TEAMS or away in BIG_TEAMS:
                rows.append({"cet": f"{day} {clock}", "competition": competition,
                             "round": round_name, "home": home, "away": away,
                             "source": f"openfootball/champions-league 2022-23/{key}.txt"})
    return rows


def main():
    rows = []
    for key, competition in FILES.items():
        found = parse(get_file(key), competition, key)
        print(f"  {competition}: {len(found)} matches of the four clubs")
        rows += found

    matches = pd.DataFrame(rows)
    cet = pd.to_datetime(matches.pop("cet")).dt.tz_localize("Europe/Paris")
    matches.insert(0, "kickoff_local", cet.dt.tz_convert("Europe/Istanbul").dt.strftime("%Y-%m-%d %H:%M"))
    matches = matches.sort_values("kickoff_local")
    matches.to_csv(OUT_FILE, index=False)
    print(f"\nUEFA matches: {len(matches)}")
    print(f"Saved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
