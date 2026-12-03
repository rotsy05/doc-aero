"""CLI : `uv run ask "question" [--retrieve-only]`."""

from __future__ import annotations

import argparse
import sys
import textwrap

from doc_aero.config import get_settings
from doc_aero.models import RetrievedChunk


def print_sources(results: list[RetrievedChunk], width: int = 100) -> None:
    for r in results:
        c = r.chunk
        sub = f" {c.sub_part}" if c.sub_part else ""
        channels = ", ".join(
            f"{name}#{r.channel_ranks[name]}={r.channel_scores[name]:.3f}"
            for name in ("lookup", "vector", "bm25", "parent_cs")
            if name in r.channel_ranks
        )
        print(f"[{r.rank}] {c.article_id}{sub} - {c.title} (p. {c.page_start}-{c.page_end})")
        print(f"    score={r.score:.4f}  {channels}")
        print(textwrap.indent(textwrap.shorten(c.text, width * 3), "    "))
        print()


def main(argv: list[str] | None = None) -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(prog="ask", description="Interroger la CS-25 indexée.")
    parser.add_argument("question")
    parser.add_argument("--retrieve-only", action="store_true", help="recherche seule, sans LLM")
    parser.add_argument("--top-k", type=int, default=settings.top_k)
    parser.add_argument(
        "--doc-type", action="append", choices=["CS", "AMC", "GM"], help="filtre (répétable)"
    )
    parser.add_argument("--embedding-model", default=settings.embedding_model)
    args = parser.parse_args(argv)

    from doc_aero.pipeline import Pipeline

    pipeline = Pipeline.from_settings(settings, embedding_model=args.embedding_model)
    if args.retrieve_only:
        print_sources(pipeline.retrieve(args.question, args.top_k, args.doc_type))
        return 0

    answer = pipeline.ask(
        args.question, top_k=args.top_k, doc_types=args.doc_type, stream=sys.stdout
    )
    print("\n")
    if answer.invalid_citations:
        print("Attention : citations absentes des extraits fournis :")
        for c in answer.invalid_citations:
            print(f"   - {c.raw}")
    if answer.degraded:
        print(f"Mode dégradé : {answer.error}")
    print("\nSources :")
    print_sources(answer.sources)
    return 0


if __name__ == "__main__":
    sys.exit(main())
