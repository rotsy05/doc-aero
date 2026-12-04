"""Tests de la génération (LLM mocké) et de la vérification des citations."""

from __future__ import annotations

from pathlib import Path

import pytest

from doc_aero.config import Settings
from doc_aero.generation.citation_check import article_key, check_citations
from doc_aero.generation.llm_client import MockLLMClient
from doc_aero.generation.prompts import REFUSAL_FR, SYSTEM_PROMPT, build_user_message
from doc_aero.models import Chunk, RetrievedChunk
from doc_aero.pipeline import Pipeline, is_refusal
from doc_aero.retrieval.bm25 import BM25Index
from doc_aero.retrieval.hybrid import HybridRetriever


def as_results(chunks: list[Chunk]) -> list[RetrievedChunk]:
    return [RetrievedChunk(chunk=c, score=1.0, rank=i) for i, c in enumerate(chunks, start=1)]


@pytest.fixture
def sources(corpus: list[Chunk]) -> list[RetrievedChunk]:
    by_id = {c.chunk_id: c for c in corpus}
    return as_results([by_id["CS25-1309"], by_id["AMC25-1309-p1"], by_id["AMC25-11"]])


@pytest.mark.parametrize(
    ("raw", "key"),
    [
        ("CS 25.1309(b)(1)", ("CS", "25.1309")),
        ("CS 25.1309", ("CS", "25.1309")),
        ("AMC 25.1309", ("AMC", "25.1309")),
        ("AMC No. 1 to CS 25.101(c)", ("AMC", "25.101")),
        ("AMC 25-11", ("AMC", "25-11")),
        ("CS 25J1011", ("CS", "25J1011")),
        ("Appendix F", ("CS", "Appendix F")),
        ("AMC to Appendix S, S25.10(a)", ("AMC", "Appendix S")),
    ],
)
def test_article_key(raw: str, key: tuple[str, str]) -> None:
    assert article_key(raw) == key


def test_valid_citations(sources: list[RetrievedChunk]) -> None:
    text = (
        "Une condition catastrophique doit être extrêmement improbable (CS 25.1309(b)(1) [1]). "
        "L'AMC donne un ordre de grandeur de 1E-9 (AMC 25.1309 §8 b [2]) ; voir aussi "
        "AMC 25-11 [3]."
    )
    cites = check_citations(text, sources)
    assert all(c.valid for c in cites)
    assert [(c.article_id, c.source_indices) for c in cites] == [
        ("CS 25.1309(b)(1)", [1]),
        ("AMC 25.1309", [2]),
        ("AMC 25-11", [3]),
    ]


def test_mention_without_reference_is_not_a_citation(sources: list[RetrievedChunk]) -> None:
    """Cas signalé sur la démo : le modèle dit qu'un article est absent des extraits."""
    text = (
        "L'AMC 25.1309 ou d'autres moyens acceptables de conformité ne sont pas présents "
        "dans les extraits fournis (CS 25.1322 non plus)."
    )
    assert check_citations(text, sources) == []


def test_citation_must_match_its_excerpt(sources: list[RetrievedChunk]) -> None:
    cites = {c.raw: c for c in check_citations("(CS 25.1309 [2]) et (CS 25.1322(e) [1])", sources)}
    assert cites["CS 25.1309 [2]"].valid is False  # l'extrait 2 est AMC 25.1309
    assert cites["CS 25.1322(e) [1]"].valid is False  # absent des extraits


def test_bare_and_out_of_range_references(sources: list[RetrievedChunk]) -> None:
    cites = {c.raw: c for c in check_citations("Voir les extraits. [1] Puis [7].", sources)}
    assert cites["[1]"].valid is True
    assert cites["[7]"].valid is False


def test_consecutive_references_share_the_article(sources: list[RetrievedChunk]) -> None:
    cites = check_citations("(AMC 25.1309 [2][3])", sources)
    assert [(c.raw, c.valid) for c in cites] == [
        ("AMC 25.1309 [2]", True),
        ("AMC 25.1309 [3]", False),  # l'extrait 3 est AMC 25-11
    ]


