import re

from ..constants.constants import OUT_OF_CONTEXT_CATEGORY
from ..model.evaluation_case import EvaluationCase
from ..model.evaluation_result import EvaluationResult
from .text_utils import extract_pages, invented_cards, keyword_coverage

def _retrieval_details(
    passages: list[str],
) -> tuple[list[dict[str, object]], list[int]]:
    details = [
        {"text": passage, "pages": extract_pages(passage)}
        for passage in passages
    ]
    pages = list(
        dict.fromkeys(
            page for passage in details for page in passage["pages"]
        )
    )
    return details, pages


def _average_passage_precision(
    metrics: list[dict[str, int | float]],
) -> float | None:
    scores = [metric["precision_estimate"] for metric in metrics]
    if not scores:
        return None
    return round(sum(scores) / len(scores) * 100, 2)


def _build_result(
    case: EvaluationCase,
    answer: str,
    retrieved_passages: list[str],
    context_found: bool,
    input_tokens: int | None,
    output_tokens: int | None,
    latency_ms: float,
    passage_precision_metrics: list[dict[str, int | float]] | None = None,
) -> EvaluationResult:
    retrieved_details, pages = _retrieval_details(retrieved_passages)
    precision_metrics = passage_precision_metrics or []
    expected_context = case.category != OUT_OF_CONTEXT_CATEGORY
    retrieval_correct = context_found == expected_context
    page_match = (
        case.expected_page in pages
        if case.expected_page > 0 and pages
        else None
    )
    context_hit = retrieval_correct and page_match is not False
    covered, coverage_pct = keyword_coverage(case.expected_keywords, answer)
    outside_context = case.category == OUT_OF_CONTEXT_CATEGORY
    invented = invented_cards(case.question, answer) if outside_context else []
    no_invented = not invented if outside_context else None
    within_limit = len(answer) <= 380
    no_extra_line_breaks = (
        "\r" not in answer
        and not answer.startswith("\n")
        and not answer.endswith("\n")
        and not re.search(r"\n[ \t]*\n", answer)
    )
    rules_compliant = (
        within_limit and no_extra_line_breaks and no_invented is not False
    )
    return EvaluationResult(
        id=case.id,
        category=case.category,
        question=case.question,
        ideal_answer=case.ideal_answer,
        expected_page=case.expected_page,
        expected_keywords=list(case.expected_keywords),
        answer=answer,
        retrieved_passages=retrieved_details,
        retrieved_pages=pages,
        passage_precision_metrics=precision_metrics,
        lexical_precision_pct=_average_passage_precision(precision_metrics),
        context_found=context_found,
        no_context_mode=not context_found,
        context_hit=context_hit,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        latency_ms=round(latency_ms, 2),
        retrieval_correct=retrieval_correct,
        page_match=page_match,
        overall_correct=context_hit,
        covered_keywords=covered,
        keyword_coverage_pct=(
            round(coverage_pct, 2) if coverage_pct is not None else None
        ),
        within_character_limit=within_limit,
        no_unnecessary_line_breaks=no_extra_line_breaks,
        no_invented_cards=no_invented,
        invented_cards=invented,
        rules_compliant=rules_compliant,
        judge_scores=None,
        judge_error=None,
        error=None,
    )


def _build_error_result(
    case: EvaluationCase,
    passages: list[str],
    retrieval_complete: bool,
    latency_ms: float,
    error: str,
    passage_precision_metrics: list[dict[str, int | float]] | None = None,
) -> EvaluationResult:
    retrieved_details, pages = _retrieval_details(passages)
    precision_metrics = passage_precision_metrics or []
    context_found = bool(passages) if retrieval_complete else None
    expected_context = case.category != OUT_OF_CONTEXT_CATEGORY
    retrieval_correct = (
        context_found == expected_context if context_found is not None else None
    )
    page_match = (
        case.expected_page in pages
        if case.expected_page > 0 and pages
        else None
    )
    context_hit = bool(
        retrieval_complete and retrieval_correct and page_match is not False
    )
    return EvaluationResult(
        id=case.id,
        category=case.category,
        question=case.question,
        ideal_answer=case.ideal_answer,
        expected_page=case.expected_page,
        expected_keywords=list(case.expected_keywords),
        answer=None,
        retrieved_passages=retrieved_details,
        retrieved_pages=pages,
        passage_precision_metrics=precision_metrics,
        lexical_precision_pct=_average_passage_precision(precision_metrics),
        context_found=context_found,
        no_context_mode=(
            not context_found if context_found is not None else None
        ),
        context_hit=context_hit,
        input_tokens=None,
        output_tokens=None,
        latency_ms=round(latency_ms, 2),
        retrieval_correct=retrieval_correct,
        page_match=page_match,
        overall_correct=False,
        covered_keywords=[],
        keyword_coverage_pct=None,
        within_character_limit=None,
        no_unnecessary_line_breaks=None,
        no_invented_cards=None,
        invented_cards=[],
        rules_compliant=None,
        judge_scores=None,
        judge_error=None,
        error=error,
    )
