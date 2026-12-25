"""Regression checks on real corpus records and isolated provider transports."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from copilot import config as c, models
from copilot.evaluate import configure_cli_loop, document_metrics, grade, judges
from copilot.index import vectors, ingest, snapshot
from copilot.pipeline import Query, run


def setUpModule():
    configure_cli_loop()


class IndexTests(unittest.TestCase):
    def test_replace_remove_and_retry(self):
        docs = c.documents()[:2]
        # A shortened copy of a real document exercises a version update.
        revised = [{**docs[0], "text": docs[0]["text"].split("\n\n")[0]}]
        c.RUNTIME.mkdir(exist_ok=True, parents=True)
        with tempfile.TemporaryDirectory(
            dir=c.RUNTIME, ignore_cleanup_errors=True
        ) as tmp:
            with (
                patch.object(c, "INDEX", Path(tmp)),
                patch.object(c, "PROVIDER", "mock"),
            ):
                with patch.object(c, "documents", return_value=docs):
                    first = ingest()
                    originals = {r["id"] for r in snapshot()}
                    self.assertEqual(first["embedded"], len(originals))
                with patch.object(c, "documents", return_value=revised):
                    with patch(
                        "copilot.index.embeddings",
                        side_effect=RuntimeError("controlled interruption"),
                    ):
                        with self.assertRaises(RuntimeError):
                            ingest()
                    with self.assertRaises(RuntimeError):
                        snapshot()
                    updated = ingest()
                    active = {r["id"] for r in snapshot()}
                    self.assertEqual(vectors.existing(), active)
                    self.assertEqual(
                        set(c.read_json(Path(tmp) / "bm25.json")["postings"]), active
                    )
                    self.assertEqual(updated["removed"], len(originals - active))
                    self.assertGreater(updated["removed"], 0)
                    self.assertEqual(ingest()["embedded"], 0)

    def test_document_cutoff(self):
        doc1, doc2 = [r["doc_id"] for r in c.documents()[:2]]
        ids, scores = document_metrics([doc1, doc1, doc2], [doc2], 3)
        self.assertEqual(ids, [doc1, doc2])
        self.assertEqual(scores, dict(hit_rate=1, precision_at_k=1 / 3, recall_at_k=1))
        self.assertEqual(document_metrics(ids, [], 3)[1], {})


class ProviderTests(unittest.TestCase):
    def test_langchain_and_ragas_http_contracts(self):
        from ragas import SingleTurnSample
        from copilot.index import chunks
        from copilot.lesson import CONTROLLED_IDS, OPENING_QUESTION

        by_id = {r["id"]: r for r in chunks(c.documents())}
        reduced = [by_id[i] for i in CONTROLLED_IDS[:-1]]
        gold = c.questions()[0]["gold_answer"]
        unsupported = next(
            f
            for f in c.questions()[0]["answer_facts"]
            if f.startswith("Privately, Sales")
        )
        calls = []

        def respond(request):
            self.assertEqual(request.url.host, "openrouter.ai")
            msg = json.loads(request.content)
            calls.append(request.url.path)
            if request.url.path.endswith("/embeddings"):
                self.assertEqual(msg["model"], c.EMBED)
                self.assertIsInstance(msg["input"][0], str)
                return httpx.Response(
                    200,
                    json={
                        "model": c.EMBED,
                        "object": "list",
                        "data": [
                            {"index": i, "object": "embedding", "embedding": [0.5, 0.5]}
                            for i in range(len(msg["input"]))
                        ],
                        "usage": {"prompt_tokens": 1, "total_tokens": 1},
                    },
                )
            prompt = msg["messages"][-1]["content"]
            if "classify if the sentence can be attributed" in prompt:
                self.assertIn(gold.split('"')[0].strip(), prompt)
                result = {
                    "classifications": [
                        {
                            "statement": unsupported,
                            "reason": "Withheld approval passage.",
                            "attributed": 0,
                        }
                    ]
                }
            elif "verify if the context was useful" in prompt:
                result = {"verdict": 1, "reason": "Relevant context."}
            elif "Generate a question for the given answer" in prompt:
                result = {"question": OPENING_QUESTION, "noncommittal": 0}
            elif "Given a ground truth and an answer statements" in prompt:
                result = {
                    "TP": [{"statement": unsupported, "reason": "Matches reference."}],
                    "FP": [],
                    "FN": [],
                }
            elif "Break down each sentence" in prompt:
                result = {"statements": [unsupported]}
            elif "judge the faithfulness" in prompt:
                result = {
                    "statements": [
                        {
                            "statement": unsupported,
                            "reason": "No private distribution permission in the reduced context.",
                            "verdict": 0,
                        }
                    ]
                }
            else:
                self.assertEqual(msg["response_format"], {"type": "json_object"})
                self.assertIn(OPENING_QUESTION, prompt)
                result = {
                    "status": "partial",
                    "claims": [
                        {
                            "text": reduced[0]["text"].splitlines()[-1],
                            "sources": ["E1"],
                        },
                        {
                            "text": "Private sharing permission is missing.",
                            "sources": [],
                        },
                    ],
                }
            return httpx.Response(
                200,
                json={
                    "id": "test",
                    "object": "chat.completion",
                    "created": 0,
                    "model": msg["model"],
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": json.dumps(result),
                            },
                        }
                    ],
                },
            )

        transport = httpx.MockTransport(respond)

        async def exercise():
            async with httpx.AsyncClient(transport=transport) as async_client:
                with (
                    httpx.Client(transport=transport) as client,
                    patch.object(c, "PROVIDER", "openrouter"),
                ):
                    kwargs = dict(
                        api_key="test-only",
                        base_url=c.BASE_URL,
                        max_retries=0,
                        http_client=client,
                        http_async_client=async_client,
                    )
                    with patch.object(models, "credentials", return_value=kwargs):
                        self.assertEqual(
                            models.embeddings().embed_query(OPENING_QUESTION),
                            [0.5, 0.5],
                        )
                        trace = run(
                            Query(question=OPENING_QUESTION), controlled_rows=reduced
                        )
                        self.assertIsNone(trace["error"])
                        self.assertEqual(trace["citations"], [reduced[0]["id"]])
                        sample = SingleTurnSample(
                            user_input=OPENING_QUESTION,
                            response=unsupported,
                            reference=gold,
                            retrieved_contexts=trace["ordered_context"],
                        )
                        row = dict(scores={}, errors=[])
                        metrics = judges(full=True)
                        await grade(sample, metrics, row)
                        self.assertEqual(row["errors"], [])
                        for name in ("faithfulness", "context_recall"):
                            self.assertEqual(row["scores"][name], 0.0)
                        for name in (
                            "context_precision",
                            "answer_correctness",
                            "answer_relevancy",
                        ):
                            self.assertAlmostEqual(row["scores"][name], 1.0)
                        self.assertEqual(
                            metrics["faithfulness"].details[0]["verdict"], 0
                        )
                        self.assertEqual(
                            len(metrics["context_precision"].details), len(reduced)
                        )
                        self.assertEqual(len(metrics["answer_relevancy"].details), 3)
                        self.assertTrue(metrics["answer_correctness"].details["TP"])

        asyncio.run(exercise())
        self.assertEqual(calls.count("/api/v1/embeddings"), 5)
        self.assertEqual(calls.count("/api/v1/chat/completions"), 10 + len(reduced))


if __name__ == "__main__":
    unittest.main()
