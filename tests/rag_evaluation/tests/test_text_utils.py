from app.core.constants import CARD_TEXT

from tests.rag_evaluation.processing.text_utils import (
    extract_pages,
    invented_cards,
    keyword_coverage,
    mentioned_cards,
    normalize_text,
    parse_keywords,
)


def test_keyword_coverage_ignores_case_and_accents():
    keywords = parse_keywords("reflexion; Pentaculos, intuicion")

    covered, percentage = keyword_coverage(
        keywords, "La reflexión abre una lectura con pentáculos."
    )

    assert covered == ["reflexion", "Pentaculos"]
    assert round(percentage, 2) == 66.67


def test_out_of_context_keyword_sentinel_is_ignored():
    assert parse_keywords("N/A (No está en el PDF)") == ()


def test_page_extraction_reads_pdf_metadata():
    assert extract_pages("[Página 4] Texto\n[Página 5] Más texto") == [4, 5]


def test_out_of_context_card_check_allows_question_card_but_flags_new_card():
    question = "¿Cuál es el significado del Tres de Espadas invertido?"

    assert invented_cards(
        question, "La guía no detalla el Tres de Espadas invertido."
    ) == []
    assert invented_cards(
        question, "La guía no lo explica, pero El Diablo indica ataduras."
    ) == ["el diablo"]


def test_major_arcana_detection_uses_shared_card_constants():
    assert all(
        normalize_text(card) in mentioned_cards(card) for card in CARD_TEXT
    )
