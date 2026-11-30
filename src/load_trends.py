"""
Load the #Secim2023 Turkey-wide trending topic files and merge them into one table.

Input : data/raw/Turkey_YYYY-MM.jsons(.gz)  (one JSON object per line = one snapshot)
Output: data/processed/trends.csv.gz        (one row per snapshot x trend)
        data/processed/snapshots_per_day.csv (data quality check)

Each output row:
    snapshot_utc   - time the trend list was recorded (the "as_of" field), UTC
    snapshot_local - same time in Turkey (Europe/Istanbul)
    rank           - position in the trend list (1 = top)
    name           - trend name (hashtag or phrase)
    tweet_volume   - tweet count reported by Twitter (often missing)

Usage:
    python src/load_trends.py
"""

import gzip
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "processed"


def open_any(path):
    """Open a file as text, whether or not it is gzip-compressed.
    Browsers sometimes drop the .gz extension, so we check the content, not the name."""
    with open(path, "rb") as f:
        is_gzip = f.read(2) == b"\x1f\x8b"
    if is_gzip:
        return gzip.open(path, "rt", encoding="utf-8")
    return open(path, "r", encoding="utf-8")


def load_file(path):
    rows = []
    bad_lines = 0
    with open_any(path) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                snap = json.loads(line)
            except json.JSONDecodeError:
                bad_lines += 1
                continue
            as_of = snap.get("as_of")
            for rank, trend in enumerate(snap.get("trends", []), start=1):
                rows.append((as_of, rank, trend.get("name"), trend.get("tweet_volume")))
    if bad_lines:
        print(f"  warning: {bad_lines} unreadable lines in {path.name}")
    return rows


def main():
    files = sorted(RAW_DIR.glob("Turkey_*.jsons*"))
    if not files:
        raise SystemExit(f"No trend files found in {RAW_DIR}")

    all_rows = []
    for path in files:
        rows = load_file(path)
        print(f"{path.name}: {len(rows):,} rows")
        all_rows.extend(rows)

    df = pd.DataFrame(all_rows, columns=["snapshot_utc", "rank", "name", "tweet_volume"])
    df["snapshot_utc"] = pd.to_datetime(df["snapshot_utc"], utc=True)
    df["snapshot_local"] = df["snapshot_utc"].dt.tz_convert("Europe/Istanbul")
    df["tweet_volume"] = df["tweet_volume"].astype("Int64")

    # The same snapshot can appear in two monthly files at month boundaries.
    before = len(df)
    df = df.drop_duplicates(subset=["snapshot_utc", "rank"]).sort_values(["snapshot_utc", "rank"])
    if before != len(df):
        print(f"Removed {before - len(df):,} duplicate rows")

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_DIR / "trends.csv.gz", index=False, compression="gzip")

    # ---- Data quality checks ----
    snaps = df.drop_duplicates("snapshot_utc")["snapshot_local"].sort_values()
    per_day = snaps.dt.date.value_counts().sort_index()
    all_days = pd.date_range(per_day.index.min(), per_day.index.max(), freq="D").date
    per_day = per_day.reindex(all_days, fill_value=0)
    per_day.rename_axis("date").rename("n_snapshots").to_csv(OUT_DIR / "snapshots_per_day.csv")

    gaps_min = snaps.diff().dt.total_seconds() / 60
    print("\n--- Summary ---")
    print(f"Period          : {snaps.min():%Y-%m-%d %H:%M} to {snaps.max():%Y-%m-%d %H:%M} (Turkey time)")
    print(f"Snapshots       : {len(snaps):,}")
    print(f"Rows            : {len(df):,}")
    print(f"Unique trends   : {df['name'].nunique():,}")
    print(f"Median gap      : {gaps_min.median():.1f} min")
    print(f"Days with 0 snapshots   : {(per_day == 0).sum()}")
    print(f"Days with <100 snapshots: {(per_day < 100).sum()}")
    big_gaps = gaps_min[gaps_min > 120]
    print(f"Gaps longer than 2 hours: {len(big_gaps)}")
    for t, g in big_gaps.items():
        end = snaps.loc[t]
        print(f"   {end - pd.Timedelta(minutes=g):%Y-%m-%d %H:%M} -> {end:%Y-%m-%d %H:%M}  ({g / 60:.1f} h)")


if __name__ == "__main__":
    main()
