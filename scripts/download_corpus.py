"""Documente la source du corpus et vérifie le PDF local.

Le site de l'EASA place ses téléchargements derrière un challenge JavaScript :
un téléchargement automatique (curl, requests) reçoit une page HTML au lieu du
PDF. Ce script ne contourne pas cette protection ; il indique où télécharger le
fichier à la main, puis vérifie son intégrité (SHA-256).

Usage :
    uv run python scripts/download_corpus.py
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

SOURCE_PAGE = (
    "https://www.easa.europa.eu/en/document-library/easy-access-rules/"
    "easy-access-rules-large-aeroplanes-cs-25"
)
PDF_URL = "https://www.easa.europa.eu/en/downloads/136694/en"
TARGET = Path("data/raw/cs25_amdt27.pdf")
SHA256 = "76b28a91ee2a24ef5eea3a72f26fc6d95c9758d9c9342a8070e27b12fd9e28c6"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main() -> int:
    if not TARGET.exists():
        print(
            "PDF absent.\n"
            f"1. Ouvrir {SOURCE_PAGE}\n"
            "2. Télécharger « Easy Access Rules for Large Aeroplanes (CS 25) (Amendment 27) (PDF) »"
            "\n"
            f"   ({PDF_URL})\n"
            f"3. L'enregistrer sous {TARGET}"
        )
        return 1
    digest = sha256(TARGET)
    if digest != SHA256:
        print(f"Attention : SHA-256 inattendu ({digest}). Autre version du document ?")
        return 2
    print(f"OK : {TARGET} (SHA-256 conforme à data/raw/SOURCES.md)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
