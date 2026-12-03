"""Évaluation de la recherche (et, si une clé API est disponible, de la génération).

Usage :
    # vérifier que chaque article attendu contient bien la réponse
    uv run python scripts/evaluate.py --check-evidence

    # recherche seule, comparaison de modèles d'embeddings
    uv run python scripts/evaluate.py --embedding-model intfloat/multilingual-e5-small \
        --embedding-model BAAI/bge-m3

    # + génération (appels API réels : coût ≈ 40 requêtes Haiku)
    uv run python scripts/evaluate.py --with-llm

Métriques :
- Hit@k : au moins un article attendu dans le top-k (questions couvertes)
- Recall@k : part des articles attendus présents dans le top-k
- MRR : rang réciproque du premier article attendu
- précision des citations : citations valides / citations totales
- refus correct : questions hors corpus refusées ; faux refus : questions couvertes refusées
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import yaml

from doc_aero.config import get_settings
from doc_aero.models import Chunk, RetrievedChunk
from doc_aero.retrieval.hybrid import HybridRetriever, build_retriever, load_chunks

KS = (1, 3, 6)
FINAL = "hybride + glossaire + max 2/article + CS mère (config. retenue)"
WITHOUT_PARENT = "hybride + glossaire + max 2 chunks/article, sans CS mère"


@dataclass
class Question:
    id: str
    q: str
    expected: list[str]
    evidence: dict[str, str]
    expect_refusal: bool
    style: str

    @property
    def covered(self) -> bool:
        return not self.expect_refusal


def load_questions(path: Path) -> list[Question]:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [
        Question(
            id=item["id"],
            q=item["q"],
            expected=item.get("expected_articles", []),
            evidence=item.get("evidence", {}),
            expect_refusal=bool(item.get("expect_refusal", False)),
            style=item.get("style", "oos" if item.get("expect_refusal") else "semantic"),
        )
        for item in raw
    ]


# --------------------------------------------------------------------------- #
# Vérification du jeu de questions
# --------------------------------------------------------------------------- #


def check_evidence(questions: list[Question], chunks: list[Chunk]) -> list[str]:
    by_article: dict[str, list[Chunk]] = defaultdict(list)
    for c in chunks:
        by_article[c.article_id].append(c)
    errors = []
    for q in questions:
        for art in q.expected:
            if art not in by_article:
                errors.append(f"{q.id}: article attendu absent du corpus : {art}")
        if q.covered and not q.evidence:
            errors.append(f"{q.id}: aucune preuve (evidence) fournie")
        for art, pattern in q.evidence.items():
            text = "\n".join(c.text for c in by_article.get(art, []))
            if not re.search(pattern, text, re.IGNORECASE):
                errors.append(f"{q.id}: « {pattern} » introuvable dans {art}")
    return errors


# --------------------------------------------------------------------------- #
# Recherche
# --------------------------------------------------------------------------- #


def matches(article_id: str, expected: str) -> bool:
    """« AMC 25.851(a)(1) » compte pour l'attendu « AMC 25.851(a) » (même AMC, paragraphe fils)."""
    return article_id == expected or article_id.startswith(expected + "(")


def retrieval_metrics(results: list[RetrievedChunk], expected: list[str]) -> dict[str, float]:
    articles = [r.chunk.article_id for r in results]
    out: dict[str, float] = {}
    for k in KS:
        top = articles[:k]
        found = [e for e in expected if any(matches(a, e) for a in top)]
        out[f"hit@{k}"] = float(bool(found))
        out[f"recall@{k}"] = len(found) / len(expected)
    first = next(
        (i for i, a in enumerate(articles, start=1) if any(matches(a, e) for e in expected)),
        None,
    )
    out["mrr"] = 1.0 / first if first else 0.0
    return out


def mean(values: list[float]) -> float:
    return statistics.fmean(values) if values else 0.0


def run_retrieval(
    retriever: HybridRetriever,
    questions: list[Question],
    channels: tuple[str, ...],
    top_k: int,
) -> tuple[dict[str, float], list[dict]]:
    rows = []
    latencies = []
    for q in questions:
        if not q.covered:
            continue
        t0 = time.perf_counter()
        results = retriever.retrieve(q.q, top_k=top_k, channels=channels)
        latencies.append(time.perf_counter() - t0)
        m = retrieval_metrics(results, q.expected)
        rows.append(
            {"id": q.id, "style": q.style, **m, "top": [r.chunk.article_id for r in results]}
        )
    summary = {
        key: mean([r[key] for r in rows]) for key in rows[0] if key not in ("id", "style", "top")
    }
    for style in ("semantic", "ref"):
        subset = [r for r in rows if r["style"] == style]
        summary[f"hit@6[{style}]"] = mean([r["hit@6"] for r in subset])
    summary["latency_ms_p50"] = statistics.median(latencies) * 1000
    return summary, rows


# --------------------------------------------------------------------------- #
# Génération
# --------------------------------------------------------------------------- #


