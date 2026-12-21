from tests.rag_evaluation.constants.constants import DIRECT_CATEGORY
from tests.rag_evaluation.model.evaluation_case import EvaluationCase
from tests.rag_evaluation.model.fake_completion import FakeCompletion
from tests.rag_evaluation.processing.evaluation import evaluate_case
from tests.rag_evaluation.processing.summary import summarize


def test_each_question_is_invoked_once_without_a_separate_retrieval():
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )
    sent_messages: list[list[dict[str, str]]] = []

    def invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        sent_messages.append(messages)
        raise RuntimeError("chat request timed out")

    retrieval_calls: list[str] = []

    def retrieve(question: str) -> str:
        retrieval_calls.append(question)
        return "[Página 3] El pasado señala experiencias."

    result = evaluate_case(
        case,
        retrieve,
        invoke,
    )

    assert sent_messages == [[{"role": "user", "content": case.question}]]
    assert result.error == "chat request timed out"
    assert retrieval_calls == []
    assert result.retrieved_pages == []
    assert result.context_found is None
    assert result.overall_correct is False


def test_completion_retrieval_is_not_searched_again_by_evaluator():
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )

    class CompletionWithRetrieval:
        reply = "El pasado señala experiencias."
        context_found = True
        input_tokens = 12
        output_tokens = 4
        retrieved_passages = ["[Página 3] El pasado señala experiencias."]
        context_passage_metrics = [
            {"passage_number": 1, "precision_estimate": 1.0}
        ]

    def retrieve(_question: str) -> str:
        raise AssertionError("The vector database must not be searched twice.")

    def invoke(_messages: list[dict[str, str]]) -> CompletionWithRetrieval:
        return CompletionWithRetrieval()

    result = evaluate_case(case, retrieve, invoke)

    assert result.retrieved_pages == [3]
    assert result.context_found is True
    assert result.answer == "El pasado señala experiencias."


def test_summary_counts_non_empty_answers_against_all_prompts():
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )

    def retrieve(question: str) -> str:
        assert question == case.question
        return "[Página 3] El pasado señala experiencias."

    def successful_invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        assert messages == [{"role": "user", "content": case.question}]
        return FakeCompletion("El pasado señala experiencias.", True, 12, 4)

    def failed_invoke(messages: list[dict[str, str]]) -> FakeCompletion:
        assert messages == [{"role": "user", "content": case.question}]
        raise RuntimeError("request failed")

    successful = evaluate_case(case, retrieve, successful_invoke)
    failed = evaluate_case(case, retrieve, failed_invoke)

    summary = summarize([successful, failed])

    assert summary.answers_obtained == 1
    assert summary.prompts_total == 2
    assert summary.context_hit_rate_pct == 50
