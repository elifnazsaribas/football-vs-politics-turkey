"""
Label every top-10 topic as political / sports / other / unclear with an LLM (Claude Haiku).

Input : data/processed/topics_rule_labels.csv   (made by src/rule_labels.py)
Output: data/processed/llm_labels.jsonl          (one line per labeled topic)

The output file is appended to as batches finish. If the script stops (network
error, Ctrl+C), just run it again: topics that are already labeled are skipped.

The API key is read from a .env file in the project folder:
    ANTHROPIC_API_KEY=sk-ant-...

Usage:
    python src/llm_labels.py --dry-run              # print the first prompt, no API call, no cost
    python src/llm_labels.py --sample 100           # pilot: 100 random topics -> llm_labels_pilot.jsonl
    python src/llm_labels.py                        # all topics -> llm_labels.jsonl
"""

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TOPICS_FILE = ROOT / "data" / "processed" / "topics_rule_labels.csv"
OUT_DIR = ROOT / "data" / "processed"

MODEL = "claude-haiku-5-5"
BATCH_SIZE = 50
N_CONTEXT = 9          # other top-10 topics shown as context
MAX_RETRIES = 4
VALID_LABELS = {"political", "sports", "other", "unclear"}

# This is the system prompt that is sent to the LLM once per batch. It contains the labeling instructions and the expected JSON output format.

SYSTEM_PROMPT = """You label Twitter trending topics from Turkey (July 2022 - June 2023). \
Most topics are in Turkish.

For each topic, give one or more labels from: political, sports, other, unclear.

political: politicians, parties, alliances, elections, candidates, government and state \
decisions or policies, laws, courts in political cases, protests, political controversies \
and slogans (for or against anyone). This includes complaints about policy even when no \
politician is named, for example price hikes, minimum wage, pensions (EYT), student loans \
(KYK), public employees' demands (appointments, permanent positions), refugees, or \
criticism of the government's earthquake response. Price hikes count as political only \
when they are about state decisions or public services; ticket price hikes of a football \
club are sports.

sports: football and other sports, including teams, players, coaches, club presidents, \
matches, transfers, referees and fan chants.

other: everything else, for example TV series, music, celebrities, brands, giveaways, \
fan campaigns, greetings, days of the week, weather, natural disasters as events, \
religious days, and national holidays or commemorations (unless the topic is used in a \
current political dispute).

A topic can have two labels if it clearly belongs to both, for example a match that \
became a political controversy is ["sports", "political"].

Each topic comes with other topics that were trending at the same moment. Use them as \
context, for example to tell whether a person's name refers to a politician, a footballer \
or a celebrity. Do not give the political label based on the context alone.

unclear: use this alone, as ["unclear"], when the topic is just a first name, a common \
word or a person you cannot identify, so you would only be guessing from the context.

Answer with JSON only, no other text, in this form:
[{"id": 1, "labels": ["political"]}, {"id": 2, "labels": ["sports"]}, {"id": 3, "labels": ["unclear"]}]"""


def load_env():
    """Read KEY=value lines from .env into the environment (no extra package needed)."""
    env_file = ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def build_prompt(batch):
    lines = []
    for i, row in enumerate(batch.itertuples(), start=1):
        context = [c for c in str(row.context).split(" | ") if c and c != "nan"][:N_CONTEXT]
        context = ", ".join(c[:60] for c in context)
        lines.append(f'{i}. "{row.topic}"  | trending at the same time: {context}')
    return "Topics:\n" + "\n".join(lines)


def parse_answer(text, n):
    """Extract the JSON list from the model's answer and check it."""
    match = re.search(r"\[.*\]", text, flags=re.DOTALL)
    if not match:
        raise ValueError("no JSON list in answer")
    items = json.loads(match.group(0))
    labels = {}
    for item in items:
        i = int(item["id"])
        got = [l for l in item["labels"] if l in VALID_LABELS]
        if 1 <= i <= n and got:
            labels[i] = sorted(set(got))
    missing = set(range(1, n + 1)) - set(labels)
    if missing:
        raise ValueError(f"answer is missing ids {sorted(missing)[:5]}...")
    return labels


def label_batch(client, batch):
    prompt = build_prompt(batch)
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = client.messages.create(
                model=MODEL,
                max_tokens=8000,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": prompt}],
            )
            # The answer can start with a "thinking" block; keep only the text blocks
            text = "".join(block.text for block in response.content if block.type == "text")
            return parse_answer(text, len(batch)), response.usage
        except Exception as e:  # network error, rate limit or a malformed answer
            wait = 5 * attempt
            print(f"  attempt {attempt} failed ({type(e).__name__}: {e}); retrying in {wait}s")
            time.sleep(wait)
    raise RuntimeError("batch failed after several attempts")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sample", type=int, help="label only N random topics (pilot run)")
    parser.add_argument("--dry-run", action="store_true", help="print the first prompt and stop")
    args = parser.parse_args()

    topics = pd.read_csv(TOPICS_FILE)
    if args.sample:
        topics = topics.sample(args.sample, random_state=42)
        out_file = OUT_DIR / "llm_labels_pilot.jsonl"
    else:
        out_file = OUT_DIR / "llm_labels.jsonl"

    if args.dry_run:
        print("SYSTEM PROMPT:\n" + SYSTEM_PROMPT + "\n")
        print("FIRST BATCH:\n" + build_prompt(topics.head(BATCH_SIZE)))
        return

    load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("No API key found. Create a .env file with ANTHROPIC_API_KEY=...")

    import anthropic
    client = anthropic.Anthropic()

    done = set()
    if out_file.exists():
        with open(out_file, encoding="utf-8") as f:
            done = {json.loads(line)["topic"] for line in f if line.strip()}
    todo = topics[~topics["topic"].isin(done)].reset_index(drop=True)
    print(f"Topics to label: {len(todo):,} (already done: {len(done):,}) -> {out_file.name}")

    tokens_in = tokens_out = 0
    with open(out_file, "a", encoding="utf-8") as f:
        for start in range(0, len(todo), BATCH_SIZE):
            batch = todo.iloc[start:start + BATCH_SIZE]
            labels, usage = label_batch(client, batch)
            for i, topic in enumerate(batch["topic"], start=1):
                f.write(json.dumps({"topic": topic, "labels": labels[i], "model": MODEL},
                                   ensure_ascii=False) + "\n")
            f.flush()
            tokens_in += usage.input_tokens
            tokens_out += usage.output_tokens
            print(f"  {min(start + BATCH_SIZE, len(todo)):,}/{len(todo):,} labeled")

    print(f"Done. Tokens used: {tokens_in:,} input, {tokens_out:,} output")


if __name__ == "__main__":
    main()