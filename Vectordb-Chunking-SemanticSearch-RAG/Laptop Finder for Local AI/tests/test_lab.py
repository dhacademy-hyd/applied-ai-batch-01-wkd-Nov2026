"""Exercise the real local stack with deterministic substitute embeddings."""

from collections.abc import Callable
from hashlib import blake2s
import json
import math
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from fastapi.testclient import TestClient
import httpx

from backend.catalog import FIXED_OVERLAP, FIXED_WORDS, fixed_chunks, heading_chunks, load_catalog
from backend.config import DEFAULT_MODEL, Settings
from backend.embeddings import ENDPOINT, EmbeddingError, OpenRouter
from backend.index_catalog import MANIFEST, build_catalog
from backend.main import create_app
from backend.ranking import bm25, rrf, tokens
from backend.teaching import METHODS, PRESETS, metric_demo, relevant_ranks, score_cutoff


FIXTURE_KEY = "test-only"


def vector(text: str) -> list[float]:
    values = [0.0] * 256
    for token in tokens(text):
        bucket = blake2s(token.encode(), digest_size=1).digest()[0]
        values[bucket] += 1
    if not any(values):
        values[0] = 1
    return values


def fixture_transport(on_request: Callable | None = None):
    def respond(request: httpx.Request):
        assert str(request.url) == ENDPOINT
        assert request.headers["Authorization"] == f"Bearer {FIXTURE_KEY}"
        data = json.loads(request.content)
        assert data["model"] == DEFAULT_MODEL
        assert data["encoding_format"] == "float"
        assert isinstance(data["input"], list) and data["input"]
        if on_request:
            on_request(data["input"])
        rows = [{"index": i, "embedding": vector(text)} for i, text in enumerate(data["input"])]
        return httpx.Response(200, json={"data": rows[::-1]})

    return httpx.MockTransport(respond)


def build_fixture(directory: Path):
    settings = Settings(api_key=FIXTURE_KEY, data_path=directory)
    requests = []
    with httpx.Client(transport=fixture_transport(requests.append)) as client:
        embed = OpenRouter(settings, client).embed
        manifest = build_catalog(settings, embed)
    assert len(requests) > 2 and all(0 < len(batch) <= 16 for batch in requests)
    assert sum(map(len, requests)) == sum(manifest["counts"].values())

    # A failed rebuild must leave the active generation available to the next process.
    def broken_embed(*args, **kwargs):
        raise EmbeddingError("simulated upstream failure")

    try:
        build_catalog(settings, broken_embed)
    except EmbeddingError:
        assert json.loads((directory / MANIFEST).read_text(encoding="utf-8")) == manifest
    else:
        raise AssertionError("The simulated rebuild should fail.")


