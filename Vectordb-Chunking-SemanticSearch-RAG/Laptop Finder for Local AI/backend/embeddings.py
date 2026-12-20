"""Use OpenRouter only to produce vectors. Chroma receives those vectors directly."""

import logging
import math

import httpx

from .config import Settings


ENDPOINT = "https://openrouter.ai/api/v1/embeddings"
logger = logging.getLogger(__name__)


class EmbeddingError(RuntimeError):
    pass


class MissingKey(EmbeddingError):
    pass


class OpenRouter:
    def __init__(self, settings: Settings, client: httpx.Client):
        self.settings = settings
        self.client = client

    def embed(self, texts: list[str], *, purpose: str) -> list[list[float]]:
        if not self.settings.api_key:
            raise MissingKey("Set OPENROUTER_API_KEY in backend/.env and restart the app.")

        logger.info("Embedding %s | model=%s inputs=%d", purpose, self.settings.model, len(texts))
        try:
            response = self.client.post(
                ENDPOINT,
                headers={"Authorization": f"Bearer {self.settings.api_key}"},
                json={"model": self.settings.model, "input": texts, "encoding_format": "float"},
            )
        except httpx.RequestError:
            raise EmbeddingError("Could not reach OpenRouter. Check the network and try again.") from None
        if not response.is_success:
            code = response.status_code
            hint = {
                401: " Check the API key in backend/.env.",
                402: " Check your OpenRouter balance.",
                429: " Wait briefly and try again.",
            }.get(code, "")
            raise EmbeddingError(f"OpenRouter returned HTTP {code}.{hint}")

        try:
            rows = sorted(response.json()["data"], key=lambda row: row["index"])
            if [row["index"] for row in rows] != list(range(len(texts))):
                raise ValueError
            vectors = [[float(value) for value in row["embedding"]] for row in rows]
            dimensions = {len(vector) for vector in vectors}
            if (
                len(dimensions) != 1 or 0 in dimensions
                or any(not all(map(math.isfinite, vector)) or not any(vector) for vector in vectors)
            ):
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            raise EmbeddingError("OpenRouter returned an invalid embedding response.") from None
        return vectors
