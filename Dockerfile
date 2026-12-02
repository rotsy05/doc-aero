# Image de la démo publique (Hugging Face Spaces, SDK Docker).
# Les index (data/index/) sont construits hors ligne et copiés tels quels :
# rien n'est recalculé au démarrage.
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    HF_HUB_DISABLE_TELEMETRY=1 \
    HF_HUB_DISABLE_PROGRESS_BARS=1

COPY --from=ghcr.io/astral-sh/uv:0.11.19 /uv /usr/local/bin/uv

# HF Spaces exécute le conteneur avec l'utilisateur 1000.
RUN useradd -m -u 1000 user
WORKDIR /home/user/app

COPY --chown=user pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY --chown=user src ./src
COPY --chown=user app ./app
COPY --chown=user .streamlit ./.streamlit
# data/ : chunks, index, et demo_cache.json s'il existe (data/raw exclu par .dockerignore)
COPY --chown=user data ./data
COPY --chown=user reports/eval_results.json ./reports/
RUN uv sync --frozen --no-dev

# Modèle d'embeddings téléchargé à la construction de l'image (pas au démarrage).
ARG EMBEDDING_MODEL=intfloat/multilingual-e5-small
ENV EMBEDDING_MODEL=${EMBEDDING_MODEL}
RUN uv run --no-sync python -c "from pathlib import Path; \
from doc_aero.retrieval.embedder import download_model; \
download_model('${EMBEDDING_MODEL}', Path('models'))"

RUN mkdir -p logs && chown -R user /home/user/app
USER user

EXPOSE 7860
CMD ["uv", "run", "--no-sync", "streamlit", "run", "app/streamlit_app.py", \
     "--server.port=7860", "--server.address=0.0.0.0"]
