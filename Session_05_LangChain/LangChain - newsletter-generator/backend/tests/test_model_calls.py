import asyncio
import unittest
from unittest.mock import patch

import httpx
from langchain_core.runnables import RunnableLambda
from openai import RateLimitError

from newsletter.model_calls import ModelCallError, invoke_model
from newsletter.openrouter_models import configured_model_ids


class ModelSettingsTests(unittest.TestCase):
    def test_each_stage_can_override_the_shared_default(self):
        settings = {
            "OPENROUTER_MODEL": "example/shared",
            "OPENROUTER_SUMMARIZER_MODEL": "example/summary",
            "OPENROUTER_WRITER_MODEL": " ",
            "OPENROUTER_EVALUATOR_MODEL": "example/review",
        }
        self.assertEqual(configured_model_ids(settings), {
            "summary": "example/summary", "writer": "example/shared", "evaluator": "example/review",
        })
        self.assertEqual(set(configured_model_ids({"OPENROUTER_MODEL": "example/shared"}).values()), {"example/shared"})


class ModelCallTests(unittest.IsolatedAsyncioTestCase):
    async def test_hung_model_call_has_wall_clock_deadline(self):
        async def slow(_):
            await asyncio.sleep(30)

        with patch("newsletter.model_calls.MODEL_TIMEOUT_SECONDS", 0.01), self.assertRaises(ModelCallError) as failure:
            await invoke_model(RunnableLambda(slow), {})
        self.assertEqual(failure.exception.code, "model_timeout")

    async def test_rate_limit_exposes_status_without_provider_body(self):
        async def limited(_):
            response = httpx.Response(429, request=httpx.Request("POST", "https://openrouter.ai"))
            raise RateLimitError("private provider payload", response=response, body={})

        with self.assertRaises(ModelCallError) as failure:
            await invoke_model(RunnableLambda(limited), {})
        self.assertEqual((failure.exception.code, failure.exception.upstream_status), ("rate_limited", 429))
        self.assertNotIn("private provider payload", str(failure.exception))
