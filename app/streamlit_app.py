"""DocAero - interface Streamlit.

Lancer : `uv run streamlit run app/streamlit_app.py`
"""

from __future__ import annotations

import contextlib
import html
import json
import logging
import sys
from pathlib import Path

import streamlit as st

# Filet de sécurité si le paquet n'est pas installé (ex. hébergeur qui n'installe que
# les dépendances) : le code source est dans src/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from doc_aero.config import PROJECT_ROOT, apply_secrets, get_settings
from doc_aero.demo_guard import (
    EXAMPLE_QUESTIONS,
    GlobalRateLimiter,
    ResponseCache,
    cache_key,
    decide,
    load_demo_cache,
    looks_like_api_key,
    seed_cache,
    session_remaining,
)
from doc_aero.models import Answer, RetrievedChunk
from doc_aero.pipeline import Pipeline
from doc_aero.ui_helpers import highlight, link_citations

log = logging.getLogger("doc_aero.app")


def _load_streamlit_secrets() -> None:
    """Secrets de Streamlit Community Cloud (ou .streamlit/secrets.toml) → environnement."""
    # Sans fichier de secrets, st.secrets lève une exception : on garde l'environnement.
    with contextlib.suppress(Exception):
        apply_secrets(st.secrets)


_load_streamlit_secrets()
settings = get_settings()

st.set_page_config(page_title="DocAero - CS-25", page_icon=":material/flight:", layout="wide")

CSS = """
<style>
.src-card {border: 1px solid rgba(128,128,128,.3); border-radius: 8px; padding: .6rem .8rem;
  margin-bottom: .7rem; scroll-margin-top: 4rem; transition: background-color .3s;}
.src-card:target {background: rgba(255, 200, 0, .18); border-color: #f0b400;}
.src-head {font-weight: 600;}
.src-meta {font-size: .8rem; opacity: .75;}
.src-text {font-size: .85rem; max-height: 22rem; overflow-y: auto; white-space: pre-wrap;}
.src-text mark {background: rgba(255, 200, 0, .45); padding: 0 .1rem; border-radius: 2px;}
.badge {display:inline-block; font-size:.7rem; padding:.05rem .4rem; border-radius:4px;
  margin-right:.3rem; color:white;}
.badge-CS {background:#1f6feb;} .badge-AMC {background:#8250df;} .badge-GM {background:#bf8700;}
.chan {font-family: monospace; font-size: .75rem; opacity: .85;}
a.cite {text-decoration: none; font-weight: 600;}
</style>
"""


# --------------------------------------------------------------------------- #
# Ressources partagées (chargées une fois par processus)
# --------------------------------------------------------------------------- #


@st.cache_resource(show_spinner="Chargement de l'index et du modèle d'embeddings…")
def get_pipeline() -> Pipeline:
    return Pipeline.from_settings(settings)


@st.cache_resource
def get_limiter() -> GlobalRateLimiter:
    return GlobalRateLimiter(settings.demo_rate_db, settings.demo_max_questions_per_hour)


@st.cache_resource
def get_cache_and_examples() -> tuple[ResponseCache, list]:
    cache = ResponseCache()
    examples = load_demo_cache(settings.demo_cache_path)
    seed_cache(cache, examples)
    return cache, examples


@st.cache_data
def eval_summary() -> dict | None:
    path = PROJECT_ROOT / "reports/eval_results.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- #
# Rendu
# --------------------------------------------------------------------------- #


def render_sources(sources: list[RetrievedChunk], question: str, transparency: bool) -> None:
    if not sources:
        st.info("Aucun extrait trouvé.")
        return
    for i, r in enumerate(sources, start=1):
        c = r.chunk
        sub = f" {html.escape(c.sub_part)}" if c.sub_part else ""
        amdt = f" · {html.escape(c.amendment)}" if c.amendment else ""
        context = " · ".join(html.escape(x) for x in (c.subpart, c.section) if x)
        chan = ""
        if transparency:
            parts = []
            for name in ("lookup", "vector", "bm25", "parent_cs"):
                if name in r.channel_ranks:
                    parts.append(f"{name} #{r.channel_ranks[name]} ({r.channel_scores[name]:.3f})")
            chan = (
                f'<div class="chan">RRF = {r.score:.4f} · rang final {r.rank} · '
                f"{' · '.join(parts) or '-'}</div>"
            )
        st.markdown(
            f"""<div class="src-card" id="src-{i}">
<div class="src-head">[{i}] <span class="badge badge-{c.doc_type}">{c.doc_type}</span>
{html.escape(c.article_id)}{sub} - {html.escape(c.title)}</div>
<div class="src-meta">p. {c.page_start}–{c.page_end}{amdt}{" · " + context if context else ""}</div>
{chan}
<div class="src-text">{highlight(c.text, question)}</div>
</div>""",
            unsafe_allow_html=True,
        )


