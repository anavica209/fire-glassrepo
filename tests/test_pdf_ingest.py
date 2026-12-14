from app.services import pdf_ingest


def test_context_filters_weak_second_and_third_passages(monkeypatch):
    passages = (
        "Luna torre estrella mundo",
        "Luna torre",
        "Estrella",
        "Mundo",
    )
    monkeypatch.setattr(pdf_ingest, "_load_passages", lambda: passages)

    context = pdf_ingest.find_relevant_passages("luna torre estrella mundo")

    assert context.split("\n\n") == [
        "Luna torre estrella mundo",
        "Luna torre",
    ]


def test_single_term_match_is_rejected_even_at_half_query_coverage(monkeypatch):
    passages = ("Luna torre", "Luna")
    monkeypatch.setattr(pdf_ingest, "_load_passages", lambda: passages)

    context = pdf_ingest.find_relevant_passages("luna torre")

    assert context == "Luna torre"


def test_top_score_tie_includes_only_the_top_two_even_with_weak_matches(
    monkeypatch,
):
    passages = ("Luna", "Torre", "Estrella")
    monkeypatch.setattr(pdf_ingest, "_load_passages", lambda: passages)

    context = pdf_ingest.find_relevant_passages("luna torre estrella mundo")

    assert context.split("\n\n") == ["Luna", "Torre"]


def test_pdf_passages_are_split_into_500_character_chunks(monkeypatch):
    monkeypatch.setattr(pdf_ingest, "load_pdf_documents", lambda: ["x" * 1100])
    pdf_ingest._load_passages.cache_clear()
    try:
        passages = pdf_ingest._load_passages()
    finally:
        pdf_ingest._load_passages.cache_clear()

    assert [len(passage) for passage in passages] == [500, 500, 220]
