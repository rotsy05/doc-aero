"""Extraction du texte du PDF, ligne par ligne, avec la mise en forme.

On garde pour chaque ligne : page, position, taille de police et gras. Ces
informations servent ensuite à repérer les titres d'articles de façon fiable
(dans les Easy Access Rules, ils sont en Calibri-Bold 16 pt), bien mieux qu'une
regex seule, qui confondrait un titre avec une référence croisée en début de ligne.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pymupdf

# Marges (en points) où se trouvent l'en-tête et le pied de page répétés :
# « Easy Access Rules for Large Aeroplanes (CS-25) / SUBPART… » en haut,
# « Powered by EASA eRules  Page X of Y | Jan 2023 » en bas.
HEADER_MARGIN = 88.0
FOOTER_MARGIN = 60.0
BOLD_FLAG = 16


@dataclass(frozen=True)
class Line:
    """Une ligne de texte du PDF (positions en points, page numérotée à partir de 1)."""

    page: int
    x: float
    y: float
    size: float
    bold: bool
    text: str


def _page_lines(page: pymupdf.Page, page_no: int) -> list[Line]:
    height = page.rect.height
    raw: list[Line] = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [s for s in line["spans"] if s["text"].strip()]
            if not spans:
                continue
            x0, y0, _, y1 = line["bbox"]
            if y0 < HEADER_MARGIN or y0 >= height - FOOTER_MARGIN:
                continue
            text = "".join(s["text"] for s in line["spans"]).strip()
            first = spans[0]
            raw.append(
                Line(
                    page=page_no,
                    x=round(x0, 1),
                    y=round(y0, 1),
                    size=round(first["size"], 1),
                    bold=bool(first["flags"] & BOLD_FLAG),
                    text=text,
                )
            )
    return _merge_same_baseline(raw)


def _merge_same_baseline(lines: list[Line], tol: float = 2.5) -> list[Line]:
    """Fusionne les fragments situés sur la même ligne visuelle.

    Word place souvent le marqueur « (a) » et le texte du paragraphe dans deux
    blocs distincts mais alignés : on les recolle en « (a) texte… ».
    """
    clusters: list[list[Line]] = []
    for ln in sorted(lines, key=lambda ln: (ln.y, ln.x)):
        if clusters and abs(clusters[-1][0].y - ln.y) <= tol:
            clusters[-1].append(ln)
        else:
            clusters.append([ln])
    merged: list[Line] = []
    for cluster in clusters:
        parts = sorted(cluster, key=lambda ln: ln.x)
        # Le style (taille, gras) est celui du fragment le plus grand : un titre reste un titre.
        main = max(parts, key=lambda ln: (ln.size, len(ln.text)))
        merged.append(
            Line(
                page=parts[0].page,
                x=parts[0].x,
                y=min(p.y for p in parts),
                size=main.size,
                bold=main.bold,
                text=" ".join(p.text for p in parts),
            )
        )
    return merged


def extract_lines(pdf_path: str | Path, first_page: int = 1) -> list[Line]:
    """Renvoie toutes les lignes utiles du PDF, à partir de `first_page` (1-indexé)."""
    lines: list[Line] = []
    with pymupdf.open(pdf_path) as doc:
        for index in range(first_page - 1, doc.page_count):
            lines.extend(_page_lines(doc[index], index + 1))
    return lines


def pdf_title(pdf_path: str | Path) -> str:
    """Titre du document tiré des métadonnées PDF."""
    with pymupdf.open(pdf_path) as doc:
        return (doc.metadata or {}).get("title") or Path(pdf_path).stem
