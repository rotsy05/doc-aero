"""Tests du lookup par numéro d'article, de BM25 et de la fusion hybride."""

from __future__ import annotations

from pathlib import Path

import pytest

from doc_aero.models import Chunk
from doc_aero.retrieval.article_lookup import ArticleLookup, find_article_refs
from doc_aero.retrieval.bm25 import BM25Index, tokenize
from doc_aero.retrieval.hybrid import HybridRetriever
from doc_aero.retrieval.vector_store import VectorStore


def ids(chunks: list[Chunk]) -> list[str]:
    return [c.chunk_id for c in chunks]


@pytest.mark.parametrize(
    "question",
    [
        "Que dit le 25.1309 ?",
        "Que dit CS25.1309 ?",
        "Que dit CS 25-1309 ?",
        "Que dit cs 25.1309 ?",
        "Que dit la CS-25.1309 ?",
    ],
)
def test_lookup_variants_find_cs_1309(corpus: list[Chunk], question: str) -> None:
    found = ids(ArticleLookup(corpus).lookup(question))
    assert found[0] == "CS25-1309"
    assert "CS25-130" not in found


def test_lookup_without_prefix_returns_cs_then_amc(corpus: list[Chunk]) -> None:
    found = ids(ArticleLookup(corpus).lookup("25.1309"))
    assert found == ["CS25-1309", "AMC25-1309-p1", "AMC25-1309-p2"]


def test_lookup_with_cs_prefix_returns_cs_only(corpus: list[Chunk]) -> None:
    assert ids(ArticleLookup(corpus).lookup("CS 25.1309")) == ["CS25-1309"]


def test_lookup_amc_prefix_returns_amc_only(corpus: list[Chunk]) -> None:
    assert ids(ArticleLookup(corpus).lookup("AMC 25.1309")) == ["AMC25-1309-p1", "AMC25-1309-p2"]


def test_lookup_is_bounded(corpus: list[Chunk]) -> None:
    lookup = ArticleLookup(corpus)
    assert ids(lookup.lookup("CS 25.130")) == ["CS25-130"]
    assert lookup.lookup("CS 25.13090") == []
    assert lookup.lookup("le paragraphe 125.1309") == []


def test_lookup_general_amc_vs_cs_dash(corpus: list[Chunk]) -> None:
    lookup = ArticleLookup(corpus)
    assert ids(lookup.lookup("Que contient l'AMC 25-11 ?")) == ["AMC25-11"]
    assert ids(lookup.lookup("CS 25-11")) == ["CS25-11"]


def test_lookup_subpart_j_and_appendix(corpus: list[Chunk]) -> None:
    lookup = ArticleLookup(corpus)
    assert ids(lookup.lookup("CS 25J1011")) == ["CS25J1011"]
    assert ids(lookup.lookup("Que dit l'Appendix F ?")) == ["Appendix-F", "AMC-to-Appendix-F"]
    assert ids(lookup.lookup("annexe F")) == ["Appendix-F", "AMC-to-Appendix-F"]


def test_lookup_respects_doc_type_filter(corpus: list[Chunk]) -> None:
    assert ids(ArticleLookup(corpus).lookup("25.1309", doc_types=["AMC"])) == [
        "AMC25-1309-p1",
        "AMC25-1309-p2",
    ]


def test_find_article_refs_ignores_numbers_that_are_not_articles() -> None:
    assert find_article_refs("une probabilité de 1 × 10-9 par heure de vol") == []
    assert find_article_refs("l'amendement 2025-12") == []
    assert find_article_refs("Amdt 25/24") == []


def test_tokenize_keeps_technical_tokens() -> None:
    toks = tokenize("CS 25.1309(b): 1 × 10-9, take-off and HIRF")
    assert "25.1309" in toks
    assert "10-9" in toks
    assert "take-off" in toks
    assert "hirf" in toks
    assert "and" not in toks


