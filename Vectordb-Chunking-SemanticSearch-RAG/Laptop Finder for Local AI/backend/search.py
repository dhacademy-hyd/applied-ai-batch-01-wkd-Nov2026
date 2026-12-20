"""Retrieve passages from one persisted collection and one shared candidate pool."""

from collections.abc import Callable
from functools import lru_cache
import json
import logging
import re
from time import perf_counter

import chromadb
from chromadb.errors import NotFoundError

from .catalog import catalog_fingerprint, catalog_sources
from .config import Settings, STRATEGIES
from .embeddings import EmbeddingError
from .index_catalog import INDEX_VERSION, MANIFEST
from .ranking import bm25, rrf


DEFAULT_K = 3
MAX_K = 6
logger = logging.getLogger(__name__)


class CatalogUnavailable(RuntimeError):
    pass


class CatalogSearch:
    def __init__(self, settings: Settings, embed: Callable):
        self.settings = settings
        self.embed = embed

    def manifest(self) -> dict:
        try:
            manifest = json.loads((self.settings.data_path / MANIFEST).read_text(encoding="utf-8"))
        except FileNotFoundError:
            raise CatalogUnavailable("Build the catalog with python -m backend.index_catalog.") from None
        except (OSError, ValueError):
            raise CatalogUnavailable("The active index is unreadable. Rebuild the catalog.") from None
        if not isinstance(manifest, dict) or manifest.get("version") != INDEX_VERSION:
            raise CatalogUnavailable("The index format changed. Rebuild with python -m backend.index_catalog.")
        if manifest.get("model") != self.settings.model:
            raise CatalogUnavailable("The embedding model changed. Rebuild with python -m backend.index_catalog.")
        try:
            current_catalog = catalog_fingerprint(catalog_sources())
        except (OSError, UnicodeError):
            raise CatalogUnavailable("Could not read the Markdown catalog.") from None
        if manifest.get("catalog_fingerprint") != current_catalog:
            raise CatalogUnavailable("The catalog changed. Rebuild with python -m backend.index_catalog.")
        generation = manifest.get("generation", "")
        if (
            not isinstance(generation, str)
            or not re.fullmatch(r"index-[a-f0-9]{32}", generation)
            or not (self.settings.data_path / generation / "chroma.sqlite3").is_file()
        ):
            raise CatalogUnavailable("The persisted collection is missing. Rebuild the catalog.")
        return manifest

    @lru_cache(maxsize=2)
    def collection(self, generation: str, strategy: str):
        client = chromadb.PersistentClient(path=str(self.settings.data_path / generation))
        try:
            collection = client.get_collection(f"catalog-{strategy}", embedding_function=None)
        except NotFoundError:
            raise CatalogUnavailable("The persisted collection is missing. Rebuild the catalog.") from None
        metadata = collection.metadata or {}
        if metadata.get("embedding_model") != self.settings.model or metadata.get("index_version") != INDEX_VERSION:
            raise CatalogUnavailable("The collection is incompatible. Rebuild the catalog.")
        return collection

    def status(self) -> dict:
        status = {"model": self.settings.model, "key_configured": bool(self.settings.api_key)}
        try:
            manifest = self.manifest()
            for strategy in STRATEGIES:
                self.collection(manifest["generation"], strategy)
        except CatalogUnavailable as exc:
            return {**status, "ready": False, "message": str(exc)}
        return {**status, "ready": True, "counts": manifest["counts"], "catalog_items": manifest["catalog_items"]}

    def search(
        self, query: str, strategy: str, min_vram: int | None = None, max_weight: float | None = None,
        *, k: int = DEFAULT_K, manifest: dict | None = None,
    ) -> dict:
        start = perf_counter()
        manifest = self.manifest() if manifest is None else manifest
        collection = self.collection(manifest["generation"], strategy)

        filters = []
        if min_vram is not None:
            filters.append({"vram_gb": {"$gte": min_vram}})
        if max_weight is not None:
            filters.append({"weight_kg": {"$lte": max_weight}})
        where = {"$and": filters} if len(filters) == 2 else next(iter(filters), None)
        pool = collection.get(where=where, include=["documents", "metadatas"])
        texts = dict(zip(pool["ids"], pool["documents"], strict=True))
        metadata = dict(zip(pool["ids"], pool["metadatas"], strict=True))

        keyword = bm25(query, texts)
        semantic = []
        if texts:
            vector = self.embed([query], purpose="query")[0]
            if len(vector) != manifest["dimension"]:
                raise EmbeddingError("Query vector dimensions differ from the index. Rebuild the catalog.")
            matches = collection.query(
                query_embeddings=[vector],
                n_results=len(texts),
                where=where,
                include=["distances"],
            )
            distances = zip(matches["ids"][0], matches["distances"][0], strict=True)
            semantic = sorted(distances, key=lambda item: (item[1], item[0]))
        hybrid = rrf(keyword, semantic)

        def top_passages(ranking):
            return [
                {
                    **metadata[key],
                    "sections": metadata[key]["sections"].split(" | "),
                    "rank": rank,
                    "chunk_id": key,
                    "passage": texts[key],
                    "value": value,
                }
                for rank, (key, value) in enumerate(ranking[:k], start=1)
            ]

        eligible_items = len({item["sku"] for item in metadata.values()})
        logger.info(
            "Retrieved %s | eligible_laptops=%d chunks=%d keyword=%d semantic=%d hybrid=%d elapsed_ms=%.1f",
            strategy, eligible_items, len(texts), len(keyword), len(semantic), len(hybrid),
            (perf_counter() - start) * 1000,
        )
        return {
            "strategy": strategy,
            "k": k,
            "eligible_items": eligible_items,
            "eligible_chunks": len(texts),
            "results": {
                "keyword": top_passages(keyword),
                "semantic": top_passages(semantic),
                "hybrid": top_passages(hybrid),
            },
        }
