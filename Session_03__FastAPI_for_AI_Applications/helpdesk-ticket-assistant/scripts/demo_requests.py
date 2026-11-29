"""Run the synthetic triage/reply demo using .env, without asking for credentials."""

import json
import os
from pathlib import Path

import httpx
from dotenv import dotenv_values

from app.schemas import DEMO_TICKET

ROOT = Path(__file__).resolve().parents[1]


def main():
    key = os.environ.get("GATEWAY_API_KEY") or dotenv_values(ROOT / ".env").get("GATEWAY_API_KEY")
    if not key or not key.strip() or key.startswith("replace-"):
        raise SystemExit(
            "Set GATEWAY_API_KEY in the project's .env, save it, and run this demo again."
        )
    base = os.environ.get("HELPDESK_BASE_URL", "http://127.0.0.1:8000")
    try:
        with httpx.Client(base_url=base, timeout=40) as client:
            health = client.get("/health")
            health.raise_for_status()
            print("Active server mode:", health.json()["mode"])
            headers = {"Authorization": f"Bearer {key}"}
            triage_response = client.post(
                "/tickets/triage", json={"text": DEMO_TICKET}, headers=headers
            )
            triage_response.raise_for_status()
            triage = triage_response.json()
            print("Triage:")
            print(json.dumps(triage, indent=2))
            reply_response = client.post(
                "/tickets/reply", json={"text": DEMO_TICKET, "triage": triage}, headers=headers
            )
            reply_response.raise_for_status()
            print("Reply draft:")
            print(json.dumps(reply_response.json(), indent=2))
    except httpx.HTTPStatusError as exc:
        raise SystemExit(
            f"API returned HTTP {exc.response.status_code}. Check .env and the running server."
        ) from None
    except httpx.RequestError:
        raise SystemExit("Cannot reach FastAPI. Start Uvicorn, then run this demo again.") from None


if __name__ == "__main__":
    main()