def run_generation(
    embedding_model: str, questions: list[Question], top_k: int
) -> tuple[dict, list[dict]]:
    from doc_aero.pipeline import Pipeline

    settings = get_settings()
    pipeline = Pipeline.from_settings(settings, embedding_model=embedding_model)
    if pipeline.llm_for() is None:
        raise SystemExit("ANTHROPIC_API_KEY absente : impossible d'évaluer la génération.")
    rows = []
    for q in questions:
        answer = pipeline.ask(q.q, top_k=top_k)
        article_cites = [c for c in answer.citations if not c.raw.startswith("[")]
        rows.append(
            {
                "id": q.id,
                "covered": q.covered,
                "refused": answer.refused,
                "degraded": answer.degraded,
                "error": answer.error,
                "citations": len(article_cites),
                "valid_citations": sum(c.valid for c in article_cites),
                "invalid": [c.raw for c in article_cites if not c.valid],
                "cited_expected": any(
                    any(matches(s.chunk.article_id, e) for e in q.expected)
                    for c in article_cites
                    for i in c.source_indices
                    for s in [answer.sources[i - 1]]
                ),
                "answer": answer.text,
            }
        )
        print(f"  {q.id} refus={answer.refused} citations={rows[-1]['citations']}", flush=True)
    covered = [r for r in rows if r["covered"]]
    oos = [r for r in rows if not r["covered"]]
    total_cites = sum(r["citations"] for r in rows)
    summary = {
        "citation_precision": sum(r["valid_citations"] for r in rows) / total_cites
        if total_cites
        else 0.0,
        "answers_without_citation": sum(
            1 for r in covered if not r["refused"] and r["citations"] == 0
        ),
        "correct_refusal_rate": mean([float(r["refused"]) for r in oos]),
        "false_refusal_rate": mean([float(r["refused"]) for r in covered]),
        "cites_expected_article": mean([float(r["cited_expected"]) for r in covered]),
        "degraded": sum(r["degraded"] for r in rows),
    }
    return summary, rows


# --------------------------------------------------------------------------- #
# Rapport
# --------------------------------------------------------------------------- #


def fmt(x: float) -> str:
    return f"{x:.3f}"


