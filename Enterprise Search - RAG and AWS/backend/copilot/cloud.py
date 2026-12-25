"""Read secrets on the host and emit allowlisted metrics only."""

import os
import json
import time
import logging
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache


def configure():
    secret = os.getenv("COPILOT_OPENROUTER_SECRET")
    if not secret:
        return
    import boto3

    client = boto3.client("secretsmanager", region_name=os.environ["AWS_REGION"])
    try:
        raw = client.get_secret_value(SecretId=secret)["SecretString"]
    except client.exceptions.ResourceNotFoundException:
        raw = "{}"
    key = json.loads(raw).get("OPENROUTER_API_KEY", "").strip()
    os.environ["COPILOT_PROVIDER"] = "openrouter" if key else "mock"
    os.environ["OPENROUTER_API_KEY"] = key


pool = ThreadPoolExecutor(max_workers=1)


@lru_cache
def logger(group):
    import boto3

    client = boto3.client("logs", region_name=os.environ["AWS_REGION"])
    try:
        client.create_log_stream(logGroupName=group, logStreamName="queries")
    except client.exceptions.ResourceAlreadyExistsException:
        pass
    return client


def publish(group, event, timestamp):
    try:
        logger(group).put_log_events(
            logGroupName=group,
            logStreamName="queries",
            logEvents=[dict(timestamp=timestamp, message=json.dumps(event))],
        )
    except Exception as exc:
        logging.warning("CloudWatch delivery failed %s", type(exc).__name__)


def step(rid, stage, message, **fields):
    """Keep the human-readable part first in the CloudWatch event list."""
    group = os.getenv("COPILOT_LOG_GROUP")
    if rid and group:
        event = dict(
            message=f"[{rid[:8]}] {message}", request_id=rid, stage=stage, **fields
        )
        pool.submit(publish, group, event, int(time.time() * 1000))


def record(result):
    group = os.getenv("COPILOT_LOG_GROUP")
    if group:
        event = {
            k: result.get(k)
            for k in (
                "provider",
                "mode",
                "strategy",
                "rerank",
                "ranker",
                "rank_usage",
                "store",
                "top_k",
                "timings_ms",
                "status",
            )
        }
        event["chunks"] = len(result.get("selected", []))
        step(
            result["request_id"],
            "response",
            f"Response ready for UI: {result['status']}, {event['chunks']} chunks, {len(result['citations'])} cited",
            **event,
        )
