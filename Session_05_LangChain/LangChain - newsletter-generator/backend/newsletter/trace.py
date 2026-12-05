import asyncio
import json
import logging
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

logger = logging.getLogger("newsletter.trace")
logger.setLevel(logging.INFO)
handler = logging.StreamHandler()
handler.setFormatter(logging.Formatter("%(message)s"))
logger.addHandler(handler)
logger.propagate = False


class RunError(Exception):
    def __init__(self, code, message, *, article_id=None, attempt=None, issues=None, **diagnostics):
        super().__init__(message)
        self.code = code
        self.article_id = article_id
        self.attempt = attempt
        self.issues = issues
        self.diagnostics = diagnostics


class RunTrace:
    def __init__(self):
        self.request_id = str(uuid4())
        self.started = perf_counter()
        self.events = asyncio.Queue()

    def emit(self, stage, status, message, *, article_id=None, attempt=None, verdict=None, code=None,
             model=None, model_attempt=None, upstream_status=None, failed_stage=None, **payload):
        metadata = {
            "request_id": self.request_id,
            "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
            "elapsed_ms": round((perf_counter() - self.started) * 1000),
            "stage": stage,
            "status": status,
        }
        for name, value in (("article_id", article_id), ("attempt", attempt), ("verdict", verdict), ("code", code),
                            ("model", model), ("model_attempt", model_attempt), ("upstream_status", upstream_status),
                            ("failed_stage", failed_stage)):
            if value is not None:
                metadata[name] = value
        # Log only trace metadata. Result, issue text and prompt-derived fields stay out of logs.
        logger.info(json.dumps(metadata))
        self.events.put_nowait({**metadata, "message": message, **payload})
