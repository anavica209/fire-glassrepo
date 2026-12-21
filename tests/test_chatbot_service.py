import logging
from unittest.mock import AsyncMock

import httpx
import pytest
from sqlalchemy.exc import SQLAlchemyError
from fastapi.testclient import TestClient

from app.core.constants import (
    DEMO_PASSWORD,
    DEMO_USERNAME,
    FIELD_ACCESS_TOKEN,
    FIELD_GRANT_TYPE,
    FIELD_PASSWORD,
    FIELD_USERNAME,
    GRANT_TYPE_PASSWORD,
)
from app.main import app
from app.services import chatbot_service
from app.services.chatbot_service import (
    ChatbotCompletion,
    _format_reply,
    invoke_chatbot,
    invoke_chatbot_with_metrics,
)


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(client):
    response = client.post(
        "/auth/token",
        data={
            FIELD_USERNAME: DEMO_USERNAME,
            FIELD_PASSWORD: DEMO_PASSWORD,
            FIELD_GRANT_TYPE: GRANT_TYPE_PASSWORD,
        },
    )
    assert response.status_code == 200
    return {
        "Authorization": f"Bearer {response.json()[FIELD_ACCESS_TOKEN]}"
    }


def test_chat_requires_authentication(client):
    response = client.post(
        "/api/chat",
        json={"messages": [{"role": "user", "content": "¿Qué significa el tarot?"}]},
    )

    assert response.status_code == 401


