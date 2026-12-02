"""ChromaDB exige SQLite ≥ 3.35. Certains hébergeurs (dont, historiquement, Streamlit
Community Cloud) fournissent une version plus ancienne : on bascule alors sur
`pysqlite3-binary`, qui embarque une SQLite récente.
`ensure_recent_sqlite()` doit être appelée avant d'importer `chromadb`.
"""

from __future__ import annotations

import sqlite3
import sys

MIN_SQLITE = (3, 35, 0)


def ensure_recent_sqlite() -> None:
    if sqlite3.sqlite_version_info >= MIN_SQLITE:
        return
    try:
        import pysqlite3  # type: ignore[import-not-found]
    except ImportError:  # chromadb lèvera une erreur explicite
        return
    sys.modules["sqlite3"] = pysqlite3
