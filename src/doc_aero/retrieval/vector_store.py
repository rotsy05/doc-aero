"""Index vectoriel ChromaDB persistant (`data/index/<modèle>/chroma`)."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from doc_aero.models import Chunk
from doc_aero.sqlite_compat import ensure_recent_sqlite


def _client(path: Path):  # noqa: ANN202 - type chromadb non exporté proprement
    ensure_recent_sqlite()  # doit précéder l'import de chromadb
    import chromadb
    from chromadb.config import Settings as ChromaSettings

    return chromadb.PersistentClient(
        path=str(path), settings=ChromaSettings(anonymized_telemetry=False)
    )


def _metadata(chunk: Chunk) -> dict[str, str | int]:
    """Chroma n'accepte que des scalaires non nuls en métadonnées."""
    meta: dict[str, str | int] = {
        "article_id": chunk.article_id,
        "doc_type": chunk.doc_type,
        "page_start": chunk.page_start,
    }
    if chunk.ref_article:
        meta["ref_article"] = chunk.ref_article
    return meta


class VectorStore:
    COLLECTION = "cs25"

    def __init__(self, path: Path) -> None:
        self.path = path
        self.client = _client(path)
        self.collection = self.client.get_or_create_collection(
            self.COLLECTION, metadata={"hnsw:space": "cosine"}, embedding_function=None
        )

    @classmethod
    def build(cls, path: Path, chunks: Sequence[Chunk], embeddings: np.ndarray) -> VectorStore:
        path.mkdir(parents=True, exist_ok=True)
        client = _client(path)
        if cls.COLLECTION in [c.name for c in client.list_collections()]:
            client.delete_collection(cls.COLLECTION)
        store = cls(path)
        batch = 500
        for i in range(0, len(chunks), batch):
            part = chunks[i : i + batch]
            store.collection.add(
                ids=[c.chunk_id for c in part],
                embeddings=embeddings[i : i + batch].tolist(),
                metadatas=[_metadata(c) for c in part],
            )
        return store

    def count(self) -> int:
        return self.collection.count()

    def search(
        self, query_embedding: np.ndarray, n: int, doc_types: Sequence[str] | None = None
    ) -> list[tuple[str, float]]:
        """Renvoie [(chunk_id, similarité cosinus)] triés par similarité décroissante."""
        where = None
        if doc_types:
            where = (
                {"doc_type": doc_types[0]}
                if len(doc_types) == 1
                else {"doc_type": {"$in": list(doc_types)}}
            )
        res = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=min(n, max(1, self.count())),
            where=where,
            include=["distances"],
        )
        ids = res["ids"][0]
        distances = res["distances"][0] if res["distances"] else [0.0] * len(ids)
        return [(cid, 1.0 - float(d)) for cid, d in zip(ids, distances, strict=True)]
