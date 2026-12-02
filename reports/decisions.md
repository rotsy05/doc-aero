# Écarts à CLAUDE.md et choix techniques

Chaque entrée : ce qui a été décidé, pourquoi, et l'alternative écartée.

## Corpus

### D1 — Téléchargement du PDF à la main
- **Constat** : `https://www.easa.europa.eu/en/downloads/136694/en` renvoie un challenge
  JavaScript anti-robot (page HTML « Client Challenge ») à `curl`.
- **Décision** : ne pas contourner la protection. Le PDF a été déposé à la main dans
  `data/raw/` ; `scripts/download_corpus.py` documente la source et vérifie le SHA-256
  au lieu de télécharger.

### D2 — Version : Amendment 27
- Version la plus récente proposée sur la page Easy Access Rules CS-25 au moment du
  téléchargement (2026-12-02). Fichier daté « Jan 2023 ».

## Ingestion

### D3 — `pymupdf` épinglé en `>=1.26,<1.27`
- **Constat** : PyMuPDF ≥ 1.27 tire `pymupdf4llm` / `pymupdf-layout`, qui dépendent de
  `onnxruntime` ; or `onnxruntime` récent n'a pas de wheel pour macOS Intel (machine
  de dev) et alourdit l'install (~200 Mo).
- **Décision** : 1.26.7, sans dépendance.

### D4 — Titres détectés par la mise en forme, identifiants par regex
- CLAUDE.md prévoit un découpage « par regex sur les titres ». Une regex seule sur
  `^CS 25\.\d+` matche aussi les **références croisées** en début de ligne
  (« CS 25.1309(b) apply to… ») et rate les titres sur deux lignes.
- **Décision** : un titre est une ligne en **gras ≥ 13 pt** (les titres d'articles des Easy
  Access Rules sont en Calibri-Bold 16 pt, les sections en 18 pt, les Subparts en
  20 pt) ; la regex sert ensuite à reconnaître et normaliser l'identifiant. Les signets
  du PDF servent de **contrôle** (couverture des 439 articles CS listés : 100 %).
- En-têtes et pieds de page supprimés **par position** (marges haute/basse), plus
  robuste que des regex sur leur texte ; une regex de secours supprime d'éventuels résidus.

### D5 — Pages 1 à 56 exclues
- Disclaimer, note de l'éditeur, table des matières (28 pages) et préambule
  (historique des amendements) : aucune exigence ni moyen de conformité, et la table
  des matières polluerait la recherche par mots-clés. L'ingestion démarre au premier
  signet « SUBPART ».

### D6 — Pas de GM dans CS-25 Amdt 27
- Le document ne contient que des CS et des AMC (aucun « GM 25.xxx »). Le schéma et les
  regex gèrent quand même `GM` / `GM1` (utile pour d'autres CS).

### D7 — Champs ajoutés au schéma de chunk
- `ref_article` : article CS auquel se rattache un AMC (`AMC 25.21(g)` → `CS 25.21`).
  Permet au lookup « 25.21 » de ramener la CS **et** ses AMC.
- `section` (« GENERAL », « FUEL SYSTEM »…), `amendments` (liste complète des tags
  `[Amdt 25/x]`), `ed_decision`. `amendment` = le plus récent de la liste.
- `article_id` des AMC conserve le paragraphe visé (`AMC 25.1305(d)(1)`) : c'est ainsi
  que l'EASA les nomme et qu'on les cite.

### D8 — Annexes de CS-25
- `APPENDIX H – …` (capitales) = annexe de CS-25 → `article_id: "Appendix H"`,
  `doc_type: "CS"`. `Appendix 1 – …` (casse normale) = annexe interne à un AMC →
  sous-titre de cet AMC.
- Dans le PDF, les « AMC to Appendix X » sont **intercalés** entre les sections d'une
  annexe. Un titre de section d'annexe (`S25.10 …`, `Part II – …`) rouvre donc l'annexe
  au lieu d'être rattaché à l'AMC qui précède.
- Appendix A (schémas de trains d'atterrissage) ne contient que des figures : article
  vide, signalé dans le rapport puis écarté.

### D9 — Tokens estimés à 4 caractères/token
- Le seuil de redécoupage (~1 500 tokens) n'a pas besoin d'un tokenizer exact ; on évite
  une dépendance. Les sous-chunks sont coupés aux frontières de plus haut niveau
  disponibles : sous-titre → (a), (b)… → 1., 2.… → paragraphe → phrase.

### D10 — Tableaux et exposants
- Les tableaux sont extraits cellule par cellule en texte linéaire (lisible mais sans
  structure). Les exposants sont aplatis : « 10⁻⁹ » devient « 10-9 ». Pas de traitement
  générique ajouté (conformément à CLAUDE.md : attendre de voir des cas réels gênants
  pendant l'évaluation).
