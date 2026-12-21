import time
from typing import Callable

import httpx

from ..model.chatbot_completion import ChatbotCompletionLike
from ..model.evaluation_case import EvaluationCase
from ..model.evaluation_result import EvaluationResult
from .judge import llm_as_a_judge
from .result_builder import _build_error_result, _build_result

def evaluate_case(
    case: EvaluationCase,
    retrieve: Callable[[str], str],
    invoke: Callable[[list[dict[str, str]]], ChatbotCompletionLike],
    use_judge: bool = False,
    before_invoke: Callable[[], None] | None = None,
    judge: Callable[[str, str, str], dict[str, int]] | None = None,
    before_judge: Callable[[], None] | None = None,
    estimate_precision: (
        Callable[[str, list[str]], list[dict[str, int | float]]] | None
    ) = None,
) -> EvaluationResult:
    request_started = time.perf_counter()
    passages: list[str] = []
    passage_precision_metrics: list[dict[str, int | float]] = []
    retrieval_complete = False
    try:
        if before_invoke is not None:
            before_invoke()
        request_started = time.perf_counter()
        completion = invoke([{"role": "user", "content": case.question}])
        completion_passages = getattr(completion, "retrieved_passages", None)
        if completion_passages is not None:
            passages = list(completion_passages)
            retrieval_complete = True
            completion_metrics = getattr(
                completion, "context_passage_metrics", None
            )
            if completion_metrics:
                passage_precision_metrics = list(completion_metrics)
            elif estimate_precision is not None:
                passage_precision_metrics = estimate_precision(case.question, passages)
            retrieval_complete = True
        latency_ms = (time.perf_counter() - request_started) * 1000
    except (httpx.HTTPError, OSError, RuntimeError, TimeoutError, ValueError) as exc:
        return _build_error_result(
            case=case,
            passages=passages,
            retrieval_complete=retrieval_complete,
            latency_ms=(time.perf_counter() - request_started) * 1000,
            error=str(exc),
            passage_precision_metrics=passage_precision_metrics,
        )

    result = _build_result(
        case=case,
        answer=completion.reply,
        retrieved_passages=passages,
        context_found=completion.context_found,
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        latency_ms=latency_ms,
        passage_precision_metrics=passage_precision_metrics,
    )
    if use_judge:
        try:
            if before_judge is not None:
                before_judge()
            judge_call = judge or llm_as_a_judge
            result.judge_scores = judge_call(
                case.question, case.ideal_answer, completion.reply
            )
        except (httpx.HTTPError, RuntimeError, ValueError, KeyError, IndexError) as exc:
            result.judge_error = str(exc)
    return result
