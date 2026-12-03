"""PDF CS-25 → chunks JSONL, avec statistiques de contrôle et rapport de vérification.

Usage :
    uv run python scripts/ingest.py --pdf data/raw/cs25_amdt27.pdf \
        --out data/processed/cs25_chunks.jsonl --report reports/ingestion_report.md
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pymupdf

from doc_aero.ingestion.chunking import DEFAULT_MAX_TOKENS, chunk_document, estimate_tokens
from doc_aero.ingestion.pdf_extract import extract_lines, pdf_title
from doc_aero.models import Chunk

EXPECTED_ARTICLES = [
    "CS 25.1309",
    "AMC 25.1309",
    "CS 25.1322",
    "AMC 25.1322",
    "CS 25.571",
    "AMC 25.571",
    "CS 25.803",
    "CS 25.807",
    "CS 25.810",
    "CS 25.853",
    "CS 25.1419",
    "CS 25.1529",
    "CS 25.1583",
    "AMC 25-11",
    "Appendix F",
    "CS 25J1011",
]
CONTROL_ARTICLES = ["CS 25.1309", "CS 25.1322"]


def first_body_page(pdf: Path) -> int:
    """Première page du corps réglementaire (premier signet « SUBPART A »)."""
    with pymupdf.open(pdf) as doc:
        for level, title, page in doc.get_toc():
            if level == 1 and title.upper().startswith("SUBPART"):
                return page
    return 1


def appendix_titles(pdf: Path) -> dict[str, str]:
    """Titres d'annexes tels qu'écrits dans les signets (« Appendix I – Automatic … »)."""
    titles: dict[str, str] = {}
    with pymupdf.open(pdf) as doc:
        for _, title, _ in doc.get_toc():
            parts = title.split(" – ", 1)
            head = parts[0].strip()
            if len(parts) == 2 and head.startswith("Appendix ") and len(head) == len("Appendix X"):
                titles[head] = parts[1].strip()
    return titles


def toc_article_coverage(pdf: Path, chunks: list[Chunk]) -> tuple[int, list[str]]:
    """Compare les articles trouvés aux entrées « CS 25.xxx » des signets du PDF."""
    found = {c.article_id for c in chunks}
    with pymupdf.open(pdf) as doc:
        toc_cs = []
        for _, title, _ in doc.get_toc():
            parts = title.split()
            if len(parts) >= 2 and parts[0] == "CS" and parts[1].startswith("25"):
                toc_cs.append(f"CS {parts[1]}")
    missing = sorted({a for a in toc_cs if a not in found})
    return len(set(toc_cs)), missing


def article_text(chunks: list[Chunk], article_id: str) -> str:
    parts = [c for c in chunks if c.article_id == article_id]
    if not parts:
        return "_(article introuvable)_"
    out = []
    for c in parts:
        label = f" - sous-partie `{c.sub_part}`" if c.sub_part else ""
        out.append(
            f"**`{c.chunk_id}`**{label} - pages {c.page_start}–{c.page_end} - "
            f"~{estimate_tokens(c.text)} tokens\n\n```text\n{c.text}\n```"
        )
    return "\n\n".join(out)


def build_report(pdf: Path, chunks: list[Chunk], max_tokens: int, seed: int) -> tuple[str, dict]:
    by_article: dict[str, list[Chunk]] = defaultdict(list)
    for c in chunks:
        by_article[c.article_id].append(c)
    types = Counter(c.doc_type for c in chunks)
    art_types = Counter(cs[0].doc_type for cs in by_article.values())
    empty = sorted({c.article_id for c in chunks if not c.text.strip()})
    oversized = [c for c in chunks if estimate_tokens(c.text) > max_tokens]
    toc_total, toc_missing = toc_article_coverage(pdf, chunks)
    expected_missing = [a for a in EXPECTED_ARTICLES if a not in by_article]
    no_amdt = sum(
        1 for a, cs in by_article.items() if cs[0].doc_type == "CS" and not cs[0].amendment
    )
    tokens = sorted(estimate_tokens(c.text) for c in chunks)

    stats = {
        "chunks": len(chunks),
        "articles": len(by_article),
        "chunks_by_type": dict(types),
        "articles_by_type": dict(art_types),
        "empty_articles": empty,
        "oversized_chunks": [c.chunk_id for c in oversized],
        "toc_cs_entries": toc_total,
        "toc_cs_missing": toc_missing,
        "expected_missing": expected_missing,
        "cs_articles_without_amendment_tag": no_amdt,
        "tokens_median": tokens[len(tokens) // 2],
        "tokens_max": tokens[-1],
    }

    rng = random.Random(seed)
    pool = sorted(
        a for a, cs in by_article.items() if a not in CONTROL_ARTICLES and any(c.text for c in cs)
    )
    sample = rng.sample(pool, 10)

    lines = [
        "# Rapport d'ingestion - CS-25",
        "",
        f"Source : `{pdf}` - {pdf_title(pdf)}",
        "",
        "Généré par `scripts/ingest.py`. À relire à la main pour valider le découpage.",
        "",
        "## Statistiques de contrôle",
        "",
        "| Indicateur | Valeur |",
        "|---|---|",
        f"| Chunks | {len(chunks)} |",
        f"| Articles distincts | {len(by_article)} |",
        f"| Articles par type | {', '.join(f'{k}: {v}' for k, v in sorted(art_types.items()))} |",
        f"| Chunks par type | {', '.join(f'{k}: {v}' for k, v in sorted(types.items()))} |",
        f"| Articles vides | {len(empty)} {('(' + ', '.join(empty) + ')') if empty else ''} |",
        f"| Chunks > {max_tokens} tokens (estimés) | {len(oversized)} |",
        f"| Taille des chunks (tokens estimés) | médiane {stats['tokens_median']}, "
        f"max {stats['tokens_max']} |",
        f"| Articles CS listés dans les signets du PDF | {toc_total} |",
        f"| … dont absents des chunks | {len(toc_missing)} "
        f"{('(' + ', '.join(toc_missing) + ')') if toc_missing else ''} |",
        f"| Articles CS sans tag `[Amdt 25/x]` | {no_amdt} |",
        "",
        "### Articles attendus",
        "",
        "| Article | Présent | Chunks |",
        "|---|---|---|",
    ]
    for a in EXPECTED_ARTICLES:
        lines.append(
            f"| {a} | {'oui' if a in by_article else '**NON**'} | {len(by_article.get(a, []))} |"
        )
    lines += ["", "## Articles de contrôle", ""]
    for a in CONTROL_ARTICLES:
        c0 = by_article[a][0] if a in by_article else None
        meta = ""
        if c0:
            meta = (
                f"\n\n_Titre :_ {c0.title} - _Subpart :_ {c0.subpart} - _Section :_ {c0.section}"
                f" - _Amendements :_ {', '.join(c0.amendments) or '-'}"
                f" - _ED Decision :_ {c0.ed_decision}"
            )
        lines += [f"### {a}{meta}", "", article_text(chunks, a), ""]
    lines += [f"## 10 articles tirés au hasard (graine {seed})", ""]
    for a in sample:
        c0 = by_article[a][0]
        lines += [
            f"### {a} - {c0.title}",
            "",
            f"_Subpart :_ {c0.subpart} - _Section :_ {c0.section} - "
            f"_Amendements :_ {', '.join(c0.amendments) or '-'}",
            "",
            article_text(chunks, a),
            "",
        ]
    return "\n".join(lines), stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("data/processed/cs25_chunks.jsonl"))
    parser.add_argument("--report", type=Path, default=Path("reports/ingestion_report.md"))
    parser.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    parser.add_argument("--source-doc", default=None, help="Nom du document source")
    parser.add_argument("--seed", type=int, default=25)
    args = parser.parse_args()

    source_doc = args.source_doc or pdf_title(args.pdf).replace("Easy Access Rules", "EAR")
    lines = extract_lines(args.pdf, first_page=first_body_page(args.pdf))
    chunks = chunk_document(
        lines, source_doc=source_doc, max_tokens=args.max_tokens, titles=appendix_titles(args.pdf)
    )

    # Les articles sans texte (ex. annexe réduite à des figures) sont signalés puis écartés.
    report, stats = build_report(args.pdf, chunks, args.max_tokens, args.seed)
    chunks = [c for c in chunks if c.text.strip()]

    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", encoding="utf-8") as f:
        for c in chunks:
            f.write(json.dumps(c.model_dump(), ensure_ascii=False) + "\n")

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(report, encoding="utf-8")

    print(json.dumps(stats, indent=2, ensure_ascii=False))
    print(f"\n{len(chunks)} chunks → {args.out}\nRapport → {args.report}")
    return 1 if stats["expected_missing"] else 0


if __name__ == "__main__":
    sys.exit(main())
