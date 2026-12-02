"""Chunks JSONL → index BM25 (commun) + index ChromaDB (un par modèle d'embeddings).

Usage :
    uv run python scripts/build_index.py --chunks data/processed/cs25_chunks.jsonl
    uv run python scripts/build_index.py --embedding-model BAAI/bge-m3
"""

from __future__ import annotations

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path

from doc_aero.config import PROJECT_ROOT, get_settings
from doc_aero.retrieval.bm25 import BM25Index
from doc_aero.retrieval.embedder import MODEL_SPECS, OnnxEmbedder
from doc_aero.retrieval.hybrid import index_paths, load_chunks
from doc_aero.retrieval.vector_store import VectorStore


def _relative(path: Path) -> str:
    """Chemin relatif au projet : l'index est versionné, pas de chemin local publié."""
    try:
        return str(path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        return path.name


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chunks", type=Path, default=settings.chunks_path)
    parser.add_argument("--index-dir", type=Path, default=settings.index_dir)
    parser.add_argument(
        "--embedding-model", default=settings.embedding_model, choices=sorted(MODEL_SPECS)
    )
    parser.add_argument("--batch-size", type=int, default=16)
    args = parser.parse_args()

    chunks = load_chunks(args.chunks)
    chroma_path, bm25_path = index_paths(args.index_dir, args.embedding_model)

    t0 = time.perf_counter()
    BM25Index.build(chunks).save(bm25_path)
    print(f"BM25 : {len(chunks)} chunks → {bm25_path} ({time.perf_counter() - t0:.1f} s)")

    t0 = time.perf_counter()
    embedder = OnnxEmbedder(args.embedding_model, settings.models_dir, batch_size=args.batch_size)
    texts = [c.embedding_text() for c in chunks]
    vectors = []
    step = 64
    for i in range(0, len(texts), step):
        vectors.append(embedder.embed_documents(texts[i : i + step]))
        done = min(i + step, len(texts))
        print(f"  embeddings {done}/{len(texts)} ({time.perf_counter() - t0:.0f} s)", flush=True)
    import numpy as np

    matrix = np.vstack(vectors)
    store = VectorStore.build(chroma_path, chunks, matrix)
    elapsed = time.perf_counter() - t0
    print(f"Chroma : {store.count()} vecteurs de dim {matrix.shape[1]} → {chroma_path}")

    meta = {
        "embedding_model": args.embedding_model,
        "dimension": int(matrix.shape[1]),
        "chunks": len(chunks),
        "chunks_file": _relative(args.chunks),
        "embedding_seconds": round(elapsed, 1),
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    (chroma_path.parent / "index_meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
