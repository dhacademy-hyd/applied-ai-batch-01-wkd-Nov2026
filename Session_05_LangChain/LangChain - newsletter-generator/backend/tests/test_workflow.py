import json
import unittest
from dataclasses import replace
from functools import partial
from unittest.mock import patch

from fastapi.testclient import TestClient
from langchain_core.runnables import RunnableLambda

from newsletter import api, demo
from newsletter.articles import ArticleError, BlockedDestination, checked_url, extract_article
from newsletter.chains import build_chains
from newsletter.models import Review


URLS = [f"https://newsletter.example/articles/{slug}" for slug in demo.SLUGS]


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(api.app)
        self.addCleanup(self.client.close)
        mode = patch.object(api, "MODE", "demo")
        mode.start()
        self.addCleanup(mode.stop)

    def events(self, urls=URLS):
        response = self.client.post("/api/newsletter", json={"urls": urls})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "application/x-ndjson")
        events = [json.loads(line) for line in response.text.splitlines()]
        self.assertEqual({event["request_id"] for event in events}, {response.headers["x-request-id"]})
        return events

    def test_parallel_batch_then_verified_revision(self):
        events = self.events()
        summaries = [event for event in events if event["stage"] == "summary"]
        self.assertEqual([event["status"] for event in summaries], ["started"] * 4 + ["finished"] * 4)
        self.assertEqual([event["article_id"] for event in summaries[4:]], ["A2", "A4", "A1", "A3"])
        self.assertLess(summaries[3]["elapsed_ms"], summaries[4]["elapsed_ms"])
        writer = next(event for event in events if event["stage"] == "writer")
        self.assertGreater(events.index(writer), events.index(summaries[-1]))
        reviews = [event for event in events if "verdict" in event]
        self.assertEqual([(event["attempt"], event["verdict"]) for event in reviews], [(1, "revise"), (2, "pass")])
        self.assertTrue(all("newsletter" not in event for event in events[:-1]))
        self.assertEqual(events[-1]["status"], "approved")
        newsletter = events[-1]["newsletter"]
        self.assertEqual([section["source_ids"] for section in newsletter["sections"]], [["A1"], ["A2"], ["A3"], ["A4"]])
        self.assertIn("plans", newsletter["sections"][0]["body"])
        for source in newsletter["sources"]:
            self.assertEqual(self.client.get(source["url"]).status_code, 200)

    def test_review_failure_stops_after_two_revisions(self):
        async def keep_revising(_):
            return Review.model_validate({"verdict": "revise", "issues": [{"detail": "Clarify the date.", "source_ids": ["A1"]}]})

        fetch = partial(demo.fetch_demo_article, fixture_base="http://testserver/demo/articles")
        chains = replace(demo.build_demo_chains(), evaluator=RunnableLambda(keep_revising))
        with patch.object(api, "workflow_dependencies", return_value=(fetch, chains)):
            events = self.events()
        self.assertEqual([event["attempt"] for event in events if event.get("verdict") == "revise"], [1, 2, 3])
        self.assertEqual(events[-1]["code"], "review_failed")
        self.assertEqual(events[-1]["issues"][0]["source_ids"], ["A1"])
        self.assertTrue(all("newsletter" not in event for event in events))

    def test_malformed_review_retries_same_revised_draft(self):
        inputs = []

        async def evaluator(prompt):
            inputs.append(demo.prompt_data(prompt))
            if len(inputs) == 2:
                return '{"verdict":"pass"'
            if len(inputs) == 3:
                self.assertIn("previous response failed validation", prompt.to_messages()[0].content)
            return await demo.demo_evaluator(prompt)

        chains = build_chains(RunnableLambda(demo.demo_summary), RunnableLambda(demo.demo_writer), RunnableLambda(evaluator),
                              model_ids={"evaluator": "example/reviewer"})
        fetch = partial(demo.fetch_demo_article, fixture_base="http://testserver/demo/articles")
        with patch.object(api, "workflow_dependencies", return_value=(fetch, chains)):
            events = self.events()
        self.assertEqual(len(inputs), 3)
        self.assertEqual(inputs[1], inputs[2])
        retry = next(event for event in events if event["status"] == "retrying")
        self.assertEqual((retry["attempt"], retry["code"], retry["model"]), (2, "invalid_json", "example/reviewer"))
        self.assertEqual((events[-1]["status"], events[-1]["attempt"]), ("approved", 2))

    def test_second_review_failure_identifies_stage_and_keeps_feedback(self):
        calls = 0

        async def evaluator(prompt):
            nonlocal calls
            calls += 1
            if calls == 1:
                return await demo.demo_evaluator(prompt)
            return '{"verdict":"revise","issues":[]}'

        chains = build_chains(RunnableLambda(demo.demo_summary), RunnableLambda(demo.demo_writer), RunnableLambda(evaluator),
                              model_ids={"evaluator": "example/reviewer"})
        fetch = partial(demo.fetch_demo_article, fixture_base="http://testserver/demo/articles")
        with patch.object(api, "workflow_dependencies", return_value=(fetch, chains)):
            events = self.events()
        self.assertEqual(calls, 3)
        terminal = events[-1]
        self.assertEqual((terminal["failed_stage"], terminal["attempt"], terminal["model_attempt"], terminal["code"]),
                         ("evaluator", 2, 2, "invalid_schema"))
        self.assertEqual(terminal["model"], "example/reviewer")
        self.assertTrue(any(event.get("verdict") == "revise" and event["issues"] for event in events))
        self.assertTrue(all("newsletter" not in event for event in events))

    def test_input_failure_identifies_source_and_stops(self):
        events = self.events([URLS[0], "https://example.org/wrong", *URLS[2:]])
        self.assertEqual(events[-1]["code"], "article_fetch_failed")
        self.assertEqual(events[-1]["article_id"], "A2")
        self.assertFalse(any(event["stage"] in {"summary", "writer", "evaluator"} for event in events))

    def test_wrong_request_shape_has_streamed_failure(self):
        self.assertEqual(self.events(URLS[:3])[-1]["code"], "invalid_request")


class ArticleChecks(unittest.TestCase):
    def test_public_url_validation(self):
        self.assertEqual(str(checked_url("https://example.org/story#section")), "https://example.org/story")
        for url in ("http://127.0.0.1/", "http://127.1/", "http://[::1]/", "http://[::ffff:127.0.0.1]/", "http://[ff02::1]/"):
            with self.subTest(url=url), self.assertRaises(BlockedDestination):
                checked_url(url)
        for url in ("ftp://example.org/article", "https://user@example.org/article", "file:///notes"):
            with self.subTest(url=url), self.assertRaises(ArticleError):
                checked_url(url)

    def test_empty_article_is_reported(self):
        with self.assertRaisesRegex(ArticleError, "No usable article text"):
            extract_article("A1", URLS[0], "<html><nav>menu</nav><article><p>Short.</p></article></html>")