class TeachingTests(unittest.TestCase):
    def test_catalog_and_provenance(self):
        pages = load_catalog()
        self.assertEqual(len(pages), 50)
        self.assertEqual(len({page.sku for page in pages}), 50)
        self.assertLess(len({page.model for page in pages}), 50)
        for page in pages:
            headings = heading_chunks(page)
            self.assertEqual(len(headings), 3)
            self.assertEqual(headings[1].metadata["sections"], "Intended workloads")
            windows = fixed_chunks(page)
            self.assertTrue(all(len(chunk.text.split()) == FIXED_WORDS for chunk in windows[:-1]))
            for left, right in zip(windows, windows[1:]):
                self.assertEqual(left.text.split()[-FIXED_OVERLAP:], right.text.split()[:FIXED_OVERLAP])
        catalog = {page.source: page for page in pages}
        for preset in PRESETS:
            for judgment in preset["expected"]:
                page = catalog[judgment["source"]]
                self.assertGreaterEqual(page.vram, preset.get("min_vram", 0))
                self.assertLessEqual(page.weight, preset.get("max_weight", math.inf))
                chunks = heading_chunks(page)
                section = next(chunk for chunk in chunks if judgment["section"] in chunk.metadata["sections"])
                passage = {**section.metadata, "rank": 1, "passage": section.text}
                passage["sections"] = section.metadata["sections"].split(" | ")
                self.assertEqual(relevant_ranks([passage], (judgment,)), [1])
                self.assertEqual(relevant_ranks([{**passage, "passage": "Different text"}], (judgment,)), [])

    def test_evaluation_distinguishes_metrics_and_deduplicates_passages(self):
        judgments = PRESETS[0]["expected"]
        first = {
            "source": judgments[0]["source"], "sections": [judgments[0]["section"]],
            "passage": judgments[0]["excerpt"], "rank": 1,
        }
        second = {
            "source": judgments[1]["source"], "sections": [judgments[1]["section"]],
            "passage": judgments[1]["excerpt"], "rank": 5,
        }
        ranks = relevant_ranks([first, {**first, "rank": 2}, second], judgments)
        self.assertEqual(ranks, [1, 5])
        runs = [
            {"id": "first", "expected_count": 3, "ranks": dict.fromkeys(METHODS, ranks)},
            {"id": "second", "expected_count": 1, "ranks": dict.fromkeys(METHODS, [])},
        ]
        three = score_cutoff(runs, 3)
        self.assertEqual(three["runs"][0]["methods"]["keyword"], {"ranks": [1], "precision": 1 / 3, "recall": 1 / 3})
        self.assertEqual(three["summary"]["keyword"], {"hits": 1, "hit_rate": .5, "precision": 1 / 6, "recall": 1 / 6})
        five = score_cutoff(runs, 5)
        self.assertEqual(five["runs"][0]["methods"]["keyword"], {"ranks": [1, 5], "precision": 2 / 5, "recall": 2 / 3})

    def test_ranking(self):
        self.assertEqual(tokens("kite-s14-12, KITE-S14M-08."), ["kite-s14-12", "kite-s14m-08"])
        keyword = bm25("KITE-S14-12", {"exact": "SKU: KITE-S14-12", "other": "SKU: KITE-S14M-12"})
        self.assertEqual([key for key, _ in keyword], ["exact"])
        combined = rrf([("a", 10), ("b", 4), ("c", 1)], [("b", .2), ("c", .6), ("a", .9)])
        self.assertEqual([key for key, _ in combined], ["b", "a", "c"])
        self.assertAlmostEqual(combined[0][1], 1 / 62 + 1 / 61)

    def test_vector_orders(self):
        self.assertEqual(metric_demo()["order"], {
            "cosine": ["A", "C", "B"],
            "dot": ["B", "A", "C"],
            "euclidean": ["C", "A", "B"],
        })

    def test_embedding_error_keeps_provider_body_out(self):
        transport = httpx.MockTransport(lambda _: httpx.Response(401, text=FIXTURE_KEY))
        with httpx.Client(transport=transport) as client:
            with self.assertRaisesRegex(EmbeddingError, "HTTP 401") as caught:
                OpenRouter(Settings(api_key=FIXTURE_KEY), client).embed(["example"], purpose="test")
        self.assertNotIn(FIXTURE_KEY, str(caught.exception))


