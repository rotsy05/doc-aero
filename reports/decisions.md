# Écarts à la spécification et choix techniques

Chaque entrée : ce qui a été décidé, pourquoi, et l'alternative écartée.

## Corpus

### D1 - Téléchargement du PDF à la main
- **Constat** : `https://www.easa.europa.eu/en/downloads/136694/en` renvoie un challenge
  JavaScript anti-robot (page HTML « Client Challenge ») à `curl`.
- **Décision** : ne pas contourner la protection. Le PDF a été déposé à la main dans
  `data/raw/` ; `scripts/download_corpus.py` documente la source et vérifie le SHA-256
  au lieu de télécharger.

### D2 - Version : Amendment 27
- Version la plus récente proposée sur la page Easy Access Rules CS-25 au moment du
  téléchargement (2026-12-02). Fichier daté « Jan 2023 ».

## Ingestion

### D3 - `pymupdf` épinglé en `>=1.26,<1.27`
- **Constat** : PyMuPDF ≥ 1.27 tire `pymupdf4llm` / `pymupdf-layout`, qui dépendent de
  `onnxruntime` ; or `onnxruntime` récent n'a pas de wheel pour macOS Intel (machine
  de dev) et alourdit l'install (~200 Mo).
- **Décision** : 1.26.7, sans dépendance.

### D4 - Titres détectés par la mise en forme, identifiants par regex
- La spécification prévoit un découpage « par regex sur les titres ». Une regex seule sur
  `^CS 25\.\d+` matche aussi les **références croisées** en début de ligne
  (« CS 25.1309(b) apply to… ») et rate les titres sur deux lignes.
- **Décision** : un titre est une ligne en **gras ≥ 13 pt** (les titres d'articles des Easy
  Access Rules sont en Calibri-Bold 16 pt, les sections en 18 pt, les Subparts en
  20 pt) ; la regex sert ensuite à reconnaître et normaliser l'identifiant. Les signets
  du PDF servent de **contrôle** (couverture des 439 articles CS listés : 100 %).
- En-têtes et pieds de page supprimés **par position** (marges haute/basse), plus
  robuste que des regex sur leur texte ; une regex de secours supprime d'éventuels résidus.

### D5 - Pages 1 à 56 exclues
- Disclaimer, note de l'éditeur, table des matières (28 pages) et préambule
  (historique des amendements) : aucune exigence ni moyen de conformité, et la table
  des matières polluerait la recherche par mots-clés. L'ingestion démarre au premier
  signet « SUBPART ».

