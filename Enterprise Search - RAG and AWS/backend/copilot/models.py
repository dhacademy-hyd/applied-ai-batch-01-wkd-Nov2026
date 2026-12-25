import hashlib
import math
import os
import re

from langchain_core.embeddings import Embeddings
from langchain_openai import ChatOpenAI, OpenAIEmbeddings

from . import config as c


def tokens(text):
    return re.findall(r"[\w]+", text.casefold())


class TestEmbeddings(Embeddings):
    """Deterministic lexical vectors for wiring tests. No external calls."""

    def embed_query(self, text):
        vector = [0.0] * 384
        for word in tokens(text):
            index = int.from_bytes(
                hashlib.sha256(word.encode()).digest()[:4], "little"
            ) % len(vector)
            vector[index] += 1
        norm = math.sqrt(sum(x * x for x in vector)) or 1
        return [x / norm for x in vector]

    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]


def credentials():
    key = os.getenv("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError(
            "Set OPENROUTER_API_KEY in backend/.env or select the mock provider."
        )
    return dict(api_key=key, base_url=c.BASE_URL, timeout=60, max_retries=2)


def embeddings():
    if c.PROVIDER == "mock":
        return TestEmbeddings()
    return OpenAIEmbeddings(
        model=c.EMBED, check_embedding_ctx_length=False, chunk_size=32, **credentials()
    )


def chat(model):
    return ChatOpenAI(model=model, temperature=0, max_tokens=1800, **credentials())
