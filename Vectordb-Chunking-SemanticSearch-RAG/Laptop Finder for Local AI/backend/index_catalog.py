"""Build both persistent collections with: python -m backend.index_catalog"""

from collections.abc import Callable
import json
import logging
from uuid import uuid4

import chromadb
import httpx

from .catalog import catalog_fingerprint, fixed_chunks, heading_chunks, load_catalog
from .config import Settings, configure_logging
from .embeddings import EmbeddingError, OpenRouter


BATCH_SIZE = 16
INDEX_VERSION = 1
MANIFEST = "active-index.json"
logger = logging.getLogger("backend.index_catalog")


def build_catalog(settings: Settings, embed: Callable, batch_size: int = BATCH_SIZE) -> dict:
    if batch_size < 1:
        raise ValueError("Batch size must be positive.")
    pages = load_catalog()
    generation = f"index-{uuid4().hex}"
    settings.data_path.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(settings.data_path / generation))
    counts = {}
    dimension = None
    logger.info("Building catalog | laptops=%d model=%s generation=%s", len(pages), settings.model, generation)

    for strategy, chunker in (("fixed", fixed_chunks), ("headings", heading_chunks)):
        chunks = [chunk for page in pages for chunk in chunker(page)]
        collection = client.create_collection(
            f"catalog-{strategy}",
            embedding_function=None,
            configuration={"hnsw": {"space": "cosine"}},
            metadata={"embedding_model": settings.model, "index_version": INDEX_VERSION},
        )
        for offset in range(0, len(chunks), batch_size):
            batch = chunks[offset:offset + batch_size]
            vectors = embed([chunk.text for chunk in batch], purpose=f"catalog/{strategy}")
            if len(vectors) != len(batch) or not vectors[0]:
                raise EmbeddingError("The catalog batch returned an unexpected number of vectors.")
            dimension = dimension or len(vectors[0])
            if any(len(vector) != dimension for vector in vectors):
                raise EmbeddingError("Embedding dimensions changed during indexing.")
            collection.add(
                ids=[chunk.id for chunk in batch],
                embeddings=vectors,
                documents=[chunk.text for chunk in batch],
                metadatas=[chunk.metadata for chunk in batch],
            )
            logger.info("Indexed %s | chunks=%d/%d", strategy, offset + len(batch), len(chunks))
        counts[strategy] = collection.count()
        if counts[strategy] != len(chunks):
            raise RuntimeError(f"Incomplete {strategy} collection.")

    # Publish only after both collections are ready. Readers keep a complete generation.
    manifest = {
        "generation": generation,
        "model": settings.model,
        "version": INDEX_VERSION,
        "dimension": dimension,
        "catalog_items": len(pages),
        "catalog_fingerprint": catalog_fingerprint((page.source, page.text) for page in pages),
        "counts": counts,
    }
    temporary = settings.data_path / f"{generation}.json"
    temporary.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    temporary.replace(settings.data_path / MANIFEST)
    logger.info("Catalog ready | %s", settings.data_path / MANIFEST)
    return manifest


def main():
    configure_logging()
    settings = Settings.from_env_file()
    if not settings.api_key:
        logger.error("Set OPENROUTER_API_KEY in backend/.env before indexing.")
        return 1
    try:
        with httpx.Client(timeout=45) as client:
            build_catalog(settings, OpenRouter(settings, client).embed)
    except (EmbeddingError, ValueError, OSError, RuntimeError) as exc:
        logger.error("Indexing failed | %s", exc)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
