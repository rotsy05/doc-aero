# Déploiement — étapes manuelles restantes

Tout ce qui sortait du périmètre autorisé (dépôt distant, push, déploiement, clé API,
réglages de compte) n'a **pas** été fait. Voici, dans l'ordre, ce qu'il reste à faire.

## 0. Prérequis locaux (déjà faits dans ce dépôt)

- PDF dans `data/raw/cs25_amdt27.pdf` (SHA-256 vérifié par `scripts/download_corpus.py`)
- chunks : `data/processed/cs25_chunks.jsonl` (versionné)
- index e5-small : `data/index/multilingual-e5-small/` + `data/index/bm25.pkl` (non versionnés,
  ~7 Mo) — à reconstruire si les chunks changent : `uv run python scripts/build_index.py`

## 1. Clé API Anthropic dédiée à la démo (Console Anthropic)

1. Créer un **Workspace** dédié (ex. `docaero-demo`) dans https://console.anthropic.com.
2. Y fixer un **plafond de dépense mensuel** (ex. 5 à 10 $) : c'est la protection ultime,
   indépendante du code.
3. Créer une clé API dans ce Workspace. Ne jamais la committer.
4. En local, la mettre dans `.env` (ignoré par git) :
   ```bash
   cp .env.example .env   # puis compléter ANTHROPIC_API_KEY=
   ```

> Pendant cette session, `ANTHROPIC_API_KEY` n'était pas présente dans l'environnement :
> les étapes 2 et 3 ci-dessous n'ont donc pas pu être lancées.

## 2. Évaluation de la génération (≈ 40 appels Haiku, quelques centimes)

```bash
uv run python scripts/evaluate.py --holdout eval/questions_holdout.yaml --with-llm
```

Ajoute à `reports/eval_results.md` : précision des citations, réponses sans citation,
taux de refus correct (hors corpus) et de faux refus (questions couvertes). Reporter
ensuite ces chiffres dans le tableau « Résultats d'évaluation » du `README.md`.
Les réponses sont journalisées dans `logs/queries.jsonl` : à relire pour repérer les
citations invalides.

## 3. Cache des questions d'exemple (8 appels)

```bash
uv run python scripts/build_demo_cache.py
git add data/demo_cache.json && git commit -m "feat(demo): precomputed example answers"
```

Sans ce fichier, la démo affiche quand même les questions d'exemple, mais chacune consomme
un appel API au lieu d'être servie instantanément.

## 4. Capture d'écran pour le README

Lancer `uv run streamlit run app/streamlit_app.py`, poser une question d'exemple avec le
mode transparence activé, puis enregistrer une capture (ou un GIF court) dans
`docs/screenshot.png` — le README y fait référence.

## 5. Dépôt GitHub

1. Choisir une **licence** pour le code (MIT est courant pour un portfolio) et ajouter `LICENSE`.
   Le corpus EASA, lui, n'est pas redistribué (seuls des extraits figurent dans les chunks et
   la fixture de test, avec mention de la source).
2. Créer le dépôt (ex. `doc-aero`), puis :
   ```bash
   git remote add origin git@github.com:<vous>/doc-aero.git
   git push -u origin main
   ```
3. Remplacer `OWNER` dans le `README.md` (badge CI et lien de la démo).
4. Vérifier que le workflow **CI** (`.github/workflows/ci.yml` : ruff + pytest) passe au vert.

## 6. Hugging Face Space (SDK Docker)

Limites de l'offre gratuite « CPU basic » à vérifier au moment du déploiement (au moment de
l'écriture : 2 vCPU, 16 Go de RAM, mise en veille après inactivité). Avec e5-small, le
modèle pèse 470 Mo et la recherche hybride prend ~0,1 s par question sur le Mac de dev ;
bge-m3 pèse 2,3 Go (latences comparées dans `reports/eval_results.md`).

> Le `Dockerfile` n'a pas été testé localement : Docker est installé mais son démon n'était
> pas lancé, et je ne l'ai pas démarré (hors périmètre). Premier test : le build du Space,
> ou `docker build -t docaero . && docker run -p 7860:7860 -e ANTHROPIC_API_KEY=... docaero`.

1. Créer un Space : https://huggingface.co/new-space → SDK **Docker**, matériel **CPU basic**.
2. Dans *Settings → Variables and secrets* :
   - secret `ANTHROPIC_API_KEY` = la clé du Workspace de démo ;
   - variables facultatives : `LLM_MODEL` (défaut : le modèle Haiku de `src/doc_aero/config.py`),
     `DEMO_MAX_QUESTIONS_PER_SESSION` (10), `DEMO_MAX_QUESTIONS_PER_HOUR` (100).
3. Pousser le code **et les index** vers le Space (les index ne sont pas dans le dépôt GitHub) :
   ```bash
   git clone https://huggingface.co/spaces/<vous>/doc-aero ../hf-space
   # uniquement les fichiers versionnés (jamais .env, .venv, models/…) + les index
   git ls-files | rsync -a --files-from=- ./ ../hf-space/
   rsync -a data/index ../hf-space/data/
   [ -f data/demo_cache.json ] && cp data/demo_cache.json ../hf-space/data/
   cp deploy/hf_space/README.md ../hf-space/README.md   # en-tête YAML requis par HF
   cd ../hf-space
   git lfs install && git lfs track "data/index/**" "*.pdf"   # HF refuse les binaires hors LFS
   git add .gitattributes && git add -f data/index && git add .
   git status   # vérifier qu'aucun .env n'apparaît
   git commit -m "Deploy DocAero" && git push
   ```
4. Le Dockerfile télécharge le modèle d'embeddings pendant la construction de l'image :
   rien n'est recalculé au démarrage.
5. Tester la démo publique : une question d'exemple (instantanée), une question libre,
   onze questions d'affilée (la 11e doit être refusée proprement), une clé invalide dans
   « Votre clé API » (message d'erreur, pas de stack trace).
6. Mettre l'URL du Space en haut du `README.md` et dans la page « À propos ».

## 7. (Optionnel) Reprendre la comparaison avec bge-m3

Reportée à votre demande (~3 h d'embeddings sur ce CPU). Pour la reprendre puis, si bge-m3
est meilleur, le déployer à la place d'e5-small :
- construire son index : `uv run python scripts/build_index.py --embedding-model BAAI/bge-m3`
  (plusieurs heures sur un CPU portable) ;
- définir la variable `EMBEDDING_MODEL=BAAI/bge-m3` dans le Space **et** passer
  `--build-arg EMBEDDING_MODEL=BAAI/bge-m3` (sur HF : variable du même nom, lue au build) ;
- vérifier la RAM et la latence sur le Space avant de figer ce choix.
