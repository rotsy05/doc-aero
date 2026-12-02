"""Lookup exact : une question qui cite un article (« CS 25.1309 », « AMC 25-11 »)
récupère directement les chunks de cet article.

Point d'attention : l'identifiant est borné. « 25.130 » ne doit pas matcher
« 25.1309 » et « 25.1309 » ne doit pas matcher « 25.13090 ».
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass

from doc_aero.models import Chunk

# préfixe optionnel, « 25 », séparateur (., -, J, espace), numéro, lettre optionnelle
ARTICLE_REF_RE = re.compile(
    r"(?<![\w.])(?:(?P<prefix>CS|AMC\d*|GM\d*)\s*)?"
    r"25\s?(?P<sep>[.\-]|J|A)\s?(?P<num>\d{1,4})(?P<letter>[A-Z])?(?![\d])",
    re.IGNORECASE,
)
APPENDIX_RE = re.compile(r"\b(?:appendix|annexe)\s+(?P<letter>[A-S])\b", re.IGNORECASE)


@dataclass(frozen=True)
class ArticleRef:
    """Référence trouvée dans la question."""

    raw: str
    kind: str | None  # "CS", "AMC", "GM" ou None si pas de préfixe
    base: str  # identifiant CS de base, ex. "CS 25.1309" ou "Appendix F"
    general_amc: str | None = None  # ex. "AMC 25-11" si la forme « AMC 25-11 » est utilisée


def find_article_refs(text: str) -> list[ArticleRef]:
    """Extrait les références d'articles d'une question (ordre d'apparition, sans doublon)."""
    refs: list[ArticleRef] = []
    for m in ARTICLE_REF_RE.finditer(text):
        prefix = (m.group("prefix") or "").upper() or None
        kind = re.sub(r"\d+$", "", prefix) if prefix else None
        sep = m.group("sep").upper()
        num = m.group("num") + (m.group("letter") or "").upper()
        general = (
            f"{prefix} 25-{m.group('num')}" if (kind in ("AMC", "GM") and sep == "-") else None
        )
        base_sep = sep if sep in ("J", "A") else "."
        refs.append(ArticleRef(m.group(0), kind, f"CS 25{base_sep}{num}", general))
    for m in APPENDIX_RE.finditer(text):
        refs.append(ArticleRef(m.group(0), None, f"Appendix {m.group('letter').upper()}"))
    seen: set[tuple[str | None, str, str | None]] = set()
    unique = []
    for r in refs:
        key = (r.kind, r.base, r.general_amc)
        if key not in seen:
            seen.add(key)
            unique.append(r)
    return unique


class ArticleLookup:
    def __init__(self, chunks: Sequence[Chunk]) -> None:
        self.chunks = list(chunks)

    def lookup(self, question: str, doc_types: Sequence[str] | None = None) -> list[Chunk]:
        """Chunks des articles cités, CS d'abord puis AMC/GM, dans l'ordre du document."""
        found: list[Chunk] = []
        for ref in find_article_refs(question):
            found.extend(self._resolve(ref))
        out, seen = [], set()
        for c in found:
            if c.chunk_id in seen or (doc_types and c.doc_type not in doc_types):
                continue
            seen.add(c.chunk_id)
            out.append(c)
        return out

    def _resolve(self, ref: ArticleRef) -> list[Chunk]:
        if ref.general_amc:
            general = [c for c in self.chunks if c.article_id.upper() == ref.general_amc.upper()]
            if general:
                return general
        base = ref.base
        cs = [c for c in self.chunks if c.article_id == base]
        guidance = [c for c in self.chunks if c.ref_article == base]
        if base.startswith("Appendix"):
            return cs + guidance
        if ref.kind == "CS":
            return cs
        if ref.kind in ("AMC", "GM"):
            kind_only = [c for c in guidance if c.doc_type == ref.kind]
            return kind_only or guidance
        return cs + guidance