def test_similar_numbers_are_not_confused(sources: list[RetrievedChunk]) -> None:
    cites = {c.raw: c for c in check_citations("(CS 25.130 [1]) et (CS 25.13090 [1])", sources)}
    assert cites["CS 25.130 [1]"].valid is False


def test_prompt_contains_numbered_excerpts_and_rules(sources: list[RetrievedChunk]) -> None:
    user = build_user_message("Question ?", sources)
    assert "[1] CS 25.1309" in user
    assert "[2] AMC 25.1309" in user
    assert user.strip().endswith("Question: Question ?")
    assert REFUSAL_FR in SYSTEM_PROMPT
    assert "ONLY" in SYSTEM_PROMPT


def test_is_refusal() -> None:
    assert is_refusal(REFUSAL_FR + " Les articles trouvés portent sur…")
    assert not is_refusal("La CS 25.1309 exige…")


@pytest.fixture
def pipeline(corpus: list[Chunk], tmp_path: Path) -> Pipeline:
    settings = Settings(
        _env_file=None,
        anthropic_api_key=None,
        logs_path=tmp_path / "queries.jsonl",
    )
    retriever = HybridRetriever(corpus, None, None, BM25Index.build(corpus))
    return Pipeline(settings, retriever)


def test_pipeline_ask_with_mock_llm_streams_and_checks(pipeline: Pipeline) -> None:
    pipeline.llm = MockLLMClient(
        response="Il doit être extrêmement improbable (CS 25.1309(b) [1]), voir (CS 25.999 [2])."
    )
    tokens: list[str] = []
    answer = pipeline.ask("Que dit la CS 25.1309 ?", top_k=3, on_token=tokens.append)
    assert "".join(tokens) == answer.text
    assert answer.sources[0].chunk.article_id == "CS 25.1309"
    assert [c.raw for c in answer.invalid_citations] == ["CS 25.999 [2]"]
    assert not answer.degraded
    system, user = pipeline.llm.calls[0]
    assert system == SYSTEM_PROMPT
    assert "[1] CS 25.1309" in user
    log = pipeline.settings.logs_path.read_text()
    assert '"invalid_citations": ["CS 25.999 [2]"]' in log


def test_pipeline_degraded_mode_when_llm_fails(pipeline: Pipeline) -> None:
    pipeline.llm = MockLLMClient(fail_with="API Anthropic injoignable.")
    answer = pipeline.ask("Que dit la CS 25.1322 ?")
    assert answer.degraded
    assert answer.error == "API Anthropic injoignable."
    assert answer.sources  # les extraits restent disponibles


def test_pipeline_without_key_returns_sources_only(pipeline: Pipeline) -> None:
    answer = pipeline.ask("Que dit la CS 25.1322 ?")
    assert answer.degraded
    assert answer.sources


def test_pipeline_refusal_detected(pipeline: Pipeline) -> None:
    pipeline.llm = MockLLMClient(response=REFUSAL_FR)
    answer = pipeline.ask("Procédure de dégivrage d'un A320 ?")
    assert answer.refused


def test_question_is_truncated(pipeline: Pipeline) -> None:
    pipeline.llm = MockLLMClient(response="ok")
    answer = pipeline.ask("x" * 2000 + " CS 25.1309")
    assert len(answer.question) == pipeline.settings.demo_max_question_chars


def test_top_k_is_bounded(pipeline: Pipeline) -> None:
    assert pipeline.clamp_top_k(50) == pipeline.settings.max_top_k
    assert pipeline.clamp_top_k(0) == pipeline.settings.top_k


def test_anthropic_request_disables_thinking_and_bounds_cost() -> None:
    """La réflexion compte dans max_tokens : active, elle tronquait les réponses."""
    from doc_aero.generation.llm_client import AnthropicClient

    client = AnthropicClient(api_key="sk-ant-test", model="m", max_tokens=800)
    params = client.request_params("sys", "question")
    assert params["thinking"] == {"type": "disabled"}
    assert params["max_tokens"] == 800
    assert "temperature" not in params
    assert params["output_config"] == {"effort": "low"}
