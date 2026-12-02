"""Tests de l'ingestion sur un extrait réel du PDF (6 pages, cf. tests/fixtures/README.md)."""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import pytest

from doc_aero.ingestion.chunking import (
    chunk_document,
    estimate_tokens,
    parse_heading,
)
from doc_aero.ingestion.cleaning import join_hyphenated, latest_amendment
from doc_aero.ingestion.pdf_extract import extract_lines
from doc_aero.models import Chunk

FIXTURE = Path(__file__).parent / "fixtures" / "cs25_excerpt.pdf"


@pytest.fixture(scope="module")
def chunks() -> list[Chunk]:
    return chunk_document(extract_lines(FIXTURE), source_doc="test")


def by_id(chunks: list[Chunk], article_id: str) -> list[Chunk]:
    return [c for c in chunks if c.article_id == article_id]


def test_detected_article_ids(chunks: list[Chunk]) -> None:
    ids = [c.article_id for c in chunks]
    assert ids[:5] == [
        "AMC 25.1305(d)(1)",
        "CS 25.1307",
        "CS 25.1309",
        "CS 25.1321",
        "CS 25.1322",
    ]
    assert "Appendix S" in ids
    assert "AMC to Appendix S, S25.1" in ids


def test_no_residual_headers_or_footers(chunks: list[Chunk]) -> None:
    for c in chunks:
        for marker in ("Easy Access Rules", "Powered by EASA", "of 1495", "ED Decision"):
            assert marker not in c.text, f"{marker!r} trouvé dans {c.chunk_id}"


def test_cs_1309_content_and_metadata(chunks: list[Chunk]) -> None:
    (c,) = by_id(chunks, "CS 25.1309")
    assert c.chunk_id == "CS25-1309"
    assert c.doc_type == "CS"
    assert c.title == "Equipment, systems and installations"
    assert c.amendments == ["Amdt 25/5", "Amdt 25/6", "Amdt 25/19", "Amdt 25/20", "Amdt 25/24"]
    assert c.amendment == "Amdt 25/24"
    assert c.ed_decision == "2020/001/R"
    assert (c.page_start, c.page_end) == (1, 2)
    # Le texte traverse le saut de page sans perdre le paragraphe (b)(1)(i).
    assert "(b) The aeroplane systems and associated components" in c.text
    assert "(i) is extremely improbable; and" in c.text
    assert "[Amdt" not in c.text


def test_paragraph_markers_are_glued_to_text(chunks: list[Chunk]) -> None:
    (c,) = by_id(chunks, "CS 25.1322")
    assert "(i) Red for Warning alert indications." in c.text
    assert "\n(a)\n" not in c.text


def test_amc_has_reference_to_cs(chunks: list[Chunk]) -> None:
    (c,) = by_id(chunks, "AMC 25.1305(d)(1)")
    assert c.doc_type == "AMC"
    assert c.ref_article == "CS 25.1305"


def test_appendix_section_after_interleaved_amc_returns_to_appendix(chunks: list[Chunk]) -> None:
    """S25.10 suit l'« AMC to Appendix S, S25.1 » mais appartient à l'Appendix S."""
    amc = by_id(chunks, "AMC to Appendix S, S25.1")
    assert all("S25.10 General Cabin Arrangement" not in c.text for c in amc)
    appendix = by_id(chunks, "Appendix S")
    assert any("S25.10 General Cabin Arrangement" in c.text for c in appendix)


def test_chunk_ids_are_unique(chunks: list[Chunk]) -> None:
    counts = Counter(c.chunk_id for c in chunks)
    assert max(counts.values()) == 1


def test_long_article_is_split_with_same_article_id() -> None:
    lines = extract_lines(FIXTURE)
    small = chunk_document(lines, source_doc="test", max_tokens=300)
    parts = by_id(small, "CS 25.1309")
    assert len(parts) > 1
    assert all(estimate_tokens(p.text) <= 300 for p in parts)
    assert {p.sub_part for p in parts} >= {"(a)", "(b)"} or any(
        (p.sub_part or "").startswith("(b)") for p in parts
    )
    assert len({p.chunk_id for p in parts}) == len(parts)


@pytest.mark.parametrize(
    ("heading", "article_id", "doc_type", "ref"),
    [
        ("CS 25.1309 Equipment, systems and installations", "CS 25.1309", "CS", None),
        ("CS 25J1011 General", "CS 25J1011", "CS", None),
        ("AMC 25.1309 System design and analysis", "AMC 25.1309", "AMC", "CS 25.1309"),
        ("AMC 25.21(g) Performance in icing", "AMC 25.21(g)", "AMC", "CS 25.21"),
        (
            "AMC 25.109(a) and (b) Accelerate-stop distance",
            "AMC 25.109(a) and (b)",
            "AMC",
            "CS 25.109",
        ),
        (
            "AMC No. 1 to CS 25.101(c) Extrapolation",
            "AMC No. 1 to CS 25.101(c)",
            "AMC",
            "CS 25.101",
        ),
        ("AMC No 2 to CS 25.603(a) Glass", "AMC No. 2 to CS 25.603(a)", "AMC", "CS 25.603"),
        ("AMC to CS 25.1319 Security", "AMC to CS 25.1319", "AMC", "CS 25.1319"),
        ("AMC 25-11 Electronic Flight Deck Displays", "AMC 25-11", "AMC", None),
        ("AMC to Appendix S, S25.10(a) Doors", "AMC to Appendix S, S25.10(a)", "AMC", "Appendix S"),
        ("APPENDIX H – INSTRUCTIONS FOR CONTINUED AIRWORTHINESS", "Appendix H", "CS", None),
        ("GM1 25.1309 Guidance", "GM1 25.1309", "GM", "CS 25.1309"),
    ],
)
def test_parse_heading(heading: str, article_id: str, doc_type: str, ref: str | None) -> None:
    parsed = parse_heading(heading)
    assert parsed is not None
    assert (parsed.article_id, parsed.doc_type, parsed.ref_article) == (article_id, doc_type, ref)


@pytest.mark.parametrize(
    "heading", ["GENERAL", "Part I – Meteorology", "S25.10 General", "(a) foo"]
)
def test_parse_heading_rejects_non_articles(heading: str) -> None:
    assert parse_heading(heading) is None


def test_join_hyphenated_uses_vocabulary() -> None:
    vocab = Counter({"international": 5, "passenger-operated": 3})
    assert join_hyphenated("an inter-", "national rule", vocab) == "an international rule"
    assert (
        join_hyphenated("the passenger-", "operated exit", vocab) == "the passenger-operated exit"
    )
    assert join_hyphenated("plain", "text", vocab) == "plain text"


def test_latest_amendment() -> None:
    assert latest_amendment(["Amdt 25/5", "Amdt 25/24", "Amdt 25/19"]) == "Amdt 25/24"
    assert latest_amendment([]) is None
