import sys
from types import SimpleNamespace

from app.services import pdf_ingest


class FakeEmbeddingModel:
    def __init__(self):
        self.encoded_texts = []

    def encode(self, texts, **_kwargs):
        self.encoded_texts.extend(texts)
        return FakeArray([[float(index + 1), 0.5] for index, _ in enumerate(texts)])


class FakeArray(list):
    def tolist(self):
        return list(self)


class FakeCollection:
    def __init__(self, documents=None, metadatas=None):
        self.documents = documents or []
        self.metadatas = metadatas or []
        self.added = None
        self.query_args = None
        self.deleted = None

    def delete(self, **kwargs):
        self.deleted = kwargs

    def add(self, **kwargs):
        self.added = kwargs

    def query(self, **kwargs):
        self.query_args = kwargs
        return {
            "documents": [self.documents],
            "metadatas": [self.metadatas],
        }

    def get(self, **_kwargs):
        return {
            "documents": self.documents,
            "metadatas": self.metadatas,
        }


def test_pdf_extraction_preserves_each_page_number(tmp_path, monkeypatch):
    pdf_path = tmp_path / "guide.pdf"
    pdf_path.touch()

    class FakeReader:
        pages = [
            SimpleNamespace(extract_text=lambda: " First page\n text "),
            SimpleNamespace(extract_text=lambda: "Second page"),
            SimpleNamespace(extract_text=lambda: ""),
        ]

    monkeypatch.setattr(pdf_ingest, "PdfReader", lambda _path: FakeReader())

    assert pdf_ingest.data_loading_ingestion(pdf_path) == [
        {"text": "First page text", "metadata": {"page_number": 1}},
        {"text": "Second page", "metadata": {"page_number": 2}},
    ]


def test_ingestion_splits_pages_and_persists_dense_passage_embeddings(
    tmp_path, monkeypatch
):
    model = FakeEmbeddingModel()
    collection = FakeCollection()
    monkeypatch.setattr(pdf_ingest, "get_embedding_model", lambda: model)
    monkeypatch.setattr(pdf_ingest, "get_chroma_collection", lambda: collection)
    monkeypatch.setattr(
        pdf_ingest,
        "load_pdf_documents",
        lambda _path: [
            {
                "text": "A" * (pdf_ingest.CHUNK_SIZE + 1),
                "metadata": {"page_number": 4},
            }
        ],
    )

    class FakeSplitter:
        def __init__(self, *, chunk_size, chunk_overlap):
            assert chunk_size == pdf_ingest.CHUNK_SIZE
            assert chunk_overlap == pdf_ingest.CHUNK_OVERLAP

        def split_text(self, text):
            return [
                text[: pdf_ingest.CHUNK_SIZE],
                text[pdf_ingest.CHUNK_SIZE - pdf_ingest.CHUNK_OVERLAP :],
            ]

    monkeypatch.setitem(
        sys.modules,
        "langchain_text_splitters",
        SimpleNamespace(RecursiveCharacterTextSplitter=FakeSplitter),
    )

    passages = pdf_ingest.vector_storage_indexing(tmp_path / "guide.pdf")
    source = str((tmp_path / "guide.pdf").resolve())

    assert len(passages) == 2
    assert passages[0].startswith("[Página 4]")
    assert collection.deleted == {"where": {"source": source}}
    assert collection.added["documents"] == ["A" * 500, "A" * 101]
    assert [metadata["page_number"] for metadata in collection.added["metadatas"]] == [
        4,
        4,
    ]
    assert all(
        metadata["source"] == source
        for metadata in collection.added["metadatas"]
    )
    assert model.encoded_texts == [
        "passage: " + text for text in collection.added["documents"]
    ]
    assert collection.added["embeddings"] == [[1.0, 0.5], [2.0, 0.5]]


def test_retrieval_encodes_query_and_formats_relevant_pages(monkeypatch):
    pdf_ingest.get_bm25_index.cache_clear()
    model = FakeEmbeddingModel()
    collection = FakeCollection(
        documents=["A meaningful passage.", "Another relevant passage."],
        metadatas=[{"page_number": 5}, {"page_number": 9}],
    )
    monkeypatch.setattr(pdf_ingest, "get_embedding_model", lambda: model)
    monkeypatch.setattr(pdf_ingest, "get_chroma_collection", lambda: collection)

    context = pdf_ingest.find_relevant_passages("meaning of the cards")

    assert context == (
        "[Página 5] A meaningful passage.\n\n"
        "[Página 9] Another relevant passage."
    )
    assert model.encoded_texts == ["query: meaning of the cards"]
    assert collection.query_args == {
        "query_embeddings": [[1.0, 0.5]],
        "n_results": pdf_ingest.RETRIEVAL_INITIAL_K,
        "include": ["documents", "metadatas"],
    }


def test_retrieval_fuses_dense_and_bm25_results_and_caches_index(monkeypatch):
    pdf_ingest.get_bm25_index.cache_clear()
    documents = [
        "oracle alpha",
        "unrelated passage",
        "oracle moon and moon",
    ]
    metadatas = [{"page_number": page} for page in [1, 2, 3]]
    collection = FakeCollection(
        documents=documents[:2],
        metadatas=metadatas[:2],
    )
    collection.get = lambda **_kwargs: {
        "documents": documents,
        "metadatas": metadatas,
    }
    monkeypatch.setattr(pdf_ingest, "get_chroma_collection", lambda: collection)
    monkeypatch.setattr(
        pdf_ingest,
        "query_embedding",
        lambda _query: [1.0, 0.5],
    )

    first = pdf_ingest.retrieval("ORACLE moon")
    second = pdf_ingest.retrieval("ORACLE moon")

    assert first == second
    assert first == (
        "[Página 1] oracle alpha\n\n"
        "[Página 3] oracle moon and moon\n\n"
        "[Página 2] unrelated passage"
    )
    assert pdf_ingest.get_bm25_index.cache_info().misses == 1
    assert pdf_ingest.get_bm25_index.cache_info().hits == 1


def test_blank_query_does_not_query_collection(monkeypatch):
    collection = FakeCollection()
    monkeypatch.setattr(pdf_ingest, "get_chroma_collection", lambda: collection)

    assert pdf_ingest.retrieval("  ") == ""
    assert collection.query_args is None
