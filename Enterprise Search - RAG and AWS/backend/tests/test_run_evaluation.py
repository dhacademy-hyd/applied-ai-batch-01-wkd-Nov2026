"""Check run identity, eligibility and retries without a live model."""

import time
import unittest
from unittest.mock import patch, AsyncMock

from fastapi.testclient import TestClient
from copilot import config as c, api
from copilot.pipeline import assemble
from copilot.lesson import OPENING_QUESTION
from copilot.index import chunks
from copilot.run_evaluation import EvaluationStore, prepare


def example(**changes):
    q = c.questions()[0]
    docs = list(chunks(c.documents()))
    rows = [next(d for d in docs if d["doc_id"] == i) for i in q["expected_doc_ids"]]
    rows += [rows[-1]] * 3
    return dict(
        dict(
            request_id="example",
            question=OPENING_QUESTION,
            mode="rag",
            provider="openrouter",
            status="answered",
            error=None,
            chunks=rows,
            answer="A saved claim [E2]",
            ordered_context=assemble(rows),
            top_k=6,
        ),
        **changes,
    )


class EvaluationTests(unittest.TestCase):
    def setUp(self):
        self.store = EvaluationStore(limit=2)
        self.addCleanup(self.store.worker.shutdown)
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)
        substitute = patch.object(api, "evaluations", self.store)
        substitute.start()
        self.addCleanup(substitute.stop)

    def test_metric_selection(self):
        self.assertEqual(
            prepare(example(question="New question")).report["available"],
            ["faithfulness", "answer_relevancy"],
        )
        search = prepare(example(mode="search", answer="", ordered_context=[]))
        self.assertEqual(
            search.report["available"], ["context_recall", "context_precision"]
        )
        self.assertEqual(len(search.sample["retrieved_contexts"]), 6)
        bare = prepare(example(mode="llm", chunks=[], ordered_context=[]))
        self.assertEqual(
            bare.report["available"], ["answer_relevancy", "answer_correctness"]
        )
        self.assertFalse(bare.report["scores"])
        missing = next(
            q for q in c.questions() if q["question_type"] == "info_not_found"
        )
        abstain = prepare(example(question=missing["question"], status="insufficient"))
        self.assertEqual(abstain.report["scores"], {"abstention": 1})
        self.assertIsNone(abstain.sample["reference"])
        self.assertEqual(
            prepare(example(error={"stage": "generation"}, answer="")).report[
                "available"
            ],
            ["context_recall", "context_precision"],
        )
        self.assertEqual(
            prepare(example(chunks=[], ordered_context=[])).report["available"],
            ["answer_relevancy", "answer_correctness"],
        )

    def test_offline_and_expiry(self):
        with patch("copilot.run_evaluation.judges") as judges:
            for key in ("first", "next", "last"):
                self.store.register(example(request_id=key, provider="mock"))
            url = "/api/evaluations/"
            self.assertEqual(self.client.post(url + "first").status_code, 404)
            self.assertEqual(self.client.get(url + "unknown").status_code, 404)
            self.assertEqual(
                self.client.post(url + "last").json()["state"], "unavailable"
            )
            judges.assert_not_called()

    def test_saved_run_partial_failure_and_retry(self):
        run = example()
        url = "/api/evaluations/example"

        def wait():
            for _ in range(300):
                r = self.client.get(url).json()
                if r["state"] not in ("queued", "running"):
                    return r
                time.sleep(0.02)
            self.fail("judge timed out")

        with patch.object(api, "run", return_value=run) as generate:
            r = self.client.post(
                "/api/query", json={"question": OPENING_QUESTION}
            ).json()
            ev = r["evaluation"]
            self.assertEqual(
                ev["scores"], {"precision_at_k": 0.5, "recall_at_k": 1.0, "hit_rate": 1}
            )
            self.assertEqual(len(ev["available"]), 5)
            judges = {name: AsyncMock() for name in ev["available"]}
            for m in judges.values():
                m.single_turn_ascore.return_value = 0.75
                m.details = []
            judges["answer_relevancy"].single_turn_ascore.side_effect = [
                float("nan"),
                0.0,
            ]
            with patch("copilot.run_evaluation.judges", return_value=judges):
                self.client.post(url, json={"answer": "must be ignored"})
                self.client.post(url)
                r = wait()
                self.assertEqual(r["state"], "partial")
                self.assertEqual(list(r["errors"]), ["answer_relevancy"])
                self.client.post(url + "?retry=true")
                r = wait()
                self.assertEqual(r["state"], "complete")
                self.assertEqual(r["scores"]["answer_relevancy"], 0)
                self.assertEqual(self.client.post(url).json()["state"], "complete")
                for key, m in judges.items():
                    self.assertEqual(
                        m.single_turn_ascore.await_count,
                        2 if key == "answer_relevancy" else 1,
                    )
                    sample = m.single_turn_ascore.await_args.args[0]
                    self.assertEqual(sample.response, run["answer"])
                    self.assertEqual(sample.retrieved_contexts, run["ordered_context"])
            generate.assert_called_once()
