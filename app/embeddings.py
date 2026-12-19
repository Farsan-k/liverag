
from functools import lru_cache
import threading

import numpy as np
from sentence_transformers import SentenceTransformer

_MODEL_LOCK = threading.Lock()
_MODEL: SentenceTransformer | None = None
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Lazily load the embedding model, preferring cached local files."""
    global _MODEL
    with _MODEL_LOCK:
        if _MODEL is None:
            try:
                _MODEL = SentenceTransformer(
                    EMBEDDING_MODEL_NAME,
                    local_files_only=True,
                )
            except Exception:
                _MODEL = SentenceTransformer(EMBEDDING_MODEL_NAME)
        return _MODEL


def generate_embedding(text: str) -> list[float]:
    embedding = get_embedding_model().encode(text)
    return embedding.tolist()


def cosine_similarity(vector_a, vector_b) -> float:
    a = np.array(vector_a)
    b = np.array(vector_b)

    denominator = np.linalg.norm(a) * np.linalg.norm(b)

    if denominator == 0:
        return 0.0

    return float(np.dot(a, b) / denominator)
