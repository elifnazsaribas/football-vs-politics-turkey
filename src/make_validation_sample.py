"""
Draw the sample of topics for hand validation of the labels.

Input : data/processed/topics_labeled.csv     (src/combine_labels.py)
Output: data/validation/validation_sample.xlsx   - the sheet to fill in by hand (blind)
        data/validation/validation_key.csv       - which category each topic got (do not
                                                   look at it while labeling)

The sample is stratified by the final category: 150 political, 150 sports, 150 other
and 50 unclear topics (500 in total). Equal numbers per category are needed because
political and sports topics are a minority; a simple random sample would contain too
few of them to measure their accuracy.

Topics are picked by a hash of their name, not by a random generator. This keeps the
sample the same even if a few topics are added or removed later.

The sheet does not show the model's labels, so that the hand labels are not
influenced by them. Topics from all categories are mixed in one shuffled list.

Usage:
    python src/make_validation_sample.py
"""

import hashlib
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation

ROOT = Path(__file__).resolve().parents[1]
IN_FILE = ROOT / "data" / "processed" / "topics_labeled.csv"
OUT_DIR = ROOT / "data" / "validation"

SAMPLE_SIZES = {"political": 150, "sports": 150, "other": 150, "unclear": 50}
LABEL_CHOICES = "political,sports,other,political+sports,unclear"


def stable_hash(text, salt=""):
    return hashlib.md5((salt + str(text)).encode("utf-8")).hexdigest()


def category(row):
    """One category per topic, for drawing the sample."""
    if row["is_political"]:
        return "political"
    if row["is_sports"]:
        return "sports"
    if row["is_unclear"]:
        return "unclear"
    return "other"


def main():
    if (OUT_DIR / "validation_sample.xlsx").exists():
        raise SystemExit("data/validation/validation_sample.xlsx already exists. It may contain your "
                         "hand labels, so it is not overwritten. Rename or delete it first.")
    df = pd.read_csv(IN_FILE)
    df["category"] = df.apply(category, axis=1)
    df["h"] = df["topic"].apply(stable_hash)

    parts = [df[df["category"] == cat].sort_values("h").head(n) for cat, n in SAMPLE_SIZES.items()]
    sample = pd.concat(parts)
    # Shuffle the order (again by hash) so that categories are mixed
    sample["order"] = sample["topic"].apply(lambda t: stable_hash(t, salt="order"))
    sample = sample.sort_values("order").reset_index(drop=True)
    sample["id"] = range(1, len(sample) + 1)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    sample[["id", "topic", "category", "llm_labels", "label_source"]].to_csv(
        OUT_DIR / "validation_key.csv", index=False)

    wb = Workbook()
    ws = wb.active
    ws.title = "labels"
    headers = ["id", "topic", "first_seen", "trending at the same time", "my_label", "note"]
    ws.append(headers)
    for row in sample.itertuples():
        context = ", ".join(str(row.context).split(" | ")[:9]) if pd.notna(row.context) else ""
        ws.append([row.id, row.topic, str(row.first_seen)[:16], context, None, None])

    header_fill = PatternFill("solid", fgColor="DDE7F5")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = header_fill
    widths = {"A": 6, "B": 34, "C": 17, "D": 90, "E": 18, "F": 30}
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2, min_col=4, max_col=4):
        row[0].alignment = Alignment(wrap_text=False)
    ws.freeze_panes = "B2"

    dv = DataValidation(type="list", formula1=f'"{LABEL_CHOICES}"', allow_blank=True)
    dv.error = "Choose one of: " + LABEL_CHOICES
    ws.add_data_validation(dv)
    dv.add(f"E2:E{len(sample) + 1}")

    guide = wb.create_sheet("how to label")
    for line in [
        ["How to label"],
        [],
        ["political", "Politicians, parties, elections, government decisions and policies, laws, protests,"],
        ["", "political controversies, policy complaints and demands (price hikes, EYT, KYK, appointments)."],
        ["sports", "Football and other sports: teams, players, coaches, club presidents, matches, transfers."],
        ["other", "Everything else: TV, music, celebrities, brands, greetings, days, weather, disasters,"],
        ["", "religious days, national holidays (unless used in a current political dispute)."],
        ["political+sports", "Clearly both, e.g. a match that became a political controversy."],
        ["unclear", "You cannot tell what the topic is about, even with the other trending topics."],
        [],
        ["Tip", "Label from what you know and the context column. You may search a topic on the web."],
        ["", "Use the note column for anything worth remembering."],
    ]:
        guide.append(line)
    guide["A1"].font = Font(bold=True, size=13)
    guide.column_dimensions["A"].width = 18
    guide.column_dimensions["B"].width = 100

    wb.save(OUT_DIR / "validation_sample.xlsx")
    print(f"Sample: {len(sample)} topics")
    print(sample["category"].value_counts().to_string())
    print(f"Saved to {(OUT_DIR / 'validation_sample.xlsx').relative_to(ROOT)} "
          f"and {(OUT_DIR / 'validation_key.csv').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
