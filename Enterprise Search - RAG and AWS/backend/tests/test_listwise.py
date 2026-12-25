import unittest
from unittest.mock import patch
from copilot import rerank


class ListwiseTest(unittest.TestCase):
    @patch.object(rerank.c, "PROVIDER", "openrouter")
    @patch("copilot.models.credentials", return_value={"api_key": "fixture"})
    @patch.object(rerank.httpx, "post")
    def test_order_validation_and_usage(self, post, _):
        docs = {i: dict(id=i, title=i, text=i, source="jira") for i in ("a", "b")}

        def score(order):
            post.return_value.json.return_value = {
                "usage": {"total_tokens": 120, "cost": 0.00001},
                "choices": [{"message": {"content": '{"order":' + order + "}"}}],
            }
            return rerank.listwise("test", list(docs.values()), docs, usage)

        usage = {}
        result = score("[2,1]")
        self.assertEqual([r["id"] for r in result], ["b", "a"])
        self.assertEqual(usage, dict(tokens=120, cost=0.00001, candidates=2))
        for order in ("[1,1]", "[1]", "[1,3]", "[true,2]"):
            with self.assertRaises(ValueError):
                score(order)

    @patch.object(rerank.c, "PROVIDER", "mock")
    @patch.object(rerank.httpx, "post")
    def test_offline(self, post):
        with self.assertRaises(ValueError):
            rerank.listwise("test", [], {}, {})
        post.assert_not_called()
