import unittest
from unittest.mock import patch
from copilot import index
from copilot.pipeline import Query


class RankingTest(unittest.TestCase):
    def test_optional_second_stage(self):
        rows = [
            dict(id=str(i), text="test", source="jira", project="x") for i in range(24)
        ]

        def reverse(query, items, eligible):
            self.assertEqual(len(items), 20)
            return list(reversed(items))

        with (
            patch.object(index, "snapshot", return_value=rows),
            patch.object(index, "embeddings"),
            patch.object(index.vectors, "nearest", return_value=rows[:20]),
            patch.object(index.scoring, "rank", side_effect=reverse) as scorer,
        ):
            q = Query(question="same", strategy="semantic", top_k=1)
            self.assertFalse(q.rerank)
            self.assertEqual(index.retrieve(q.question, q.strategy, 1)[2], ["0"])
            scorer.assert_not_called()
            hits, trace, ids = index.retrieve(q.question, q.strategy, 1, rerank=True)
            self.assertEqual(ids, ["19"])
            self.assertEqual(hits, [rows[19]])
            self.assertEqual(trace["vector"][0]["id"], "0")
            self.assertEqual(trace["reranked"][0]["id"], "19")
