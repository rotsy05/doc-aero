"""Recherche par mots-clés (BM25) : utile pour les termes exacts (« HIRF », « 10-9 »)."""

from __future__ import annotations

import pickle
import re
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from rank_bm25 import BM25Okapi

from doc_aero.models import Chunk

# Garde ensemble « 25.1309 », « 10-9 », « take-off », « (b)(1) » est découpé.
TOKEN_RE = re.compile(r"[a-z0-9]+(?:[.\-/][a-z0-9]+)*")
_STOPWORDS_TEXT = """a an and are as at be by for from has have if in into is it its may must
    of on or such that the their then there these this to was were which will with not no shall
    should can each any all other than under per being been le la les des du de un une et
    est sont pour par dans sur au aux quel quelle quels quelles que qui quoi ce cette ces
    en il elle ils doit doivent faut quoi comment avec selon"""
STOPWORDS = frozenset(_STOPWORDS_TEXT.split())


def tokenize(text: str) -> list[str]:
    """Minuscules, mots vides retirés, lettres isolées retirées.

    Les lettres isolées (« d » de « d'alerte », « a » de « (a) ») matchent les repères de
    paragraphe présents dans presque tous les chunks : du bruit pur pour BM25.
    """
    return [
        t
        for t in TOKEN_RE.findall(text.lower())
        if t not in STOPWORDS and (len(t) > 1 or t.isdigit())
    ]


class BM25Index:
    def __init__(self, chunk_ids: list[str], doc_types: list[str], bm25: BM25Okapi) -> None:
        self.chunk_ids = chunk_ids
        self.doc_types = np.array(doc_types)
        self.bm25 = bm25

    @classmethod
    def build(cls, chunks: Sequence[Chunk]) -> BM25Index:
        corpus = [tokenize(c.embedding_text()) for c in chunks]
        return cls([c.chunk_id for c in chunks], [c.doc_type for c in chunks], BM25Okapi(corpus))

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("wb") as f:
            pickle.dump(self, f)

    @staticmethod
    def load(path: Path) -> BM25Index:
        # Fichier produit localement par scripts/build_index.py (source de confiance).
        with path.open("rb") as f:
            return pickle.load(f)  # noqa: S301

    def coverage(self, query: str) -> float:
        """Part des termes de la question présents dans le vocabulaire du corpus.

        Une question en français partage peu de mots avec un corpus anglais : son
        classement BM25 est alors peu fiable et doit peser moins dans la fusion.
        """
        tokens = tokenize(query)
        if not tokens:
            return 0.0
        return sum(t in self.bm25.idf for t in tokens) / len(tokens)

    def search(
        self, query: str, n: int, doc_types: Sequence[str] | None = None
    ) -> list[tuple[str, float]]:
        tokens = tokenize(query)
        if not tokens:
            return []
        scores = self.bm25.get_scores(tokens)
        if doc_types:
            scores = np.where(np.isin(self.doc_types, list(doc_types)), scores, 0.0)
        top = np.argsort(-scores)[:n]
        return [(self.chunk_ids[i], float(scores[i])) for i in top if scores[i] > 0]
