"""
Collect Süper Lig matches of Galatasaray, Fenerbahçe, Beşiktaş and Trabzonspor during the 2022-23 season from FBref.
Kick-off times are already in Turkey time. Unplayed matches awarded after the February 2023 earthquake are excluded.
HTML files are saved locally and reused in later runs.
Output: data/external/superlig_matches.csv
"""

import re
import time
from io import StringIO
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
HTML_DIR = ROOT / "data" / "external" / "fbref_html"
OUT_FILE = ROOT / "data" / "external" / "superlig_matches.csv"

# fbref team id and URL name of each club. c26 = Süper Lig.
TEAMS = {
    "Galatasaray": ("ecd11ca2", "Galatasaray"),
    "Fenerbahçe": ("ae1e2d7d", "Fenerbahce"),
    "Beşiktaş": ("0f9294bd", "Besiktas"),
    "Trabzonspor": ("c8ad3091", "Trabzonspor"),
}
URL = ("https://fbref.com/en/squads/{team_id}/2022-2023/matchlogs/c26/schedule/"
       "{name}-Scores-and-Fixtures-Super-Lig")
HEADERS = {"User-Agent": "Mozilla/5.0 (DSA 210 student project; one-off download)"}
WAIT_SECONDS = 7  # fbref allows about 10 requests per minute


def get_page(team, team_id, name):
    """Return the HTML of a club's fixtures page, downloading it only if there is no saved copy."""
    path = HTML_DIR / f"{name}.html"
    if path.exists():
        print(f"  {team}: using saved page {path.relative_to(ROOT)}")
        return path.read_text(encoding="utf-8")

    url = URL.format(team_id=team_id, name=name)
    print(f"  {team}: downloading {url}")
    response = requests.get(url, headers=HEADERS, timeout=30)
    if response.status_code != 200:
        raise SystemExit(
            f"\nDownload refused (HTTP {response.status_code}).\n"
            f"Open this page in your browser:\n  {url}\n"
            f"save it as Page Source to:\n  {path}\n"
            f"and run this script again.")
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text, encoding="utf-8")
    time.sleep(WAIT_SECONDS)
    return response.text


def parse_fixtures(html, team):
    """Turn the 'Scores & Fixtures' table of one club into rows of home/away matches."""
    table = pd.read_html(StringIO(html), attrs={"id": "matchlogs_for"})[0]
    table = table[table["Date"].astype(str).str.match(r"\d{4}-\d{2}-\d{2}")]  # drop repeated header rows
    if "Comp" in table.columns:  # an "All Competitions" page: keep only the league matches
        table = table[table["Comp"] == "Süper Lig"]

    rows, awarded = [], 0
    for _, r in table.iterrows():
        # The Time cell can hold the venue time plus the reader's local time, e.g. "20:00 (20:00)".
        found = re.search(r"\d{1,2}:\d{2}", str(r["Time"]))
        if not found:
            awarded += 1
            continue
        opponent = str(r["Opponent"]).strip()
        home, away = (team, opponent) if r["Venue"] == "Home" else (opponent, team)
        rows.append({
            "kickoff_local": f"{r['Date']} {found.group().zfill(5)}",
            "competition": "Süper Lig",
            "round": str(r["Round"]).strip(),
            "home": home,
            "away": away,
            "source": f"fbref.com: {team} 2022-2023 Scores & Fixtures",
        })
    print(f"    {len(rows)} played matches, {awarded} awarded without being played")
    return rows


def main():
    rows = []
    for team, (team_id, name) in TEAMS.items():
        rows += parse_fixtures(get_page(team, team_id, name), team)

    matches = pd.DataFrame(rows)
    # A match between two of the four clubs appears on both clubs' pages: keep it once,
    # after checking that both pages give the same kick-off time.
    times = matches.groupby(["home", "away", matches["kickoff_local"].str[:10]])["kickoff_local"].nunique()
    if (times > 1).any():
        print("Warning: these matches have different times on the two clubs' pages:")
        print(times[times > 1])
    matches = (matches.drop_duplicates(["kickoff_local", "home", "away"])
                      .sort_values("kickoff_local"))

    matches.to_csv(OUT_FILE, index=False)
    print(f"\nSüper Lig matches: {len(matches)}")
    print(f"Saved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
