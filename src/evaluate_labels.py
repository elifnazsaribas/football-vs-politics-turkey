"""
Compare the hand labels with the final (rule + LLM) labels and report accuracy.

Inputs : data/validation/validation_sample.xlsx   (hand labels in the "my_label" column)
         data/validation/validation_key.csv       (category given by the labeling pipeline)
Output : data/validation/validation_results.csv   (one row per topic: model and hand label)
         printed summary: confusion matrix, precision per category, Cohen's kappa

For the comparison, a hand label of "political+sports" counts as political, the same way
the pipeline's category does (see src/make_validation_sample.py).

Usage:
    python src/evaluate_labels.py
"""

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
VAL = ROOT / "data" / "validation"
CATS = ["political", "sports", "other", "unclear"]


# Learned from nlp course, to add random agreement to the observed agreement and get a better measure of inter-rater reliability.:
def cohen_kappa(a, b):
    observed = (a == b).mean()
    pa, pb = a.value_counts(normalize=True), b.value_counts(normalize=True)
    expected = sum(pa.get(c, 0) * pb.get(c, 0) for c in set(pa.index) | set(pb.index))
    return (observed - expected) / (1 - expected)


def main():
    hand = pd.read_excel(VAL / "validation_sample.xlsx", sheet_name="labels")
    key = pd.read_csv(VAL / "validation_key.csv")
    df = key.merge(hand[["id", "my_label"]], on="id")

    missing = df["my_label"].isna().sum()
    if missing:
        print(f"Warning: {missing} topics have no hand label and are left out.")
        df = df.dropna(subset=["my_label"])

    df["hand"] = df["my_label"].str.strip().apply(lambda x: "political" if "political" in x else x)
    df["model"] = df["category"]
    df[["id", "topic", "model", "hand", "my_label", "label_source"]].to_csv(
        VAL / "validation_results.csv", index=False)

    print(f"Hand-labeled topics: {len(df)}\n")
    print("Rows: label from the pipeline. Columns: hand label.")
    print(pd.crosstab(df["model"], df["hand"]).reindex(index=CATS, columns=CATS, fill_value=0), "\n")

    print("Precision: of the topics the pipeline put in a category, the share that the hand label agrees with")
    for cat in ["political", "sports", "other"]:
        part = df[df["model"] == cat]
        decided = part[part["hand"] != "unclear"]
        print(f"  {cat:<10} {(part['hand'] == cat).mean():.1%} of all {len(part)}   "
              f"{(decided['hand'] == cat).mean():.1%} of the {len(decided)} the hand label could decide")

    unclear = df[df["model"] == "unclear"]["hand"].value_counts()
    print(f"\nWhat the {unclear.sum()} 'unclear' topics really are (hand label): {unclear.to_dict()}")

    both = df[(df["model"] != "unclear") & (df["hand"] != "unclear")]
    print(f"\nAgreement where both gave a category: {(both['model'] == both['hand']).mean():.1%} "
          f"({len(both)} topics)")
    print(f"Agreement on all {len(df)} topics: {(df['model'] == df['hand']).mean():.1%}")
    print(f"Cohen's kappa (4 categories): {cohen_kappa(df['model'], df['hand']):.2f}")
    print(f"\nSaved to {(VAL / 'validation_results.csv').relative_to(ROOT)}")


if __name__ == "__main__":
    main()
