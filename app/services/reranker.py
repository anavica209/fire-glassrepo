"""Cached neural reranker used by the RAG pipeline."""

from functools import lru_cache
from typing import Any

from app.core.config import RERANKER_MODEL


@lru_cache(maxsize=1)
def get_reranker() -> Any:
    from sentence_transformers import CrossEncoder

    return CrossEncoder(RERANKER_MODEL, max_length=512)
