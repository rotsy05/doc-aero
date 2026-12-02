"""Post-vérification des citations : chaque article cité doit figurer dans les extraits fournis.

On compare l'article « de base » : `CS 25.1309(b)(1)` est valide si un extrait de
`CS 25.1309` a été fourni ; `AMC 25.1309` si un extrait d'AMC rattaché à
`CS 25.1309` a été fourni. Les renvois `[n]` doivent désigner un extrait existant.
"""

from __future__ import annotations

import re

from doc_aero.models import Citation, RetrievedChunk

_PARENS = r"(?:\([a-z0-9]{1,4}\))*"
CITATION_RE = re.compile(
    r"(?P<id>"
    r"(?:AMC|GM)\d*\s+No\.?\s*\d+\s+to\s+CS\s*25[.A-Z]\d+[A-Z]?" + _PARENS + r"|"
    r"(?:AMC|GM)\s+to\s+Appendix\s+[A-Z](?:,\s*[A-Z(][\w.() ]*?\d[\w()]*)?|"
    r"(?:AMC|GM)\d*\s+25-\d+|"
    r"(?:AMC|GM)\d*\s+25\s+Subpart\s+[A-Z]|"
    r"(?:CS|AMC\d*|GM\d*)\s*25[.J]\s?\d+[A-Z]?" + _PARENS + r"|"
    r"Appendix\s+[A-Z]\b"
    r")"
)
REF_NUMBER_RE = re.compile(r"\[(\d{1,2})\]")


def article_key(article_id: str) -> tuple[str, str]:
    """Clé de comparaison (type, article CS de base).

    >>> article_key("CS 25.1309(b)(1)")
    ('CS', '25.1309')
    >>> article_key("AMC No. 1 to CS 25.101(c)")
    ('AMC', '25.101')
    """
    text = re.sub(r"\s+", " ", article_id.strip())
    if text.startswith("Appendix"):
        return "CS", text
    m = re.match(r"(AMC|GM)\d*\s+to\s+(Appendix [A-Z])", text)
    if m:
        return m.group(1), m.group(2)
    m = re.match(r"(AMC|GM)\d*\s+(25-\d+|25 Subpart [A-Z])", text)
    if m:
        return m.group(1), m.group(2)
    m = re.match(r"(CS|AMC|GM)\d*.*?25\s?([.A-Z])\s?(\d+[A-Z]?)", text)
    if m:
        sep = "." if m.group(2) == "." else m.group(2)
        return m.group(1), f"25{sep}{m.group(3)}"
    return "", text


def _chunk_keys(r: RetrievedChunk) -> set[tuple[str, str]]:
    c = r.chunk
    keys = {article_key(c.article_id)}
    if c.ref_article:  # un AMC rattaché à CS 25.1309 rend « AMC 25.1309 » valide
        keys.add((c.doc_type, article_key(c.ref_article)[1]))
    return keys


def check_citations(answer: str, sources: list[RetrievedChunk]) -> list[Citation]:
    """Extrait les citations de la réponse et les valide contre les extraits fournis."""
    citations: list[Citation] = []
    seen: set[str] = set()
    source_keys = [_chunk_keys(r) for r in sources]
    for m in CITATION_RE.finditer(answer):
        raw = re.sub(r"\s+", " ", m.group("id")).strip()
        if raw in seen:
            continue
        seen.add(raw)
        key = article_key(raw)
        matches = [i + 1 for i, keys in enumerate(source_keys) if key in keys]
        citations.append(
            Citation(raw=raw, article_id=raw, valid=bool(matches), source_indices=matches)
        )
    for m in REF_NUMBER_RE.finditer(answer):
        n = int(m.group(1))
        raw = f"[{n}]"
        if raw in seen:
            continue
        seen.add(raw)
        valid = 1 <= n <= len(sources)
        article = sources[n - 1].chunk.article_id if valid else "?"
        citations.append(
            Citation(raw=raw, article_id=article, valid=valid, source_indices=[n] if valid else [])
        )
    return citations
