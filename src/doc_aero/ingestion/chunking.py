"""Découpage du texte en articles puis en chunks.

Principe :
1. Les titres sont repérés par leur mise en forme (gras, ≥ 13 pt) : 20 pt = Subpart,
   18 pt = section (« GENERAL », « PERFORMANCE »…), 16 pt = titre d'article ou
   sous-titre. Un titre peut tenir sur plusieurs lignes : on les fusionne.
2. Un titre de 16 pt est un **article** si une regex reconnaît un identifiant
   (`CS 25.1309`, `AMC 25.1309`, `AMC No. 1 to CS 25.101(c)`, `AMC 25-11`,
   `Appendix F`…). Sinon c'est un sous-titre interne à l'article courant.
3. Un article trop long est redécoupé en sous-chunks (par paragraphe (a), (b)…,
   ou 1., 2.…, ou sous-titre) en gardant le même `article_id`.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from doc_aero.ingestion.cleaning import (
    Paragraph,
    build_vocabulary,
    extract_metadata,
    latest_amendment,
    lines_to_paragraphs,
    normalize_spaces,
)
from doc_aero.ingestion.pdf_extract import Line
from doc_aero.models import Chunk

SUBPART_SIZE = 19.5
SECTION_SIZE = 17.5
HEADING_MIN_SIZE = 12.5
HEADING_JOIN_GAP = 30.0
DEFAULT_MAX_TOKENS = 1500
SUBHEADING_Y = -1.0  # marqueur des sous-titres insérés dans les lignes d'un article

_PARENS = r"(?:\([a-z0-9]{1,4}\))+"
_PAREN_LIST = rf"(?:{_PARENS}(?:(?:\s*,\s*|\s+and\s+|\s+or\s+){_PARENS})*)"

# Ordre important : du plus spécifique au plus général.
_ARTICLE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    # AMC 25-11 Electronic Flight Deck Displays (AMC « généraux »)
    ("general", re.compile(r"^(?P<kind>AMC|GM)(?P<n>\d*)\s+25-(?P<num>\d+)\b\s*(?P<title>.*)$")),
    # AMC No. 1 to CS 25.101(c) …
    (
        "numbered_to",
        re.compile(
            rf"^(?P<kind>AMC|GM)\s+No\.?\s*(?P<n>\d+)\s+to\s+CS\s*25(?P<sep>[.A-Z])\s?(?P<num>\d+[A-Z]?)"
            rf"(?P<par>{_PAREN_LIST})?\s*(?P<title>.*)$"
        ),
    ),
    # AMC to CS 25.1319 …
    (
        "to_cs",
        re.compile(
            rf"^(?P<kind>AMC|GM)\s+to\s+CS\s*25(?P<sep>[.A-Z])\s?(?P<num>\d+[A-Z]?)"
            rf"(?P<par>{_PAREN_LIST})?\s*(?P<title>.*)$"
        ),
    ),
    # AMC to Appendix S, S25.10(a) … / AMC to Appendix F, Part IV – …
    (
        "to_appendix",
        re.compile(
            r"^(?P<kind>AMC|GM)\s+to\s+Appendix\s+(?P<app>[A-Z])\b,?\s*"
            rf"(?P<sec>Part\s+[IVX]+|\(SAL\)\s?25\.\d+{_PAREN_LIST}?|[A-Z]\s?25\.\d+{_PAREN_LIST}?)?"
            r"\s*[–-]?\s*(?P<title>.*)$"
        ),
    ),
    # AMC 25 Subpart H …
    ("subpart", re.compile(r"^(?P<kind>AMC|GM)\s+25\s+Subpart\s+(?P<sp>[A-Z])\b\s*(?P<title>.*)$")),
    # AMC 25.1309 … / AMC1 25.1309 / AMC 25J1093(b) / AMC 25.109(a) and (b) …
    (
        "amc",
        re.compile(
            rf"^(?P<kind>AMC|GM)(?P<n>\d*)\s+(?:CS\s*)?25(?P<sep>[.A-Z])\s?(?P<num>\d+[A-Z]?)"
            rf"(?P<par>{_PAREN_LIST})?\s*(?P<title>.*)$"
        ),
    ),
    # CS 25.1309 Equipment, systems and installations / CS 25J1011
    ("cs", re.compile(r"^CS\s*25(?P<sep>[.A-Z])\s?(?P<num>\d+[A-Z]?)\b\s*(?P<title>.*)$")),
    # Appendix F / APPENDIX H – INSTRUCTIONS FOR CONTINUED AIRWORTHINESS
    ("appendix", re.compile(r"^APPENDIX\s+(?P<app>[A-Z])\b\s*[–:-]?\s*(?P<title>.*)$", re.I)),
]


@dataclass(frozen=True)
class ArticleHeading:
    article_id: str
    doc_type: str
    title: str
    ref_article: str | None


def parse_heading(heading: str) -> ArticleHeading | None:
    """Reconnaît un titre d'article et en extrait l'identifiant normalisé.

    >>> parse_heading("CS 25.1309 Equipment, systems and installations").article_id
    'CS 25.1309'
    """
    text = normalize_spaces(heading)
    for name, pattern in _ARTICLE_PATTERNS:
        m = pattern.match(text)
        if not m:
            continue
        g = m.groupdict()
        title = (g.get("title") or "").strip(" –-")
        if name == "cs":
            aid = f"CS 25{g['sep']}{g['num']}"
            return ArticleHeading(aid, "CS", title, None)
        if name == "appendix":
            app = g["app"].upper()
            return ArticleHeading(f"Appendix {app}", "CS", title, None)
        kind = g["kind"]
        if name == "general":
            return ArticleHeading(f"{kind}{g['n']} 25-{g['num']}", kind, title, None)
        if name == "subpart":
            return ArticleHeading(f"{kind} 25 Subpart {g['sp']}", kind, title, None)
        if name == "to_appendix":
            sec = f", {normalize_spaces(g['sec'])}" if g.get("sec") else ""
            return ArticleHeading(
                f"{kind} to Appendix {g['app']}{sec}", kind, title, f"Appendix {g['app']}"
            )
        par = re.sub(r"\s+", " ", g.get("par") or "")
        ref = f"CS 25{g['sep']}{g['num']}"
        if name == "numbered_to":
            aid = f"{kind} No. {g['n']} to {ref}{par}"
        elif name == "to_cs":
            aid = f"{kind} to {ref}{par}"
        else:
            aid = f"{kind}{g['n']} 25{g['sep']}{g['num']}{par}"
        return ArticleHeading(aid, kind, title, ref)
    return None


@dataclass
class _Heading:
    text: str
    size: float
    page: int


@dataclass
class _Article:
    heading: ArticleHeading
    subpart: str | None
    section: str | None
    lines: list[Line] = field(default_factory=list)


def _group_headings(lines: list[Line]) -> list[Line | _Heading]:
    """Fusionne les lignes de titre consécutives en un seul objet `_Heading`."""
    out: list[Line | _Heading] = []
    prev_line: Line | None = None
    for ln in lines:
        is_heading = ln.bold and ln.size >= HEADING_MIN_SIZE
        if is_heading:
            last = out[-1] if out else None
            if (
                isinstance(last, _Heading)
                and prev_line is not None
                and prev_line.page == ln.page
                and 0 < ln.y - prev_line.y < HEADING_JOIN_GAP
                and _same_heading(last, ln)
            ):
                last.text = f"{last.text} {ln.text}"
            else:
                out.append(_Heading(ln.text, ln.size, ln.page))
        else:
            out.append(ln)
        prev_line = ln
    return out


def _same_heading(last: _Heading, ln: Line) -> bool:
    """La ligne `ln` prolonge-t-elle le titre `last` ?

    Même niveau (section/section ou article/article), ou petite ligne de suite
    (13–14,5 pt) sous un titre d'annexe en 18 pt.
    """
    same_level = (ln.size < SECTION_SIZE) == (last.size < SECTION_SIZE)
    continuation = last.size >= SECTION_SIZE and ln.size < 15.5
    return same_level or continuation


def _clean_section_title(text: str) -> str:
    return normalize_spaces(text).replace(" - ", " – ")


APPENDIX_SECTION_RE = re.compile(r"^(\(SAL\)\s?25\.\d+|[A-Z]\s?25\.\d+|Part\s+[IVX]+\s*[–-])")


def split_articles(lines: list[Line]) -> list[_Article]:
    """Regroupe les lignes en articles, avec leur contexte hiérarchique.

    Particularité des annexes : dans les Easy Access Rules, les « AMC to Appendix X »
    sont intercalés entre les sections de l'annexe (S25.1, AMC…, S25.10, AMC…).
    Un titre de section d'annexe (« S25.10 … », « Part II – … ») rouvre donc
    l'annexe en cours au lieu d'être rattaché à l'AMC qui précède.
    """
    articles: list[_Article] = []
    current: _Article | None = None
    appendix: ArticleHeading | None = None
    subpart: str | None = None
    section: str | None = None

    def open_article(heading: ArticleHeading) -> _Article:
        article = _Article(heading, subpart, section)
        articles.append(article)
        return article

    for item in _group_headings(lines):
        if not isinstance(item, _Heading):
            if current is not None:
                current.lines.append(item)
            continue

        text = normalize_spaces(item.text)
        parsed = parse_heading(text)
        if item.size >= SUBPART_SIZE:
            subpart, section, current, appendix = _clean_section_title(text), None, None, None
            continue
        if parsed is not None and parsed.article_id.startswith("Appendix"):
            # « APPENDIX H – … » (capitales, 16 ou 18 pt) est une annexe de CS-25 ;
            # « Appendix 1 – … » / « Appendix A – Example… » est interne à un AMC.
            if text.startswith("APPENDIX"):
                appendix = parsed
                current = open_article(parsed)
                continue
            parsed = None
        if item.size >= SECTION_SIZE:
            section, current = _clean_section_title(text), None
            continue
        if parsed is not None:
            current = open_article(parsed)
            continue
        if (
            appendix is not None
            and APPENDIX_SECTION_RE.match(text)
            and (current is None or current.heading is not appendix)
        ):
            current = open_article(appendix)
        if current is not None:
            current.lines.append(Line(item.page, 72.0, SUBHEADING_Y, 16.0, True, text))
    return articles


# --------------------------------------------------------------------------- #
# Sous-découpage
# --------------------------------------------------------------------------- #


def estimate_tokens(text: str) -> int:
    """Approximation : ~4 caractères par token pour de l'anglais technique."""
    return max(1, len(text) // 4)


def _tokens(paras: list[Paragraph]) -> int:
    return estimate_tokens("\n".join(p.text for p in paras))


_LETTER_RE = re.compile(r"^\(([a-z])\)\s")
_NUMBER_RE = re.compile(r"^(\d{1,2})\.?\s")


def _sequence_boundaries(
    paras: list[Paragraph], regex: re.Pattern[str], letters: bool
) -> list[int]:
    """Indices des paragraphes qui suivent une séquence (a),(b),(c)… ou 1, 2, 3…"""
    expected = "a" if letters else "1"
    idx: list[int] = []
    for i, p in enumerate(paras):
        m = regex.match(p.text)
        if m and m.group(1) == expected:
            idx.append(i)
            expected = chr(ord(expected) + 1) if letters else str(int(expected) + 1)
    return idx


def _label(p: Paragraph) -> str | None:
    if p.heading:
        return p.text[:60]
    m = _LETTER_RE.match(p.text)
    if m:
        return f"({m.group(1)})"
    m = _NUMBER_RE.match(p.text)
    if m:
        return f"§{m.group(1)}"
    return None


def _segments(paras: list[Paragraph]) -> list[list[Paragraph]]:
    """Coupe aux frontières de plus haut niveau : sous-titres, puis (a)(b)…, puis 1. 2.…"""
    candidates = [
        [i for i, p in enumerate(paras) if p.heading],
        _sequence_boundaries(paras, _LETTER_RE, letters=True),
        _sequence_boundaries(paras, _NUMBER_RE, letters=False),
    ]
    bounds = next((b for b in candidates if len(b) >= 2), None)
    if bounds is None:
        return [[p] for p in paras]
    cuts = sorted({0, *bounds})
    ends = [*cuts[1:], len(paras)]
    return [paras[a:b] for a, b in zip(cuts, ends, strict=True) if paras[a:b]]


def _pack(paras: list[Paragraph], max_tokens: int, depth: int = 0) -> list[list[Paragraph]]:
    """Regroupe des segments consécutifs sans dépasser `max_tokens`, récursivement."""
    groups: list[list[Paragraph]] = []
    segments = _segments(paras)
    for seg in segments:
        if _tokens(seg) > max_tokens:
            if len(seg) > 1 and len(segments) > 1 and depth < 4:
                # le segment a sa propre structure interne : on la découpe à son tour
                groups.extend(_pack(seg, max_tokens, depth + 1))
            elif len(seg) > 1:
                groups.extend(_pack_flat(seg, max_tokens))
            else:
                groups.extend([[piece] for piece in _split_long_paragraph(seg[0], max_tokens)])
            continue
        if groups and _tokens(groups[-1] + seg) <= max_tokens:
            groups[-1] = groups[-1] + seg
        else:
            groups.append(list(seg))
    return groups


def _pack_flat(paras: list[Paragraph], max_tokens: int) -> list[list[Paragraph]]:
    groups: list[list[Paragraph]] = []
    for p in paras:
        for piece in _split_long_paragraph(p, max_tokens):
            if groups and _tokens(groups[-1] + [piece]) <= max_tokens:
                groups[-1].append(piece)
            else:
                groups.append([piece])
    return groups


def _split_long_paragraph(p: Paragraph, max_tokens: int) -> list[Paragraph]:
    """Un paragraphe géant (souvent un tableau) est coupé entre phrases."""
    if estimate_tokens(p.text) <= max_tokens:
        return [p]
    pieces: list[Paragraph] = []
    buf = ""
    for sentence in re.split(r"(?<=[.;:])\s+", p.text):
        if buf and estimate_tokens(f"{buf} {sentence}") > max_tokens:
            pieces.append(Paragraph(buf, p.page_start, p.page_end))
            buf = sentence
        else:
            buf = f"{buf} {sentence}".strip()
    if buf:
        pieces.append(Paragraph(buf, p.page_start, p.page_end))
    return pieces


def _group_label(group: list[Paragraph], index: int) -> str:
    labels = [lbl for lbl in (_label(p) for p in group) if lbl]
    first = _label(group[0])
    if first is None:
        return f"part {index + 1}"
    same_kind = [lbl for lbl in labels if lbl[0] == first[0] and len(lbl) <= 6]
    last = same_kind[-1] if same_kind else first
    if not group[0].heading and len(same_kind) > 1 and _order(last) > _order(first):
        return f"{first}–{last}"
    return first


def _order(label: str) -> int:
    """Rang d'un libellé « (c) » ou « §3 », pour n'afficher que des plages croissantes."""
    inner = label.strip("()§")
    if inner.isdigit():
        return int(inner)
    return ord(inner[0]) - ord("a") if inner else 0


def _short(heading: str) -> str:
    """« Part III – Test Method to… » → « Part III » ; sinon les premiers mots."""
    head = re.split(r"\s[–-]\s|:", heading, maxsplit=1)[0].strip()
    return head if len(head) <= 30 else " ".join(head.split()[:4])


def _slug(text: str) -> str:
    """« CS 25.1309 » → « CS25-1309 », « AMC 25.21(g) » → « AMC25-21-g »."""
    s = re.sub(r"^(CS|AMC\d*|GM\d*) 25", r"\g<1>25", text)
    s = s.replace(" No. ", "No").replace(" to ", "-to-")
    s = re.sub(r"[^A-Za-z0-9]+", "-", s)
    return s.strip("-")


def article_to_chunks(
    article: _Article,
    vocab: Counter[str],
    source_doc: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    used_ids: set[str] | None = None,
) -> list[Chunk]:
    """Transforme un article en un ou plusieurs chunks."""
    used_ids = used_ids if used_ids is not None else set()
    content, ed_decision, amendments = extract_metadata(article.lines)

    paras: list[Paragraph] = []
    block: list[Line] = []
    for ln in content:
        if ln.y == SUBHEADING_Y:  # sous-titre interne (marqué par split_articles)
            paras.extend(lines_to_paragraphs(block, vocab))
            block = []
            paras.append(Paragraph(ln.text, ln.page, ln.page, heading=True))
        else:
            block.append(ln)
    paras.extend(lines_to_paragraphs(block, vocab))

    pages = [ln.page for ln in article.lines]
    groups = (
        [paras] if _tokens(paras) <= max_tokens or len(paras) <= 1 else _pack(paras, max_tokens)
    )

    chunks: list[Chunk] = []
    base = _slug(article.heading.article_id)
    context: str | None = None  # dernier sous-titre rencontré, pour situer les sous-chunks
    for i, group in enumerate(groups):
        sub_part = None
        if len(groups) > 1:
            sub_part = _group_label(group, i)
            if context and not group[0].heading:
                sub_part = f"{_short(context)} {sub_part}"
        for p in group:
            if p.heading:
                context = p.text
        chunk_id = base + (
            f"-{_slug(_short(sub_part) if group[0].heading else sub_part)[:24]}" if sub_part else ""
        )
        candidate, n = chunk_id, 2
        while candidate in used_ids:
            candidate, n = f"{chunk_id}-{n}", n + 1
        used_ids.add(candidate)
        if group:
            page_start = min(p.page_start for p in group)
            page_end = max(p.page_end for p in group)
        else:  # article vide (ex. « Reserved » réduit au titre)
            page_start = page_end = min(pages) if pages else 0
        chunks.append(
            Chunk(
                chunk_id=candidate,
                article_id=article.heading.article_id,
                doc_type=article.heading.doc_type,  # type: ignore[arg-type]
                title=article.heading.title,
                ref_article=article.heading.ref_article,
                subpart=article.subpart,
                section=article.section,
                sub_part=sub_part,
                amendment=latest_amendment(amendments),
                amendments=amendments,
                ed_decision=ed_decision,
                source_doc=source_doc,
                page_start=page_start,
                page_end=page_end,
                text="\n".join(p.text for p in group),
            )
        )
    return chunks


def chunk_document(
    lines: list[Line],
    source_doc: str,
    max_tokens: int = DEFAULT_MAX_TOKENS,
    titles: dict[str, str] | None = None,
) -> list[Chunk]:
    """Point d'entrée : lignes du PDF → liste de chunks.

    `titles` permet de remplacer un titre (ex. titres d'annexes en capitales dans le
    corps du texte, mais correctement casés dans les signets du PDF).
    """
    vocab = build_vocabulary(lines)
    used: set[str] = set()
    chunks: list[Chunk] = []
    for article in split_articles(lines):
        if titles and article.heading.article_id in titles:
            h = article.heading
            article.heading = ArticleHeading(
                h.article_id, h.doc_type, titles[h.article_id], h.ref_article
            )
        chunks.extend(article_to_chunks(article, vocab, source_doc, max_tokens, used))
    return chunks
