"""
Stage 1 - Indexing Pipeline.

Steps implemented in this file:
1. Data Loading / Ingestion: data_loading_ingestion()
2. Chunking / Text Splitting: chunking_text_splitting()
3. Embedding: embedding() - current placeholder based on keyword terms
4. Vector Storage / Indexing: vector_storage_indexing() - current placeholder
   with an in-memory cache; it does not use a persistent vector database yet.

Stage 2 - Retrieval & Generation is implemented in app/services/chatbot/.
"""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from pypdf import PdfReader

from app.core.config import PROJECT_ROOT

PDF_PATH = PROJECT_ROOT / "data" / "raw" / "guia_completa_tarot-v2.pdf"
CHUNK_SIZE = 300
CHUNK_OVERLAP = 60
MAX_PASSAGES = 3
MIN_PASSAGE_MATCH_RATIO = 0.5
MIN_PASSAGE_MATCHES = 2
STOP_WORDS = {
    "como",
    "con",
    "de",
    "del",
    "el",
    "en",
    "es",
    "esta",
    "este",
    "la",
    "las",
    "lo",
    "los",
    "mi",
    "para",
    "por",
    "que",
    "se",
    "un",
    "una",
    "y",
}


def load_pdf_documents(pdf_path: Path = PDF_PATH) -> list[str]:
    return data_loading_ingestion(pdf_path)


def data_loading_ingestion(pdf_path: Path = PDF_PATH) -> list[str]:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"No se encuentra la guía de tarot: {pdf_path}")

    documents = []
    reader = PdfReader(str(pdf_path))
    for page_number, page in enumerate(reader.pages, start=1):
        text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
        if text:
            documents.append(f"[Página {page_number}] {text}")

    if not documents:
        raise ValueError(f"No se pudo extraer texto de la guía de tarot: {pdf_path}")
    return documents


@lru_cache(maxsize=1)
def _load_passages() -> tuple[str, ...]:
    return vector_storage_indexing()


def chunking_text_splitting(documents: list[str]) -> tuple[str, ...]:
    passages = []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    for document in documents:
        for start in range(0, len(document), step):
            passage = document[start : start + CHUNK_SIZE].strip()
            if passage:
                passages.append(passage)
    return tuple(passages)


def embedding(text: str) -> set[str]:
    # Placeholder RAG stage: no numeric vector embeddings are generated yet.
    # This keyword-term projection supports the current lexical retrieval fallback.
    return _search_terms(text)


def vector_storage_indexing() -> tuple[str, ...]:
    # Placeholder RAG stage: chunks are kept in a process-memory cache, not
    # persisted in a vector database or indexed with vector-search structures.
    documents = load_pdf_documents()
    return chunking_text_splitting(documents)


def _search_terms(text: str) -> set[str]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    without_accents = "".join(
        character for character in normalized if not unicodedata.combining(character)
    )
    return {
        term
        for term in re.findall(r"[a-z0-9]+", without_accents)
        if len(term) > 2 and term not in STOP_WORDS
    }


def find_relevant_passages(query: str) -> str:
    return retrieval(query)


def query_embedding(query: str) -> set[str]:
    # Placeholder RAG stage: the query uses keyword terms rather than a
    # generated numeric embedding until an embedding model is integrated.
    return embedding(query)


def retrieval(query: str) -> str:
    query_terms = query_embedding(query)
    if not query_terms:
        return ""

    ranked_passages = []
    for index, passage in enumerate(_load_passages()):
        overlap = query_terms & embedding(passage)
        if overlap:
            ranked_passages.append((len(overlap), index, passage))

    ranked_passages.sort(key=lambda result: (-result[0], result[1]))
    selected_passages = reranking(query_terms, ranked_passages)
    return "\n\n".join(selected_passages)


def reranking(
    query_terms: set[str],
    ranked_passages: list[tuple[int, int, str]],
) -> list[str]:
    # Placeholder RAG stage: this is lexical overlap filtering, not a learned
    # cross-encoder or dedicated reranking model.
    has_top_tie = (
        len(ranked_passages) > 1
        and ranked_passages[0][0] == ranked_passages[1][0]
    )
    max_passages = 2 if has_top_tie else MAX_PASSAGES
    selected_passages = []
    for rank, (matched_terms, _, passage) in enumerate(
        ranked_passages[:max_passages]
    ):
        if rank > 0 and not (has_top_tie and rank == 1) and (
            matched_terms < MIN_PASSAGE_MATCHES
            or matched_terms / len(query_terms) < MIN_PASSAGE_MATCH_RATIO
        ):
            continue
        selected_passages.append(passage)
    return selected_passages


def estimate_passage_precision(
    query: str, passages: list[str]
) -> list[dict[str, int | float]]:
    query_terms = _search_terms(query)
    if not query_terms:
        return []

    metrics = []
    for passage_number, passage in enumerate(passages, start=1):
        matched_terms = len(query_terms & _search_terms(passage))
        metrics.append(
            {
                "passage_number": passage_number,
                "matched_terms": matched_terms,
                "query_terms": len(query_terms),
                "precision_estimate": matched_terms / len(query_terms),
            }
        )
    return metrics
