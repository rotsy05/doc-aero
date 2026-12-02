"""Pipeline complet : question → recherche hybride → génération → vérification des citations.

`ask()` ne lève jamais d'exception vers l'appelant : en cas d'échec du LLM, la réponse
est marquée `degraded` et contient quand même les extraits sources (mode dégradé).
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime

from doc_aero.config import Settings
from doc_aero.generation.citation_check import check_citations
from doc_aero.generation.llm_client import AnthropicClient, LLMClient, LLMError
from doc_aero.generation.prompts import (
    PROMPT_VERSION,
    REFUSAL_EN,
    REFUSAL_FR,
    SYSTEM_PROMPT,
    build_user_message,
)
from doc_aero.models import Answer, RetrievedChunk
from doc_aero.retrieval.hybrid import HybridRetriever, build_retriever

log = logging.getLogger(__name__)

NO_KEY_MESSAGE = "Aucune clé API configurée : affichage des extraits sources seulement."


def is_refusal(text: str) -> bool:
    head = text.strip().lower()[:200]
    return REFUSAL_FR.lower()[:40] in head or REFUSAL_EN.lower()[:40] in head


@dataclass
class Pipeline:
    settings: Settings
    retriever: HybridRetriever
    llm: LLMClient | None = None
    log_queries: bool = True
    _llm_cache: dict[str, LLMClient] = field(default_factory=dict, repr=False)

    @classmethod
    def from_settings(cls, settings: Settings, embedding_model: str | None = None) -> Pipeline:
        retriever = build_retriever(
            settings.chunks_path,
            settings.index_dir,
            embedding_model or settings.embedding_model,
            settings.models_dir,
            rrf_k=settings.rrf_k,
            candidates=settings.channel_candidates,
        )
        return cls(settings, retriever)

    # ------------------------------------------------------------------ #

    def clamp_top_k(self, top_k: int | None) -> int:
        return max(1, min(top_k or self.settings.top_k, self.settings.max_top_k))

    def clean_question(self, question: str) -> str:
        return " ".join(question.split())[: self.settings.demo_max_question_chars]

    def retrieve(
        self, question: str, top_k: int | None = None, doc_types: Sequence[str] | None = None
    ) -> list[RetrievedChunk]:
        return self.retriever.retrieve(
            self.clean_question(question), self.clamp_top_k(top_k), doc_types
        )

    def llm_for(self, api_key: str | None = None) -> LLMClient | None:
        """LLM injecté (tests) ou client Anthropic construit avec la clé fournie / configurée."""
        if self.llm is not None and api_key is None:
            return self.llm
        key = api_key or (
            self.settings.anthropic_api_key.get_secret_value()
            if self.settings.anthropic_api_key
            else None
        )
        if not key:
            return None
        if api_key:  # clé du visiteur : jamais mise en cache au-delà de l'appel
            return self._make_client(key)
        if "default" not in self._llm_cache:
            self._llm_cache["default"] = self._make_client(key)
        return self._llm_cache["default"]

    def _make_client(self, key: str) -> LLMClient:
        s = self.settings
        return AnthropicClient(
            api_key=key,
            model=s.llm_model,
            max_tokens=s.llm_max_tokens,
            effort=s.llm_effort,
            base_url=s.llm_base_url,
        )

    # ------------------------------------------------------------------ #

    def ask(
        self,
        question: str,
        top_k: int | None = None,
        doc_types: Sequence[str] | None = None,
        on_token: Callable[[str], None] | None = None,
        api_key: str | None = None,
        sources: list[RetrievedChunk] | None = None,
    ) -> Answer:
        started = time.perf_counter()
        question = self.clean_question(question)
        if sources is None:
            sources = self.retriever.retrieve(question, self.clamp_top_k(top_k), doc_types)

        answer = self._generate(question, sources, on_token, api_key)
        if self.log_queries:
            self._log(answer, time.perf_counter() - started)
        return answer

    def _generate(
        self,
        question: str,
        sources: list[RetrievedChunk],
        on_token: Callable[[str], None] | None,
        api_key: str | None,
    ) -> Answer:
        if not sources:
            return Answer(question=question, text=REFUSAL_FR, sources=[], refused=True)
        llm = self.llm_for(api_key)
        if llm is None:
            return Answer(
                question=question, text="", sources=sources, degraded=True, error=NO_KEY_MESSAGE
            )
        try:
            completion = llm.generate(
                SYSTEM_PROMPT, build_user_message(question, sources), on_token
            )
        except LLMError as e:
            return Answer(question=question, text="", sources=sources, degraded=True, error=str(e))
        except Exception as e:  # noqa: BLE001 - la démo ne doit jamais planter
            log.exception("Échec inattendu du LLM")
            return Answer(
                question=question,
                text="",
                sources=sources,
                degraded=True,
                error=f"Erreur inattendue ({type(e).__name__}).",
            )
        text = completion.text.strip()
        if completion.stop_reason == "max_tokens":
            text += "\n\n_(réponse tronquée : limite de longueur atteinte)_"
        return Answer(
            question=question,
            text=text,
            sources=sources,
            citations=check_citations(text, sources),
            refused=is_refusal(text),
        )

    def _log(self, answer: Answer, seconds: float) -> None:
        """Une ligne JSON par requête dans logs/queries.jsonl (jamais de clé API)."""
        record = {
            "ts": datetime.now(UTC).isoformat(timespec="seconds"),
            "question": answer.question,
            "prompt_version": PROMPT_VERSION,
            "llm_model": self.settings.llm_model,
            "embedding_model": getattr(self.retriever.embedder, "name", None),
            "sources": [
                {
                    "chunk_id": r.chunk.chunk_id,
                    "article_id": r.chunk.article_id,
                    "score": r.score,
                    "channels": r.channel_ranks,
                }
                for r in answer.sources
            ],
            "answer": answer.text,
            "refused": answer.refused,
            "degraded": answer.degraded,
            "from_cache": answer.from_cache,
            "error": answer.error,
            "invalid_citations": [c.raw for c in answer.invalid_citations],
            "seconds": round(seconds, 2),
        }
        try:
            path = self.settings.logs_path
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
            for c in answer.invalid_citations:
                log.warning("Citation hors contexte : %s", c.raw)
        except OSError:
            log.warning("Impossible d'écrire le log de requête", exc_info=True)
