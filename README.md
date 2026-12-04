<div align="center">

# DocAero

### Assistant de recherche sourcé sur la réglementation de certification aéronautique EASA CS-25

**Une question en français ou en anglais, une réponse où chaque affirmation cite l'article réglementaire qui la justifie.**

<br/>

[![Ouvrir la démo](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://doc-aero.streamlit.app)

### [Essayer la démo en ligne : doc-aero.streamlit.app](https://doc-aero.streamlit.app)

Aucune installation · questions d'exemple instantanées · français ou anglais

<br/>

[![CI](https://github.com/rotsy05/doc-aero/actions/workflows/ci.yml/badge.svg)](https://github.com/rotsy05/doc-aero/actions/workflows/ci.yml) ![Python 3.11](https://img.shields.io/badge/python-3.11-3776AB?logo=python&logoColor=white) ![Streamlit](https://img.shields.io/badge/interface-Streamlit-FF4B4B?logo=streamlit&logoColor=white) ![RAG hybride](https://img.shields.io/badge/RAG-hybride%20%2B%20citations%20v%C3%A9rifi%C3%A9es-1f6feb) ![Tests](https://img.shields.io/badge/tests-87%20pass%C3%A9s-2ea44f)

</div>

<br/>

<p align="center">
  <a href="https://doc-aero.streamlit.app">
    <img src="docs/demo-answer.png" alt="DocAero : réponse sourcée à une question sur les conditions de panne catastrophique, avec les extraits de la CS-25 à droite" width="100%"/>
  </a>
</p>

<div align="center">

| **99 %** | **100 %** | **84 %** | **0 €** |
|:---:|:---:|:---:|:---:|
| des citations renvoient au bon extrait | de refus sur les questions hors corpus | des questions retrouvent l'article attendu dans les 6 extraits | de coût API pour les questions d'exemple (précalculées) |

</div>

---

## Le problème

La CS-25, référentiel de certification des avions de ligne en Europe, fait **1 495 pages** : exigences
réglementaires (CS), moyens de conformité acceptables (AMC) et annexes, avec de nombreux renvois croisés.
Retrouver la bonne exigence prend du temps, et un assistant conversationnel généraliste répond de mémoire,
sans source vérifiable : inacceptable dans un domaine réglementé.

**DocAero ne répond qu'à partir du texte officiel indexé, cite l'article après chaque affirmation, vérifie
automatiquement chaque citation et refuse de répondre quand l'information n'est pas dans le corpus.**

> Outil d'aide à la recherche documentaire, **pas un outil de conformité** : seul le texte officiel publié
> par l'EASA fait foi.

## Ce que fait l'application

- **Réponses sourcées et vérifiées** : chaque affirmation cite son article, par exemple `(CS 25.1309(b)(1)(ii) [2])`.
  Un contrôle automatique vérifie que l'article cité correspond bien à l'extrait désigné ; toute anomalie est
  signalée dans l'interface.
- **Exigence ou moyen de conformité** : la réponse distingue ce qui est obligatoire (CS) de ce qui est une
  méthode acceptée pour le démontrer (AMC). Quand un AMC est retenu, l'exigence CS qu'il sert est ajoutée
  automatiquement aux extraits.
- **Refus explicite** : « Je ne trouve pas cette information dans la documentation indexée » plutôt qu'une
  réponse inventée (8 questions hors corpus sur 8 refusées).
- **Questions en français sur un corpus anglais** : recherche multilingue, glossaire technique FR vers EN,
  termes réglementaires anglais conservés entre parenthèses.
- **Citations cliquables** : un clic sur `[2]` fait défiler et met en évidence l'extrait source, termes de la
  question surlignés.
- **Mode transparence** : rang et score de chaque canal de recherche pour chaque extrait, pour comprendre
  pourquoi un passage a été retenu.

<p align="center">
  <img src="docs/demo-transparency.png" alt="Mode transparence : scores de la recherche vectorielle et BM25 pour chaque extrait" width="90%"/>
  <br/><sub><b>Mode transparence</b> : sous chaque extrait, son rang final et le score de chaque canal de recherche (vectoriel, mots-clés, lookup).</sub>
</p>

<p align="center">
  <img src="docs/demo-refusal.png" alt="Refus explicite pour une question hors du périmètre de la CS-25" width="90%"/>
  <br/><sub><b>Refus explicite</b> : une procédure opérationnelle d'A320 n'est pas dans la CS-25 ; l'assistant le dit au lieu d'inventer.</sub>
</p>

### Questions à essayer

| Question | Ce qu'elle montre |
|---|---|
| *Quels sont les objectifs de probabilité pour une condition de panne catastrophique ?* | exigence CS 25.1309 et valeur 10⁻⁹ de l'AMC, clairement distinguées |
| *Quelle couleur doivent avoir les alertes de type Warning, Caution et Advisory ?* | question en français, texte source en anglais |
| *Que dit la CS 25.1309 sur les pannes latentes ?* | lookup direct par numéro d'article |
| *What are the bird strike requirements for the windshield?* | question en anglais, plusieurs articles croisés |
| *Quelle est la procédure de dégivrage au sol d'un A320 ?* | refus : hors du périmètre du corpus |

La démo est limitée à 10 questions libres par visiteur (les questions d'exemple sont illimitées). Un champ
permet d'utiliser sa propre clé API, pour la session uniquement. Si l'application est en veille, le bouton
de réveil la relance en une minute environ.

---

## Résultats d'évaluation

L'évaluation a été construite **dès le début du projet**, et chaque modification (découpage, recherche, prompt)
a été mesurée avant et après. Pour chaque question, un test vérifie automatiquement que l'article attendu
contient réellement la réponse.

**Jeux de questions** : 40 questions de référence (32 couvertes, majoritairement en français, et 8 hors corpus)
et 16 questions *held-out*, écrites **après** le gel des réglages pour vérifier que les gains se généralisent.

**Génération** (40 questions)

| Mesure | Résultat |
|---|---|
| Citations valides : l'article cité est bien celui de l'extrait `[n]` | **99 %** (138 / 140) |
| Refus correct sur les questions hors corpus | **100 %** (8 / 8) |
| Réponses couvertes qui citent un article attendu | 84 % |
| Réponses couvertes sans aucune citation | 0 |
| Faux refus sur les questions couvertes | 9 % (3 / 32), uniquement quand la recherche échoue : le modèle refuse au lieu d'inventer |

**Recherche** : *Hit@6* = au moins un article attendu parmi les 6 extraits fournis au modèle ;
*MRR* = rang moyen du premier bon article (1 = toujours premier).

| Configuration | Hit@6 jeu principal | MRR | Hit@6 held-out | MRR |
|---|:---:|:---:|:---:|:---:|
| Recherche vectorielle seule | 0,59 | 0,53 | 0,50 | 0,38 |
| Hybride (vectoriel + BM25 + lookup), fusion RRF | 0,72 | 0,57 | 0,56 | 0,44 |
| **+ glossaire FR vers EN, diversité, CS mère des AMC** (retenue) | **0,84** | **0,69** | **0,81** | **0,62** |

Détail par question et ablations complètes : [`reports/eval_results.md`](reports/eval_results.md).

### Exemples d'itérations mesurées

Plusieurs améliorations sont venues de l'utilisation réelle de la démo, puis ont été diagnostiquées,
corrigées et mesurées :

| Constat | Cause identifiée | Correctif | Effet mesuré |
|---|---|---|---|
| Réponses coupées en plein milieu | la réflexion du modèle consommait le budget de 800 tokens | réflexion désactivée, longueur bornée dans le prompt | réponses tronquées : 29 / 48 → 3 / 40 |
| Exigence citée mais absente des extraits | la recherche ramenait l'AMC sans la CS qu'il sert | ajout automatique de la CS mère de chaque AMC retenu | citations valides : 85 % → 93 % |
| Faux avertissement « citation absente » | toute mention d'article était traitée comme une citation | vérificateur v2 : citation = article + renvoi `[n]`, contrôlé contre l'extrait n | citations valides : 93 % → 99 %, chaque cas relu |
| Questions en français mal retrouvées | corpus anglais, BM25 sans mot commun avec la question | glossaire technique FR vers EN pour la recherche par mots-clés | Hit@6 held-out : 0,56 → 0,75 |

Les 28 décisions du projet, leurs raisons et les alternatives écartées sont tracées dans
[`reports/decisions.md`](reports/decisions.md).

---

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

<details>
<summary><b>Comment ça marche, étape par étape</b></summary>

<br/>

1. **Ingestion** (`src/doc_aero/ingestion/`) : extraction du PDF ligne par ligne avec la mise en forme. Les
   titres d'articles sont repérés par leur style (gras 16 pt), puis l'identifiant est normalisé
   (`CS 25.1309`, `AMC 25.21(g)`, `AMC No. 1 to CS 25.101(c)`, `AMC 25-11`, `Appendix F`). En-têtes et pieds
   de page retirés par position, amendements `[Amdt 25/x]` extraits en métadonnées, articles longs redécoupés
   par paragraphe en gardant leur identifiant. Contrôle : les 439 articles CS listés dans les signets du PDF
   sont tous retrouvés ([rapport d'ingestion](reports/ingestion_report.md)).
2. **Recherche** (`src/doc_aero/retrieval/`) : trois canaux fusionnés par *Reciprocal Rank Fusion*.
   - *lookup exact* quand la question cite un numéro d'article, prioritaire ;
   - *recherche vectorielle multilingue* (`multilingual-e5-small`, ONNX Runtime, ChromaDB) ;
   - *BM25* sur les termes exacts (« HIRF », « VMCG », « 10-9 »), avec glossaire FR vers EN.

   Puis au plus 2 extraits par article, et la CS mère de chaque AMC bien classé.
3. **Génération** (`src/doc_aero/generation/`) : prompt versionné. Réponse uniquement à partir des extraits
   numérotés, citation après chaque affirmation, distinction CS / AMC, phrase de refus imposée, réponse en
   streaming.
4. **Vérification** : chaque citation `article [n]` est comparée à l'extrait n. Une anomalie est affichée dans
   l'interface et journalisée (`logs/queries.jsonl`).

</details>

---

## Choix techniques

| Choix | Pourquoi | Alternative écartée |
|---|---|---|
| **Pipeline écrit à la main**, sans LangChain ni LlamaIndex | chaque étape est lisible, testable et débogable ; le mode transparence expose l'intérieur du pipeline | un framework aurait masqué la fusion, le lookup et la vérification des citations |
| **Découpage par article** | l'article est l'unité de citation réglementaire : un chunk = une référence vérifiable | découpage par taille fixe, qui coupe les exigences au milieu |
| **Titres détectés par la mise en forme** | une regex seule confond un titre avec un renvoi en début de ligne et rate les titres sur deux lignes | regex seule, ou signets du PDF (4 annexes absentes) |
| **Recherche hybride** | le vectoriel comprend le sens, BM25 les termes exacts, le lookup les numéros d'article | vectoriel seul : 0,59 de Hit@6 |
| **Glossaire FR vers EN** | gratuit, déterministe, fonctionne même sans LLM ; gain confirmé sur le held-out | traduction de la question par LLM : un appel API de plus par question |
| **ONNX Runtime** | pas de PyTorch (~800 Mo), démarrage rapide, ~1 Go de mémoire au pic | `sentence-transformers` |
| **Modèle Haiku** | rapide et peu coûteux : la qualité vient des extraits fournis, pas de la mémoire du modèle | un modèle plus gros, plus cher sans gain mesuré sur cette tâche |
| **Streamlit Community Cloud** | démo gratuite déployée depuis ce dépôt, index livré avec le code : rien de coûteux au démarrage | Hugging Face Spaces (Docker devenu payant), API et front séparés |

### Une démo publique au coût maîtrisé

- clé API dédiée, dans un espace de travail avec **plafond de dépense mensuel** ;
- **10 questions par visiteur** et **100 par heure** pour toute la démo (compteur partagé) ;
- question limitée à 500 caractères, réponse à 800 tokens, 8 extraits au plus ;
- questions d'exemple **précalculées** et cache des questions déjà posées : aucun appel API ;
- **mode dégradé** : si l'API échoue ou si un quota est atteint, les extraits sources restent affichés,
  jamais de message d'erreur technique ;
- application maintenue éveillée par une tâche planifiée (GitHub Actions + Playwright), sans appel au LLM.

---

## Qualité et méthode

- **87 tests automatisés** (LLM simulé), dont des tests d'ingestion sur un extrait réel du PDF ;
- **intégration continue** GitHub Actions : `ruff` et `pytest` à chaque push ;
- **évaluation reproductible** avant et après chaque changement, avec un jeu *held-out* ;
- **journal de décisions** : 28 choix argumentés, écarts à la spécification initiale compris ;
- **journalisation** de chaque requête (extraits, scores, citations invalides) pour l'analyse.

**Stack** : Python 3.11 · uv · PyMuPDF · ONNX Runtime · ChromaDB · rank-bm25 · API Anthropic (Haiku) ·
Streamlit · pytest · ruff · GitHub Actions

<details>
<summary><b>Lancer le projet en local</b></summary>

<br/>

```bash
uv sync
uv run python scripts/download_corpus.py      # indique où télécharger le PDF EASA, vérifie son SHA-256
uv run python scripts/ingest.py --pdf data/raw/cs25_amdt27.pdf
uv run python scripts/build_index.py           # index déjà fourni dans data/index/
uv run ask "Quelle couleur pour les alertes Caution ?" --retrieve-only
cp .env.example .env                           # puis renseigner ANTHROPIC_API_KEY
uv run streamlit run app/streamlit_app.py
uv run python scripts/evaluate.py --holdout eval/questions_holdout.yaml
uv run pytest && uv run ruff check .
```

</details>

<details>
<summary><b>Structure du dépôt</b></summary>

<br/>

```
app/streamlit_app.py        interface
src/doc_aero/ingestion/     extraction PDF, nettoyage, découpage par article
src/doc_aero/retrieval/     embeddings ONNX, ChromaDB, BM25, lookup, glossaire, fusion RRF
src/doc_aero/generation/    client LLM, prompts versionnés, vérification des citations
src/doc_aero/demo_guard.py  quotas, cache, clé visiteur
src/doc_aero/pipeline.py    question vers réponse sourcée (ne lève jamais d'exception)
scripts/                    ingestion, index, évaluation, cache de démo, maintien en éveil
eval/                       questions de référence et held-out
reports/                    rapport d'ingestion, évaluation, décisions, déploiement
tests/                      87 tests, extrait réel du PDF en fixture
```

</details>

## Limites connues et pistes

- **Tableaux et formules** extraits en texte linéaire ; **figures** ignorées.
- **Une seule version** du corpus (Amendment 27).
- **Glossaire** FR vers EN rédigé à la main (178 termes).
- **Jeu d'évaluation** de taille modeste (48 questions couvertes) : une question représente 3 à 6 points de Hit@6.
- **Pistes** : reranker cross-encoder, pénalisation des extraits génériques qui remontent trop souvent,
  comparaison avec le modèle d'embeddings `bge-m3` (code prêt, calcul reporté), ajout des *Advisory Circulars*
  de la FAA, historique de conversation.

---

<div align="center">

Conçu et développé par **Rotsy** · [github.com/rotsy05](https://github.com/rotsy05)

<sub>Corpus : © EASA, <i>Easy Access Rules for Large Aeroplanes (CS-25)</i>, Amendment 27, reproduit avec mention de la source.
Outil d'aide à la recherche documentaire, pas un outil de conformité.</sub>

</div>
