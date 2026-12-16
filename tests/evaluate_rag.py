"""Run an isolated, on-demand evaluation of the tarot RAG chatbot."""

import argparse
import csv
import json
import math
import os
import re
import sys
import tempfile
import time
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Protocol, TypeVar

import httpx

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.constants import CARD_TEXT

DATASET_CANDIDATES = (
    PROJECT_ROOT / "tests" / "data" / "golden_dataset_tarot_30.csv",
    PROJECT_ROOT / "data" / "golden_dataset_tarot_30.csv",
)
LOG_DIRECTORY = PROJECT_ROOT / "tests" / "logs"
HISTORY_PATH = LOG_DIRECTORY / "eval_history.csv"
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_JUDGE_MODEL = "qwen/qwen3.8-27b" #openai/gpt-oss-120b #qwen/qwen3.8-27b #openai/gpt-oss-20b
DEFAULT_REQUEST_INTERVAL_SECONDS = 6.2
MAX_RATE_LIMIT_RETRIES = 3
ResultType = TypeVar("ResultType")
REQUIRED_COLUMNS = {
    "id",
    "categoria",
    "pregunta",
    "respuesta_ideal",
    "pagina_pdf",
    "palabras_clave_esperadas",
}
HISTORY_COLUMNS = (
    "judge_model",
    "timestamp",
    "tag",
    "overall_accuracy_pct",
    "direct_accuracy_pct",
    "synonym_accuracy_pct",
    "out_of_context_accuracy_pct",
    "answers_obtained",
    "prompts_total",
    "keyword_precision_pct",
    "context_hit_rate_pct",
    "avg_input_tokens",
    "avg_output_tokens",
    "avg_latency_ms",
)
MAJOR_ARCANA = tuple(CARD_TEXT)
MINOR_CARD_PATTERN = re.compile(
    r"\b(?:as|uno|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|"
    r"sota|paje|caballero|reina|rey)\s+de\s+"
    r"(?:bastos|copas|espadas|oros|pentaculos)\b"
)


class ChatbotCompletionLike(Protocol):
    reply: str
    context_found: bool
    input_tokens: int | None
    output_tokens: int | None


class RateLimitedInvoker:
    def __init__(
        self,
        invoke: Callable[[list[dict[str, str]]], ChatbotCompletionLike],
        request_interval_seconds: float,
    ) -> None:
        self._invoke = invoke
        self._request_interval_seconds = request_interval_seconds
        self._last_request_started: float | None = None

    def wait_for_slot(self) -> None:
        if self._last_request_started is not None:
            elapsed = time.monotonic() - self._last_request_started
            delay = self._request_interval_seconds - elapsed
            if delay > 0:
                time.sleep(delay)
        self._last_request_started = time.monotonic()

    def run_with_retries(self, operation: Callable[[], ResultType]) -> ResultType:
        retry_number = 0
        while True:
            try:
                return operation()
            except (RuntimeError, httpx.HTTPStatusError) as exc:
                is_rate_limited = (
                    exc.response.status_code == 429
                    if isinstance(exc, httpx.HTTPStatusError)
                    else bool(re.search(r"\bHTTP\s*429\b", str(exc), re.IGNORECASE))
                )
                if (
                    not is_rate_limited
                    or retry_number >= MAX_RATE_LIMIT_RETRIES
                ):
                    raise
                retry_delay = max(
                    DEFAULT_REQUEST_INTERVAL_SECONDS,
                    self._request_interval_seconds,
                ) * (2**retry_number)
                print(
                    "Groq rate limit reached; retrying in "
                    f"{retry_delay:.1f} seconds "
                    f"({retry_number + 1}/{MAX_RATE_LIMIT_RETRIES})."
                )
                time.sleep(retry_delay)
                self._last_request_started = time.monotonic()
                retry_number += 1

    def __call__(
        self, messages: list[dict[str, str]]
    ) -> ChatbotCompletionLike:
        return self.run_with_retries(lambda: self._invoke(messages))


@dataclass(frozen=True)
class EvaluationCase:
    id: str
    category: str
    question: str
    ideal_answer: str
    expected_page: int
    expected_keywords: tuple[str, ...]


