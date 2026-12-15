"""
Combine the rule-based labels and the LLM labels into one final label per topic.

Inputs : data/processed/topics_rule_labels.csv   (src/rule_labels.py)
         data/processed/llm_labels.jsonl          (src/llm_labels.py)
Output : data/processed/topics_labeled.csv

Final columns (one row per topic):
    is_political, is_sports, is_other, is_unclear  - True/False
    label_source - "llm", or "rule" when the rule decided

How the two sources are combined:
    1. The LLM label is used as the starting point.
    2. If the LLM said "unclear" but a rule matched a politician's name, handle or a
       party, the topic is political. The LLM often does not recognize less famous
       MPs and ministers (e.g. "Mahir Ünal", "Vedat Bilgin"); the politician list does.
    3. If the LLM said "sports" or "other" and a rule matched, the LLM label is kept.
       These are mostly other people with the same name (a footballer called
       "Uğur Poyraz") or false rule matches ("EzgiDemirtaş Evleniyor").

Usage:
    python src/combine_labels.py
"""

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RULES_FILE = ROOT / "data" / "processed" / "topics_rule_labels.csv"
LLM_FILE = ROOT / "data" / "processed" / "llm_labels.jsonl"
OUT_FILE = ROOT / "data" / "processed" / "topics_labeled.csv"


def main():
    topics = pd.read_csv(RULES_FILE)
    with open(LLM_FILE, encoding="utf-8") as f:
        llm = pd.DataFrame([json.loads(line) for line in f if line.strip()])
    llm = llm.drop_duplicates("topic", keep="last")

    df = topics.merge(llm[["topic", "labels"]], on="topic", how="left")
    missing = df["labels"].isna().sum()
    if missing:
        print(f"Warning: {missing} topics have no LLM label. Run src/llm_labels.py again.")
    df["labels"] = df["labels"].apply(lambda x: x if isinstance(x, list) else ["unclear"])

    for name in ["political", "sports", "other", "unclear"]:
        df[f"is_{name}"] = df["labels"].apply(lambda labels: name in labels)
    df["label_source"] = "llm"

    # Rule 2: unclear for the LLM, but a known politician or party for the rules
    upgrade = df["is_unclear"] & df["rule_political"]
    df.loc[upgrade, ["is_political", "is_unclear"]] = [True, False]
    df.loc[upgrade, "label_source"] = "rule"

    df["llm_labels"] = df["labels"].apply("+".join)
    df = df.drop(columns=["labels"])
    df.to_csv(OUT_FILE, index=False)

    print(f"Topics: {len(df):,}")
    print(f"Unclear topics turned political by rules: {upgrade.sum():,}")
    for name in ["political", "sports", "other", "unclear"]:
        n = df[f"is_{name}"].sum()
        print(f"  {name:<10} {n:>6,}  ({n / len(df):.1%})")
    print("(A topic can be counted in two categories, e.g. political and sports.)")
    print(f"Saved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
