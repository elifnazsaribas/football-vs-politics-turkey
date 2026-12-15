"""
Rule-based first pass of topic labeling: mark topics that clearly refer to a
politician or a political party as "political".

This step is designed for HIGH PRECISION, not high recall. It only catches the
obvious cases. Everything it does not catch is labeled later by the LLM, which
can also recognize political topics that do not name anyone.

Inputs : data/processed/topics_top10.csv          (made by src/extract_topics.py)
         data/external/TwitterAccountList.csv     (#Secim2023 political account list)
Output : data/processed/topics_rule_labels.csv

Added columns:
    rule_political - True if a rule matched
    rule_match     - what matched (e.g. "name:Kemal Kılıçdaroğlu", "party:chp")

Usage:
    python src/rule_labels.py
"""

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TOPICS_FILE = ROOT / "data" / "processed" / "topics_top10.csv"
ACCOUNTS_FILE = ROOT / "data" / "external" / "TwitterAccountList.csv"
OUT_FILE = ROOT / "data" / "processed" / "topics_rule_labels.csv"

TR_ASCII = str.maketrans("çğıöşüâîû", "cgiosuaiu")


def fold(text):
    """Turkish-aware lowercase + fold Turkish letters to ASCII."""
    return str(text).replace("I", "ı").replace("İ", "i").lower().translate(TR_ASCII)


def normalize(text):
    """'#Kemal Kılıçdaroğlu' -> 'kemalkilicdaroglu'"""
    return re.sub(r"[^a-z0-9]", "", fold(text))


def tokens(text):
    """Split a topic into normalized words. CamelCase hashtags are split too:
    '#ErdoğanYineKazanacak' -> ['erdogan', 'yine', 'kazanacak']."""
    text = re.sub(r"(?<=[a-zçğıöşü])(?=[A-ZÇĞİÖŞÜ])", " ", str(text))
    return re.findall(r"[a-z0-9]+", fold(text))


# Common Turkish case endings (after fold()). A name followed by one of these is
# still the same name: "Kılıçdaroğlu'na", "Erdoğan'dan", "Akşener'in".
# Anything else is treated as a different word: "Öz" + "veren" is not "Öz".
SUFFIXES = {
    "", "a", "e", "i", "u", "ya", "ye", "yi", "yu", "na", "ne", "ni", "nu",
    "in", "un", "nin", "nun", "yla", "yle", "la", "le",
    "da", "de", "ta", "te", "dan", "den", "tan", "ten",
}


def word_matches(word, name_word):
    return word.startswith(name_word) and word[len(name_word):] in SUFFIXES


def has_sequence(topic_tokens, name_tokens):
    """True if name_tokens appear as consecutive words in topic_tokens.
    The last word may carry a Turkish case ending: 'Kılıçdaroğlu'na' matches 'kilicdaroglu'."""
    n = len(name_tokens)
    for i in range(len(topic_tokens) - n + 1):
        window = topic_tokens[i:i + n]
        if window[:-1] == name_tokens[:-1] and word_matches(window[-1], name_tokens[-1]):
            return True
    return False


# Parties and alliances that are unambiguous as a substring of the normalized topic.
# Ambiguous words (deva, zafer, gelecek, memleket, iyi) only count together with "parti".
PARTY_SUBSTRINGS = [
    "akparti", "iyiparti", "devaparti", "zaferparti", "gelecekparti", "memleketparti",
    "saadetparti", "yenidenrefah", "turkiyeiscipartisi", "yesilsolparti",
    "cumhurittifak", "milletittifak", "emekveozgurluk", "altilimasa", "6limasa",
]
# Abbreviations: must start a word ("CHP'nin", "#AKPilinizBİTTİ", "Hdpkk").
PARTY_PREFIXES = ["akp", "chp", "mhp", "hdp"]
# Ordinary words that start like a party abbreviation (the surname Akpınar)
NOT_PARTY_WORDS = ("akpinar",)

# Well-known politicians whose surname alone is enough (as the start of a word).
# Left out on purpose: surnames that are common words or part of common words
# (Yavaş = slow, İnce = thin, Bahçeli -> Fenerbahçeli / Bahçelievler). These
# politicians are still caught by their full name.
# Each surname comes with the politician's first name(s). A topic like
# "Volkan Babacan" or "Yusuf Erdoğan" (other people with the same surname)
# is not matched.
SURNAMES = {
    "erdogan": {"recep", "tayyip"},
    "kilicdaroglu": {"kemal"},
    "aksener": {"meral"},
    "imamoglu": {"ekrem"},
    "babacan": {"ali"},
    "davutoglu": {"ahmet"},
    "ozdag": {"umit"},
    "demirtas": {"selahattin"},
    "soylu": {"suleyman"},
    "karamollaoglu": {"temel"},
}
# Titles and common words that can come before a surname without making it another person
TITLE_WORDS = {"cumhurbaskani", "baskan", "genelbaskan", "sayin", "sn", "bay", "tesekkurler", "ben", "inadina"}


def build_patterns(accounts):
    # Only politicians: the list also contains news outlets, which have no party.
    politicians = accounts[accounts["Political Party"].notna()]
    names = {}
    for full_name in politicians["Full Name"].dropna():
        name_tokens = tokens(full_name)
        if len(name_tokens) >= 2:
            names[tuple(name_tokens)] = full_name
    handles = {}
    for url in politicians["Twitter"].dropna():
        handle = url.rstrip("/").split("/")[-1].lstrip("@")
        if len(handle) >= 5:
            handles[normalize(handle)] = handle
    return names, handles


def match_topic(topic, names, handles):
    norm = normalize(topic)
    toks = tokens(topic)

    # 1. A politician's full name, as whole words, or as the whole hashtag (#KEMALKILIÇDAROĞLU)
    for name_tokens, full_name in names.items():
        if has_sequence(toks, list(name_tokens)) or norm == "".join(name_tokens):
            return f"name:{full_name}"
    # 2. The topic is exactly a politician's Twitter handle
    if norm in handles:
        return f"handle:@{handles[norm]}"
    # 3. A well-known surname at the start of a word
    for key, first_names in SURNAMES.items():
        for i, t in enumerate(toks):
            if t.startswith(key):
                # "Firstname Surname" with a different first name -> another person
                if i > 0 and len(toks) == 2 and toks[0] not in first_names | TITLE_WORDS:
                    break
                return f"surname:{key}"
    # 4. Party names and alliances
    for key in PARTY_SUBSTRINGS:
        if key in norm:
            return f"party:{key}"
    for key in PARTY_PREFIXES:
        if any(t.startswith(key) and not t.startswith(NOT_PARTY_WORDS) for t in toks):
            return f"party:{key}"
    return None


def main():
    topics = pd.read_csv(TOPICS_FILE)
    accounts = pd.read_csv(ACCOUNTS_FILE)
    names, handles = build_patterns(accounts)

    topics["rule_match"] = [match_topic(t, names, handles) for t in topics["topic"]]
    topics["rule_political"] = topics["rule_match"].notna()
    topics.to_csv(OUT_FILE, index=False)

    n = topics["rule_political"].sum()
    print(f"Topics: {len(topics):,}")
    print(f"Matched as political by rules: {n:,} ({n / len(topics):.1%})")
    print("\nMatches by rule type:")
    print(topics["rule_match"].dropna().str.split(":").str[0].value_counts().to_string())
    print(f"\nSaved to {OUT_FILE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()