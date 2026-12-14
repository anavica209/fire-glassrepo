import string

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


def test_pdf_passages_respect_configured_chunk_size_and_overlap(monkeypatch):
    alphabet = string.ascii_lowercase
    document = "".join(
        alphabet[index % len(alphabet)]
        for index in range(pdf_ingest.CHUNK_SIZE + 1)
    )
    monkeypatch.setattr(pdf_ingest, "load_pdf_documents", lambda: [document])
    pdf_ingest._load_passages.cache_clear()
    try:
        passages = pdf_ingest._load_passages()
    finally:
        pdf_ingest._load_passages.cache_clear()

    assert len(passages) == 2
    assert len(passages[0]) == pdf_ingest.CHUNK_SIZE
    assert len(passages[1]) == pdf_ingest.CHUNK_OVERLAP + 1
    assert passages[0][-pdf_ingest.CHUNK_OVERLAP :] == passages[1][
        : pdf_ingest.CHUNK_OVERLAP
    ]
