"""Preset relevance judgments and a vector metric comparison."""

import math

from .ranking import tokens
from .search import DEFAULT_K, CatalogSearch


def expected(source: str, excerpt: str, section: str = "Intended workloads") -> dict:
    return {"source": source, "section": section, "excerpt": excerpt}


PRESETS = (
    {
        "id": "paraphrase", "label": "Paraphrased workload",
        "query": "Turn the audio from a team huddle into searchable notes with no Wi-Fi",
        "expected": (
            expected("kite-s14-08.md", "offline transcription of recorded meetings"),
            expected("echo-a14-08.md", "On-device transcription of team meeting recordings"),
            expected("echo-a16-12.md", "Offline meeting transcription"),
        ),
        "note": "Compare the phrasing in the query with the words in the source.",
    },
    {
        "id": "sku", "label": "Exact SKU",
        "query": "KITE-S14-12",
        "expected": (expected("kite-s14-12.md", "SKU: KITE-S14-12", "Specifications"),),
        "note": "Two configurations share the Kite Studio 14 model name. Their SKU tokens differ.",
    },
    {
        "id": "mixed", "label": "SKU + workload",
        "query": "FORGE-X16-16 fine-tune a language model with LoRA",
        "expected": (expected("forge-x16-16.md", "LoRA fine-tuning of small language models"),),
        "note": "The SKU appears in Specifications. The evidence for training lives in Intended workloads.",
    },
    {
        "id": "filters", "label": "Numeric filters",
        "query": "Run a quantized 14B model during a train commute",
        "min_vram": 12, "max_weight": 1.65,
        "expected": (expected("kite-s14-12.md", "quantized 14B language model"),),
        "note": "Try clearing the filters to see which heavier configurations become eligible.",
    },
    {
        "id": "boundary", "label": "Chunk boundary",
        "query": "Which laptop has a removable dust screen for long image batches?",
        "expected": (
            expected("vela-n16-16.md", "removable dust screen", "Trade-offs"),
            expected("ember-v16-16.md", "removable dust screen", "Trade-offs"),
        ),
        "note": "Compare source line ranges. Fixed windows can mix cooling details and workloads. Headings keep them separate.",
    },
    {
        "id": "cpu", "label": "Specific workload",
        "query": "unplugged classroom notebooks and CPU embeddings",
        "expected": (
            expected("pebble-p13-00.md", "unplugged classroom notebooks, CPU embeddings"),
            expected("sprout-c13-00.md", "CPU embedding exercises on battery power"),
            expected("sprout-c14-00.md", "Unplugged CPU embeddings and notebook exercises"),
        ),
        "note": "Look for the passage about CPU exercises in the configuration with 0 GB dedicated VRAM.",
    },
)
METHODS = ("keyword", "semantic", "hybrid")


def relevant_ranks(results: list[dict], expected_passages: tuple[dict, ...]) -> list[int]:
    """Give each judged passage credit once, even if overlapping chunks repeat it."""
    remaining = list(expected_passages)
    ranks = []
    for passage in results:
        for index, judgment in enumerate(remaining):
            if passage["source"] != judgment["source"] or judgment["section"] not in passage["sections"]:
                continue
            words = tokens(passage["passage"])
            excerpt = tokens(judgment["excerpt"])
            if any(words[i:i + len(excerpt)] == excerpt for i in range(len(words) - len(excerpt) + 1)):
                ranks.append(passage["rank"])
                remaining.pop(index)
                break
    return ranks


def score_cutoff(runs: list[dict], k: int) -> dict:
    scored = []
    for run in runs:
        methods = {}
        for mode, ranks in run["ranks"].items():
            found = [rank for rank in ranks if rank <= k]
            methods[mode] = {
                "ranks": found,
                "precision": len(found) / k,
                "recall": len(found) / run["expected_count"],
            }
        scored.append({"id": run["id"], "expected_count": run["expected_count"], "methods": methods})

    summary = {}
    for mode in METHODS:
        rows = [run["methods"][mode] for run in scored]
        hits = sum(bool(row["ranks"]) for row in rows)
        summary[mode] = {
            "hits": hits,
            "hit_rate": hits / len(rows),
            "precision": sum(row["precision"] for row in rows) / len(rows),
            "recall": sum(row["recall"] for row in rows) / len(rows),
        }
    return {"runs": scored, "summary": summary, "total": len(scored)}


def evaluate(search: CatalogSearch, strategy: str, *, k: int = DEFAULT_K) -> dict:
    manifest = search.manifest()
    runs = []
    for preset in PRESETS:
        result = search.search(
            preset["query"], strategy, preset.get("min_vram"), preset.get("max_weight"), k=k, manifest=manifest,
        )
        judgments = preset["expected"]
        ranks = {mode: relevant_ranks(result["results"][mode], judgments) for mode in METHODS}
        runs.append({"id": preset["id"], "expected_count": len(judgments), "ranks": ranks})
    return {
        "strategy": strategy,
        "k": k,
        "cutoffs": {cutoff: score_cutoff(runs, cutoff) for cutoff in range(1, k + 1)},
    }


def metric_demo() -> dict:
    query = (2, 1)
    candidates = {"A": (4, 2), "B": (7, -1), "C": (2, 2)}
    rows = []
    for label, vector in candidates.items():
        dot = sum(a * b for a, b in zip(query, vector, strict=True))
        rows.append({
            "label": label,
            "vector": vector,
            "cosine": dot / (math.hypot(*query) * math.hypot(*vector)),
            "dot": dot,
            "euclidean": math.dist(query, vector),
        })
    order = {
        key: [row["label"] for row in sorted(rows, key=lambda row: row[key], reverse=(key != "euclidean"))]
        for key in ("cosine", "dot", "euclidean")
    }
    return {"query": query, "candidates": rows, "order": order}
