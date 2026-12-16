import csv
import json
from dataclasses import dataclass

import httpx

from app.core.constants import CARD_TEXT
from tests.evaluate_rag import (
    EvaluationCase,
    RateLimitedInvoker,
    _build_result,
    _write_logs,
    extract_pages,
    evaluate_case,
    get_judge_model,
    _format_answer_count,
    invented_cards,
    llm_as_a_judge,
    keyword_coverage,
    mentioned_cards,
    normalize_text,
    parse_keywords,
    print_history_table,
    summarize,
)


@dataclass
class FakeCompletion:
    reply: str
    context_found: bool
    input_tokens: int | None
    output_tokens: int | None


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


def test_result_checks_retrieval_page_and_answer_rules():
    case = EvaluationCase(
        id="1",
        category="Directa",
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
        category="Directa",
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
        return FakeCompletion("El pasado señala experiencias.", True, 12, 4)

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
        category="Fuera de contexto",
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
        category="Directa",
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


def test_each_question_is_invoked_without_history_and_timeout_keeps_retrieval():
    case = EvaluationCase(
        id="1",
        category="Directa",
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )
    sent_messages: list[list[dict[str, str]]] = []

    def invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        sent_messages.append(messages)
        raise RuntimeError("chat request timed out")

    def retrieve(question: str) -> str:
        assert question == case.question
        return "[Página 3] El pasado señala experiencias."

    result = evaluate_case(
        case,
        retrieve,
        invoke,
    )

    assert sent_messages == [[{"role": "user", "content": case.question}]]
    assert result.error == "chat request timed out"
    assert result.retrieved_pages == [3]
    assert result.context_found is True
    assert result.overall_correct is False


def test_summary_counts_non_empty_answers_against_all_prompts():
    case = EvaluationCase(
        id="1",
        category="Directa",
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )

    def retrieve(question: str) -> str:
        assert question == case.question
        return "[Página 3] El pasado señala experiencias."

    def successful_invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        assert messages == [{"role": "user", "content": case.question}]
        return FakeCompletion("El pasado señala experiencias.", True, 12, 4)

    def failed_invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        assert messages == [{"role": "user", "content": case.question}]
        raise RuntimeError("request failed")

    successful = evaluate_case(case, retrieve, successful_invoke)
    failed = evaluate_case(case, retrieve, failed_invoke)

    summary = summarize([successful, failed])

    assert summary.answers_obtained == 1
    assert summary.prompts_total == 2
    assert summary.context_hit_rate_pct == 100


def test_history_table_shows_answer_count_and_migrates_existing_rows(
    monkeypatch, tmp_path, capsys
):
    history_path = tmp_path / "eval_history.csv"
    history_path.write_text(
        "timestamp,tag,overall_accuracy_pct,direct_accuracy_pct,"
        "synonym_accuracy_pct,out_of_context_accuracy_pct,avg_input_tokens,"
        "avg_output_tokens,avg_latency_ms\n"
        "2026-12-16T19:39:14+00:00,previous,33.33,66.67,0,0,10,5,100\n",
        encoding="utf-8",
    )
    monkeypatch.setattr("tests.evaluate_rag.LOG_DIRECTORY", tmp_path)
    monkeypatch.setattr("tests.evaluate_rag.HISTORY_PATH", history_path)
    case = EvaluationCase(
        id="1",
        category="Directa",
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )
    result = _build_result(
        case,
        "El pasado señala experiencias.",
        ["[Página 3] El pasado señala experiencias."],
        True,
        12,
        4,
        100,
        [
            {
                "passage_number": 1,
                "matched_terms": 2,
                "query_terms": 4,
                "precision_estimate": 0.5,
            }
        ],
    )

    detail_path = _write_logs(
        [result],
        summarize([result]),
        "2026-12-16T20:00:00+00:00",
        "new",
        True,
        judge_model="qwen/qwen3.8-27b",
    )
    print_history_table()
    with history_path.open(encoding="utf-8", newline="") as history_file:
        rows = list(csv.DictReader(history_file))

    assert rows[0]["answers_obtained"] == ""
    assert rows[0]["judge_model"] == ""
    assert rows[1]["answers_obtained"] == "1"
    assert rows[1]["prompts_total"] == "1"
    assert rows[1]["judge_model"] == "qwen/qwen3.8-27b"
    assert rows[1]["keyword_precision_pct"] == "50.0"
    assert rows[1]["context_hit_rate_pct"] == "100.0"
    detail_record = json.loads(
        detail_path.read_text(encoding="utf-8").splitlines()[0]
    )
    assert detail_record["judge_model"] == "qwen/qwen3.8-27b"
    output = capsys.readouterr().out
    assert output.index("Judge Model") < output.index("Timestamp")
    assert "qwen/qwen3.8-27b" in output
    assert "Answers/prompts" in output
    assert "Keyword Precision / Match Score" in output
    assert "Context Hit Rate" in output
    assert "50.0%" in output
    assert "100.0%" in output
    assert _format_answer_count("1", "30") == "1/30"
    assert _format_answer_count(None, None) == "--/--"


def test_llm_judge_returns_validated_fidelity_and_relevance(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-for-network")
    captured_request = {}

    def fake_post(url, *, headers, json, timeout):
        captured_request.update(url=url, headers=headers, payload=json, timeout=timeout)
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"fidelity": 4, "relevance": 5}'
                        }
                    }
                ]
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr("tests.evaluate_rag.httpx.post", fake_post)

    scores = llm_as_a_judge("Question", "Ideal answer", "Real answer")

    assert scores == {"fidelity": 4, "relevance": 5}
    assert captured_request["headers"]["Authorization"] == (
        "Bearer test-key-not-for-network"
    )
    assert captured_request["timeout"] == 30.0
    assert captured_request["payload"]["model"] == get_judge_model()


