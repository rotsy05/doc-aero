"""Fixtures partagées : petit corpus synthétique et embedder factice (sans modèle)."""

from __future__ import annotations

import hashlib

import numpy as np
import pytest

from doc_aero.models import Chunk


def make_chunk(
    chunk_id: str,
    article_id: str,
    text: str,
    doc_type: str = "CS",
    ref: str | None = None,
    title: str = "Title",
) -> Chunk:
    return Chunk(
        chunk_id=chunk_id,
        article_id=article_id,
        doc_type=doc_type,  # type: ignore[arg-type]
        title=title,
        ref_article=ref,
        source_doc="test",
        page_start=1,
        page_end=1,
        text=text,
    )


@pytest.fixture
def corpus() -> list[Chunk]:
    return [
        make_chunk(
            "CS25-1309",
            "CS 25.1309",
            "Any catastrophic failure condition is extremely improbable.",
            title="Equipment, systems and installations",
        ),
        make_chunk(
            "AMC25-1309-p1",
            "AMC 25.1309",
            "Extremely improbable failure conditions: probability of the order of 1E-9.",
            "AMC",
            "CS 25.1309",
        ),
        make_chunk(
            "AMC25-1309-p2",
            "AMC 25.1309",
            "Functional hazard assessment and fault tree analysis.",
            "AMC",
            "CS 25.1309",
        ),
        make_chunk("CS25-130", "CS 25.130", "Reserved paragraph about something else."),
        make_chunk(
            "CS25-1322",
            "CS 25.1322",
            "Red for Warning alert indications. Amber or yellow for Caution.",
            title="Flight Crew Alerting",
        ),
        make_chunk("AMC25-1322", "AMC 25.1322", "Alerting systems guidance.", "AMC", "CS 25.1322"),
        make_chunk("AMC25-11", "AMC 25-11", "Electronic flight deck displays.", "AMC"),
        make_chunk("CS25-11", "CS 25.11", "Hypothetical CS 25.11 text.", "CS"),
        make_chunk("CS25J1011", "CS 25J1011", "APU oil system general.", "CS"),
        make_chunk(
            "Appendix-F", "Appendix F", "Flammability test criteria for cabin materials.", "CS"
        ),
        make_chunk(
            "AMC-to-Appendix-F",
            "AMC to Appendix F, Part IV",
            "Heat release rate guidance.",
            "AMC",
            "Appendix F",
        ),
    ]


class FakeEmbedder:
    """Embedder déterministe : sac de mots haché dans 64 dimensions."""

    name = "fake"

    def _vec(self, text: str) -> np.ndarray:
        v = np.zeros(64, dtype=np.float32)
        for word in text.lower().split():
            v[int(hashlib.md5(word.strip(".,:;").encode()).hexdigest(), 16) % 64] += 1.0
        n = np.linalg.norm(v)
        return v / n if n else v

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return np.stack([self._vec(t) for t in texts])

    def embed_query(self, text: str) -> np.ndarray:
        return self._vec(text)


@pytest.fixture
def fake_embedder() -> FakeEmbedder:
    return FakeEmbedder()
