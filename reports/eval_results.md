# Résultats d'évaluation

Généré le 2026-12-03 10:14 UTC par `scripts/evaluate.py` - 32 questions couvertes, 8 hors corpus, top-k = 6.

> **Comparaison avec `BAAI/bge-m3` reportée** à la demande de l'utilisateur : construire son index demande environ 3 h d'embeddings sur le CPU de la machine de développement (Intel Core i5 de 2017, 2 cœurs). Seul `intfloat/multilingual-e5-small` est évalué et déployé. Pour reprendre : `scripts/build_index.py --embedding-model BAAI/bge-m3` puis `scripts/evaluate.py --embedding-model intfloat/multilingual-e5-small --embedding-model BAAI/bge-m3 --holdout eval/questions_holdout.yaml`.

## Recherche (questions couvertes)

| Modèle | Configuration | Hit@1 | Hit@3 | Hit@6 | Recall@6 | MRR | Hit@6 sémantique | Hit@6 avec n° d'article | Latence p50 |
|---|---|---|---|---|---|---|---|---|---|
| - | BM25 + lookup | 0.344 | 0.594 | 0.656 | 0.586 | 0.466 | 0.593 | 1.000 | 2 ms |
| - | BM25 + lookup + glossaire | 0.562 | 0.844 | 0.938 | 0.865 | 0.702 | 0.926 | 1.000 | 3 ms |
| intfloat/multilingual-e5-small | vectoriel seul | 0.500 | 0.562 | 0.594 | 0.547 | 0.534 | 0.556 | 0.800 | 16 ms |
| intfloat/multilingual-e5-small | hybride, RRF simple | 0.469 | 0.625 | 0.719 | 0.664 | 0.568 | 0.667 | 1.000 | 17 ms |
| intfloat/multilingual-e5-small | hybride + pondération BM25 | 0.562 | 0.656 | 0.688 | 0.656 | 0.609 | 0.630 | 1.000 | 17 ms |
| intfloat/multilingual-e5-small | hybride + pondération + glossaire | 0.594 | 0.781 | 0.844 | 0.779 | 0.693 | 0.815 | 1.000 | 19 ms |
| intfloat/multilingual-e5-small | hybride + glossaire, sans plafond par article | 0.594 | 0.781 | 0.875 | 0.779 | 0.698 | 0.852 | 1.000 | 19 ms |
| intfloat/multilingual-e5-small | hybride + glossaire + max 2 chunks/article, sans CS mère | 0.594 | 0.781 | 0.875 | 0.789 | 0.698 | 0.852 | 1.000 | 18 ms |
| intfloat/multilingual-e5-small | hybride + glossaire + max 2/article + CS mère (config. retenue) | 0.594 | 0.750 | 0.844 | 0.797 | 0.685 | 0.815 | 1.000 | 18 ms |

## Recherche - jeu held-out (16 questions)

Questions écrites après le gel du glossaire et des réglages : mesure de la généralisation, aucun réglage n'a été fait sur ces résultats.

| Modèle | Configuration | Hit@1 | Hit@3 | Hit@6 | MRR |
|---|---|---|---|---|---|
| - | BM25 + lookup | 0.250 | 0.312 | 0.312 | 0.281 |
| - | BM25 + lookup + glossaire | 0.500 | 0.500 | 0.750 | 0.554 |
| intfloat/multilingual-e5-small | vectoriel seul | 0.312 | 0.438 | 0.500 | 0.375 |
| intfloat/multilingual-e5-small | hybride, RRF simple | 0.375 | 0.500 | 0.562 | 0.440 |
| intfloat/multilingual-e5-small | hybride + pondération BM25 | 0.375 | 0.500 | 0.500 | 0.427 |
| intfloat/multilingual-e5-small | hybride + pondération + glossaire | 0.500 | 0.625 | 0.688 | 0.557 |
| intfloat/multilingual-e5-small | hybride + glossaire, sans plafond par article | 0.500 | 0.562 | 0.750 | 0.570 |
| intfloat/multilingual-e5-small | hybride + glossaire + max 2 chunks/article, sans CS mère | 0.500 | 0.562 | 0.750 | 0.570 |
| intfloat/multilingual-e5-small | hybride + glossaire + max 2/article + CS mère (config. retenue) | 0.500 | 0.688 | 0.812 | 0.622 |

