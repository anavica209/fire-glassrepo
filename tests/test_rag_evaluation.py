import sys
from types import SimpleNamespace

from app.core import config as settings
from app.services import reranker
from app.services.chatbot.rag_evaluation import RagEvaluation


class FakeReranker:
    def __init__(self, scores):
        self.scores = scores
        self.pairs = None

    def predict(self, pairs):
        self.pairs = pairs
        return self.scores


def test_get_reranker_loads_and_caches_configured_cross_encoder(monkeypatch):
    calls = []

    def fake_cross_encoder(model_name, *, max_length):
        model = object()
        calls.append((model_name, max_length, model))
        return model

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(CrossEncoder=fake_cross_encoder),
    )
    reranker.get_reranker.cache_clear()
    try:
        first = reranker.get_reranker()
        second = reranker.get_reranker()
    finally:
        reranker.get_reranker.cache_clear()

    assert first is second
    assert calls == [(settings.RERANKER_MODEL, 512, first)]


def test_rerank_filters_below_threshold_and_keeps_top_k(monkeypatch):
    monkeypatch.setattr(settings, "RERANK_SCORE_THRESHOLD", 0.5)
    passages = [
        "[Página 1] Pasaje en español.",
        "[Página 2] English passage.",
        "[Página 3] Otro pasaje.",
        "[Página 4] Another passage.",
    ]
    reranker = FakeReranker([0.2, 0.9, 0.5, 0.8])
    monkeypatch.setattr(
        "app.services.chatbot.rag_evaluation.get_reranker",
        lambda: reranker,
    )
    rag_evaluation = RagEvaluation(
        retrieve=lambda _query: "",
        estimate_precision=lambda _query, _passages: [],
    )

    result = rag_evaluation.rerank(
        "consulta / query",
        "\n\n".join(passages),
    )

    assert result == [
        "[Página 2] English passage.",
        "[Página 4] Another passage.",
        "[Página 3] Otro pasaje.",
    ]
    assert reranker.pairs == [
        ("consulta / query", "Pasaje en español."),
        ("consulta / query", "English passage."),
        ("consulta / query", "Otro pasaje."),
        ("consulta / query", "Another passage."),
    ]


def test_rerank_returns_no_passages_when_all_scores_are_below_threshold(
    monkeypatch,
):
    reranker = FakeReranker([0.49, 0.1])
    monkeypatch.setattr(
        "app.services.chatbot.rag_evaluation.get_reranker",
        lambda: reranker,
    )
    rag_evaluation = RagEvaluation(
        retrieve=lambda _query: "",
        estimate_precision=lambda _query, _passages: [],
    )

    result = rag_evaluation.rerank(
        "consulta",
        "[Página 1] Primer pasaje.\n\n[Página 2] Segundo pasaje.",
    )

    assert result == []