def write_report(path: Path, payload: dict) -> None:
    lines = [
        "# Résultats d'évaluation",
        "",
        f"Généré le {payload['date']} par `scripts/evaluate.py` - "
        f"{payload['n_covered']} questions couvertes, {payload['n_oos']} hors corpus, top-k = {payload['top_k']}.",
        "",
        "> **Comparaison avec `BAAI/bge-m3` reportée** à la demande de l'utilisateur : "
        "construire son index demande environ 3 h d'embeddings sur le CPU de la machine de "
        "développement (Intel Core i5 de 2017, 2 cœurs). Seul `intfloat/multilingual-e5-small` "
        "est évalué et déployé. Pour reprendre : `scripts/build_index.py --embedding-model "
        "BAAI/bge-m3` puis `scripts/evaluate.py --embedding-model intfloat/multilingual-e5-small "
        "--embedding-model BAAI/bge-m3 --holdout eval/questions_holdout.yaml`.",
        "",
        "## Recherche (questions couvertes)",
        "",
        "| Modèle | Configuration | Hit@1 | Hit@3 | Hit@6 | Recall@6 | MRR | Hit@6 sémantique | Hit@6 avec n° d'article | Latence p50 |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for run in payload["retrieval"]:
        s = run["summary"]
        lines.append(
            f"| {run['model']} | {run['channels']} | {fmt(s['hit@1'])} | {fmt(s['hit@3'])} | "
            f"{fmt(s['hit@6'])} | {fmt(s['recall@6'])} | {fmt(s['mrr'])} | "
            f"{fmt(s['hit@6[semantic]'])} | {fmt(s['hit@6[ref]'])} | {s['latency_ms_p50']:.0f} ms |"
        )
    if payload.get("holdout"):
        lines += [
            "",
            f"## Recherche - jeu held-out ({payload['n_holdout']} questions)",
            "",
            "Questions écrites après le gel du glossaire et des réglages : mesure de la "
            "généralisation, aucun réglage n'a été fait sur ces résultats.",
            "",
            "| Modèle | Configuration | Hit@1 | Hit@3 | Hit@6 | MRR |",
            "|---|---|---|---|---|---|",
        ]
        for run in payload["holdout"]:
            s = run["summary"]
            lines.append(
                f"| {run['model']} | {run['channels']} | {fmt(s['hit@1'])} | {fmt(s['hit@3'])} | "
                f"{fmt(s['hit@6'])} | {fmt(s['mrr'])} |"
            )
    if payload.get("generation"):
        lines += [
            "",
            "## Génération",
            "",
            "| Modèle d'embeddings | Précision des citations | Réponses sans citation | "
            "Cite un article attendu | Refus correct (hors corpus) | Faux refus (couvertes) |",
            "|---|---|---|---|---|---|",
        ]
        for run in payload["generation"]:
            s = run["summary"]
            lines.append(
                f"| {run['model']} | {fmt(s['citation_precision'])} | {s['answers_without_citation']} | "
                f"{fmt(s['cites_expected_article'])} | {fmt(s['correct_refusal_rate'])} | "
                f"{fmt(s['false_refusal_rate'])} |"
            )
    lines += ["", "## Détail par question (hybride)", ""]
    for run in payload["retrieval"]:
        if run["channels"] != FINAL:
            continue
        lines += [
            f"### {run['model']}",
            "",
            "| id | style | Hit@6 | rang 1er attendu | top-3 |",
            "|---|---|---|---|---|",
        ]
        for r in run["rows"]:
            rank = f"{1 / r['mrr']:.0f}" if r["mrr"] else "-"
            lines.append(
                f"| {r['id']} | {r['style']} | {int(r['hit@6'])} | {rank} | {', '.join(r['top'][:3])} |"
            )
        lines.append("")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    settings = get_settings()
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--questions", type=Path, default=Path("eval/questions.yaml"))
    parser.add_argument(
        "--holdout",
        type=Path,
        default=None,
        help="jeu held-out évalué en plus (recherche seule), ex. eval/questions_holdout.yaml",
    )
    parser.add_argument("--embedding-model", action="append", dest="models")
    parser.add_argument("--top-k", type=int, default=settings.top_k)
    parser.add_argument("--check-evidence", action="store_true")
    parser.add_argument("--with-llm", action="store_true")
    parser.add_argument("--report", type=Path, default=Path("reports/eval_results.md"))
    parser.add_argument("--json", type=Path, default=Path("reports/eval_results.json"))
    args = parser.parse_args()

    questions = load_questions(args.questions)
    holdout = load_questions(args.holdout) if args.holdout else []
    chunks = load_chunks(settings.chunks_path)
    errors = check_evidence(questions + holdout, chunks)
    if args.check_evidence:
        for e in errors:
            print("ERREUR", e)
        n = sum(q.covered for q in questions)
        print(f"{len(questions)} questions ({n} couvertes) - {len(errors)} erreur(s)")
        return 1 if errors else 0
    if errors:
        print("Jeu de questions invalide, lancer --check-evidence", file=sys.stderr)
        return 1

    models = args.models or [settings.embedding_model]
    payload: dict = {
        "date": datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        "top_k": args.top_k,
        "n_covered": sum(q.covered for q in questions),
        "n_oos": sum(not q.covered for q in questions),
        "n_holdout": len(holdout),
        "retrieval": [],
        "holdout": [],
        "generation": [],
    }
    # (libellé, canaux, pondération BM25 par couverture, glossaire FR→EN, dépend du modèle)
    variants = [
        ("BM25 + lookup", ("lookup", "bm25"), False, False, False),
        ("BM25 + lookup + glossaire", ("lookup", "bm25"), False, True, False),
        ("vectoriel seul", ("vector",), False, False, True),
        ("hybride, RRF simple", ("lookup", "vector", "bm25"), False, False, True),
        ("hybride + pondération BM25", ("lookup", "vector", "bm25"), True, False, True),
        ("hybride + pondération + glossaire", ("lookup", "vector", "bm25"), True, True, True),
        (
            "hybride + glossaire, sans plafond par article",
            ("lookup", "vector", "bm25"),
            False,
            True,
            True,
        ),
        (WITHOUT_PARENT, ("lookup", "vector", "bm25"), False, True, True),
        (FINAL, ("lookup", "vector", "bm25"), False, True, True),
    ]
    model_free_done = False
    for model in models:
        retriever = build_retriever(
            settings.chunks_path,
            settings.index_dir,
            model,
            settings.models_dir,
            settings.rrf_k,
            settings.channel_candidates,
        )
        for label, channels, weight, expansion, uses_model in variants:
            if not uses_model and model_free_done:
                continue
            retriever.bm25_coverage_weight = weight
            retriever.query_expansion = expansion
            retriever.max_per_article = None if "sans plafond" in label else 2
            retriever.parent_cs = label == FINAL
            for key, qset in (("retrieval", questions), ("holdout", holdout)):
                if not qset:
                    continue
                summary, rows = run_retrieval(retriever, qset, channels, args.top_k)
                name = model if uses_model else "-"
                payload[key].append(
                    {"model": name, "channels": label, "summary": summary, "rows": rows}
                )
                print(
                    f"[{key:9s}] {name:32s} {label:40s} "
                    f"hit@6={summary['hit@6']:.3f} mrr={summary['mrr']:.3f}"
                )
        model_free_done = True
        retriever.bm25_coverage_weight, retriever.query_expansion = False, True
        retriever.max_per_article, retriever.parent_cs = 2, True
        if args.with_llm:
            summary, rows = run_generation(model, questions, args.top_k)
            payload["generation"].append({"model": model, "summary": summary, "rows": rows})
            print(json.dumps(summary, indent=2))

    write_report(args.report, payload)
    args.json.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Rapport → {args.report}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
