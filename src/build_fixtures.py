"""
Build one table of the football matches used in the analysis (July 2022 - June 2023):
every competitive match of Galatasaray, Fenerbahçe, Beşiktaş, Trabzonspor and the
Turkey national team, with its kick-off time in Turkey time.

Inputs (data/external/), each made by a script in src/:
    superlig_matches.csv  - Süper Lig matches of the four clubs (scrape_fixtures.py, fbref.com)
    uefa_matches.csv      - UEFA group and knockout matches (scrape_uefa.py, openfootball)
    wikipedia_matches.csv - qualifiers, Super Cup, Turkish Cup and national team
                            (scrape_wikipedia.py, Wikipedia)
A match found in more than one source is kept once, in the order above. Where two sources
give different kick-off times for the same match, the script prints both.
Output:
    data/processed/matches.csv

Columns: kickoff_local, end_local (kick-off + 2 hours), competition, round, home, away,
         big_team (which of the five teams played), source

Usage:
    python src/build_fixtures.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "data" / "external"
OUT_FILE = ROOT / "data" / "processed" / "matches.csv"

BIG_TEAMS = ["Galatasaray", "Fenerbahçe", "Beşiktaş", "Trabzonspor"]
TEAMS_OF_INTEREST = set(BIG_TEAMS) | {"Turkey"}

# Kick-off times known from Wikipedia (Turkey time), used to check superlig_matches.csv
REFERENCE = {
    ("Fenerbahçe", "Galatasaray", "2023-01-08"): "19:00",
    ("Beşiktaş", "Fenerbahçe", "2022-10-02"): "20:00",
    ("Trabzonspor", "Galatasaray", "2022-08-28"): "21:45",
    ("Galatasaray", "Trabzonspor", "2023-02-05"): "19:00",
}
MATCH_LENGTH = pd.Timedelta(hours=2)  # 90 minutes + half-time + stoppage time


def load_league():
    league = pd.read_csv(EXT / "superlig_matches.csv")

    # Check the kick-off times against the reference matches (all should match).
    hits = 0
    for (home, away, day), hhmm in REFERENCE.items():
        row = league[(league["home"] == home) & (league["away"] == away)
                     & league["kickoff_local"].str.startswith(day)]
        hits += int(len(row) == 1 and row.iloc[0]["kickoff_local"].endswith(hhmm))
    print(f"  Süper Lig reference kick-offs matching: {hits}/{len(REFERENCE)}")
    if hits < len(REFERENCE):
        print("  Warning: not all reference kick-offs match. Check superlig_matches.csv by hand.")
    return league


def main():
    parts = [load_league(),
             pd.read_csv(EXT / "uefa_matches.csv"),
             pd.read_csv(EXT / "wikipedia_matches.csv")]
    matches = pd.concat(parts, ignore_index=True)  # in order of priority

    matches["big_team"] = matches.apply(
        lambda r: " / ".join(t for t in (r["home"], r["away"]) if t in TEAMS_OF_INTEREST), axis=1)
    matches = matches[matches["big_team"] != ""]
    kickoff = pd.to_datetime(matches["kickoff_local"])
    matches = matches[(kickoff >= "2022-07-01") & (kickoff < "2023-07-01")]

    # The same match can come from two sources with differently written opponents
    # (e.g. "Dinamo Kiev" and "Dynamo Kyiv"), so a match is identified by its day and
    # which of the five teams played. Keep the first source, and report differing times.
    matches["day"] = matches["kickoff_local"].str[:10]
    for _, same in matches.groupby(["day", "big_team"]):
        if same["kickoff_local"].nunique() > 1:
            print("  Different kick-off times for one match:")
            print(same[["kickoff_local", "home", "away", "source"]].to_string(index=False, header=False))
    matches = matches.drop_duplicates(["day", "big_team"]).sort_values("kickoff_local")
    matches["end_local"] = (pd.to_datetime(matches["kickoff_local"]) + MATCH_LENGTH).dt.strftime("%Y-%m-%d %H:%M")

    cols = ["kickoff_local", "end_local", "competition", "round", "home", "away", "big_team", "source"]
    matches[cols].to_csv(OUT_FILE, index=False)

    print(f"\nMatches: {len(matches)}")
    print(matches["competition"].value_counts().to_string())
    print("\nMatches per team:")
    for team in sorted(TEAMS_OF_INTEREST):
        print(f"  {team:<12} {matches['big_team'].str.contains(team).sum()}")
    print(f"\nSaved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()