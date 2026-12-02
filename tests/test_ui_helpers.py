"""Tests des fonctions de rendu de l'interface."""

from doc_aero.ui_helpers import highlight, link_citations


def test_link_citations_only_for_existing_sources() -> None:
    out = link_citations("A [1], B [3].", n_sources=2)
    assert '<a class="cite" href="#src-1">[1]</a>' in out
    assert "[3]" in out and "#src-3" not in out


def test_highlight_escapes_html_and_marks_terms() -> None:
    out = highlight("Red for <Warning> alert", "couleur warning")
    assert "&lt;<mark>Warning</mark>&gt;" in out
    assert "<script>" not in highlight("<script>x</script>", "x")
