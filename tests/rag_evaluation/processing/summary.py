from collections import defaultdict

from ..constants.constants import (
    DIRECT_CATEGORY,
    OUT_OF_CONTEXT_CATEGORY,
    SYNONYM_CATEGORY,
)
from ..model.evaluation_result import EvaluationResult
from ..model.run_summary import RunSummary

def _mean(values: list[int | float | None]) -> float | None:
    present_values = [value for value in values if value is not None]
    if not present_values:
        return None
    return sum(present_values) / len(present_values)


def _accuracy(results: list[EvaluationResult]) -> float:
    if not results:
        return 0.0
    correct = sum(result.overall_correct is True for result in results)
    return correct / len(results) * 100


def summarize(results: list[EvaluationResult]) -> RunSummary:
    category_results: dict[str, list[EvaluationResult]] = defaultdict(list)
    for result in results:
        category_results[result.category].append(result)
    return RunSummary(
        total_accuracy_pct=_accuracy(results),
        direct_accuracy_pct=_accuracy(category_results[DIRECT_CATEGORY]),
        synonym_accuracy_pct=_accuracy(category_results[SYNONYM_CATEGORY]),
        out_of_context_accuracy_pct=_accuracy(
            category_results[OUT_OF_CONTEXT_CATEGORY]
        ),
        answers_obtained=sum(
            result.answer is not None and bool(result.answer.strip())
            for result in results
        ),
        prompts_total=len(results),
        avg_keyword_precision_pct=_mean(
            [result.lexical_precision_pct for result in results]
        ),
        context_hit_rate_pct=(
            sum(result.context_hit for result in results) / len(results) * 100
            if results
            else 0.0
        ),
        avg_input_tokens=_mean([result.input_tokens for result in results]),
        avg_output_tokens=_mean([result.output_tokens for result in results]),
        avg_latency_ms=_mean([result.latency_ms for result in results]) or 0.0,
    )
