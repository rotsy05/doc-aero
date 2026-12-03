"""Recherche hybride : lookup exact + vectoriel + BM25, fusionnés par Reciprocal Rank Fusion.

RRF : score(d) = Σ_canal w_canal / (k + rang_canal(d)), avec k = 60 et w = 1.
La requête BM25 est enrichie par un glossaire FR → EN (`glossary.py`). Option :
w_bm25 = part des mots de la question connus du corpus (`bm25_coverage_weight`).
Les chunks trouvés par le lookup exact reçoivent un bonus qui les place en tête
(priorité maximale), ordonnés entre eux par leur score RRF sur les deux autres canaux.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from doc_aero.models import Chunk, RetrievedChunk
from doc_aero.retrieval.article_lookup import ArticleLookup
from doc_aero.retrieval.bm25 import BM25Index
from doc_aero.retrieval.embedder import Embedder, model_slug
from doc_aero.retrieval.glossary import expand_query
from doc_aero.retrieval.vector_store import VectorStore

LOOKUP_BONUS = 1.0  # > tout score RRF possible (max 2/(k+1) ≈ 0,033)


def load_chunks(path: Path) -> list[Chunk]:
    with path.open(encoding="utf-8") as f:
        return [Chunk.model_validate(json.loads(line)) for line in f if line.strip()]


def index_paths(index_dir: Path, embedding_model: str) -> tuple[Path, Path]:
    """(dossier Chroma propre au modèle, fichier BM25 commun)."""
    return index_dir / model_slug(embedding_model) / "chroma", index_dir / "bm25.pkl"


@dataclass
class HybridRetriever:
    chunks: list[Chunk]
    embedder: Embedder | None
    vector_store: VectorStore | None
    bm25: BM25Index
    rrf_k: int = 60
    candidates: int = 30
    # Pondération BM25 par couverture : utile sans glossaire, contre-productive avec
    # (cf. reports/eval_results.md) ; désactivée par défaut.
    bm25_coverage_weight: bool = False
    query_expansion: bool = True  # glossaire FR → EN pour BM25
    max_per_article: int | None = 2  # plafond de chunks par article (hors lookup)
    # Un AMC retenu entraîne sa CS « mère » (exigence) si elle manque au top-k.
    parent_cs: bool = True
    max_parents: int = 2
    parent_max_rank: int = 3  # seuls les AMC du top-3 font entrer leur CS mère
    by_id: dict[str, Chunk] = field(init=False)
    lookup: ArticleLookup = field(init=False)
    by_article: dict[str, list[str]] = field(init=False)

    def __post_init__(self) -> None:
        self.by_id = {c.chunk_id: c for c in self.chunks}
        self.lookup = ArticleLookup(self.chunks)
        self.by_article = {}
        for c in self.chunks:
            self.by_article.setdefault(c.article_id, []).append(c.chunk_id)

    def _add_parents(
        self,
        selected: list[str],
        fused: dict[str, float],
        top_k: int,
        doc_types: Sequence[str] | None,
    ) -> tuple[list[str], set[str]]:
        """Place la CS mère de chaque AMC/GM bien classé juste après lui.

        Un AMC est un moyen de conformité à une exigence (sa CS mère, `ref_article`).
        Sans la CS dans les extraits, le modèle la cite d'après le texte de l'AMC et la
        citation est signalée comme hors contexte. Seuls les AMC classés dans les
        `parent_max_rank` premiers déclenchent l'ajout (un AMC hors sujet n'a pas à faire
        entrer sa CS). Si la CS est déjà plus bas dans la liste, elle remonte ; sinon on
        insère son meilleur chunk (plus haut score, sinon le premier). On coupe ensuite
        à `top_k`. Les CS étant courtes, le surcoût est faible.
        """
        if doc_types and "CS" not in doc_types:
            return selected, set()
        out = list(selected)
        added: set[str] = set()
        for amc_id in selected[: self.parent_max_rank]:
            if len(added) >= self.max_parents:
                break
            chunk = self.by_id[amc_id]
            parent = chunk.ref_article
            if chunk.doc_type not in ("AMC", "GM") or not parent or parent not in self.by_article:
                continue
            pos = out.index(amc_id)
            already = [c for c in out if self.by_id[c].article_id == parent]
            if already and out.index(already[0]) < pos:
                continue  # la CS précède déjà son AMC
            if already:
                best = already[0]
                out.remove(best)
            else:
                candidates = self.by_article[parent]
                best = max(candidates, key=lambda c: (fused.get(c, 0.0), -candidates.index(c)))
            out.insert(out.index(amc_id) + 1, best)
            added.add(best)
        out = out[:top_k]
        return out, added & set(out)

    def retrieve(
        self,
        question: str,
        top_k: int = 6,
        doc_types: Sequence[str] | None = None,
        channels: Sequence[str] = ("lookup", "vector", "bm25"),
        lookup_share: float = 0.67,
    ) -> list[RetrievedChunk]:
        """Renvoie les `top_k` meilleurs chunks.

        `lookup_share` limite la part du top-k occupée par le lookup exact quand un
        article cité compte beaucoup de chunks (ex. AMC 25.1309 : 23 chunks), pour
        laisser de la place aux deux autres canaux.
        """
        doc_types = list(doc_types) if doc_types else None
        ranked: dict[str, list[tuple[str, float]]] = {}
        if "vector" in channels and self.embedder is not None and self.vector_store is not None:
            query_vec = self.embedder.embed_query(question)
            ranked["vector"] = self.vector_store.search(query_vec, self.candidates, doc_types)
        bm25_query = expand_query(question) if self.query_expansion else question
        if "bm25" in channels:
            ranked["bm25"] = self.bm25.search(bm25_query, self.candidates, doc_types)
        lookup_ids = (
            [c.chunk_id for c in self.lookup.lookup(question, doc_types)]
            if "lookup" in channels
            else []
        )

        weights = {name: 1.0 for name in ranked}
        if "bm25" in ranked and self.bm25_coverage_weight:
            weights["bm25"] = self.bm25.coverage(bm25_query)

        fused: dict[str, float] = {}
        channel_scores: dict[str, dict[str, float]] = {}
        channel_ranks: dict[str, dict[str, int]] = {}
        for name, results in ranked.items():
            for rank, (cid, score) in enumerate(results, start=1):
                fused[cid] = fused.get(cid, 0.0) + weights[name] / (self.rrf_k + rank)
                channel_scores.setdefault(cid, {})[name] = round(score, 4)
                channel_ranks.setdefault(cid, {})[name] = rank

        for rank, cid in enumerate(lookup_ids, start=1):
            fused.setdefault(cid, 0.0)
            channel_scores.setdefault(cid, {})["lookup"] = 1.0
            channel_ranks.setdefault(cid, {})["lookup"] = rank

        def sort_key(cid: str) -> tuple[float, float]:
            return (LOOKUP_BONUS if cid in lookup_ids else 0.0) + fused[cid], -len(cid)

        ordered = sorted(fused, key=sort_key, reverse=True)
        if self.max_per_article:
            # Diversité : un long AMC découpé en 15 chunks ne doit pas occuper tout le top-k.
            # Les chunks d'un article explicitement cité (lookup) ne sont pas plafonnés.
            seen: dict[str, int] = {}
            diverse = []
            for cid in ordered:
                article = self.by_id[cid].article_id
                if cid not in lookup_ids and seen.get(article, 0) >= self.max_per_article:
                    continue
                seen[article] = seen.get(article, 0) + 1
                diverse.append(cid)
            ordered = diverse
        if lookup_ids and len(ordered) > top_k:
            max_lookup = max(1, round(top_k * lookup_share))
            from_lookup = [c for c in ordered if c in lookup_ids][:max_lookup]
            others = [c for c in ordered if c not in lookup_ids]
            ordered = from_lookup + others
        selected = ordered[:top_k]
        parents: set[str] = set()
        if self.parent_cs:
            selected, parents = self._add_parents(selected, fused, top_k, doc_types)
        results: list[RetrievedChunk] = []
        for rank, cid in enumerate(selected, start=1):
            bonus = LOOKUP_BONUS if cid in lookup_ids else 0.0
            scores = dict(channel_scores.get(cid, {}))
            ranks = dict(channel_ranks.get(cid, {}))
            if cid in parents:  # visible en mode transparence
                scores["parent_cs"] = 1.0
                ranks["parent_cs"] = rank
            results.append(
                RetrievedChunk(
                    chunk=self.by_id[cid],
                    score=round(fused.get(cid, 0.0) + bonus, 5),
                    rank=rank,
                    channel_scores=scores,
                    channel_ranks=ranks,
                )
            )
        return results


def build_retriever(
    chunks_path: Path,
    index_dir: Path,
    embedding_model: str,
    models_dir: Path,
    rrf_k: int = 60,
    candidates: int = 30,
    with_vectors: bool = True,
) -> HybridRetriever:
    """Charge les chunks et les index construits hors ligne par `scripts/build_index.py`."""
    from doc_aero.retrieval.embedder import get_embedder

    chunks = load_chunks(chunks_path)
    chroma_path, bm25_path = index_paths(index_dir, embedding_model)
    bm25 = BM25Index.load(bm25_path) if bm25_path.exists() else BM25Index.build(chunks)
    embedder = vector_store = None
    if with_vectors:
        if not chroma_path.exists():
            raise FileNotFoundError(
                f"Index vectoriel absent ({chroma_path}). Lancer scripts/build_index.py."
            )
        embedder = get_embedder(embedding_model, models_dir)
        vector_store = VectorStore(chroma_path)
    return HybridRetriever(chunks, embedder, vector_store, bm25, rrf_k, candidates)
