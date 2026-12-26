"""
Split each topic's time in the top 10 into trend episodes.

A topic can be in the top 10 many times (e.g. "Hayırlı Cumalar" every Friday), so its
lifespan is measured per episode: one continuous stay in the top 10. An episode ends
when the topic is missing from more than one snapshot in a row. Missing one single
snapshot does not end it, because topics often drop to rank 11 for a moment.

Snapshots are about 15 minutes apart until October 2022 and about 10 minutes apart
after that. Durations are therefore measured in minutes, not in snapshots:
    duration = time of the first snapshot without the topic - time the episode started

Censoring: if the data has a gap (no snapshot for more than 35 minutes) right before an
episode starts or right after it ends, or the episode touches the start or end of the
data, its true start or end is unknown. These episodes are flagged as censored, so the
analysis can leave them out or treat them as censored in a survival model.

Inputs : data/processed/trends.csv.gz      (src/load_trends.py)
         data/processed/topics_labeled.csv (src/combine_labels.py)
Output : data/processed/episodes.csv

Usage:
    python src/build_episodes.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TRENDS_FILE = ROOT / "data" / "processed" / "trends.csv.gz"
LABELS_FILE = ROOT / "data" / "processed" / "topics_labeled.csv"
OUT_FILE = ROOT / "data" / "processed" / "episodes.csv"

TOP_N = 10
MAX_SNAPSHOT_STEP = 2         # 2 = the topic may be missing from one snapshot in a row
DATA_GAP = pd.Timedelta(minutes=35)  # longer than this between snapshots = missing data


def main():
    trends = pd.read_csv(TRENDS_FILE, usecols=["snapshot_utc", "rank", "name", "tweet_volume"])
    trends["snapshot_utc"] = pd.to_datetime(trends["snapshot_utc"], utc=True)

    # Every snapshot in the data, numbered in time order
    snaps = pd.Series(sorted(trends["snapshot_utc"].unique()))
    snap_index = pd.Series(range(len(snaps)), index=snaps)
    next_time = snaps.shift(-1)    # time of the next snapshot
    prev_time = snaps.shift(1)     # time of the previous snapshot

    top = trends[trends["rank"] <= TOP_N].copy()
    top["i"] = top["snapshot_utc"].map(snap_index)
    top = top.sort_values(["name", "i"])

    # A new episode starts when the topic was absent for 2+ snapshots in a row, or when
    # the time between its two appearances is longer than a data gap.
    step = top.groupby("name")["i"].diff()
    time_step = top.groupby("name")["snapshot_utc"].diff()
    new_episode = step.isna() | (step > MAX_SNAPSHOT_STEP) | (time_step > DATA_GAP)
    top["episode"] = new_episode.cumsum()

    ep = top.groupby("episode").agg(
        topic=("name", "first"),
        first_i=("i", "min"),
        last_i=("i", "max"),
        n_snapshots=("i", "size"),
        best_rank=("rank", "min"),
        mean_rank=("rank", "mean"),
        max_tweet_volume=("tweet_volume", "max"),
    ).reset_index(drop=True)

    start = snaps[ep["first_i"]].reset_index(drop=True)
    last_seen = snaps[ep["last_i"]].reset_index(drop=True)
    exit_time = next_time[ep["last_i"]].reset_index(drop=True)   # first snapshot without the topic
    before_start = prev_time[ep["first_i"]].reset_index(drop=True)

    right_censored = exit_time.isna() | ((exit_time - last_seen) > DATA_GAP)
    left_censored = before_start.isna() | ((start - before_start) > DATA_GAP)
    # Where the exit is unknown, count the episode as lasting until its last snapshot
    end = exit_time.where(~right_censored, last_seen)

    ep["start_local"] = start.dt.tz_convert("Europe/Istanbul").dt.strftime("%Y-%m-%d %H:%M")
    ep["end_local"] = end.dt.tz_convert("Europe/Istanbul").dt.strftime("%Y-%m-%d %H:%M")
    ep["duration_min"] = ((end - start).dt.total_seconds() / 60).round(1)
    ep["left_censored"] = left_censored
    ep["right_censored"] = right_censored
    ep["mean_rank"] = ep["mean_rank"].round(2)

    # How many times the topic had been in the top 10 before this episode
    ep = ep.sort_values(["topic", "first_i"])
    ep["episode_no"] = ep.groupby("topic").cumcount() + 1
    ep["n_episodes_topic"] = ep.groupby("topic")["topic"].transform("size")

    labels = pd.read_csv(LABELS_FILE, usecols=["topic", "is_political", "is_sports", "is_other",
                                               "is_unclear", "llm_labels"])
    ep = ep.merge(labels, on="topic", how="left")
    missing = ep["is_political"].isna().sum()
    if missing:
        print(f"Warning: {missing} episodes have a topic without a label")

    cols = ["topic", "episode_no", "n_episodes_topic", "start_local", "end_local", "duration_min",
            "n_snapshots", "best_rank", "mean_rank", "max_tweet_volume",
            "left_censored", "right_censored",
            "is_political", "is_sports", "is_other", "is_unclear", "llm_labels"]
    ep = ep.sort_values("start_local")[cols]
    ep.to_csv(OUT_FILE, index=False)

    # ---- Summary ----
    censored = ep["left_censored"] | ep["right_censored"]
    print(f"Topics            : {ep['topic'].nunique():,}")
    print(f"Episodes          : {len(ep):,}")
    print(f"Censored episodes : {censored.sum():,} ({censored.mean():.1%})")
    print(f"Topics with more than one episode: {(ep.groupby('topic').size() > 1).sum():,}")
    print("\nDuration of uncensored episodes (minutes):")
    rows = []
    for name in ["political", "sports", "other", "unclear"]:
        d = ep.loc[ep[f"is_{name}"].astype(bool) & ~censored, "duration_min"]
        rows.append((name, len(d), d.median(), d.mean(), d.quantile(0.9)))
    print(pd.DataFrame(rows, columns=["label", "episodes", "median", "mean", "90th pct"])
            .round(1).to_string(index=False))
    print(f"\nSaved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