## Génération

| Modèle d'embeddings | Précision des citations | Réponses sans citation | Cite un article attendu | Refus correct (hors corpus) | Faux refus (couvertes) |
|---|---|---|---|---|---|
| intfloat/multilingual-e5-small | 0.986 | 0 | 0.844 | 1.000 | 0.094 |

Précision des citations recalculée sans nouvel appel API, sur les mêmes 40 réponses, avec le vérificateur v2 (citation = article + renvoi `[n]`, l'article doit correspondre à l'extrait n). Avec le vérificateur v1, qui comptait toute mention d'article comme une citation : 0.935.

## Détail par question (hybride)

### intfloat/multilingual-e5-small

| id | style | Hit@6 | rang 1er attendu | top-3 |
|---|---|---|---|---|
| q01 | semantic | 1 | 1 | AMC 25.1309, CS 25.1309, AMC 25.1309 |
| q02 | semantic | 1 | 1 | CS 25.1322, AMC 25.1322, AMC 25.1322 |
| q03 | semantic | 1 | 1 | Appendix J, CS 25.803, Appendix S |
| q04 | semantic | 1 | 3 | AMC 25.813(c), CS 25.813, CS 25.807 |
| q05 | semantic | 1 | 1 | CS 25.812, CS 25.812, CS 25.811 |
| q06 | semantic | 1 | 2 | AMC 25.853, CS 25.853, Appendix F |
| q07 | ref | 1 | 1 | CS 25.571, CS 25.571, AMC 25.571 |
| q08 | semantic | 1 | 2 | AMC 25.207(c) and (d), CS 25.207, AMC 25.145(a) |
| q09 | semantic | 1 | 1 | CS 25.107, AMC 25.111(b), CS 25.111 |
| q10 | semantic | 1 | 2 | AMC 25.149(e), CS 25.149, AMC 25.149 |
| q11 | semantic | 1 | 4 | AMC 25.954, CS 25.954, AMC 25.954 |
| q12 | semantic | 1 | 1 | CS 25.1317, AMC 25.981(a), CS 25.981 |
| q13 | semantic | 0 | - | CS 25.1415, AMC 25.671, CS 25.671 |
| q14 | semantic | 1 | 1 | Appendix M, AMC 25.981(a), CS 25.981 |
| q15 | semantic | 1 | 1 | AMC 25.1457, CS 25.1457, AMC 25.1457 |
| q16 | ref | 1 | 1 | CS 25.1459, AMC 25.1459, AMC 25.1457 |
| q17 | semantic | 1 | 3 | CS 25.1445, CS 25.1447, CS 25.1443 |
| q18 | semantic | 0 | - | AMC 25.734, CS 25.734, AMC 25.788(b) |
| q19 | semantic | 1 | 1 | CS 25.841, AMC 25.783, CS 25.783 |
| q20 | semantic | 1 | 4 | AMC 25.855, CS 25.855, AMC 25.851(b) |
| q21 | semantic | 1 | 4 | AMC 25.855, CS 25.855, AMC 25.855 |
| q22 | semantic | 1 | 1 | Appendix H, AMC to Appendix H, H25.5, Appendix H |
| q23 | semantic | 0 | - | AMC 25.1581, CS 25.1581, AMC 25.1581 |
| q24 | semantic | 0 | - | AMC 25.1322, CS 25.1322, AMC 25.1322 |
| q25 | semantic | 1 | 1 | CS 25.733, AMC 25.734, CS 25.734 |
| q26 | ref | 1 | 1 | AMC 25-11, AMC 25-11, AMC 25-11 |
| q27 | semantic | 1 | 1 | CS 25.1319, AMC to CS 25.1319, Appendix H |
| q28 | semantic | 1 | 1 | AMC 25.21(g), CS 25.21, CS 25.161 |
| q29 | semantic | 1 | 1 | AMC 25.1707, CS 25.1707, AMC 25.1701 |
| q30 | ref | 1 | 1 | Appendix I, Appendix I, CS 25.904 |
| q31 | ref | 1 | 1 | CS 25.562, AMC 25.813(c), CS 25.813 |
| q32 | semantic | 0 | - | CS 25.812, AMC 25.783, CS 25.783 |