@dataclass
class EvaluationResult:
    id: str
    category: str
    question: str
    ideal_answer: str
    expected_page: int
    expected_keywords: list[str]
    answer: str | None
    retrieved_passages: list[dict[str, object]]
    retrieved_pages: list[int]
    passage_precision_metrics: list[dict[str, int | float]]
    lexical_precision_pct: float | None
    context_found: bool | None
    no_context_mode: bool | None
    context_hit: bool
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float
    retrieval_correct: bool | None
    page_match: bool | None
    overall_correct: bool | None
    covered_keywords: list[str]
    keyword_coverage_pct: float | None
    within_character_limit: bool | None
    no_unnecessary_line_breaks: bool | None
    no_invented_cards: bool | None
    invented_cards: list[str]
    rules_compliant: bool | None
    judge_scores: dict[str, int] | None
    judge_error: str | None
    error: str | None


@dataclass(frozen=True)
class RunSummary:
    total_accuracy_pct: float
    direct_accuracy_pct: float
    synonym_accuracy_pct: float
    out_of_context_accuracy_pct: float
    answers_obtained: int
    prompts_total: int
    avg_keyword_precision_pct: float | None
    context_hit_rate_pct: float
    avg_input_tokens: float | None
    avg_output_tokens: float | None
    avg_latency_ms: float


def normalize_text(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(
        character
        for character in decomposed
        if not unicodedata.combining(character)
    )


def parse_keywords(raw_keywords: str) -> tuple[str, ...]:
    return tuple(
        keyword.strip()
        for keyword in re.split(r"[,;]", raw_keywords)
        if keyword.strip()
        and not normalize_text(keyword.strip()).startswith("n/a")
        and normalize_text(keyword.strip()) != "na"
    )


def keyword_coverage(
    expected_keywords: tuple[str, ...], answer: str
) -> tuple[list[str], float | None]:
    if not expected_keywords:
        return [], None

    normalized_answer = normalize_text(answer)
    covered = [
        keyword
        for keyword in expected_keywords
        if re.search(
            rf"(?<!\w){re.escape(normalize_text(keyword))}(?!\w)",
            normalized_answer,
        )
    ]
    return covered, len(covered) / len(expected_keywords) * 100


def extract_pages(passage: str) -> list[int]:
    return [
        int(page)
        for page in re.findall(r"\[\s*p[aá]gina\s+(\d+)\s*\]", passage, re.IGNORECASE)
    ]


def mentioned_cards(text: str) -> set[str]:
    normalized = normalize_text(text)
    cards = {
        normalize_text(card)
        for card in MAJOR_ARCANA
        if re.search(rf"(?<!\w){re.escape(normalize_text(card))}(?!\w)", normalized)
    }
    cards.update(MINOR_CARD_PATTERN.findall(normalized))
    return cards


def invented_cards(question: str, answer: str) -> list[str]:
    question_cards = mentioned_cards(question)
    answer_cards = mentioned_cards(answer)
    return sorted(answer_cards - question_cards)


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
    expected_context = case.category != "Fuera de contexto"
    retrieval_correct = context_found == expected_context
    page_match = (
        case.expected_page in pages
        if case.expected_page > 0 and pages
        else None
    )
    context_hit = retrieval_correct and page_match is not False
    covered, coverage_pct = keyword_coverage(case.expected_keywords, answer)
    outside_context = case.category == "Fuera de contexto"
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
    expected_context = case.category != "Fuera de contexto"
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


def load_dataset(dataset_path: Path) -> list[EvaluationCase]:
    with dataset_path.open("r", encoding="utf-8-sig", newline="") as dataset_file:
        reader = csv.DictReader(dataset_file)
        columns = set(reader.fieldnames or [])
        missing_columns = REQUIRED_COLUMNS - columns
        if missing_columns:
            missing = ", ".join(sorted(missing_columns))
            raise ValueError(f"Dataset is missing required columns: {missing}")

        cases = []
        for row_number, row in enumerate(reader, start=2):
            category = row["categoria"].strip()
            if category not in {"Directa", "Sinonimo", "Fuera de contexto"}:
                raise ValueError(
                    f"Invalid categoria value on CSV row {row_number}: {category}"
                )
            try:
                page = int(row["pagina_pdf"])
            except (TypeError, ValueError) as exc:
                raise ValueError(
                    f"Invalid pagina_pdf value on CSV row {row_number}."
                ) from exc
            cases.append(
                EvaluationCase(
                    id=row["id"].strip(),
                    category=category,
                    question=row["pregunta"].strip(),
                    ideal_answer=row["respuesta_ideal"].strip(),
                    expected_page=page,
                    expected_keywords=parse_keywords(
                        row["palabras_clave_esperadas"]
                    ),
                )
            )

    if not cases:
        raise ValueError(f"Dataset contains no evaluation rows: {dataset_path}")
    return cases


def _load_rag_dependencies() -> tuple[
    Callable[[str], str],
    Callable[[list[dict[str, str]]], ChatbotCompletionLike],
    Callable[[str, list[str]], list[dict[str, int | float]]],
]:
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql://rag-evaluator:unused@localhost/rag-evaluator",
    )
    from app.services.chatbot_service import invoke_chatbot_with_metrics
    from app.services.pdf_ingest import (
        estimate_passage_precision,
        find_relevant_passages,
    )

    return (
        find_relevant_passages,
        invoke_chatbot_with_metrics,
        estimate_passage_precision,
    )


