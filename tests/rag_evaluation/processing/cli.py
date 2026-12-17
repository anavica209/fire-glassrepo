import argparse
import math
from datetime import datetime, timezone
from pathlib import Path

from tests.rag_evaluation.constants.constants import (
    DATASET_CANDIDATES,
    DEFAULT_REQUEST_INTERVAL_SECONDS,
    HISTORY_PATH,
)
from tests.rag_evaluation.processing.dataset import load_dataset
from tests.rag_evaluation.processing.evaluation import evaluate_case
from tests.rag_evaluation.processing.judge import (
    _load_rag_dependencies,
    get_judge_model,
    llm_as_a_judge,
)
from tests.rag_evaluation.processing.history_table import print_history_table
from tests.rag_evaluation.processing.history_writer import _write_logs
from tests.rag_evaluation.model.rate_limited_invoker import RateLimitedInvoker
from tests.rag_evaluation.processing.summary import _mean, summarize


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Evaluate the tarot RAG chatbot against its golden CSV dataset."
    )
    parser.add_argument(
        "--tag",
        default="baseline",
        help="Label stored with this evaluation run (default: baseline).",
    )
    parser.add_argument(
        "--judge",
        action="store_true",
        help="Score answer fidelity and relevance with the Groq API.",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=None,
        help="Optional path to the golden dataset CSV.",
    )
    parser.add_argument(
        "--request-interval",
        type=float,
        default=DEFAULT_REQUEST_INTERVAL_SECONDS,
        help=(
            "Minimum seconds between Groq requests "
            f"(default: {DEFAULT_REQUEST_INTERVAL_SECONDS})."
        ),
    )
    args = parser.parse_args()
    if not math.isfinite(args.request_interval) or args.request_interval < 0:
        parser.error("--request-interval must be a finite non-negative number.")
    return args


def main() -> int:
    args = _parse_args()
    dataset_path = args.dataset or next(
        (path for path in DATASET_CANDIDATES if path.is_file()), None
    )
    if dataset_path is None:
        candidates = ", ".join(str(path) for path in DATASET_CANDIDATES)
        raise FileNotFoundError(f"Golden dataset not found. Checked: {candidates}")

    cases = load_dataset(dataset_path)
    retrieve, invoke, estimate_precision = _load_rag_dependencies()
    rate_limited_invoke = RateLimitedInvoker(invoke, args.request_interval)

    def rate_limited_judge(
        question: str, ideal: str, actual: str
    ) -> dict[str, int]:
        return rate_limited_invoke.run_with_retries(
            lambda: llm_as_a_judge(question, ideal, actual)
        )

    results = [
        evaluate_case(
            case,
            retrieve,
            rate_limited_invoke,
            use_judge=args.judge,
            before_invoke=rate_limited_invoke.wait_for_slot,
            judge=rate_limited_judge,
            before_judge=rate_limited_invoke.wait_for_slot,
            estimate_precision=estimate_precision,
        )
        for case in cases
    ]
    summary = summarize(results)
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    judge_model = get_judge_model() if args.judge else None
    detail_path = _write_logs(
        results,
        summary,
        timestamp,
        args.tag,
        judge_enabled=args.judge,
        judge_model=judge_model,
    )

    print(
        f"Evaluated {len(results)} questions. "
        f"Retrieval/page accuracy: {summary.total_accuracy_pct:.1f}%; "
        f"average keyword coverage: "
        f"{_mean([result.keyword_coverage_pct for result in results]) or 0.0:.1f}%."
    )
    print(
        f"Answers obtained: {summary.answers_obtained}/{summary.prompts_total} prompts."
    )
    print(
        f"Average tokens: input={summary.avg_input_tokens or 0:.1f}, "
        f"output={summary.avg_output_tokens or 0:.1f}; "
        f"average latency={summary.avg_latency_ms:.1f} ms."
    )
    failures = sum(result.error is not None for result in results)
    judge_failures = sum(result.judge_error is not None for result in results)
    print(
        f"Question errors: {failures}; judge errors: {judge_failures}. "
        f"Detailed log: {detail_path}"
    )
    print(f"History: {HISTORY_PATH}")
    print_history_table()
    return int(failures > 0 or judge_failures > 0)
