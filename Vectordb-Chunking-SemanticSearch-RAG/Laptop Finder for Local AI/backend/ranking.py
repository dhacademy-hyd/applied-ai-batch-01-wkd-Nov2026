"""Small, readable implementations of BM25 and Reciprocal Rank Fusion."""

from collections import Counter, defaultdict
import math
import re


# Keep hyphenated model codes as single, case-insensitive tokens.
TOKEN = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")
RRF_K = 60


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text.lower())


def bm25(query: str, documents: dict[str, str]) -> list[tuple[str, float]]:
    terms = set(tokens(query))
    if not documents or not terms:
        return []
    bag = {key: Counter(tokens(text)) for key, text in documents.items()}
    lengths = {key: frequencies.total() for key, frequencies in bag.items()}
    size = len(bag)
    average_length = sum(lengths.values()) / size or 1
    k1, b = 1.5, 0.75
    scores = defaultdict(float)
    for term in sorted(terms):
        matches = {key: frequencies[term] for key, frequencies in bag.items() if term in frequencies}
        df = len(matches)
        idf = math.log1p((size - df + 0.5) / (df + 0.5))
        for key, frequency in matches.items():
            norm = k1 * (1 - b + b * lengths[key] / average_length)
            scores[key] += idf * frequency * (k1 + 1) / (frequency + norm)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))


def rrf(*rankings: list[tuple[str, float]]) -> list[tuple[str, float]]:
    scores = defaultdict(float)
    for ranking in rankings:
        for rank, (key, _) in enumerate(ranking, start=1):
            scores[key] += 1 / (RRF_K + rank)
    return sorted(scores.items(), key=lambda item: (-item[1], item[0]))
