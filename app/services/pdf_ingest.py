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
    passages = []
    step = CHUNK_SIZE - CHUNK_OVERLAP
    for document in load_pdf_documents():
        for start in range(0, len(document), step):
            passage = document[start : start + CHUNK_SIZE].strip()
            if passage:
                passages.append(passage)
    return tuple(passages)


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
    query_terms = _search_terms(query)
    if not query_terms:
        return ""

    ranked_passages = []
    for index, passage in enumerate(_load_passages()):
        overlap = query_terms & _search_terms(passage)
        if overlap:
            ranked_passages.append((len(overlap), index, passage))

    ranked_passages.sort(key=lambda result: (-result[0], result[1]))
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
    return "\n\n".join(selected_passages)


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
