import httpx

import app.services.chatbot_service as chatbot_service
from app.services.chatbot.system_prompt import SYSTEM_PROMPT


def configure_chat_retrieval(monkeypatch, context):
    monkeypatch.setattr(chatbot_service, "GROQ_API_KEY", "test-key-not-for-network")
    searched_queries = []

    def fake_find_relevant_passages(query):
        searched_queries.append(query)
        return context

    monkeypatch.setattr(
        chatbot_service,
        "find_relevant_passages",
        fake_find_relevant_passages,
    )
    return searched_queries


def test_short_followup_searches_with_previous_assistant_message(monkeypatch):
    searched_queries = configure_chat_retrieval(
        monkeypatch,
        "[Página 2] La carta pasada representa experiencias acumuladas.",
    )

    captured_payload = {}
    def fake_post(url, *, headers, json, timeout):
        captured_payload.update(json)
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "El pasado aporta contexto."}}]},
            request=httpx.Request("POST", url),
        )

    monkeypatch.setattr(chatbot_service.httpx, "post", fake_post)

    messages = [
        {"role": "assistant", "content": "La carta muestra patrones personales"},
        {"role": "user", "content": "¿Y el pasado?"},
    ]

    completion = chatbot_service.invoke_chatbot_with_metrics(messages)

    assert searched_queries == [
        "La carta muestra patrones personales\n¿Y el pasado?"
    ]
    assert completion.prompt == "¿Y el pasado?"
    assert completion.context_found is True

    system_prompt = captured_payload["messages"][0]["content"]
    assert system_prompt == (
        f"{SYSTEM_PROMPT}\n\n"
        "Material de referencia de la guía de tarot:\n"
        "[Página 2] La carta pasada representa experiencias acumuladas."
    )
    assert captured_payload["messages"][0]["role"] == "system"
    assert captured_payload["messages"][1:] == messages


def test_long_followup_searches_only_the_user_question(monkeypatch):
    searched_queries = configure_chat_retrieval(
        monkeypatch,
        "[Página 3] El presente muestra decisiones actuales.",
    )

    monkeypatch.setattr(
        chatbot_service.httpx,
        "post",
        lambda url, **kwargs: httpx.Response(
            200,
            json={"choices": [{"message": {"content": "El presente señala decisiones."}}]},
            request=httpx.Request("POST", url),
        ),
    )

    messages = [
        {"role": "assistant", "content": "La carta muestra patrones personales"},
        {"role": "user", "content": "¿Qué significa esta carta en el presente?"},
    ]

    completion = chatbot_service.invoke_chatbot_with_metrics(messages)

    assert searched_queries == ["¿Qué significa esta carta en el presente?"]
    assert completion.context_found is True
