import httpx

from tests.rag_evaluation.model.fake_completion import FakeCompletion
from tests.rag_evaluation.model.rate_limited_invoker import RateLimitedInvoker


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

    monkeypatch.setattr(
        "tests.rag_evaluation.model.rate_limited_invoker.time.sleep", sleep
    )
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
        "tests.rag_evaluation.model.rate_limited_invoker.time.sleep",
        lambda delay: retry_delays.append(delay),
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