def test_bm25_finds_exact_term_and_filters(corpus: list[Chunk]) -> None:
    bm25 = BM25Index.build(corpus)
    assert bm25.search("amber caution", 3)[0][0] == "CS25-1322"
    assert all(cid.startswith("AMC") for cid, _ in bm25.search("alerting", 5, ["AMC"]))


@pytest.fixture
def retriever(corpus: list[Chunk], fake_embedder, tmp_path: Path) -> HybridRetriever:
    vectors = fake_embedder.embed_documents([c.embedding_text() for c in corpus])
    store = VectorStore.build(tmp_path / "chroma", corpus, vectors)
    return HybridRetriever(corpus, fake_embedder, store, BM25Index.build(corpus))


def test_hybrid_lookup_has_priority(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("Que dit la CS 25.1322 sur les couleurs ?", top_k=3)
    assert results[0].chunk.chunk_id == "CS25-1322"
    assert results[0].channel_ranks["lookup"] == 1
    assert [r.rank for r in results] == [1, 2, 3]


def test_hybrid_lookup_share_leaves_room_for_other_channels(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("25.1309 amber caution", top_k=3, lookup_share=0.34)
    # la CS mère ajoutée après un AMC ne compte pas dans la part du lookup
    from_lookup = [
        r for r in results if "lookup" in r.channel_ranks and "parent_cs" not in r.channel_ranks
    ]
    assert len(from_lookup) == 1
    assert len(results) == 3


def test_hybrid_without_reference_fuses_vector_and_bm25(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("amber caution warning red", top_k=4)
    top = results[0]
    assert top.chunk.chunk_id == "CS25-1322"
    assert set(top.channel_ranks) == {"vector", "bm25"}
    assert top.score == pytest.approx(
        1 / (60 + top.channel_ranks["vector"]) + 1 / (60 + top.channel_ranks["bm25"]), abs=1e-4
    )


def test_hybrid_doc_type_filter(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("alerting warning", top_k=5, doc_types=["AMC"])
    assert results
    assert all(r.chunk.doc_type == "AMC" for r in results)


def test_glossary_expands_french_terms() -> None:
    from doc_aero.retrieval.glossary import expand_query

    expanded = expand_query("Comment se protéger de la foudre et du givrage ?")
    assert "lightning" in expanded and "icing" in expanded
    assert "landing gear" in expand_query("le train d'atterrissage")
    assert expand_query("What is VMCG?") == "What is VMCG?"


def test_bm25_coverage(corpus: list[Chunk]) -> None:
    bm25 = BM25Index.build(corpus)
    assert bm25.coverage("amber caution") == 1.0
    assert bm25.coverage("couleur amber") == 0.5
    assert bm25.coverage("le la les") == 0.0


def test_hybrid_bm25_query_is_expanded(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("Quelle est la couleur ambre ?", top_k=2, channels=("bm25",))
    assert results[0].chunk.chunk_id == "CS25-1322"


def test_parent_cs_is_added_right_after_its_amc(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("functional hazard assessment fault tree", top_k=3)
    ids = [r.chunk.chunk_id for r in results]
    assert len(ids) == 3
    i = ids.index("AMC25-1309-p2")
    assert ids[i + 1] == "CS25-1309"
    assert "parent_cs" in results[i + 1].channel_ranks


def test_parent_cs_respects_filter_and_flag(retriever: HybridRetriever) -> None:
    query = "functional hazard assessment fault tree"
    only_amc = retriever.retrieve(query, top_k=3, doc_types=["AMC"])
    assert all(r.chunk.doc_type == "AMC" for r in only_amc)
    retriever.parent_cs = False
    plain = retriever.retrieve(query, top_k=3)
    assert all("parent_cs" not in r.channel_ranks for r in plain)


def test_parent_cs_not_duplicated_when_already_present(retriever: HybridRetriever) -> None:
    results = retriever.retrieve("25.1309 failure condition", top_k=4)
    ids = [r.chunk.chunk_id for r in results]
    assert ids.count("CS25-1309") == 1
