import pytest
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


@pytest.fixture(autouse=True)
def mock_reranker(monkeypatch):
    class FakeReranker:
        def predict(self, pairs):
            return [0.0] * len(pairs)

    monkeypatch.setattr(
        "app.services.chatbot.rag_evaluation.get_reranker",
        lambda: FakeReranker(),
    )