class ApplicationTests(unittest.TestCase):
    def test_missing_index_and_input_validation(self):
        with TemporaryDirectory() as empty, TestClient(create_app(Settings(data_path=Path(empty)))) as client:
            self.assertEqual(client.get("/").status_code, 200)
            self.assertEqual(client.get("/static/lab.js").status_code, 200)
            self.assertFalse(client.get("/api/lab").json()["index"]["ready"])
            self.assertEqual(client.post("/api/search", json={"query": "a", "strategy": "headings"}).status_code, 503)
            self.assertEqual(client.post("/api/search", json={"query": " ", "strategy": "fixed"}).status_code, 422)
            self.assertEqual(client.post("/api/search", json={"query": "a", "strategy": "other"}).status_code, 422)
            for invalid_k in (0, 7, 2.5, True):
                self.assertEqual(client.post("/api/search", json={"query": "a", "strategy": "fixed", "k": invalid_k}).status_code, 422)
                self.assertEqual(client.post("/api/evaluate", json={"strategy": "fixed", "k": invalid_k}).status_code, 422)

    def test_persisted_chroma_search_filters_and_evaluation(self):
        with TemporaryDirectory(ignore_cleanup_errors=True) as temp:
            directory = Path(temp)
            subprocess.run([sys.executable, "-B", "-m", "tests.test_lab", "--build", temp], check=True, timeout=60)
            calls = []
            settings = Settings(api_key=FIXTURE_KEY, data_path=directory)
            with TestClient(create_app(settings, fixture_transport(calls.append))) as client:
                info = client.get("/api/lab").json()
                self.assertEqual((info["default_k"], info["max_k"]), (3, 6))
                index = info["index"]
                self.assertTrue(index["ready"])
                self.assertEqual(index["catalog_items"], 50)
                exact_query = {"query": "KITE-S14-12"}
                for strategy in ("fixed", "headings"):
                    response = client.post("/api/search", json={**exact_query, "strategy": strategy})
                    self.assertEqual(response.status_code, 200, response.text)
                    result = response.json()
                    self.assertEqual(result["eligible_items"], 50)
                    self.assertEqual(result["k"], 3)
                    self.assertEqual(result["eligible_chunks"], index["counts"][strategy])
                    self.assertEqual(result["results"]["keyword"][0]["sku"], "KITE-S14-12")
                    self.assertEqual(len(result["results"]["semantic"]), 3)
                    self.assertEqual(len(result["results"]["hybrid"]), 3)
                    self.assertIn("Specifications", result["results"]["keyword"][0]["sections"])
                    row = result["results"]["semantic"][0]
                    a, b = vector(exact_query["query"]), vector(row["passage"])
                    similarity = sum(x * y for x, y in zip(a, b, strict=True)) / (math.hypot(*a) * math.hypot(*b))
                    self.assertAlmostEqual(row["value"], 1 - similarity, places=5)
                self.assertEqual(calls, [["KITE-S14-12"], ["KITE-S14-12"]])
                for k in (1, 6):
                    result = client.post("/api/search", json={**exact_query, "strategy": "headings", "k": k}).json()
                    self.assertEqual(result["k"], k)
                    self.assertEqual(len(result["results"]["semantic"]), k)
                    self.assertEqual(len(result["results"]["hybrid"]), k)

                filters = {"query": "quantized 14B language model", "strategy": "headings", "min_vram": 12, "max_weight": 1.65}
                response = client.post("/api/search", json=filters)
                self.assertEqual(response.status_code, 200, response.text)
                result = response.json()
                self.assertEqual((result["eligible_items"], result["eligible_chunks"]), (2, 6))
                for hits in result["results"].values():
                    self.assertTrue(hits)
                    self.assertTrue(all(row["sku"] in {"KITE-S14-12", "VELA-N14-12"} for row in hits))
                empty = client.post("/api/search", json={**filters, "min_vram": 48}).json()
                self.assertEqual(empty["eligible_items"], 0)
                self.assertTrue(all(not hits for hits in empty["results"].values()))
                self.assertEqual(len(calls), 5)

                for strategy in ("fixed", "headings"):
                    response = client.post("/api/evaluate", json={"strategy": strategy, "k": 6})
                    self.assertEqual(response.status_code, 200, response.text)
                    result = response.json()
                    self.assertEqual(set(result["cutoffs"]), set("123456"))
                    for k, card in result["cutoffs"].items():
                        self.assertEqual(len(card["runs"]), 6)
                        for method, summary in card["summary"].items():
                            rows = [run["methods"][method] for run in card["runs"]]
                            self.assertEqual(summary["hit_rate"], sum(bool(row["ranks"]) for row in rows) / 6)
                            self.assertEqual(summary["precision"], sum(row["precision"] for row in rows) / 6)
                            self.assertEqual(summary["recall"], sum(row["recall"] for row in rows) / 6)
                            self.assertTrue(all(rank <= int(k) for row in rows for rank in row["ranks"]))
                    exact = result["cutoffs"]["3"]["runs"][1]["methods"]["keyword"]
                    self.assertEqual(exact, {"ranks": [1], "precision": 1 / 3, "recall": 1})
                self.assertEqual(len(calls), 17)
                self.assertTrue(all(len(batch) == 1 for batch in calls))

            changed = Settings(model="changed-model", api_key=FIXTURE_KEY, data_path=directory)
            with TestClient(create_app(changed, fixture_transport(calls.append))) as client:
                self.assertIn("model changed", client.get("/api/lab").json()["index"]["message"])
                self.assertEqual(client.post("/api/search", json={**exact_query, "strategy": "fixed"}).status_code, 503)
                self.assertEqual(len(calls), 17)

            manifest_path = directory / MANIFEST
            original = manifest_path.read_text(encoding="utf-8")
            manifest_path.write_text(json.dumps({**json.loads(original), "catalog_fingerprint": "stale"}), encoding="utf-8")
            with TestClient(create_app(settings, fixture_transport(calls.append))) as client:
                self.assertIn("catalog changed", client.get("/api/lab").json()["index"]["message"])
                self.assertEqual(client.post("/api/search", json={**exact_query, "strategy": "headings"}).status_code, 503)
                self.assertEqual(len(calls), 17)
            manifest_path.write_text(original, encoding="utf-8")

            with TestClient(create_app(Settings(data_path=directory))) as client:
                self.assertTrue(client.get("/api/lab").json()["index"]["ready"])
                response = client.post("/api/search", json={**exact_query, "strategy": "fixed"})
                self.assertEqual(response.status_code, 503)
                self.assertIn("OPENROUTER_API_KEY", response.json()["detail"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--build":
        build_fixture(Path(sys.argv[2]))
    else:
        unittest.main()
