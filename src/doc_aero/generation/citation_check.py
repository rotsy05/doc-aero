"""Post-vérification des citations.

Le prompt impose la forme « (CS 25.1309(b) [2]) » : identifiant d'article suivi du numéro
de l'extrait. Une **citation** est donc un identifiant d'article accolé à un renvoi `[n]`
(au plus quelques mots d'écart, ex. « AMC 25.1309 §8 b [1] »). Elle est valide si
l'extrait n°n porte bien cet article (on compare l'article « de base » : `CS 25.1309(b)(1)`
correspond à un extrait de `CS 25.1309`).

Un identifiant cité **sans** renvoi `[n]` n'est pas une citation : c'est une simple mention,
par exemple « l'AMC 25.1309 ne figure pas dans les extraits ». Le vérifier produisait de
faux avertissements. Un renvoi `[n]` seul doit désigner un extrait existant.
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


MAX_GAP = 40  # caractères tolérés entre l'identifiant et son renvoi « [n] »
_SEGMENT_BREAK = re.compile(r"[;\n]|\[\d{1,2}\]")


def check_citations(answer: str, sources: list[RetrievedChunk]) -> list[Citation]:
    """Extrait les citations « article [n] » et les valide contre l'extrait n°n."""
    citations: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    source_keys = [_chunk_keys(r) for r in sources]
    previous_end = 0
    previous_article: str | None = None
    for ref in REF_NUMBER_RE.finditer(answer):
        n = int(ref.group(1))
        window = answer[previous_end : ref.start()]
        # « [1][3] » ou « [1], [3] » : le second renvoi se rattache au même article
        if previous_article and re.fullmatch(r"[\s,et]*", window):
            article = previous_article
        else:
            # segment courant : depuis le dernier « ; », retour à la ligne ou renvoi
            breaks = list(_SEGMENT_BREAK.finditer(window))
            segment_start = breaks[-1].end() if breaks else 0
            segment = window[segment_start:]
            matches = list(CITATION_RE.finditer(segment))
            last = matches[-1] if matches else None
            attached = last is not None and len(segment) - last.end() <= MAX_GAP
            article = re.sub(r"\s+", " ", last.group("id")).strip() if attached else None
        previous_end, previous_article = ref.end(), article

        in_range = 1 <= n <= len(sources)
        key = (article or f"[{n}]", n)
        if key in seen:
            continue
        seen.add(key)
        if article is None:  # renvoi seul
            citations.append(
                Citation(
                    raw=f"[{n}]",
                    article_id=sources[n - 1].chunk.article_id if in_range else "?",
                    valid=in_range,
                    source_indices=[n] if in_range else [],
                )
            )
            continue
        valid = in_range and article_key(article) in source_keys[n - 1]
        citations.append(
            Citation(
                raw=f"{article} [{n}]",
                article_id=article,
                valid=valid,
                source_indices=[n] if in_range else [],
            )
        )
    return citations
