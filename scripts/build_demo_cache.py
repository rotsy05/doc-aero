"""Précalcule les réponses des questions d'exemple de la démo (`data/demo_cache.json`).

Ces réponses sont servies sans appel API : la page d'accueil reste instantanée et
gratuite, même si le quota est épuisé ou l'API indisponible.

Usage (appels API réels, ≈ 8 requêtes Haiku) :
    uv run python scripts/build_demo_cache.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

from doc_aero.config import get_settings
from doc_aero.demo_guard import EXAMPLE_QUESTIONS
from doc_aero.generation.prompts import PROMPT_VERSION
from doc_aero.pipeline import Pipeline


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=settings.demo_cache_path)
    parser.add_argument("--top-k", type=int, default=settings.top_k)
    args = parser.parse_args()

    pipeline = Pipeline.from_settings(settings)
    if pipeline.llm_for() is None:
        print("ANTHROPIC_API_KEY absente : impossible de construire le cache.", file=sys.stderr)
        return 1

    examples = []
    for question in EXAMPLE_QUESTIONS:
        answer = pipeline.ask(question, top_k=args.top_k)
        if answer.degraded:
            print(f"ÉCHEC : {question} → {answer.error}", file=sys.stderr)
            return 1
        flag = " [citations invalides]" if answer.invalid_citations else ""
        print(f"OK  {question[:70]} (refus={answer.refused}){flag}")
        examples.append({"question": question, "top_k": args.top_k, "answer": answer.model_dump()})

    payload = {
        "built_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "llm_model": settings.llm_model,
        "embedding_model": settings.embedding_model,
        "prompt_version": PROMPT_VERSION,
        "corpus_version": settings.corpus_version,
        "examples": examples,
    }
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(examples)} réponses → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