def render_answer(answer: Answer) -> None:
    if answer.from_cache:
        st.caption("Réponse servie depuis le cache (aucun appel API).")
    if answer.degraded:
        st.warning(
            f"**Mode dégradé** - {answer.error or 'génération indisponible'}\n\n"
            "Les extraits les plus pertinents sont affichés à droite."
        )
        return
    st.markdown(link_citations(answer.text, len(answer.sources)), unsafe_allow_html=True)
    if answer.invalid_citations:
        st.warning(
            "Citation(s) absente(s) des extraits fournis, à vérifier : "
            + ", ".join(f"`{c.raw}`" for c in answer.invalid_citations)
        )


# --------------------------------------------------------------------------- #
# Logique de question
# --------------------------------------------------------------------------- #


def handle_question(
    question: str,
    top_k: int,
    doc_types: list[str] | None,
    visitor_key: str | None,
    answer_slot,  # noqa: ANN001 - conteneur Streamlit
) -> Answer:
    pipeline = get_pipeline()
    cache, _ = get_cache_and_examples()
    question = pipeline.clean_question(question)
    key = cache_key(question, top_k, doc_types)
    cached = cache.get(key)
    if cached is not None:
        return cached

    sources = pipeline.retrieve(question, top_k, doc_types)
    decision = decide(
        st.session_state,
        get_limiter(),
        settings.demo_max_questions_per_session,
        visitor_key,
        server_key_available=pipeline.llm_for() is not None,
    )
    if not decision.allowed:
        return Answer(
            question=question, text="", sources=sources, degraded=True, error=decision.reason
        )

    streamed: list[str] = []

    def on_token(tok: str) -> None:
        streamed.append(tok)
        answer_slot.markdown("".join(streamed) + " ▌")

    answer = pipeline.ask(
        question,
        sources=sources,
        on_token=on_token,
        api_key=visitor_key.strip() if decision.use_visitor_key and visitor_key else None,
    )
    answer_slot.empty()
    cache.put(key, answer)
    return answer


# --------------------------------------------------------------------------- #
# Pages
# --------------------------------------------------------------------------- #


def sidebar() -> tuple[list[str] | None, int, str | None, bool]:
    with st.sidebar:
        st.markdown("### DocAero")
        st.caption(f"Corpus : **{settings.corpus_version}**")
        st.divider()
        st.markdown("**Filtres**")
        types = [t for t in ("CS", "AMC") if st.checkbox(t, value=True, key=f"type_{t}")]
        st.caption("CS = exigence réglementaire · AMC = moyen de conformité acceptable")
        top_k = st.slider("Nombre d'extraits (top-k)", 3, settings.max_top_k, settings.top_k)
        transparency = st.toggle(
            "Mode transparence", help="Affiche les scores de chaque canal de recherche"
        )
        st.divider()
        remaining = session_remaining(st.session_state, settings.demo_max_questions_per_session)
        visitor_key = st.text_input(
            "Votre clé API Anthropic (optionnel)",
            type="password",
            help="Utilisée pour cette session uniquement, sans limite. "
            "Jamais enregistrée ni journalisée.",
        )
        if visitor_key and not looks_like_api_key(visitor_key):
            st.caption("Format de clé non reconnu : la clé de la démo sera utilisée.")
        if looks_like_api_key(visitor_key):
            st.caption("Clé personnelle active pour cette session.")
        else:
            st.caption(
                f"Questions restantes : **{remaining}/{settings.demo_max_questions_per_session}**"
            )
        st.divider()
        st.caption(
            "Outil d'aide à la recherche documentaire, **pas un outil de conformité**. "
            "Vérifiez toujours le texte officiel de l'EASA."
        )
    doc_types = types if 0 < len(types) < 2 else None
    if not types:
        doc_types = None
    return doc_types, top_k, visitor_key or None, transparency


