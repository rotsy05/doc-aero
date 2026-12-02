"""Modèles de données partagés par tout le pipeline."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

DocType = Literal["CS", "AMC", "GM", "AC"]


class Chunk(BaseModel):
    """Un morceau de texte indexable, rattaché à un article réglementaire."""

    chunk_id: str
    article_id: str = Field(description="Identifiant de l'article, ex. 'CS 25.1309'")
    doc_type: DocType
    title: str
    ref_article: str | None = Field(
        default=None,
        description="Article CS auquel se rattache un AMC/GM, ex. 'CS 25.1309' pour 'AMC 25.1309'",
    )
    subpart: str | None = None
    section: str | None = None
    sub_part: str | None = Field(default=None, description="Sous-découpage, ex. '(b)'")
    amendment: str | None = Field(default=None, description="Dernier amendement, ex. 'Amdt 25/24'")
    amendments: list[str] = Field(default_factory=list)
    ed_decision: str | None = None
    source_doc: str
    page_start: int
    page_end: int
    text: str

    def embedding_text(self) -> str:
        """Texte utilisé pour l'indexation : en-tête d'article + contenu.

        L'en-tête est répété dans chaque sous-chunk pour que le modèle d'embeddings
        et BM25 sachent de quel article il s'agit.
        """
        head = f"{self.article_id} {self.title}"
        if self.sub_part:
            head += f" {self.sub_part}"
        return f"{head}\n{self.text}"


class RetrievedChunk(BaseModel):
    """Un chunk renvoyé par la recherche, avec les scores de chaque canal."""

    chunk: Chunk
    score: float = Field(description="Score final après fusion RRF")
    rank: int
    channel_scores: dict[str, float] = Field(default_factory=dict)
    channel_ranks: dict[str, int] = Field(default_factory=dict)


class Citation(BaseModel):
    """Une citation d'article trouvée dans la réponse générée."""

    raw: str
    article_id: str
    valid: bool
    source_indices: list[int] = Field(default_factory=list)


class Answer(BaseModel):
    """Réponse complète du pipeline."""

    question: str
    text: str
    sources: list[RetrievedChunk]
    citations: list[Citation] = Field(default_factory=list)
    refused: bool = False
    degraded: bool = Field(default=False, description="Vrai si la génération a échoué")
    from_cache: bool = False
    error: str | None = None

    @property
    def invalid_citations(self) -> list[Citation]:
        return [c for c in self.citations if not c.valid]