def test_chat_returns_reply_for_authenticated_user(client, auth_headers, monkeypatch):
    completion = ChatbotCompletion(
        prompt="¿Y el pasado?",
        reply="El pasado señala experiencias que influyen en el presente.",
        context_found=True,
        context_passage_count=1,
        context_precision=0.5,
        context_passage_metrics=[
            {
                "passage_number": 1,
                "matched_terms": 1,
                "query_terms": 2,
                "precision_estimate": 0.5,
            }
        ],
        input_tokens=200,
        output_tokens=20,
    )

    def invoke_mock(_messages):
        return completion

    store_mock = AsyncMock()
    monkeypatch.setattr("app.api.chat.invoke_chatbot_with_metrics", invoke_mock)
    monkeypatch.setattr("app.api.chat._store_chatbot_turn", store_mock)
    response = client.post(
        "/api/chat",
        headers=auth_headers,
        json={
            "messages": [
                {"role": "user", "content": "¿Cómo se lee una tirada?"},
                {"role": "assistant", "content": "Se interpreta cada carta."},
                {"role": "user", "content": "¿Y el pasado?"},
            ]
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "reply": "El pasado señala experiencias que influyen en el presente."
    }
    store_mock.assert_awaited_once_with(completion)


def test_chat_returns_reply_when_analytics_storage_fails(
    client, auth_headers, monkeypatch, caplog
):
    completion = ChatbotCompletion(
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
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", "test-key-not-for-network")
    monkeypatch.setattr(
        chatbot_service,
        "find_relevant_passages",
        lambda _query: "[Página 1] El pasado influye en el presente.",
    )

    def fake_post(url, *, headers, json, timeout):
        return httpx.Response(
            200,
            json={
                "choices": [{"message": {"content": "El pasado da contexto."}}],
                "usage": {"prompt_tokens": 210, "completion_tokens": 34},
            },
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(chatbot_service.httpx, "post", fake_post)
    completion = invoke_chatbot_with_metrics(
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
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", "test-key-not-for-network")
    monkeypatch.setattr(chatbot_service, "find_relevant_passages", lambda _query: "")
    monkeypatch.setattr(
        chatbot_service.httpx,
        "post",
        lambda url, **_kwargs: httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Respuesta sin contexto."}}]},
            request=httpx.Request("POST", url),
        ),
    )

    completion = invoke_chatbot_with_metrics(
        [{"role": "user", "content": "¿Qué significa?"}]
    )

    assert completion.context_found is False
    assert completion.context_passage_count == 0
    assert completion.context_precision is None
    assert completion.context_passage_metrics == []
    assert completion.input_tokens is None
    assert completion.output_tokens is None


@pytest.mark.parametrize(
    ("prompt", "expected_query"),
    [
        ("¿Y el pasado?", "La carta señala patrones\n¿Y el pasado?"),
        ("¿Y qué significa pasado?", "¿Y qué significa pasado?"),
    ],
)
def test_short_question_uses_previous_message_for_pdf_search(
    monkeypatch, prompt, expected_query
):
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", "test-key-not-for-network")
    searched_queries = []

    def fake_find_relevant_passages(query):
        searched_queries.append(query)
        return ""

    def fake_post(url, *, headers, json, timeout):
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "Respuesta breve."}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(
        chatbot_service, "find_relevant_passages", fake_find_relevant_passages
    )
    monkeypatch.setattr(chatbot_service.httpx, "post", fake_post)
    messages = [
        {"role": "assistant", "content": "La carta señala patrones"},
        {"role": "user", "content": prompt},
    ]

    completion = invoke_chatbot_with_metrics(messages)

    assert searched_queries == [expected_query]
    assert completion.prompt == prompt


def test_chat_provider_error_logs_diagnostic_without_api_key(monkeypatch, caplog):
    api_key = "test-key-not-for-logging"
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", api_key)
    monkeypatch.setattr(chatbot_service, "find_relevant_passages", lambda _query: "")
    response = httpx.Response(
        404,
        json={"error": {"message": "Route not found", "type": "invalid_request_error"}},
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
    )
    monkeypatch.setattr(chatbot_service.httpx, "post", lambda *_args, **_kwargs: response)

    with caplog.at_level(logging.ERROR, logger="app.services.chatbot_service"):
        with pytest.raises(RuntimeError, match="404"):
            invoke_chatbot([{"role": "user", "content": "¿Qué significa el pasado?"}])

    assert "Route not found" in caplog.text
    assert api_key not in caplog.text


def test_chat_uses_available_groq_model(monkeypatch):
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", "test-key-not-for-network")
    monkeypatch.setattr(chatbot_service, "find_relevant_passages", lambda _query: "")
    captured_request = {}

    def fake_post(url, *, headers, json, timeout):
        captured_request.update(url=url, headers=headers, payload=json, timeout=timeout)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "El pasado aporta contexto."}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(chatbot_service.httpx, "post", fake_post)
    reply = invoke_chatbot(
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
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", "test-key-not-for-network")
    monkeypatch.setattr(chatbot_service, "find_relevant_passages", lambda _query: "")
    response = httpx.Response(
        200,
        json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}]},
        request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"),
    )
    monkeypatch.setattr(chatbot_service.httpx, "post", lambda *_args, **_kwargs: response)

    with caplog.at_level(logging.ERROR, logger="app.services.chatbot_service"):
        with pytest.raises(RuntimeError, match="agotó el límite"):
            invoke_chatbot([{"role": "user", "content": "¿Qué representa el pasado?"}])

    assert "finish_reason=length" in caplog.text


def test_chat_reply_is_limited_to_five_short_lines():
    reply = _format_reply(" ".join(["tarot"] * 100))
    lines = reply.splitlines()

    assert len(lines) == 5
    assert all(len(line) <= 44 for line in lines)
    assert lines[0].startswith("tarot")
    assert lines[-2].endswith(".")
    assert lines[-1] == "Pregúntame por otro tema si quieres."


def test_chat_reply_truncates_only_after_complete_sentences():
    response = (
        "El pasado influye en el presente. "
        + "Esta carta señala aprendizajes que vale la pena observar con calma. " * 8
    )
    lines = _format_reply(response).splitlines()

    assert len(lines) <= 5
    assert lines[-1] == "Pregúntame por otro tema si quieres."
    assert "\n".join(lines[:-1]).rstrip().endswith(".")