def assistant_page(
    doc_types: list[str] | None, top_k: int, visitor_key: str | None, transparency: bool
) -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    st.title("DocAero - assistant CS-25")
    st.caption(
        "Posez une question (FR ou EN) sur la réglementation EASA CS-25. "
        "Chaque affirmation de la réponse cite l'article source."
    )
    _, examples = get_cache_and_examples()
    questions = [ex.question for ex in examples] or EXAMPLE_QUESTIONS
    st.markdown(
        "**Questions d'exemple**"
        + (" (réponses précalculées, instantanées) :" if examples else " :")
    )
    cols = st.columns(2)
    for i, q in enumerate(questions):
        if cols[i % 2].button(q, key=f"ex{i}", width="stretch"):
            st.session_state["question_input"] = q
            st.session_state["submit"] = True

    with st.form("ask", clear_on_submit=False):
        question = st.text_area(
            "Votre question",
            key="question_input",
            max_chars=settings.demo_max_question_chars,
            placeholder="Ex. : Quelle couleur doivent avoir les alertes de type Caution ?",
            height=80,
        )
        submitted = st.form_submit_button("Rechercher", type="primary")

    left, right = st.columns([3, 2], gap="large")
    if (submitted or st.session_state.pop("submit", False)) and question.strip():
        with left:
            slot = st.empty()
            with st.spinner("Recherche des extraits…"):
                answer = handle_question(question, top_k, doc_types, visitor_key, slot)
        st.session_state["last_answer"] = answer

    answer: Answer | None = st.session_state.get("last_answer")
    if answer is None:
        return
    with left:
        st.markdown("#### Réponse")
        render_answer(answer)
    with right:
        st.markdown("#### Extraits sources")
        render_sources(answer.sources, answer.question, transparency)


def about_page() -> None:
    st.title("Comment ça marche")
    st.markdown(
        f"""
**DocAero** répond à des questions sur la CS-25 **uniquement à partir des documents indexés**
et cite chaque article utilisé. Si les extraits ne suffisent pas, il le dit au lieu d'inventer.

**Corpus :** {settings.corpus_version}. Spécifications (CS 25.xxx), moyens de conformité (AMC)
et annexes, découpés **par article**.

**Pipeline**

1. **Recherche hybride** - trois canaux fusionnés par *Reciprocal Rank Fusion* (k = 60) :
   - lookup exact si la question cite un article (`CS 25.1309`, `AMC 25-11`…), priorité maximale ;
   - recherche vectorielle multilingue (`{settings.embedding_model}`, ChromaDB) : une question en
     français retrouve un texte en anglais ;
   - BM25 sur les termes exacts (« HIRF », « 10-9 », « VMCG »).
2. **Génération** - `{settings.llm_model}` reçoit les extraits numérotés et doit citer l'article
   après chaque affirmation, en distinguant exigence (CS) et moyen de conformité (AMC).
3. **Vérification** - chaque citation est comparée aux extraits fournis ; une citation hors
   contexte est signalée.

Activez le **mode transparence** dans la barre latérale pour voir les scores de chaque canal.
"""
    )
    data = eval_summary()
    if data:
        st.markdown("#### Évaluation")
        rows = [
            {
                "Modèle": r["model"],
                "Canaux": r["channels"],
                "Hit@6": round(r["summary"]["hit@6"], 3),
                "MRR": round(r["summary"]["mrr"], 3),
            }
            for r in data["retrieval"]
        ]
        st.dataframe(rows, hide_index=True, width="stretch")
        for g in data.get("generation", []):
            s = g["summary"]
            st.markdown(
                f"Génération ({g['model']}) : précision des citations "
                f"**{s['citation_precision']:.0%}**, refus correct hors corpus "
                f"**{s['correct_refusal_rate']:.0%}**, "
                f"faux refus **{s['false_refusal_rate']:.0%}**."
            )
        st.caption(
            f"{data['n_covered']} questions couvertes + {data['n_oos']} hors corpus "
            "(eval/questions.yaml)."
        )
    st.warning(
        "Outil d'aide à la recherche documentaire, **pas un outil de conformité**. "
        "Seul le texte officiel publié par l'EASA fait foi."
    )


def main() -> None:
    doc_types, top_k, visitor_key, transparency = sidebar()
    tab_ask, tab_about = st.tabs(["Assistant", "À propos / Comment ça marche"])
    with tab_ask:
        assistant_page(doc_types, top_k, visitor_key, transparency)
    with tab_about:
        about_page()


try:
    main()
except Exception:  # noqa: BLE001 - la démo ne doit jamais afficher de stack trace
    log.exception("Erreur dans l'application")
    st.error(
        "Une erreur inattendue est survenue. Réessayez dans un instant ; "
        "si le problème persiste, la recherche reste disponible via la CLI du dépôt."
    )
