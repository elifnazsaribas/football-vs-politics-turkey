"""
Collect UEFA qualifying matches, Turkish Super Cup, Turkish Cup and Turkey national team matches from Wikipedia.
Extract match dates, kick-off times, team names and competitions. Convert all kick-off times to Turkey time (UTC+3).
HTML files are saved locally and reused in later runs.
Output: data/external/wikipedia_matches.csv
"""

import re
import time
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
HTML_DIR = ROOT / "data" / "external" / "wikipedia_html"
OUT_FILE = ROOT / "data" / "external" / "wikipedia_matches.csv"

# Wikipedia page title -> (team whose matches the page lists, file name for the saved copy)
PAGES = {
    "2022–23 Galatasaray S.K. season": ("Galatasaray", "Galatasaray_2022-23"),
    "2022–23 Fenerbahçe S.K. season": ("Fenerbahçe", "Fenerbahce_2022-23"),
    "2022–23 Beşiktaş J.K. season": ("Beşiktaş", "Besiktas_2022-23"),
    "2022–23 Trabzonspor season": ("Trabzonspor", "Trabzonspor_2022-23"),
    "Turkey national football team results (2020–present)": ("Turkey", "Turkey_national_team"),
}
HEADERS = {"User-Agent": "DSA210-student-project/1.0 (Sabanci University course project)"}

# Sections that are not wanted: the league (comes from fbref), friendlies of the clubs,
# and the parts of a season page that are not match lists.
SKIP_SECTION = re.compile(r"süper lig|friendl|pre-season|preseason|mid-season", re.I)
# Headings that name a part of a competition rather than the competition itself
GENERIC_HEADING = re.compile(r"^(matches|results|fixtures|group stage|knockout|play-?offs?|"
                             r"qualifying|round|first|second|third|fourth|fifth|final|"
                             r"quarter|semi|league table|overview|\d{4}$)", re.I)
UTC_OFFSET = re.compile(r"UTC\s*([+−–-])\s*(\d{1,2})(?::(\d{2}))?")
CLOCK = re.compile(r"\b(\d{1,2}):(\d{2})\b")
ISO_DATE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
WRITTEN_DATE = re.compile(r"\b(\d{1,2}) (January|February|March|April|May|June|July|August|"
                          r"September|October|November|December) (\d{4})\b")


def get_page(title, file_name):
    path = HTML_DIR / f"{file_name}.html"
    if path.exists():
        print(f"  {title}: using saved page {path.relative_to(ROOT)}")
        return path.read_text(encoding="utf-8")
    url = "https://en.wikipedia.org/wiki/" + title.replace(" ", "_")
    print(f"  {title}: downloading {url}")
    response = requests.get(url, headers=HEADERS, timeout=30)
    if response.status_code != 200:
        raise SystemExit(f"\nDownload refused (HTTP {response.status_code}).\n"
                         f"Open this page in your browser:\n  {url}\n"
                         f"save it as Page Source to:\n  {path}\nand run this script again.")
    HTML_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(response.text, encoding="utf-8")
    time.sleep(2)
    return response.text


def headings_above(box):
    """Texts of the h2-h4 headings above a match box, nearest first."""
    return [h.get_text(" ", strip=True).replace("[edit]", "").strip()
            for h in box.find_all_previous(["h2", "h3", "h4"])]


def team_names(box):
    home = box.select_one('[itemprop="homeTeam"], .fhome')
    away = box.select_one('[itemprop="awayTeam"], .faway')
    if home and away:
        return home.get_text(" ", strip=True), away.get_text(" ", strip=True)
    teams = box.select(".vcard.attendee")  # older "collapsible" football boxes
    if len(teams) >= 2:
        return teams[0].get_text(" ", strip=True), teams[1].get_text(" ", strip=True)
    return None, None


