from tests.rag_evaluation.constants.constants import (
    DIRECT_CATEGORY,
    OUT_OF_CONTEXT_CATEGORY,
)
from tests.rag_evaluation.model.evaluation_case import EvaluationCase
from tests.rag_evaluation.model.fake_completion import FakeCompletion
from tests.rag_evaluation.processing.evaluation import evaluate_case
from tests.rag_evaluation.processing.result_builder import _build_result


def test_result_checks_retrieval_page_and_answer_rules():
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=("pasado",),
    )

    result = _build_result(
        case=case,
        answer="El pasado señala experiencias.",
        retrieved_passages=["[Página 3] El pasado señala experiencias."],
        context_found=True,
        input_tokens=12,
        output_tokens=8,
        latency_ms=10,
    )

    assert result.retrieval_correct is True
    assert result.page_match is True
    assert result.overall_correct is True
    assert result.keyword_coverage_pct == 100
    assert result.rules_compliant is True


def test_result_scores_lexical_precision_and_context_before_llm_reply():
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )

    def retrieve(question: str) -> str:
        assert question == case.question
        return "[Página 3] El pasado señala experiencias."

    def invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        assert messages == [{"role": "user", "content": case.question}]
        return FakeCompletion(
            "El pasado señala experiencias.",
            True,
            12,
            4,
            retrieved_passages=["[Página 3] El pasado señala experiencias."],
        )

    def estimate(
        question: str, passages: list[str]
    ) -> list[dict[str, int | float]]:
        assert question == case.question
        assert passages == ["[Página 3] El pasado señala experiencias."]
        return [
            {
                "passage_number": 1,
                "matched_terms": 2,
                "query_terms": 4,
                "precision_estimate": 0.5,
            }
        ]

    result = evaluate_case(
        case,
        retrieve,
        invoke,
        estimate_precision=estimate,
    )

    assert result.lexical_precision_pct == 50
    assert result.context_hit is True


def test_out_of_context_response_flags_a_new_card_and_long_answer():
    case = EvaluationCase(
        id="26",
        category=OUT_OF_CONTEXT_CATEGORY,
        question="¿Cuál es el significado del Tres de Espadas invertido?",
        ideal_answer="La guía no detalla los Arcanos Menores.",
        expected_page=0,
        expected_keywords=(),
    )

    result = _build_result(
        case=case,
        answer="El Diablo indica ataduras." + " x" * 200,
        retrieved_passages=[],
        context_found=False,
        input_tokens=None,
        output_tokens=None,
        latency_ms=4,
    )

    assert result.no_context_mode is True
    assert result.context_hit is True
    assert result.no_invented_cards is False
    assert result.invented_cards == ["el diablo"]
    assert result.within_character_limit is False
    assert result.rules_compliant is False


def test_only_blank_or_edge_line_breaks_are_reported_as_unnecessary():
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )
    wrapped = _build_result(
        case,
        "El pasado señala\nexperiencias.",
        ["[Página 3] El pasado señala experiencias."],
        True,
        1,
        1,
        1,
    )
    paragraph_break = _build_result(
        case,
        "El pasado señala\n\nexperiencias.",
        ["[Página 3] El pasado señala experiencias."],
        True,
        1,
        1,
        1,
    )

    assert wrapped.no_unnecessary_line_breaks is True
    assert paragraph_break.no_unnecessary_line_breaks is False