def llm_as_a_judge(
    pregunta: str, respuesta_ideal: str, respuesta_real: str
) -> dict[str, int]:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is required when --judge is enabled.")

    response = httpx.post(
        GROQ_API_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json={
            "model": get_judge_model(),
            "temperature": 0,
            "max_completion_tokens": 160,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Evaluate the real answer against the ideal answer for "
                        "fidelity and relevance to the question. Return only a "
                        'JSON object with integer fields "fidelity" and '
                        '"relevance", each from 1 to 5.'
                    ),
                },
                {
                    "role": "user",
                    "content": (
                        f"Question: {pregunta}\n"
                        f"Ideal answer: {respuesta_ideal}\n"
                        f"Real answer: {respuesta_real}"
                    ),
                },
            ],
        },
        timeout=30.0,
    )
    response.raise_for_status()
    payload = response.json()
    choices = payload.get("choices") if isinstance(payload, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices else None
    message = choice.get("message") if isinstance(choice, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content:
        raise ValueError("The judge returned no text content.")
    json_match = re.search(r"\{.*\}", content, re.DOTALL)
    if json_match is None:
        raise ValueError("The judge response did not contain a JSON object.")

    scores = json.loads(json_match.group())
    if not isinstance(scores, dict):
        raise ValueError("The judge response must be a JSON object.")
    validated_scores = {}
    for metric in ("fidelity", "relevance"):
        score = scores.get(metric)
        if type(score) is not int or not 1 <= score <= 5:
            raise ValueError(f"The judge returned an invalid {metric} score.")
        validated_scores[metric] = score
    return validated_scores


def get_judge_model() -> str:
    return os.getenv("RAG_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)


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
        context = retrieve(case.question)
        passages = [passage for passage in context.split("\n\n") if passage]
        if estimate_precision is not None:
            passage_precision_metrics = estimate_precision(case.question, passages)
        retrieval_complete = True
        if before_invoke is not None:
            before_invoke()
        request_started = time.perf_counter()
        completion = invoke([{"role": "user", "content": case.question}])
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
        direct_accuracy_pct=_accuracy(category_results["Directa"]),
        synonym_accuracy_pct=_accuracy(category_results["Sinonimo"]),
        out_of_context_accuracy_pct=_accuracy(
            category_results["Fuera de contexto"]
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


def _history_values(
    timestamp: str,
    tag: str,
    summary: RunSummary,
    judge_model: str | None,
) -> dict[str, str | int | float | None]:
    return {
        "judge_model": judge_model,
        "timestamp": timestamp,
        "tag": tag,
        "overall_accuracy_pct": round(summary.total_accuracy_pct, 2),
        "direct_accuracy_pct": round(summary.direct_accuracy_pct, 2),
        "synonym_accuracy_pct": round(summary.synonym_accuracy_pct, 2),
        "out_of_context_accuracy_pct": round(
            summary.out_of_context_accuracy_pct, 2
        ),
        "answers_obtained": summary.answers_obtained,
        "prompts_total": summary.prompts_total,
        "keyword_precision_pct": (
            round(summary.avg_keyword_precision_pct, 2)
            if summary.avg_keyword_precision_pct is not None
            else None
        ),
        "context_hit_rate_pct": round(summary.context_hit_rate_pct, 2),
        "avg_input_tokens": (
            round(summary.avg_input_tokens, 2)
            if summary.avg_input_tokens is not None
            else None
        ),
        "avg_output_tokens": (
            round(summary.avg_output_tokens, 2)
            if summary.avg_output_tokens is not None
            else None
        ),
        "avg_latency_ms": round(summary.avg_latency_ms, 2),
    }


def _write_logs(
    results: list[EvaluationResult],
    summary: RunSummary,
    timestamp: str,
    tag: str,
    judge_enabled: bool,
    judge_model: str | None = None,
) -> Path:
    LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    safe_tag = re.sub(r"[^A-Za-z0-9._-]+", "_", tag).strip("._-") or "run"
    filename_timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    detail_path = LOG_DIRECTORY / f"eval_{filename_timestamp}_{safe_tag}.jsonl"
    with detail_path.open("w", encoding="utf-8", newline="\n") as detail_file:
        for result in results:
            record = {
                "judge_model": judge_model,
                "record_type": "result",
                **asdict(result),
            }
            detail_file.write(json.dumps(record, ensure_ascii=False) + "\n")
        detail_file.write(
            json.dumps(
                {
                    "record_type": "summary",
                    "timestamp": timestamp,
                    "tag": tag,
                    "judge_enabled": judge_enabled,
                    "judge_model": judge_model,
                    **asdict(summary),
                },
                ensure_ascii=False,
            )
            + "\n"
        )

    history_values = _history_values(timestamp, tag, summary, judge_model)
    history_exists = HISTORY_PATH.is_file() and HISTORY_PATH.stat().st_size > 0
    if not history_exists:
        with HISTORY_PATH.open("a", encoding="utf-8", newline="") as history_file:
            writer = csv.DictWriter(history_file, fieldnames=HISTORY_COLUMNS)
            writer.writeheader()
            writer.writerow(history_values)
    else:
        with HISTORY_PATH.open("r", encoding="utf-8", newline="") as history_file:
            reader = csv.DictReader(history_file)
            existing_rows = list(reader)
            existing_columns = reader.fieldnames

        if existing_columns == list(HISTORY_COLUMNS):
            with HISTORY_PATH.open(
                "a", encoding="utf-8", newline=""
            ) as history_file:
                csv.DictWriter(
                    history_file, fieldnames=HISTORY_COLUMNS
                ).writerow(history_values)
        else:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=LOG_DIRECTORY,
                delete=False,
            ) as history_file:
                migrated_path = Path(history_file.name)
                writer = csv.DictWriter(
                    history_file, fieldnames=HISTORY_COLUMNS
                )
                writer.writeheader()
                for row in existing_rows:
                    writer.writerow(
                        {column: row.get(column, "") for column in HISTORY_COLUMNS}
                    )
                writer.writerow(history_values)
            os.replace(migrated_path, HISTORY_PATH)
    return detail_path


def _format_percentage(value: str | float | None) -> str:
    if value is None or value == "":
        return "--"
    return f"{float(value):.1f}%"


def _format_answer_count(answers: str | None, prompts: str | None) -> str:
    if not answers or not prompts:
        return "--/--"
    return f"{answers}/{prompts}"


def print_history_table() -> None:
    with HISTORY_PATH.open("r", encoding="utf-8", newline="") as history_file:
        rows = list(csv.DictReader(history_file))[-10:]
    headers = (
        "Judge Model",
        "Timestamp",
        "Tag",
        "Total",
        "Directa",
        "Sinonimo",
        "Fuera de contexto",
        "Answers/prompts",
        "Keyword Precision / Match Score",
        "Context Hit Rate",
        "Input tokens",
        "Output tokens",
        "Latency ms",
    )
    table_rows = [
        [
            row.get("judge_model") or "--",
            row["timestamp"],
            row["tag"],
            _format_percentage(row["overall_accuracy_pct"]),
            _format_percentage(row["direct_accuracy_pct"]),
            _format_percentage(row["synonym_accuracy_pct"]),
            _format_percentage(row["out_of_context_accuracy_pct"]),
            _format_answer_count(
                row.get("answers_obtained"), row.get("prompts_total")
            ),
            _format_percentage(row.get("keyword_precision_pct")),
            _format_percentage(row.get("context_hit_rate_pct")),
            row["avg_input_tokens"] or "--",
            row["avg_output_tokens"] or "--",
            row["avg_latency_ms"] or "--",
        ]
        for row in rows
    ]
    widths = [
        max(len(header), *(len(row[index]) for row in table_rows))
        for index, header in enumerate(headers)
    ]
    print("\nRecent evaluation runs:")
    print(
        " | ".join(
            header.ljust(widths[index]) for index, header in enumerate(headers)
        )
    )
    print("-+-".join("-" * width for width in widths))
    for row in table_rows:
        print(" | ".join(value.ljust(widths[index]) for index, value in enumerate(row)))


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


if __name__ == "__main__":
    raise SystemExit(main())
