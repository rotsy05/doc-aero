"""Fonctions de rendu de l'interface, isolées pour être testables sans Streamlit."""

from __future__ import annotations

import html
import re

from doc_aero.retrieval.bm25 import tokenize
from doc_aero.retrieval.glossary import expand_query


def link_citations(text: str, n_sources: int) -> str:
    """Transforme « [2] » en lien cliquable vers l'extrait n°2 (ancre `#src-2`)."""

    def repl(m: re.Match[str]) -> str:
        n = int(m.group(1))
        if 1 <= n <= n_sources:
            return f'<a class="cite" href="#src-{n}">[{n}]</a>'
        return m.group(0)

    return re.sub(r"\[(\d{1,2})\]", repl, text)


def highlight(text: str, question: str) -> str:
    """Échappe le HTML du texte et surligne les termes de la question (hors mots vides)."""
    escaped = html.escape(text)
    # termes de la question + équivalents anglais du glossaire (corpus en anglais)
    query = expand_query(question)
    terms = sorted({t for t in tokenize(query) if len(t) > 2}, key=len, reverse=True)
    if not terms:
        return escaped
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(html.escape(t)) for t in terms) + r")\b", re.IGNORECASE
    )
    return pattern.sub(r"<mark>\1</mark>", escaped)
