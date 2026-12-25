"""Opt-in Bedrock checks for the private classroom. Never log assessed text."""

import os
import re
import time
from functools import lru_cache
from .cloud import step

CUSTOMER = re.compile(r"DH-[0-9]{6}", re.I)


class Stopped(Exception):
    pass


@lru_cache
def client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "bedrock-runtime",
        region_name=os.environ["AWS_REGION"],
        config=Config(
            connect_timeout=4, read_timeout=20, retries={"total_max_attempts": 2}
        ),
    )


def block(text, kind):
    return {"text": {"text": text, "qualifiers": [kind]}}


class Checks:
    def __init__(self, rid):
        self.rid = rid
        self.events = []

    def decision(self, stage, action, reason, started):
        elapsed = round(1000 * (time.monotonic() - started))
        self.events.append(dict(stage=stage, action=action, reason=reason, ms=elapsed))
        step(self.rid, "guardrail", f"{stage}: {action} | {reason} ({elapsed} ms)")
        if action in ("Blocked", "Unavailable"):
            raise Stopped()

    def inspect(self, stage, text, question=None, evidence=None):
        started = time.monotonic()
        output = stage == "Answer"
        masked = CUSTOMER.sub("[CUSTOMER_ID]", text)
        if masked != text and stage != "Question":
            self.decision(stage, "Blocked", "Customer ID detected", started)
        content = [block(masked, "guard_content")]
        if evidence:
            content = [
                block(evidence, "grounding_source"),
                block(question, "query"),
            ] + content
        try:
            response = client().apply_guardrail(
                guardrailIdentifier=os.environ["COPILOT_GUARDRAIL_ID"],
                guardrailVersion="DRAFT",
                source="OUTPUT" if output else "INPUT",
                content=content,
            )
            action = response["action"]
            reasons = set()
            grounding = None
            for a in response.get("assessments", []):
                if a.get("wordPolicy"):
                    reasons.add("Restricted phrase")
                if a.get("sensitiveInformationPolicy"):
                    reasons.add("Sensitive information")
                if a.get("contentPolicy"):
                    reasons.add("Prompt attack")
                for f in a.get("contextualGroundingPolicy", {}).get("filters", []):
                    if f.get("type") == "GROUNDING":
                        grounding = f.get("score")
                        if f.get("action") == "BLOCKED":
                            reasons.add("Insufficient grounding")
        except Exception as exc:
            step(self.rid, "guardrail_error", type(exc).__name__)
            self.decision(
                stage,
                "Unavailable",
                "Bedrock check failed. Processing stopped.",
                started,
            )
        if action != "NONE":
            self.decision(
                stage,
                "Blocked",
                ", ".join(sorted(reasons)) or "Bedrock policy intervention",
                started,
            )
        note = "Bedrock allowed"
        if grounding is not None:
            note += f" · grounding {grounding:.0%}"
        if text != masked:
            note = "Customer ID masked before external calls"
        self.decision(stage, "Masked" if text != masked else "Allowed", note, started)
        return masked

    def context(self, rows):
        # Keep passages intact. Check all candidates before any external re-ranking.
        batch = []
        for row in rows:
            if batch and sum(map(len, batch)) + len(row["text"]) > 15000:
                self.inspect("Evidence", "\n\n".join(batch))
                batch = []
            batch.append(row["text"])
        if batch:
            self.inspect("Evidence", "\n\n".join(batch))
