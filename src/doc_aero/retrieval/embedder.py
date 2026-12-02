"""Modèles d'embeddings multilingues exécutés avec ONNX Runtime.

Pourquoi ONNX plutôt que `sentence-transformers` : pas de dépendance à PyTorch
(~800 Mo, plus de wheel récente pour macOS Intel), démarrage plus rapide et
empreinte mémoire plus faible sur un hébergement gratuit. Les deux modèles candidats
publient un export ONNX officiel dans leur dépôt Hugging Face.

L'interface `Embedder` isole le reste du pipeline du modèle choisi.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import numpy as np

Pooling = Literal["mean", "cls"]


class Embedder(Protocol):
    name: str

    def embed_documents(self, texts: list[str]) -> np.ndarray: ...

    def embed_query(self, text: str) -> np.ndarray: ...


@dataclass(frozen=True)
class ModelSpec:
    repo_id: str
    onnx_file: str
    tokenizer_file: str
    pooling: Pooling
    query_prefix: str = ""
    document_prefix: str = ""
    max_length: int = 512
    allow_patterns: tuple[str, ...] = ()


MODEL_SPECS: dict[str, ModelSpec] = {
    "intfloat/multilingual-e5-small": ModelSpec(
        repo_id="intfloat/multilingual-e5-small",
        onnx_file="onnx/model.onnx",
        tokenizer_file="onnx/tokenizer.json",
        pooling="mean",
        # e5 a été entraîné avec ces préfixes : les omettre dégrade la recherche.
        query_prefix="query: ",
        document_prefix="passage: ",
        allow_patterns=("onnx/model.onnx", "onnx/tokenizer.json", "onnx/config.json"),
    ),
    "BAAI/bge-m3": ModelSpec(
        repo_id="BAAI/bge-m3",
        onnx_file="onnx/model.onnx",
        tokenizer_file="onnx/tokenizer.json",
        pooling="cls",
        allow_patterns=("onnx/*",),
    ),
}


def model_slug(name: str) -> str:
    return name.split("/")[-1].replace(".", "-").lower()


def download_model(name: str, models_dir: Path) -> Path:
    """Télécharge (si besoin) les fichiers ONNX dans `models_dir` et renvoie le dossier local."""
    from huggingface_hub import snapshot_download

    os.environ.setdefault("HF_HUB_DISABLE_TELEMETRY", "1")
    os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
    spec = MODEL_SPECS[name]
    kwargs = {
        "allow_patterns": list(spec.allow_patterns),
        "cache_dir": str(models_dir / "hf"),
    }
    try:  # démarrage hors ligne si le modèle est déjà présent
        return Path(snapshot_download(spec.repo_id, local_files_only=True, **kwargs))
    except Exception:  # noqa: BLE001 - absent du cache : on télécharge
        return Path(snapshot_download(spec.repo_id, **kwargs))


class OnnxEmbedder:
    """Embedder ONNX générique : tokenisation, inférence, pooling, normalisation L2.

    Les textes plus longs que `max_length` tokens sont découpés en fenêtres ;
    l'embedding final est la moyenne normalisée des fenêtres (le texte n'est donc
    pas tronqué silencieusement).
    """

    def __init__(
        self,
        name: str,
        models_dir: Path,
        batch_size: int = 16,
        threads: int | None = None,
    ) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        if name not in MODEL_SPECS:
            raise ValueError(f"Modèle inconnu : {name}. Choix : {', '.join(MODEL_SPECS)}")
        self.name = name
        self.spec = MODEL_SPECS[name]
        self.batch_size = batch_size
        root = download_model(name, models_dir)
        self.tokenizer = Tokenizer.from_file(str(root / self.spec.tokenizer_file))
        self.tokenizer.no_padding()
        self.tokenizer.no_truncation()
        options = ort.SessionOptions()
        if threads:
            options.intra_op_num_threads = threads
        options.log_severity_level = 3
        self.session = ort.InferenceSession(
            str(root / self.spec.onnx_file), options, providers=["CPUExecutionProvider"]
        )
        self.input_names = {i.name for i in self.session.get_inputs()}
        self.pad_id = self.tokenizer.token_to_id("<pad>") or 1

    # -- API publique -------------------------------------------------------- #

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        return self._embed([self.spec.document_prefix + t for t in texts])

    def embed_query(self, text: str) -> np.ndarray:
        return self._embed([self.spec.query_prefix + text])[0]

    # -- Interne ------------------------------------------------------------- #

    def _windows(self, text: str) -> list[list[int]]:
        ids = self.tokenizer.encode(text).ids  # inclut <s> … </s>
        bos, body, eos = ids[:1], ids[1:-1], ids[-1:]
        size = self.spec.max_length - 2
        if len(body) <= size:
            return [ids]
        return [bos + body[i : i + size] + eos for i in range(0, len(body), size)]

    def _embed(self, texts: list[str]) -> np.ndarray:
        windows: list[list[int]] = []
        owner: list[int] = []
        for i, t in enumerate(texts):
            for w in self._windows(t):
                windows.append(w)
                owner.append(i)
        order = sorted(range(len(windows)), key=lambda j: len(windows[j]))
        vectors = np.zeros((len(windows), 0), dtype=np.float32)
        out: dict[int, np.ndarray] = {}
        for start in range(0, len(order), self.batch_size):
            batch_idx = order[start : start + self.batch_size]
            out.update(zip(batch_idx, self._run([windows[j] for j in batch_idx]), strict=True))
        vectors = np.stack([out[j] for j in range(len(windows))])
        result = np.zeros((len(texts), vectors.shape[1]), dtype=np.float32)
        counts = np.zeros(len(texts), dtype=np.float32)
        for j, i in enumerate(owner):
            result[i] += vectors[j]
            counts[i] += 1
        result /= counts[:, None]
        return _l2_normalize(result)

    def _run(self, batch: list[list[int]]) -> np.ndarray:
        length = max(len(x) for x in batch)
        input_ids = np.full((len(batch), length), self.pad_id, dtype=np.int64)
        mask = np.zeros((len(batch), length), dtype=np.int64)
        for row, ids in enumerate(batch):
            input_ids[row, : len(ids)] = ids
            mask[row, : len(ids)] = 1
        feeds = {"input_ids": input_ids, "attention_mask": mask}
        if "token_type_ids" in self.input_names:
            feeds["token_type_ids"] = np.zeros_like(input_ids)
        hidden = self.session.run(None, feeds)[0]
        if hidden.ndim == 2:  # le modèle renvoie déjà un vecteur poolé
            return _l2_normalize(hidden.astype(np.float32))
        if self.spec.pooling == "cls":
            pooled = hidden[:, 0]
        else:
            m = mask[..., None].astype(np.float32)
            pooled = (hidden * m).sum(axis=1) / np.clip(m.sum(axis=1), 1e-9, None)
        return _l2_normalize(pooled.astype(np.float32))


def _l2_normalize(x: np.ndarray) -> np.ndarray:
    return x / np.clip(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12, None)


def get_embedder(name: str, models_dir: Path) -> Embedder:
    return OnnxEmbedder(name, models_dir)
