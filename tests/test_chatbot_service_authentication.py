from unittest.mock import AsyncMock

from app.services.chatbot_service import ChatbotCompletion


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