def kickoff_turkey_time(box):
    """Kick-off in Turkey time as 'YYYY-MM-DD HH:MM', or None if the box has no time."""
    stamp = box.find("time", attrs={"datetime": True})  # e.g. 2022-07-20T20:00+02:00
    if stamp and "T" in stamp["datetime"]:
        moment = datetime.fromisoformat(stamp["datetime"].replace("Z", "+00:00"))
        if moment.tzinfo:  # convert to UTC, then to Turkey time (UTC+3)
            turkey = moment.replace(tzinfo=None) - moment.utcoffset() + timedelta(hours=3)
            return turkey.strftime("%Y-%m-%d %H:%M")

    text = box.get_text(" ", strip=True)
    bday = box.select_one(".bday")
    if bday:
        date = bday.get_text(strip=True)
    elif ISO_DATE.search(text):
        date = ISO_DATE.search(text).group(1)
    elif WRITTEN_DATE.search(text):  # e.g. "20 December 2022" in the collapsible boxes
        date = datetime.strptime(WRITTEN_DATE.search(text).group(0), "%d %B %Y").strftime("%Y-%m-%d")
    else:
        date = None
    clock = CLOCK.search(text)
    if not date or not clock:
        return None
    offset = UTC_OFFSET.search(text)
    if offset:
        sign = -1 if offset.group(1) in "−–-" else 1
        hours = sign * (int(offset.group(2)) + int(offset.group(3) or 0) / 60)
    else:
        hours = 3  # no offset written: the page uses Turkey time
    local = datetime.strptime(f"{date} {clock.group(1)}:{clock.group(2)}", "%Y-%m-%d %H:%M")
    return (local - timedelta(hours=hours) + timedelta(hours=3)).strftime("%Y-%m-%d %H:%M")


def round_text(box):
    """The round or competition written inside the box (e.g. 'Friendly', 'Second qualifying round')."""
    left = box.select_one(".fleft")
    if left:
        parts = [d.get_text(" ", strip=True) for d in left.find_all("div", recursive=False)
                 if not d.select_one(".bday") and not CLOCK.search(d.get_text())]
        return " ".join(p for p in parts if p)
    first_cell = box.find("td")
    if first_cell and first_cell.find("small"):  # collapsible box: round under the date
        return first_cell.find("small").get_text(" ", strip=True)
    if first_cell and first_cell.find("br"):
        return first_cell.get_text("|", strip=True).split("|")[-1]
    return ""


def parse_page(html, title, team):
    soup = BeautifulSoup(html, "lxml")
    boxes = soup.select('[itemtype*="SportsEvent"], table.vevent')
    rows, skipped, no_time = [], 0, 0
    for box in boxes:
        if box.find_parent(attrs={"itemtype": re.compile("SportsEvent")}) or box.find_parent("table", class_="vevent"):
            continue  # a box nested inside another box: already counted
        heads = headings_above(box)
        rnd = round_text(box)
        if team == "Turkey":
            if any("unofficial" in h.lower() for h in heads[:3]):
                skipped += 1
                continue
            competition = rnd or "International"
        else:
            section = next((h for h in heads if not GENERIC_HEADING.match(h)), "")
            if SKIP_SECTION.search(section):
                skipped += 1
                continue
            competition = section
        home, away = team_names(box)
        kickoff = kickoff_turkey_time(box)
        if not home or not kickoff:
            no_time += 1
            continue
        rows.append({"kickoff_local": kickoff, "competition": competition, "round": rnd,
                     "home": normalise(home, team), "away": normalise(away, team),
                     "source": f"Wikipedia: {title}"})
    print(f"    {len(boxes)} match boxes, {len(rows)} kept, {skipped} skipped (league, club friendlies, unofficial), "
          f"{no_time} without teams or time")
    return rows


def normalise(name, team):
    """Write the page's own team the same way everywhere (e.g. 'Türkiye' -> 'Turkey')."""
    name = re.sub(r"\s+", " ", name).strip()
    if team == "Turkey" and name in ("Türkiye", "Turkey"):
        return "Turkey"
    first_word = team.split()[0].lower()
    return team if name.lower().startswith(first_word) else name


def main():
    rows = []
    for title, (team, file_name) in PAGES.items():
        rows += parse_page(get_page(title, file_name), title, team)
    matches = pd.DataFrame(rows).drop_duplicates(["kickoff_local", "home", "away"])
    matches = matches[(matches["kickoff_local"] >= "2022-07-01") & (matches["kickoff_local"] < "2023-07-01")]
    matches = matches.sort_values("kickoff_local")
    matches.to_csv(OUT_FILE, index=False)
    print(f"\nWikipedia matches (Jul 2022 - Jun 2023): {len(matches)}")
    print(matches["competition"].value_counts().to_string())
    print(f"Saved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()