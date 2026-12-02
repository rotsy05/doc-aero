"""Nettoyage du texte : métadonnées en ligne, paragraphes, mots coupés.

Les en-têtes et pieds de page sont déjà retirés à l'extraction (par position).
Ce module reconstruit des paragraphes lisibles à partir des lignes du PDF.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass

from doc_aero.ingestion.pdf_extract import Line

ED_DECISION_RE = re.compile(r"^ED Decision\s+(\S+)")
AMDT_TAG_RE = re.compile(r"\[Amdt\.?\s*(?:No:?\s*)?(25/\d+)[^\]]*\]")
AMDT_LINE_RE = re.compile(r"^(?:\s*\[Amdt[^\]]*\]\s*)+$")
# Restes de l'en-tête/pied de page qui échapperaient au filtrage par position.
RESIDUAL_HEADER_RE = re.compile(
    r"^(Easy Access Rules for Large Aeroplanes|\(CS-25\)$|Powered by EASA eRules|"
    r"Page \d+ of \d+)"
)
# Début de paragraphe : (a), (12), (iv), 1., 2.3, tiret cadratin, puce.
MARKER_RE = re.compile(
    r"^(\([a-z]{1,4}\)|\(\d{1,3}\)|\d{1,2}(\.\d{1,2})*\.?\s|[—–•▪-]\s|[a-z]\.\s)"
)
WORD_RE = re.compile(r"[A-Za-z][A-Za-z\-]*[A-Za-z]")
PARAGRAPH_GAP = 16.5  # interligne normal ≈ 13.4 pt, saut de paragraphe ≈ 19.4 pt


def build_vocabulary(lines: Iterable[Line]) -> Counter[str]:
    """Fréquence des mots du document, pour décider comment recoller les césures."""
    vocab: Counter[str] = Counter()
    for ln in lines:
        vocab.update(w.lower() for w in WORD_RE.findall(ln.text))
    return vocab


def join_hyphenated(left: str, right: str, vocab: Counter[str]) -> str:
    """Recolle deux lignes quand la première finit par un trait d'union.

    « inter- / national » → « international » si cette forme est plus fréquente
    dans le document, sinon on garde le trait d'union (mot composé réel, ex.
    « passenger- / operated » → « passenger-operated »).
    """
    head = left.rstrip()
    tail = right.lstrip()
    m_left = re.search(r"([A-Za-z]+)-$", head)
    m_right = re.match(r"([a-z]+)", tail)
    if not (m_left and m_right):
        return f"{head} {tail}"
    a, b = m_left.group(1).lower(), m_right.group(1)
    if vocab.get(a + b, 0) > vocab.get(f"{a}-{b}", 0):
        return head[:-1] + tail
    return head + tail


def extract_metadata(lines: list[Line]) -> tuple[list[Line], str | None, list[str]]:
    """Retire de la liste les lignes « ED Decision … » et « [Amdt 25/x] ».

    Renvoie (lignes de contenu, ED decision, amendements dans l'ordre d'apparition).
    """
    content: list[Line] = []
    ed_decision: str | None = None
    amendments: list[str] = []
    for ln in lines:
        text = ln.text.strip()
        m = ED_DECISION_RE.match(text)
        if m:
            ed_decision = ed_decision or m.group(1)
            continue
        tags = [f"Amdt {t}" for t in AMDT_TAG_RE.findall(text)]
        if tags:
            amendments.extend(t for t in tags if t not in amendments)
        if AMDT_LINE_RE.match(text):
            continue
        if RESIDUAL_HEADER_RE.match(text):
            continue
        content.append(ln)
    return content, ed_decision, amendments


def latest_amendment(amendments: list[str]) -> str | None:
    """« Amdt 25/24 » est plus récent que « Amdt 25/5 » : on compare le numéro."""
    if not amendments:
        return None
    return max(amendments, key=lambda a: int(a.rsplit("/", 1)[1]))


@dataclass
class Paragraph:
    text: str
    page_start: int
    page_end: int
    heading: bool = False


def lines_to_paragraphs(lines: list[Line], vocab: Counter[str]) -> list[Paragraph]:
    """Regroupe les lignes en paragraphes, en gardant les pages de début et de fin."""
    paragraphs: list[Paragraph] = []
    current: Paragraph | None = None
    prev: Line | None = None
    for ln in lines:
        text = normalize_spaces(ln.text)
        if not text:
            continue
        new_para = (
            prev is None
            or MARKER_RE.match(text) is not None
            or (ln.page == prev.page and ln.y - prev.y > PARAGRAPH_GAP)
            or (ln.page == prev.page and ln.y < prev.y)  # retour en haut (colonne, tableau)
            or abs(ln.size - prev.size) > 1.5
        )
        if new_para or current is None:
            if current is not None:
                paragraphs.append(current)
            current = Paragraph(text, ln.page, ln.page)
        else:
            current.text = join_hyphenated(current.text, text, vocab)
            current.page_end = ln.page
        prev = ln
    if current is not None:
        paragraphs.append(current)
    return paragraphs


def normalize_spaces(text: str) -> str:
    text = text.replace(" ", " ").replace("­", "").replace("\t", " ")
    return re.sub(r"\s{2,}", " ", text).strip()
