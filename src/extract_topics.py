"""
Extract every unique topic that reached the top 10 of the Turkey-wide trending list.

Input : data/processed/trends.csv.gz   (made by src/load_trends.py)
Output: data/processed/topics_top10.csv

One row per topic:
    topic            - trend name
    first_seen       - first time the topic was in the top 10 (Turkey time)
    last_seen        - last time the topic was in the top 10 (Turkey time)
    n_snapshots      - number of snapshots in which the topic was in the top 10
    best_rank        - highest position reached (1 = top)
    context          - the other top-10 topics at first_seen (used later as LLM context)

Usage:
    python src/extract_topics.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
IN_FILE = ROOT / "data" / "processed" / "trends.csv.gz"
OUT_FILE = ROOT / "data" / "processed" / "topics_top10.csv"
TOP_N = 10


def main():
    df = pd.read_csv(IN_FILE, usecols=["snapshot_local", "rank", "name"])
    df["snapshot_local"] = pd.to_datetime(df["snapshot_local"], utc=True).dt.tz_convert("Europe/Istanbul")
    top = df[df["rank"] <= TOP_N]

    topics = (
        top.groupby("name")
        .agg(
            first_seen=("snapshot_local", "min"),
            last_seen=("snapshot_local", "max"),
            n_snapshots=("snapshot_local", "nunique"),
            best_rank=("rank", "min"),
        )
        .reset_index()
        .rename(columns={"name": "topic"})
    )

    # Context: what else was in the top 10 when the topic first appeared there.
    by_snapshot = top.groupby("snapshot_local")["name"].apply(list)
    topics["context"] = [
        " | ".join(t for t in by_snapshot[ts] if t != topic)
        for topic, ts in zip(topics["topic"], topics["first_seen"])
    ]

    topics = topics.sort_values("first_seen").reset_index(drop=True)
    topics.to_csv(OUT_FILE, index=False)

    print(f"Unique top-{TOP_N} topics: {len(topics):,}")
    print(f"Topics seen in only one snapshot: {(topics['n_snapshots'] == 1).sum():,}")
    print(f"Saved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
