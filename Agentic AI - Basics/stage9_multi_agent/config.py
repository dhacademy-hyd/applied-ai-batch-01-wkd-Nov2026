"""Loads environment variables from the project's .env file."""

import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))


def get_openrouter_api_key():
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError(
            "OPENROUTER_API_KEY is not set. Copy .env.example to .env and add your key."
        )
    return key


def get_openrouter_api_key_optional():
    """Return the key if configured, otherwise None (used for offline fallbacks)."""
    return os.getenv("OPENROUTER_API_KEY") or None


def get_openrouter_model():
    return os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini")
