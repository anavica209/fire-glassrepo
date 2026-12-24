import logging
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError

from app.services import chatbot_service

TEST_GROQ_API_KEY = "test-key-not-for-network"


def configure_chat(
    monkeypatch,
    *,
    api_key: str = TEST_GROQ_API_KEY,
    retrieval: str | object = "",
) -> None:
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", api_key)
    monkeypatch.setattr(
        chatbot_service,
        "find_relevant_passages",
        retrieval if callable(retrieval) else lambda _query: retrieval,
    )


def mock_provider_response(
    monkeypatch,
    content: str,
    *,
    usage: dict[str, int] | None = None,
    finish_reason: str | None = None,
    captured_request: dict[str, object] | None = None,
) -> None:
    choice = {"message": {"content": content}}
    if finish_reason is not None:
        choice["finish_reason"] = finish_reason
    payload = {"choices": [choice]}
    if usage is not None:
        payload["usage"] = usage

    def mock_post(url, *, headers, json, timeout):
        if captured_request is not None:
            captured_request.update(
                url=url,
                headers=headers,
                payload=json,
                timeout=timeout,
            )
        return httpx.Response(
            200,
            json=payload,
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(chatbot_service.httpx, "post", mock_post)


def test_chat_returns_reply_when_analytics_storage_fails(
    client, auth_headers, monkeypatch, caplog
):
    completion = chatbot_service.ChatbotCompletion(
        prompt="¿Qué significa el tarot?",
        reply="Una lectura puede ofrecer una perspectiva.",
        context_found=False,
        context_passage_count=0,
        context_precision=None,
        context_passage_metrics=[],
        input_tokens=None,
        output_tokens=None,
    )
    store_mock = AsyncMock(side_effect=SQLAlchemyError("database unavailable"))
    monkeypatch.setattr(
        "app.api.chat.invoke_chatbot_with_metrics", lambda _messages: completion
    )
    monkeypatch.setattr("app.api.chat._store_chatbot_turn", store_mock)

    with caplog.at_level(logging.ERROR, logger="app.api.chat"):
        response = client.post(
            "/api/chat",
            headers=auth_headers,
            json={"messages": [{"role": "user", "content": completion.prompt}]},
        )

    assert response.status_code == 200
    assert response.json() == {"reply": completion.reply}
    store_mock.assert_awaited_once_with(completion)
    assert "Could not save chatbot analytics" in caplog.text


def test_chat_completion_records_context_precision_and_provider_token_usage(
    monkeypatch,
):
    configure_chat(
        monkeypatch,
        retrieval="[Página 1] El pasado influye en el presente.",
    )

    mock_provider_response(
        monkeypatch,
        "El pasado da contexto.",
        usage={"prompt_tokens": 210, "completion_tokens": 34},
    )
    completion = chatbot_service.invoke_chatbot_with_metrics(
        [{"role": "user", "content": "pasado presente"}]
    )

    assert completion.prompt == "pasado presente"
    assert completion.reply == "El pasado da contexto."
    assert completion.context_found is True
    assert completion.context_passage_count == 1
    assert completion.context_precision == 1
    assert completion.context_passage_metrics == [
        {
            "passage_number": 1,
            "matched_terms": 2,
            "query_terms": 2,
            "precision_estimate": 1,
        }
    ]
    assert completion.input_tokens == 210
    assert completion.output_tokens == 34


def test_context_precision_is_not_available_without_retrieved_passages(monkeypatch):
    configure_chat(monkeypatch)

    completion = chatbot_service.invoke_chatbot_with_metrics(
        [{"role": "user", "content": "¿Qué significa?"}]
    )

    assert completion.context_found is False
    assert completion.context_passage_count == 0
    assert completion.context_precision is None
    assert completion.context_passage_metrics == []
    assert completion.input_tokens == 0
    assert completion.output_tokens == 0


def test_out_of_scope_chat_skips_provider_and_logs_zero_token_fallback(
    client, auth_headers, monkeypatch
):
    configure_chat(
        monkeypatch,
        retrieval="[Página 1] Un fragmento no relacionado.",
    )

    class BelowThresholdReranker:
        def predict(self, pairs):
            return [0.49] * len(pairs)

    monkeypatch.setattr(
        "app.services.chatbot.rag_evaluation.get_reranker",
        lambda: BelowThresholdReranker(),
    )
    monkeypatch.setattr(
        chatbot_service.httpx,
        "post",
        lambda *_args, **_kwargs: pytest.fail("Groq should not be called"),
    )
    store_mock = AsyncMock()
    monkeypatch.setattr("app.api.chat._store_chatbot_turn", store_mock)

    response = client.post(
        "/api/chat",
        headers=auth_headers,
        json={"messages": [{"role": "user", "content": "¿Qué tiempo hará?"}]},
    )

    assert response.status_code == 200
    assert "fuera del alcance de la guía de tarot" in " ".join(
        response.json()["reply"].splitlines()
    )
    store_mock.assert_awaited_once()
    completion = store_mock.await_args.args[0]
    assert completion.context_found is False
    assert completion.context_passage_count == 0
    assert completion.input_tokens == 0
    assert completion.output_tokens == 0


def test_chat_provider_error_logs_diagnostic_without_api_key(monkeypatch, caplog):
    api_key = "test-key-not-for-logging"
    configure_chat(
        monkeypatch,
        api_key=api_key,
        retrieval="[Página 1] La guía explica el tarot.",
    )
    response = httpx.Response(
        404,
        json={"error": {"message": "Route not found", "type": "invalid_request_error"}},
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
    )
    monkeypatch.setattr(chatbot_service.httpx, "post", lambda *_args, **_kwargs: response)

    with caplog.at_level(logging.ERROR, logger="app.services.chatbot_service"):
        with pytest.raises(RuntimeError, match="404"):
            chatbot_service.invoke_chatbot(
                [{"role": "user", "content": "¿Qué significa el pasado?"}]
            )

    assert "Route not found" in caplog.text
    assert api_key not in caplog.text


def test_chat_uses_available_groq_model(monkeypatch):
    configure_chat(
        monkeypatch,
        retrieval="[Página 1] La guía explica el tarot.",
    )
    captured_request = {}
    mock_provider_response(
        monkeypatch,
        "El pasado aporta contexto.",
        captured_request=captured_request,
    )
    reply = chatbot_service.invoke_chatbot(
        [{"role": "user", "content": "¿Qué representa el pasado?"}]
    )

    assert reply == "El pasado aporta contexto."
    assert captured_request["payload"]["model"] == "openai/gpt-oss-20b"
    assert captured_request["payload"]["reasoning_effort"] == "low"
    assert captured_request["payload"]["max_completion_tokens"] == 1024
    assert captured_request["headers"]["Authorization"] == (
        "Bearer test-key-not-for-network"
    )


def test_chat_explains_empty_provider_response_from_token_limit(monkeypatch, caplog):
    configure_chat(
        monkeypatch,
        retrieval="[Página 1] La guía explica el tarot.",
    )
    mock_provider_response(monkeypatch, "", finish_reason="length")

    with caplog.at_level(logging.ERROR, logger="app.services.chatbot_service"):
        with pytest.raises(RuntimeError, match="agotó el límite"):
            chatbot_service.invoke_chatbot(
                [{"role": "user", "content": "¿Qué representa el pasado?"}]
            )

    assert "finish_reason=length" in caplog.text


def test_chat_reply_is_limited_to_eight_short_lines():
    reply = chatbot_service._format_reply(" ".join(["tarot"] * 100))
    lines = reply.splitlines()

    assert len(lines) == 8
    assert all(len(line) <= 55 for line in lines)
    assert lines[0].startswith("tarot")
    assert lines[-2].endswith(".")
    assert lines[-1] == "Pregúntame por otro tema si quieres."


def test_chat_reply_truncates_only_after_complete_sentences():
    response = (
        "El pasado influye en el presente. "
        + "Esta carta señala aprendizajes que vale la pena observar con calma. " * 8
    )
    lines = chatbot_service._format_reply(response).splitlines()

    assert len(lines) <= 8
    assert lines[-1] == "Pregúntame por otro tema si quieres."
    assert "\n".join(lines[:-1]).rstrip().endswith(".")
