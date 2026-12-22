"""PDF indexing and dense retrieval with a persistent ChromaDB collection."""

import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from typing import Any

from pypdf import PdfReader

from app.core.config import (
    CHROMA_COLLECTION_NAME,
    CHROMA_PERSIST_DIR,
    EMBEDDING_MODEL,
    PDF_PATH,
    RETRIEVAL_INITIAL_K,
)

CHUNK_SIZE = 300
CHUNK_OVERLAP = 60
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


def load_pdf_documents(pdf_path: Path = PDF_PATH) -> list[dict[str, Any]]:
    return data_loading_ingestion(pdf_path)


def data_loading_ingestion(pdf_path: Path = PDF_PATH) -> list[dict[str, Any]]:
    if not pdf_path.is_file():
        raise FileNotFoundError(f"No se encuentra la guía de tarot: {pdf_path}")

    documents = []
    reader = PdfReader(str(pdf_path))
    for page_number, page in enumerate(reader.pages, start=1):
        text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
        if text:
            documents.append(
                {"text": text, "metadata": {"page_number": page_number}}
            )

    if not documents:
        raise ValueError(f"No se pudo extraer texto de la guía de tarot: {pdf_path}")
    return documents


@lru_cache(maxsize=1)
def get_embedding_model() -> Any:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(EMBEDDING_MODEL)


@lru_cache(maxsize=1)
def get_chroma_client() -> Any:
    import chromadb

    CHROMA_PERSIST_DIR.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_PERSIST_DIR))


@lru_cache(maxsize=1)
def get_chroma_collection() -> Any:
    return get_chroma_client().get_or_create_collection(
        name=CHROMA_COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def chunking_text_splitting(
    documents: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
    )
    chunks = []
    for document in documents:
        for text in splitter.split_text(document["text"]):
            if text.strip():
                chunks.append(
                    {"text": text.strip(), "metadata": dict(document["metadata"])}
                )
    return chunks


def _encode_texts(texts: list[str], prefix: str) -> list[list[float]]:
    embeddings = get_embedding_model().encode(
        [f"{prefix}{text}" for text in texts],
        convert_to_numpy=True,
        normalize_embeddings=True,
    )
    return embeddings.tolist()


def embedding(text: str) -> list[float]:
    """Encode a passage using the E5 passage prefix."""
    return _encode_texts([text], "passage: ")[0]


def vector_storage_indexing(pdf_path: Path = PDF_PATH) -> tuple[str, ...]:
    documents = load_pdf_documents(pdf_path)
    chunks = chunking_text_splitting(documents)
    if not chunks:
        raise ValueError(f"No se pudieron crear fragmentos de la guía: {pdf_path}")

    source = str(pdf_path.resolve())
    collection = get_chroma_collection()
    collection.delete(where={"source": source})
    collection.add(
        ids=[
            f"{source}:page-{chunk['metadata']['page_number']}:chunk-{index}"
            for index, chunk in enumerate(chunks)
        ],
        documents=[chunk["text"] for chunk in chunks],
        metadatas=[{**chunk["metadata"], "source": source} for chunk in chunks],
        embeddings=_encode_texts(
            [chunk["text"] for chunk in chunks],
            "passage: ",
        ),
    )
    return tuple(
        f"[Página {chunk['metadata']['page_number']}] {chunk['text']}"
        for chunk in chunks
    )


def find_relevant_passages(query: str) -> str:
    return retrieval(query)


def query_embedding(query: str) -> list[float]:
    """Encode a query using the E5 query prefix."""
    return _encode_texts([query], "query: ")[0]


def retrieval(query: str) -> str:
    if not query.strip():
        return ""

    results = get_chroma_collection().query(
        query_embeddings=[query_embedding(query)],
        n_results=RETRIEVAL_INITIAL_K,
        include=["documents", "metadatas"],
    )
    documents = results.get("documents") or [[]]
    metadatas = results.get("metadatas") or [[]]
    passages = []
    for document, metadata in zip(documents[0], metadatas[0]):
        if document and metadata and "page_number" in metadata:
            passages.append(f"[Página {metadata['page_number']}] {document}")
    return "\n\n".join(passages)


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


def main() -> None:
    passages = vector_storage_indexing()
    print(f"Indexed {len(passages)} passages from {PDF_PATH}.")


if __name__ == "__main__":
    main()