### D6 - Pas de GM dans CS-25 Amdt 27
- Le document ne contient que des CS et des AMC (aucun « GM 25.xxx »). Le schéma et les
  regex gèrent quand même `GM` / `GM1` (utile pour d'autres CS).

### D7 - Champs ajoutés au schéma de chunk
- `ref_article` : article CS auquel se rattache un AMC (`AMC 25.21(g)` → `CS 25.21`).
  Permet au lookup « 25.21 » de ramener la CS **et** ses AMC.
- `section` (« GENERAL », « FUEL SYSTEM »…), `amendments` (liste complète des tags
  `[Amdt 25/x]`), `ed_decision`. `amendment` = le plus récent de la liste.
- `article_id` des AMC conserve le paragraphe visé (`AMC 25.1305(d)(1)`) : c'est ainsi
  que l'EASA les nomme et qu'on les cite.

### D8 - Annexes de CS-25
- `APPENDIX H – …` (capitales) = annexe de CS-25 → `article_id: "Appendix H"`,
  `doc_type: "CS"`. `Appendix 1 – …` (casse normale) = annexe interne à un AMC →
  sous-titre de cet AMC.
- Dans le PDF, les « AMC to Appendix X » sont **intercalés** entre les sections d'une
  annexe. Un titre de section d'annexe (`S25.10 …`, `Part II – …`) rouvre donc l'annexe
  au lieu d'être rattaché à l'AMC qui précède.
- Appendix A (schémas de trains d'atterrissage) ne contient que des figures : article
  vide, signalé dans le rapport puis écarté.

### D9 - Tokens estimés à 4 caractères/token
- Le seuil de redécoupage (~1 500 tokens) n'a pas besoin d'un tokenizer exact ; on évite
  une dépendance. Les sous-chunks sont coupés aux frontières de plus haut niveau
  disponibles : sous-titre → (a), (b)… → 1., 2.… → paragraphe → phrase.

### D10 - Tableaux et exposants
- Les tableaux sont extraits cellule par cellule en texte linéaire (lisible mais sans
  structure). Les exposants sont aplatis : « 10⁻⁹ » devient « 10-9 ». Pas de traitement
  générique ajouté (conformément à la spécification : attendre de voir des cas réels gênants
  pendant l'évaluation).

## Recherche

### D11 - Embeddings avec ONNX Runtime au lieu de `sentence-transformers`
- **Constat** : la machine de dev est un Mac Intel ; PyTorch ne publie plus de wheel macOS
  x86_64 depuis 2.2.2 (Python ≤ 3.12, NumPy < 2). PyTorch pèse ~800 Mo et ralentit le
  démarrage sur un hébergement gratuit.
- **Décision** : `onnxruntime` + `tokenizers` + les exports ONNX **officiels** publiés dans
  les dépôts Hugging Face des deux modèles candidats (`onnx/model.onnx`). Pooling
  identique à la référence (moyenne pour e5, CLS pour bge-m3), normalisation L2, préfixes
  `query:` / `passage:` pour e5. L'interface `Embedder` est inchangée.
- `onnxruntime` borné à `<1.24` et `bcrypt` (dépendance de ChromaDB) à `<5.1` :
  dernières versions avec wheel macOS x86_64 ; bornes compatibles Linux (hébergeur de la démo).
- Modèles téléchargés dans `models/` (dans le projet, non versionné) et non dans le cache
  global de l'utilisateur.

### D12 - Textes longs : moyenne de fenêtres de 512 tokens
- Les deux modèles sont utilisés avec 512 tokens max (bge-m3 en accepte 8 192, mais le coût
  CPU est quadratique et la comparaison doit être équitable). Un chunk plus long est
  découpé en fenêtres dont on moyenne les embeddings : rien n'est tronqué en silence.

### D13 - Plafond de la part du lookup dans le top-k
- Un article cité peut compter beaucoup de chunks (AMC 25.1309 : 23). Le lookup garde la
  priorité, mais occupe au plus ~2/3 du top-k ; le reste vient de la fusion vectoriel + BM25.

### D14 - Lookup : préfixe et périmètre
- `25.1309` sans préfixe → CS 25.1309 **et** les AMC rattachés ; `CS 25.1309` → la CS seule ;
  `AMC 25.1309` → les AMC rattachés. `AMC 25-11` désigne l'AMC général, alors que
  `CS 25-1309` est lu comme `CS 25.1309`.

## Génération

### D15 - Modèle Haiku 5.5, sans `temperature`
- Modèle par défaut : Haiku 5.5 (gamme Haiku demandée par la spécification), configurable
  via `LLM_MODEL`.
- La spécification demande une température de 0 à 0,2. **Écart** : Haiku 5.5 refuse les
  paramètres d'échantillonnage non par défaut (HTTP 400), comme les versions récentes de
  l'API pour tous les modèles. La variabilité est limitée par `effort: low`, un prompt
  strict et la vérification des citations.
- `effort: low` : la pensée adaptative compte dans `max_tokens` (800) ; un effort bas la
  réduit au minimum, ce qui laisse le budget à la réponse. Une réponse coupée par
  `max_tokens` est signalée comme tronquée.
- `base_url` fixé explicitement à `https://api.anthropic.com` pour ne pas hériter d'un
  `ANTHROPIC_BASE_URL` présent dans l'environnement.

### D16 - Format de citation « (CS 25.1309(b) [1]) »
- Article + numéro d'extrait : l'article rend la réponse lisible et vérifiable, le numéro
  permet le lien cliquable vers l'extrait dans l'UI. La post-vérification valide les deux.

## Évaluation et réglages (étape 4)

Chaque réglage ci-dessous a été mesuré avant/après (`scripts/evaluate.py`, Hit@6 / MRR
sur les 32 questions couvertes, e5-small). Détail : `reports/eval_results.md`.

### D17 - BM25 : lettres isolées retirées
- « d'alerte » produisait le token `d`, qui matche les repères `(d)` de presque tous les
  chunks : du bruit (AMC 25.745(d) remontait pour toutes les questions).
- MRR hybride 0,555 → 0,568.

### D18 - Glossaire FR → EN pour la requête BM25
- Constat : sur une question en français, BM25 ne trouve presque rien (corpus anglais), et
  e5-small rapproche mal certains termes techniques (« foudre », « pneus », « amerrissage »).
- Décision : 178 termes du vocabulaire général de CS-25 (titres de Subparts/sections,
  systèmes, phénomènes), ajoutés à la requête BM25 uniquement. Coût nul, déterministe,
  fonctionne aussi en mode dégradé (sans LLM).
- Alternative écartée : traduire la question avec le LLM (un appel API de plus par
  question, indisponible en mode dégradé).
- **Risque de sur-apprentissage** : le glossaire a été écrit après l'analyse des échecs du
  jeu principal. Il a donc été gelé, puis 16 questions **held-out** ont été écrites sur
  d'autres sujets (`eval/questions_holdout.yaml`). Gain confirmé : Hit@6 hybride
  0,56 → 0,75 sur le held-out (0,72 → 0,88 sur le jeu principal).

### D19 - Pondération BM25 par couverture : testée, désactivée
- Idée : pondérer BM25 dans la RRF par la part des mots de la question connus du corpus.
- Utile **sans** glossaire (MRR 0,568 → 0,609), contre-productive **avec** (Hit@6
  0,875 → 0,812 ; held-out 0,750 → 0,688). Gardée en option (`bm25_coverage_weight`),
  désactivée par défaut.

### D20 - Génération non évaluée faute de clé API
- `ANTHROPIC_API_KEY` n'était présente ni dans l'environnement de la session ni dans un
  `.env` : les métriques de génération (précision des citations, refus correct, faux
  refus) n'ont pas pu être mesurées, et `data/demo_cache.json` n'a pas pu être construit.
  Commandes à lancer : voir `reports/DEPLOY.md`.

### D21 - Au plus 2 chunks par article dans le top-k (hors lookup)
- Constat en testant l'UI (« protection contre la foudre ») : AMC 25.954, découpé en
  14 chunks, occupait 4 des 6 places et repoussait CS 25.581 en 3e position (point
  d'attention « les AMC dominent » de la spécification).
- Neutre sur Hit@6 / MRR (jeu principal et held-out), meilleure diversité des extraits
  donnés au LLM. Les chunks d'un article cité explicitement (lookup) ne sont pas plafonnés.

### D22 - Limite connue : libellé `part N` de certains sous-chunks
- Quand un sous-chunk commence par un paragraphe sans repère (ex. « (See AMC 25.1457) »),
  son `sub_part` vaut `part 1` au lieu de `(a)–(c)`. Purement cosmétique (l'`article_id` et
  les pages sont justes) ; la correction change les `chunk_id` et impose de reconstruire les
  deux index : reportée.

### D23 - Comparaison e5-small / bge-m3 reportée
- À la demande de l'utilisateur (2026-12-02), le calcul de l'index bge-m3 a été arrêté
  après ~20 min (128/1 361 chunks) : l'index complet demandait environ 3 h d'embeddings
  sur ce CPU (Intel Core i5-7360U de 2017, 2 cœurs ; bge-m3 = 24 couches × 1 024 contre
  12 × 384 pour e5-small).
- **`intfloat/multilingual-e5-small` est le seul modèle évalué et déployé.** Le code gère
  déjà bge-m3 (`MODEL_SPECS`), et ses fichiers ONNX sont présents dans `models/`
  (2,3 Go, non versionnés) : la comparaison peut être reprise sans rien modifier.
- Le disque dispose désormais d'environ 35 Go libres : la contrainte de place notée au
  début de la session n'est plus bloquante.

## Déploiement

### D24 - Streamlit Community Cloud au lieu de Hugging Face Spaces
- **Constat** : sur Hugging Face Spaces, le SDK Docker est devenu payant et il n'y a plus de
  SDK Streamlit natif. La démo doit rester gratuite.
- **Décision** : Streamlit Community Cloud, qui déploie directement depuis le dépôt GitHub
  (`app/streamlit_app.py`, Python 3.11, secret `ANTHROPIC_API_KEY`). Le `Dockerfile` et la
  configuration du Space sont retirés : jamais testés, ils auraient trompé le lecteur.
- **Index** : l'index Chroma d'e5-small (~4 Mo) est **versionné**. Le reconstruire au premier
  démarrage prendrait ~20 min de calcul d'embeddings (mesuré sur le CPU de dev), à chaque
  réveil de l'app : inacceptable pour une démo. BM25, lui, n'est pas versionné : il se
  reconstruit en mémoire en moins d'une seconde, ce qui évite de versionner notre propre pickle.
- **Dépendances** : `requirements.txt` exporté de `uv.lock` (mêmes versions, `-e .` installe le
  paquet). Pas de PyTorch : ONNX Runtime suffit. `pysqlite3-binary` (Linux) remplace la SQLite
  système si elle est trop ancienne pour ChromaDB (< 3.35, cas connu sur cet hébergeur).
- **Mémoire** : pic mesuré à ~1 Go (modèle, index, Streamlit, SDK) pour ~2,7 Go disponibles.
  Le modèle d'embeddings est téléchargé au premier démarrage puis gardé en mémoire
  (`st.cache_resource`).
- **Secrets** : lus via `st.secrets` (copiés dans l'environnement au démarrage de l'app) et
  via les variables d'environnement ; `.streamlit/secrets.toml` est ignoré par git.

### D25 - Réflexion du modèle désactivée, longueur bornée dans le prompt (v2)
- **Constat** (signalé sur la démo en ligne) : 29 réponses sur 48 de l'évaluation, et 5 des 8
  réponses d'exemple, étaient tronquées. Sur Haiku 5.5, la réflexion (*thinking*) est active
  par défaut et ses tokens comptent dans `max_tokens` (800) : elle consommait l'essentiel du
  budget, même à `effort: low`.
- **Décision** : `thinking: {"type": "disabled"}` (accepté par Haiku 5.5 à effort low/medium/high)
  - reformuler des extraits fournis n'en a pas besoin - et prompt v2 : « moins de 250 mots ».
  `max_tokens` reste à 800 : le coût par requête reste borné.
- **Avant / après** (40 questions) : réponses tronquées 29/48 → 3/40 ; réponses couvertes sans
  citation 4 → 0 ; réponse citant un article attendu 75 % → 88 % ; précision des citations
  85 % → 85 % ; faux refus 2/32 → 3/32 (questions où la recherche échoue) ; refus correct hors
  corpus 100 % → 100 %. Les premiers chiffres avaient été mesurés sur des réponses tronquées.
- Test unitaire : les paramètres envoyés à l'API désactivent la réflexion et gardent 800 tokens.

### D26 - La CS mère accompagne chaque AMC retenu
- **Constat** (signalé sur la démo) : « objectifs de probabilité pour une panne catastrophique »
  ramenait deux chunks d'AMC 25.1309 mais pas CS 25.1309 (26e). L'AMC citant « CS 25.1309 »,
  le modèle la citait aussi : citation correcte sur le fond, mais absente des extraits, donc
  signalée. Et la réponse ne pouvait pas distinguer exigence (CS) et moyen de conformité (AMC).
- **Décision** : pour chacun des 3 premiers extraits qui est un AMC/GM, sa CS mère
  (`ref_article`) est placée juste après lui (déplacée si elle est déjà plus bas, sinon
  insérée), au plus 2 par question ; on coupe ensuite à `top_k`. Visible en mode transparence
  (canal `parent_cs`). Désactivable (`parent_cs=False`) ; ignorée si le filtre exclut les CS.
- **Avant / après** :
  - recherche, jeu principal : Hit@6 0,875 → 0,844, MRR 0,698 → 0,685 (q32 : l'article
    attendu était 6e, il sort du top-6) ;
  - recherche, held-out : Hit@6 0,750 → 0,812, MRR 0,570 → 0,622, Recall@6 0,656 → 0,750 ;
  - génération (40 questions) : citations valides **85 % → 93 %**, faux refus 3/32 → 3/32,
    réponses citant un article attendu 88 % → 84 %, refus correct 100 % → 100 % ;
  - les 8 réponses d'exemple n'ont plus aucun avertissement de citation.
- Le nombre de questions trouvées est identique sur l'ensemble (40/48) ; le gain porte sur la
  justesse des citations, ce que le projet place en premier (« une réponse non sourcée est un
  bug »).

### D27 - Garder la démo éveillée avec une GitHub Action
- **Constat** : l'offre gratuite de Streamlit Community Cloud met l'app en veille après une
  période sans visite ; le visiteur doit alors cliquer sur un bouton et attendre ~1 min.
  Aucun réglage ne l'empêche.
- **Décision** : workflow planifié (toutes les 8 h) qui ouvre la démo dans Chromium sans
  interface (Playwright), clique sur « Yes, get this app back up » si la page de veille
  s'affiche, et attend le titre de l'app. Une simple requête HTTP ne suffit pas : Streamlit
  ne compte que les vraies sessions de navigateur. Aucune question n'est posée, donc aucun
  appel au LLM ni coût API.
- Playwright n'est installé que dans le workflow (pas une dépendance du projet).
- Testé en local contre la démo en ligne (app chargée en ~10 s) ; le chemin « app en veille »
  n'a pas pu être testé, l'app étant éveillée.
- Alternatives écartées : hébergement payant (Render, Railway, VPS), disproportionné pour une
  démo de portfolio.

### D28 - Vérificateur de citations v2 : « article + [n] »
- **Constat** (signalé sur la démo) : « L'AMC 25.1309 ou d'autres moyens acceptables ne sont
  pas présents dans les extraits fournis » déclenchait l'avertissement « citation absente
  des extraits : AMC 25.1309 ». Le vérificateur v1 traitait toute mention d'identifiant comme
  une citation, y compris pour dire qu'un article manque ou pour reprendre un renvoi présent
  dans le texte d'un extrait (« as described in Appendix R »).
- **Décision** : une citation est un identifiant accolé à un renvoi `[n]` (au plus 40
  caractères d'écart, dans le même segment) - la forme imposée par le prompt. Elle est valide
  si **l'extrait n°n** porte cet article (v1 : n'importe quel extrait). Un `[n]` seul doit
  désigner un extrait existant ; `[1][3]` rattache les deux renvois au même article.
- **Mesure, sans appel API** (mêmes 40 réponses, rejouées depuis `logs/queries.jsonl`) :
  citations invalides 9 → 2 ; précision 93 % → 99 % (138/140). Les 7 avertissements disparus
  ont été relus un par un : tous des mentions ou des renvois croisés, aucune vraie citation
  masquée. Les 2 restants sont de vraies erreurs d'attribution (ex. `CS 25.1420 [1]`).
- Le cache des réponses d'exemple a été re-vérifié de la même façon (aucun avertissement).
- **Limite** : une affirmation qui citerait un article sans `[n]` n'est plus vérifiée ; le
  prompt impose `[n]` et l'évaluation compte les réponses sans aucune citation (0/32).
