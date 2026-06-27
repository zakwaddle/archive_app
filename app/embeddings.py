from __future__ import annotations

import math
import os
from array import array
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class EmbeddingConfig:
    model_path: str
    model_name: str


class EmbeddingConfigError(RuntimeError):
    pass


def get_embedding_config() -> EmbeddingConfig:
    model_path = os.environ.get("EMBEDDING_MODEL_PATH", "").strip()
    model_name = os.environ.get("EMBEDDING_MODEL_NAME", "").strip()

    if not model_path:
        raise EmbeddingConfigError("EMBEDDING_MODEL_PATH must point to a valid GGUF embedding model.")
    if not model_name:
        raise EmbeddingConfigError("EMBEDDING_MODEL_NAME must be set for embedding storage and lookup.")
    if not Path(model_path).is_file():
        raise EmbeddingConfigError(
            f"EMBEDDING_MODEL_PATH must point to a valid GGUF embedding model. Not found: {model_path}"
        )

    return EmbeddingConfig(model_path=model_path, model_name=model_name)


@lru_cache(maxsize=1)
def load_embedding_model(model_path: str):
    try:
        from llama_cpp import Llama
    except ImportError as exc:
        raise RuntimeError("Semantic search requires llama-cpp-python. Install it with: pip install llama-cpp-python") from exc

    return Llama(
        model_path=model_path,
        embedding=True,
        verbose=False,
    )


def embed_text(text: str, config: EmbeddingConfig | None = None) -> list[float]:
    config = config or get_embedding_config()
    model = load_embedding_model(config.model_path)
    response = model.create_embedding(text)
    data = response.get("data") or []
    if not data or "embedding" not in data[0]:
        raise RuntimeError("Embedding model returned no embedding data.")
    return [float(value) for value in data[0]["embedding"]]


def pack_embedding(vector: Iterable[float]) -> bytes:
    return array("f", vector).tobytes()


def unpack_embedding(blob: bytes) -> list[float]:
    vector = array("f")
    vector.frombytes(blob)
    return list(vector)


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right) or not left:
        return 0.0

    dot = 0.0
    left_norm = 0.0
    right_norm = 0.0
    for left_value, right_value in zip(left, right):
        dot += left_value * right_value
        left_norm += left_value * left_value
        right_norm += right_value * right_value

    denominator = math.sqrt(left_norm) * math.sqrt(right_norm)
    if denominator == 0:
        return 0.0
    return dot / denominator
