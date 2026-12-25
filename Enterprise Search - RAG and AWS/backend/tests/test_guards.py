import os
import unittest
from unittest.mock import patch
from copilot import api, guardrails
from copilot.pipeline import Query


@patch.dict(os.environ, COPILOT_GUARDRAIL_ID="fixture")
@patch("copilot.guardrails.client")
class GuardTests(unittest.TestCase):
    def test_input_and_failure_stop_before_retrieval(self, client):
        client.return_value.apply_guardrail.side_effect = [
            dict(action="GUARDRAIL_INTERVENED"),
            TimeoutError(),
        ]
        with patch.object(api, "run") as runner:
            for expected in ("Blocked", "Unavailable"):
                result = api.query(Query(question="test", guardrails=True))
                self.assertEqual(result["guardrails"][0]["action"], expected)
                self.assertEqual(result["chunks"], [])
            runner.assert_not_called()

    def test_output_withheld(self, client):
        client.return_value.apply_guardrail.side_effect = [
            dict(action="NONE"),
            dict(action="GUARDRAIL_INTERVENED"),
        ]
        with (
            patch.object(
                api,
                "run",
                return_value=dict(
                    answer="hidden", status="answered", ordered_context=["source"]
                ),
            ),
            patch.object(api.evaluations, "register") as register,
        ):
            result = api.query(Query(question="test", guardrails=True))
            self.assertNotIn("hidden", str(result))
            self.assertEqual(result["guardrails"][-1]["stage"], "Answer")
            register.assert_not_called()

    def test_masking(self, client):
        client.return_value.apply_guardrail.return_value = dict(action="NONE")
        value = guardrails.Checks(None).inspect("Question", "Customer DH-123456")
        self.assertNotIn("DH-123456", str(client.mock_calls))
        self.assertEqual(value, "Customer [CUSTOMER_ID]")

    def test_unsafe_evidence(self, client):
        client.return_value.apply_guardrail.return_value = dict(
            action="GUARDRAIL_INTERVENED"
        )
        with self.assertRaises(guardrails.Stopped):
            guardrails.Checks(None).context([dict(text="test")])
