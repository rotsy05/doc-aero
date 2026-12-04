# DocAero - assistant sourcé sur la réglementation CS-25

[![CI](https://github.com/rotsy05/doc-aero/actions/workflows/ci.yml/badge.svg)](https://github.com/rotsy05/doc-aero/actions/workflows/ci.yml)

**Posez une question en français ou en anglais sur la certification des avions de ligne (EASA CS-25) :
DocAero retrouve les articles pertinents et rédige une réponse où chaque affirmation cite son article.**
Pas de source, pas de réponse : si la documentation indexée ne contient pas l'information, l'assistant le dit.

**Démo : https://doc-aero.streamlit.app** - aucune installation, questions d'exemple instantanées.
Si l'app est en veille, cliquez sur le bouton de réveil (environ 1 minute).

![Interface de DocAero](docs/screenshot.png)

> Outil d'aide à la recherche documentaire, **pas un outil de conformité**. Seul le texte officiel publié
> par l'EASA fait foi.

---

## En bref

| | |
|---|---|
| **Corpus** | EASA *Easy Access Rules for Large Aeroplanes (CS-25)*, **Amendment 27** - 1 495 pages, 807 articles (CS, AMC, annexes) → 1 361 chunks |
| **Recherche** | hybride : lookup exact par n° d'article + vectorielle multilingue (ChromaDB) + BM25, fusion RRF |
| **Génération** | LLM Haiku (API Anthropic), réponse en streaming, citation après chaque affirmation, citations vérifiées automatiquement |
| **Évaluation** | 40 questions de référence (dont 8 hors corpus) + 16 questions *held-out* ; réponse attendue vérifiée dans le texte |
| **Démo publique** | coût API borné : quotas par session et par heure, cache, exemples précalculés, « apportez votre clé », mode dégradé |
| **Stack** | Python 3.11, uv, PyMuPDF, ONNX Runtime, ChromaDB, rank-bm25, Anthropic SDK, Streamlit - sans LangChain |

## Architecture

```mermaid
flowchart LR
    PDF["PDF CS-25<br/>1 495 pages"] --> ING["Ingestion<br/>PyMuPDF, découpage par article"]
    ING --> JSONL[("Chunks JSONL<br/>1 361 chunks")]
    JSONL --> IDX["Indexation hors ligne"]
    IDX --> CH[("ChromaDB<br/>embeddings e5")]
    IDX --> BM[("BM25")]
    Q["Question FR ou EN"] --> LK["Lookup exact<br/>ex. CS 25.1309"]
    Q --> GL["Glossaire FR vers EN"]
    GL --> BM
    Q --> CH
    LK --> RRF["Fusion RRF k=60<br/>max 2 chunks par article<br/>+ CS mère des AMC"]
    CH --> RRF
    BM --> RRF
    RRF --> LLM["LLM Haiku<br/>extraits numérotés"]
    LLM --> CC["Vérification<br/>des citations"]
    CC --> UI["Streamlit<br/>réponse et sources"]
```

1. **Ingestion** (`src/doc_aero/ingestion/`) - extraction ligne par ligne avec la mise en forme ; les titres
   d'articles sont repérés par leur style (gras 16 pt), puis l'identifiant est normalisé par regex
   (`CS 25.1309`, `AMC 25.21(g)`, `AMC No. 1 to CS 25.101(c)`, `AMC 25-11`, `Appendix F`…). En-têtes et pieds
   de page retirés par position, tags `[Amdt 25/x]` extraits en métadonnées, articles longs redécoupés par
   paragraphe `(a)`, `(b)`… en gardant le même `article_id`. Contrôle : les 439 articles CS des signets du
   PDF sont tous retrouvés ([rapport d'ingestion](reports/ingestion_report.md)).
2. **Recherche** (`src/doc_aero/retrieval/`) - trois canaux fusionnés par *Reciprocal Rank Fusion* ;
   le lookup exact a la priorité quand la question cite un article.
3. **Génération** (`src/doc_aero/generation/`) - prompt versionné : uniquement les extraits fournis,
   citation `(CS 25.1309(b) [1])` après chaque affirmation, distinction exigence (CS) / moyen de
   conformité (AMC), phrase de refus explicite. Chaque citation est ensuite comparée aux extraits fournis ;
   une citation hors contexte est signalée dans l'interface et journalisée.
4. **Interface** (`app/streamlit_app.py`) - réponse à gauche avec citations cliquables, extraits à droite,
   **mode transparence** qui affiche le rang et le score de chaque canal de recherche.

## Résultats d'évaluation

Jeu principal : 32 questions couvertes (majoritairement en français, sur un corpus en anglais), 8 hors
corpus. Pour chaque question, un test automatique vérifie que l'article attendu contient bien la réponse
(`scripts/evaluate.py --check-evidence`). Détail complet : [`reports/eval_results.md`](reports/eval_results.md).

**Recherche - Hit@6** (au moins un article attendu dans les 6 extraits) **et MRR**, `multilingual-e5-small` :

| Configuration | Jeu principal Hit@6 | MRR | Held-out Hit@6 | MRR |
|---|---|---|---|---|
| BM25 + lookup | 0,656 | 0,466 | 0,312 | 0,281 |
| Vectoriel seul | 0,594 | 0,534 | 0,500 | 0,375 |
| Hybride, RRF simple | 0,719 | 0,568 | 0,562 | 0,440 |
| Hybride + glossaire FR→EN + max 2 chunks/article | 0,875 | 0,698 | 0,750 | 0,570 |
| **… + CS mère de chaque AMC retenu (retenue)** | **0,844** | **0,685** | **0,812** | **0,622** |

Le jeu *held-out* (16 questions) a été écrit **après** le gel des réglages : il mesure si les gains
généralisent. Sur ces jeux, BM25 + glossaire seul fait presque aussi bien que l'hybride : avec e5-small,
le canal vectoriel apporte surtout des gains de rang (MRR) - voir « Choix du modèle d'embeddings ».

**Génération** (40 questions, modèle Haiku, prompt v2, recherche avec CS mère, `scripts/evaluate.py --with-llm`) :

| Mesure | Résultat |
|---|---|
| Citations valides (article cité = article de l'extrait [n] désigné) | 99 % (138/140) |
| Réponse qui cite un article attendu (questions couvertes) | 84 % |
| Refus correct sur les questions hors corpus | 100 % (8/8) |
| Faux refus sur les questions couvertes | 9 % (3/32) |
| Réponses couvertes sans aucune citation | 0 |
| Réponses tronquées par la limite de 800 tokens | 5 % (2/40) |

Les 3 faux refus correspondent aux questions où la recherche ne trouve pas l'article attendu :
le modèle refuse au lieu d'inventer, comme prévu. Quand un AMC est retenu, sa **CS mère**
(l'exigence qu'il permet de démontrer) est ajoutée juste après lui : le modèle peut alors citer
l'exigence elle-même au lieu de la citer d'après le texte de l'AMC (citations valides 85 % → 93 %).
Est compté comme citation un article suivi de son renvoi `[n]`, et il doit correspondre à
l'extrait n : une simple mention (« l'AMC 25.1309 ne figure pas dans les extraits ») n'est pas
vérifiée, une attribution au mauvais extrait l'est (99 % avec ce vérificateur plus strict).
Les citations invalides restantes sont signalées dans l'interface et journalisées
(`logs/queries.jsonl`).

## Choix techniques et alternatives écartées

| Choix | Pourquoi | Alternative écartée |
|---|---|---|
| **Pipeline écrit à la main**, pas de LangChain / LlamaIndex | ~2 800 lignes lisibles (interface comprise), chaque étape testable et débogable ; le mode transparence expose l'intérieur du pipeline | un framework aurait masqué la fusion, le lookup et la vérification des citations derrière des abstractions |
| **Découpage par article** | l'article est l'unité de citation réglementaire : un chunk = une référence vérifiable | découpage par taille fixe : coupe les exigences au milieu, citations imprécises |
| **Titres détectés par la mise en forme** | une regex seule confond un titre avec une référence croisée en début de ligne (« CS 25.1309(b) apply to… ») et rate les titres sur deux lignes | regex seule, ou signets du PDF (incomplets : 4 annexes absentes) |
| **Recherche hybride** | le vectoriel comprend le sens (FR → EN), BM25 les termes exacts (« HIRF », « 10-9 », « VMCG »), le lookup les numéros d'article | vectoriel seul : 0,59 de Hit@6 contre 0,88 en hybride |
| **Glossaire FR → EN pour BM25** | gratuit, déterministe, fonctionne même sans LLM ; +0,16 de Hit@6 confirmé sur le held-out | traduire la question par LLM : un appel API de plus par question |
| **ONNX Runtime** pour les embeddings | pas de PyTorch (~800 Mo), démarrage rapide, faible empreinte sur un hébergement gratuit | `sentence-transformers` (plus de wheel PyTorch récente pour macOS Intel) |
| **Modèle Haiku** | rapide et peu coûteux ; la qualité vient des extraits fournis, pas de la mémoire du modèle | un modèle plus gros : plus cher sans gain mesuré sur une tâche de reformulation sourcée |
| **Streamlit Community Cloud** | démo publique gratuite déployée depuis le dépôt GitHub ; index Chroma versionné (4 Mo) : rien de coûteux n'est recalculé au démarrage | Hugging Face Spaces : le SDK Docker y est devenu payant et le SDK Streamlit natif n'existe plus ; API + front séparés : plus de code pour une démo |

Toutes les décisions (et les écarts à la spécification initiale) sont tracées dans
[`reports/decisions.md`](reports/decisions.md).

### Choix du modèle d'embeddings

Deux candidats multilingues étaient prévus : `intfloat/multilingual-e5-small` (118 M paramètres,
470 Mo) et `BAAI/bge-m3` (568 M paramètres, 2,3 Go). **Seul e5-small est évalué et déployé** : la
comparaison avec bge-m3 a été reportée, car son index demandait environ 3 h d'embeddings sur le CPU de
développement (Intel i5 de 2017). e5-small reste adapté à l'offre gratuite de Streamlit Community Cloud
(~2,7 Go de RAM) : ~0,1 s de recherche par question, ~1 Go de mémoire au pic (mesuré). Le code gère déjà bge-m3 ; la commande pour
reprendre la comparaison est dans [`reports/eval_results.md`](reports/eval_results.md).

## Démo publique : coûts maîtrisés

- clé API d'un *Workspace* Anthropic dédié, avec **plafond de dépense mensuel** fixé dans la Console ;
- **10 questions par session**, **100 par heure** pour toute la démo (compteur SQLite partagé) ;
- question tronquée à 500 caractères, `max_tokens` = 800, top-k ≤ 8 ;
- questions d'exemple **précalculées** (aucun appel API) et cache des questions déjà posées ;
- **« apportez votre clé »** : champ optionnel, utilisé pour la session seulement, jamais stocké ni journalisé ;
- **mode dégradé** : si l'API échoue ou si le quota est atteint, les extraits sources restent affichés ;
  aucune stack trace n'est jamais montrée.

## Lancer en local

```bash
uv sync
uv run python scripts/download_corpus.py      # indique où télécharger le PDF EASA, vérifie son SHA-256
uv run python scripts/ingest.py --pdf data/raw/cs25_amdt27.pdf
uv run python scripts/build_index.py           # ~20 min sur un CPU portable (e5-small)
uv run ask "Quelle couleur pour les alertes Caution ?" --retrieve-only
cp .env.example .env                           # puis renseigner ANTHROPIC_API_KEY
uv run ask "Quelle couleur pour les alertes Caution ?"
uv run streamlit run app/streamlit_app.py
uv run python scripts/evaluate.py --holdout eval/questions_holdout.yaml
uv run pytest && uv run ruff check .
```

## Limites connues

- **Tableaux et formules** : extraits en texte linéaire ; les exposants sont aplatis (« 10⁻⁹ » → « 10-9 »).
- **Figures** ignorées (l'Appendix A, uniquement des schémas, n'est pas indexée).
- **Une seule version** du corpus (Amendment 27) ; pas de comparaison entre amendements.
- **Glossaire** FR → EN rédigé à la main (178 termes) : une question sur un sujet hors glossaire repose sur
  le seul canal vectoriel.
- Jeu d'évaluation de taille modeste (32 + 16 questions couvertes) : une question = 3 à 6 points de Hit@6.

## Pistes d'amélioration

Reranker cross-encoder (`bge-reranker-v2-m3`) sur le top-20 ; traduction de la question par LLM en option ;
historique de conversation ; ajout des *Advisory Circulars* de la FAA (même schéma de chunk, `doc_type: "AC"`) ;
évaluation de la génération par un juge LLM en plus des métriques automatiques.

## Structure

```
app/streamlit_app.py        interface
src/doc_aero/ingestion/     extraction PDF, nettoyage, découpage par article
src/doc_aero/retrieval/     embeddings ONNX, ChromaDB, BM25, lookup, glossaire, fusion RRF
src/doc_aero/generation/    client LLM, prompts versionnés, vérification des citations
src/doc_aero/demo_guard.py  quotas, cache, clé visiteur
src/doc_aero/pipeline.py    question → réponse sourcée (ne lève jamais d'exception)
scripts/                    ingest, build_index, evaluate, build_demo_cache, download_corpus
eval/                       questions de référence + held-out
reports/                    rapport d'ingestion, résultats d'évaluation, décisions, déploiement
tests/                      79 tests (LLM mocké), extrait réel du PDF en fixture
```

---

Corpus : © EASA, *Easy Access Rules for Large Aeroplanes (CS-25)*, reproduit avec mention de la source.