def test_get_judge_model_uses_environment_override(monkeypatch):
    monkeypatch.setenv("RAG_JUDGE_MODEL", "custom/test-model")

    assert get_judge_model() == "custom/test-model"


def test_rate_limited_invoker_retries_http_429(monkeypatch):
    calls = 0
    retry_delays = []
    sent_messages: list[list[dict[str, str]]] = []

    def invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        nonlocal calls
        calls += 1
        sent_messages.append(messages)
        if calls == 1:
            raise RuntimeError("Groq rejected the request (HTTP 429).")
        return FakeCompletion("Answer", True, 12, 4)

    def sleep(delay: float) -> None:
        retry_delays.append(delay)

    monkeypatch.setattr("tests.evaluate_rag.time.sleep", sleep)
    paced_invoke = RateLimitedInvoker(invoke, request_interval_seconds=6.2)
    messages = [{"role": "user", "content": "Question"}]
    paced_invoke.wait_for_slot()

    completion = paced_invoke(messages)

    assert completion.reply == "Answer"
    assert calls == 2
    assert retry_delays == [6.2]
    assert sent_messages == [messages, messages]


def test_rate_limited_invoker_retries_groq_http_status_error(monkeypatch):
    retry_delays = []
    calls = 0

    def operation() -> dict[str, int]:
        nonlocal calls
        calls += 1
        if calls == 1:
            response = httpx.Response(
                429,
                request=httpx.Request("POST", "https://api.groq.com"),
            )
            response.raise_for_status()
        return {"fidelity": 5, "relevance": 4}

    monkeypatch.setattr(
        "tests.evaluate_rag.time.sleep", lambda delay: retry_delays.append(delay)
    )

    def invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        assert messages == [{"role": "user", "content": "Question"}]
        return FakeCompletion("Answer", True, 12, 4)

    paced_invoke = RateLimitedInvoker(
        invoke,
        request_interval_seconds=6.2,
    )

    scores = paced_invoke.run_with_retries(operation)

    assert scores == {"fidelity": 5, "relevance": 4}
    assert calls == 2
    assert retry_delays == [6.2]
