"""Garde-fous de la démo publique : quotas, cache de réponses, clé « apportée » par le visiteur.

Objectif : le coût API reste borné quoi qu'il arrive.
- quota par session (compteur dans `st.session_state`, ici un simple dict) ;
- quota global glissant sur une heure (SQLite, partagé entre sessions et redémarrages) ;
- réponses mises en cache (questions identiques après normalisation) ;
- questions d'exemple précalculées servies sans appel API ;
- la clé d'un visiteur n'est jamais persistée ni loggée.
"""

from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import unicodedata
from collections.abc import MutableMapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from doc_aero.models import Answer

SESSION_COUNT_KEY = "demo_questions_asked"

# Questions d'exemple de la page d'accueil (réponses précalculées par
# scripts/build_demo_cache.py). La dernière est hors corpus : elle montre le refus.
EXAMPLE_QUESTIONS = [
    "Quels sont les objectifs de probabilité pour une condition de panne catastrophique ?",
    "Quelle couleur doivent avoir les alertes de type Warning, Caution et Advisory ?",
    "En combien de temps l'avion doit-il pouvoir être évacué lors de la démonstration ?",
    "Que dit la CS 25.1309 sur les pannes latentes ?",
    "Comment l'avion doit-il être protégé contre les effets de la foudre ?",
    "What are the bird strike requirements for the windshield?",
    "Quelle altitude cabine maximale la pressurisation doit-elle garantir ?",
    "Quelle est la procédure de dégivrage au sol d'un A320 ?",
]


# --------------------------------------------------------------------------- #
# Quotas
# --------------------------------------------------------------------------- #


def session_remaining(state: MutableMapping, limit: int) -> int:
    return max(0, limit - int(state.get(SESSION_COUNT_KEY, 0)))


def session_consume(state: MutableMapping) -> None:
    state[SESSION_COUNT_KEY] = int(state.get(SESSION_COUNT_KEY, 0)) + 1


class GlobalRateLimiter:
    """Fenêtre glissante d'une heure, stockée en SQLite (survit aux redémarrages)."""

    WINDOW_SECONDS = 3600

    def __init__(self, path: Path, limit_per_hour: int) -> None:
        self.path = path
        self.limit = limit_per_hour
        self._lock = threading.Lock()
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.execute("CREATE TABLE IF NOT EXISTS calls (ts REAL NOT NULL)")

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=5)

    def try_acquire(self, now: float | None = None) -> bool:
        """Réserve un appel si la limite horaire n'est pas atteinte."""
        now = time.time() if now is None else now
        with self._lock, self._connect() as db:
            db.execute("DELETE FROM calls WHERE ts < ?", (now - self.WINDOW_SECONDS,))
            (count,) = db.execute("SELECT COUNT(*) FROM calls").fetchone()
            if count >= self.limit:
                return False
            db.execute("INSERT INTO calls (ts) VALUES (?)", (now,))
            return True

    def used(self, now: float | None = None) -> int:
        now = time.time() if now is None else now
        with self._connect() as db:
            (count,) = db.execute(
                "SELECT COUNT(*) FROM calls WHERE ts >= ?", (now - self.WINDOW_SECONDS,)
            ).fetchone()
        return int(count)


# --------------------------------------------------------------------------- #
# Cache de réponses
# --------------------------------------------------------------------------- #


def normalize_question(question: str) -> str:
    """Casse, accents, espaces et ponctuation finale ignorés."""
    text = unicodedata.normalize("NFKD", question.casefold())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = re.sub(r"[\s ]+", " ", text).strip()
    return re.sub(r"[\s?.!;:]+$", "", text)


def cache_key(question: str, top_k: int, doc_types: Sequence[str] | None) -> str:
    types = ",".join(sorted(doc_types)) if doc_types else "*"
    return f"{normalize_question(question)}|k={top_k}|types={types}"


@dataclass
class ResponseCache:
    """Cache mémoire (+ fichier précalculé en lecture seule pour les questions d'exemple)."""

    max_entries: int = 500
    _entries: dict[str, Answer] = field(default_factory=dict)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def get(self, key: str) -> Answer | None:
        with self._lock:
            hit = self._entries.get(key)
        return hit.model_copy(update={"from_cache": True}) if hit else None

    def put(self, key: str, answer: Answer) -> None:
        # On ne met en cache que les vraies réponses (ni erreurs, ni mode dégradé).
        if answer.degraded or not answer.text:
            return
        with self._lock:
            if len(self._entries) >= self.max_entries:
                self._entries.pop(next(iter(self._entries)))
            self._entries[key] = answer

    def __len__(self) -> int:
        return len(self._entries)


@dataclass
class DemoExample:
    question: str
    answer: Answer
    top_k: int
    doc_types: list[str] | None = None


def load_demo_cache(path: Path) -> list[DemoExample]:
    """Questions d'exemple précalculées par `scripts/build_demo_cache.py`."""
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [
        DemoExample(
            question=item["question"],
            answer=Answer.model_validate(item["answer"]),
            top_k=item["top_k"],
            doc_types=item.get("doc_types"),
        )
        for item in data.get("examples", [])
    ]


def seed_cache(cache: ResponseCache, examples: Sequence[DemoExample]) -> None:
    for ex in examples:
        cache.put(cache_key(ex.question, ex.top_k, ex.doc_types), ex.answer)


# --------------------------------------------------------------------------- #
# « Apporte ta clé »
# --------------------------------------------------------------------------- #

API_KEY_RE = re.compile(r"^sk-ant-[A-Za-z0-9_\-]{20,}$")


def looks_like_api_key(value: str | None) -> bool:
    """Contrôle de forme uniquement (la vraie validation est faite par l'API)."""
    return bool(value and API_KEY_RE.match(value.strip()))


@dataclass(frozen=True)
class Decision:
    allowed: bool
    use_visitor_key: bool = False
    reason: str | None = None


def decide(
    state: MutableMapping,
    limiter: GlobalRateLimiter,
    session_limit: int,
    visitor_key: str | None,
    server_key_available: bool,
) -> Decision:
    """Autorise-t-on un appel LLM pour cette question ?

    Avec une clé visiteur : toujours (le coût est pour lui). Sinon, quota de session,
    puis quota global.
    """
    if looks_like_api_key(visitor_key):
        return Decision(True, use_visitor_key=True)
    if not server_key_available:
        return Decision(False, reason="Génération indisponible sur cette instance (pas de clé).")
    if session_remaining(state, session_limit) <= 0:
        return Decision(
            False,
            reason=f"Limite de {session_limit} questions par session atteinte. "
            "Les questions d'exemple restent disponibles, ou ajoutez votre propre clé API.",
        )
    if not limiter.try_acquire():
        return Decision(
            False,
            reason="La démo a atteint sa limite horaire de questions. Réessayez plus tard "
            "ou ajoutez votre propre clé API.",
        )
    session_consume(state)
    return Decision(True)
