import httpx

from tests.rag_evaluation.processing.judge import get_judge_model, llm_as_a_judge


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

    monkeypatch.setattr(
        "tests.rag_evaluation.processing.judge.httpx.post", fake_post
    )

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
