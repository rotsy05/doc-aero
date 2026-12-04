# Déploiement - étapes manuelles restantes

Tout ce qui sortait du périmètre autorisé (dépôt distant, push, déploiement, clé API,
réglages de compte) n'a **pas** été fait. Voici, dans l'ordre, ce qu'il reste à faire.

## 0. Prérequis locaux (déjà faits dans ce dépôt)

- PDF dans `data/raw/cs25_amdt27.pdf` (SHA-256 vérifié par `scripts/download_corpus.py`)
- chunks : `data/processed/cs25_chunks.jsonl` (versionné)
- index Chroma e5-small : `data/index/multilingual-e5-small/` (**versionné**, ~4 Mo) - à
  reconstruire et recommiter si les chunks changent : `uv run python scripts/build_index.py`.
  L'index BM25 n'est pas versionné : il est reconstruit en mémoire au démarrage (< 1 s).
- `requirements.txt` est exporté de `uv.lock` ; après tout `uv add`, le régénérer :
  `uv export --frozen --no-dev --no-hashes --format requirements-txt -o requirements.txt`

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

## 4. Captures d'écran du README (fait)

`docs/demo-answer.png`, `docs/demo-transparency.png` et `docs/demo-refusal.png` ont été prises
sur la démo en ligne avec Playwright, uniquement sur des questions d'exemple (réponses en cache,
aucun appel API). À refaire si l'interface change.

## 5. Dépôt GitHub

1. Choisir une **licence** pour le code (MIT est courant pour un portfolio) et ajouter `LICENSE`.
   Le corpus EASA, lui, n'est pas redistribué (seuls des extraits figurent dans les chunks et
   la fixture de test, avec mention de la source).
2. Créer le dépôt (ex. `doc-aero`), puis :
   ```bash
   git remote add origin git@github.com:<vous>/doc-aero.git
   git push -u origin main
   ```
3. (Fait) `OWNER` remplacé par `rotsy05` dans le `README.md` (badge CI).
4. Vérifier que le workflow **CI** (`.github/workflows/ci.yml` : ruff + pytest) passe au vert.

## 6. Streamlit Community Cloud

Hugging Face Spaces a été abandonné : le SDK Docker y est devenu payant et le SDK Streamlit
natif n'existe plus. Streamlit Community Cloud déploie directement depuis le dépôt GitHub,
gratuitement (~2,7 Go de RAM ; l'app en utilise ~1 Go au pic, mesuré en local).

1. Pousser `main` sur GitHub (l'index Chroma est versionné, rien d'autre à envoyer).
2. Sur https://share.streamlit.io, se connecter avec le compte GitHub `rotsy05`, puis
   **Create app → Deploy a public app from GitHub** :
   - Repository : `rotsy05/doc-aero`, Branch : `main`
   - Main file path : `app/streamlit_app.py`
   - App URL : `doc-aero` (→ https://doc-aero.streamlit.app ; si ce nom est pris, en choisir
     un autre et mettre à jour le lien en haut du `README.md`)
3. **Advanced settings** :
   - Python version : **3.11**
   - Secrets (format TOML) :
     ```toml
     ANTHROPIC_API_KEY = "sk-ant-..."
     # facultatif :
     # DEMO_MAX_QUESTIONS_PER_SESSION = 10
     # DEMO_MAX_QUESTIONS_PER_HOUR = 100
     ```
     Les secrets ne sont jamais dans le dépôt (`.streamlit/secrets.toml` est ignoré par git).
     L'app les lit via `st.secrets` et les variables d'environnement.
4. **Deploy**. Premier démarrage : installation des dépendances (`requirements.txt` ou
   `uv.lock`, mêmes versions), puis téléchargement du modèle e5-small (~470 Mo) dans
   `models/`, gardé en mémoire ensuite (`st.cache_resource`). Compter 2 à 5 minutes.
   - Si les logs signalent « unsupported version of sqlite3 », le contournement
     `pysqlite3-binary` (Linux) est déjà en place : vérifier qu'il figure bien dans
     `requirements.txt`.
5. Tester la démo publique : une question d'exemple (instantanée, servie par le cache),
   une question libre, onze questions d'affilée (la 11e doit être refusée proprement),
   une clé invalide dans « Votre clé API » (message d'erreur, pas de stack trace).
6. Après une période d'inactivité, l'app se met en veille. Le workflow
   `.github/workflows/keepalive.yml` l'ouvre toutes les 8 h dans un navigateur sans interface
   (`scripts/keepalive.py`, Playwright) et clique sur le bouton de réveil si besoin.
   - Premier lancement : onglet *Actions* du dépôt → *Keep demo awake* → *Run workflow*.
   - GitHub désactive les workflows planifiés après 60 jours sans activité sur le dépôt :
     le réactiver depuis l'onglet *Actions* si besoin.
   - En cas d'échec, une capture d'écran est jointe au run (artefact `keepalive-failure`).
   - Vérifier que les conditions d'utilisation de Streamlit Community Cloud autorisent
     toujours ce type de visite automatique.

## 7. (Optionnel) Reprendre la comparaison avec bge-m3

Reportée à votre demande (~3 h d'embeddings sur ce CPU). Pour la reprendre puis, si bge-m3
est meilleur, le déployer à la place d'e5-small :
- construire son index : `uv run python scripts/build_index.py --embedding-model BAAI/bge-m3`
  (plusieurs heures sur un CPU portable) ;
- versionner son index (`data/index/bge-m3/`, à autoriser dans `.gitignore`) et ajouter
  `EMBEDDING_MODEL = "BAAI/bge-m3"` aux secrets de l'app ;
- attention à la RAM : bge-m3 pèse 2,3 Go, ce qui dépasse probablement la limite de
  Streamlit Community Cloud (~2,7 Go au total).
