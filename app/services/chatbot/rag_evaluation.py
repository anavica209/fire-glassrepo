"""
Stage 2 - Retrieval & Generation Pipeline.

Steps implemented in this file:
1. Query Embedding: embed_query()
2. Retrieval: retrieve()
3. Reranking: rerank()
4. Prompt Augmentation: prompt_augmentation()
5. Generation: continues in ChatBotService and GroqChatProvider.
"""

from collections.abc import Callable
from statistics import mean


class RagEvaluation:
    def __init__(
        self,
        retrieve: Callable[[str], str],
        estimate_precision: Callable[
            [str, list[str]], list[dict[str, int | float]]
        ],
    ) -> None:
        self.retrieve_callback = retrieve
        self.estimate_precision = estimate_precision

    def evaluate(
        self, messages: list[dict[str, str]]
    ) -> tuple[str, str, list[str], list[dict[str, int | float]], float | None]:
        # Step 1 - Query Embedding.
        prompt = messages[-1]["content"]
        query = self.embed_query(messages)

        # Step 2 - Retrieval.
        retrieved_context = self.retrieve(query)

        # Step 3 - Reranking.
        passages = self.rerank(query, retrieved_context)

        # Step 4 - Prompt Augmentation.
        context = self.prompt_augmentation(passages)
        metrics = self.estimate_precision(query, passages)
        precision = (
            mean(metric["precision_estimate"] for metric in metrics)
            if metrics
            else None
        )
        return prompt, context, passages, metrics, precision

    def embed_query(self, messages: list[dict[str, str]]) -> str:
        # Placeholder for the Query Embedding stage: this currently builds a
        # keyword-oriented retrieval query and does not generate a vector.
        prompt = messages[-1]["content"]
        if len(prompt.split()) < 4 and len(messages) > 1:
            return f"{messages[-2]['content']}\n{prompt}"
        return prompt

    def retrieve(self, query: str) -> str:
        return self.retrieve_callback(query)

    def rerank(
        self,
        _query: str,
        retrieved_context: str,
    ) -> list[str]:
        # Placeholder for Reranking: PDF retrieval already ranks passages before
        # this method splits them. No separate reranker model is used yet.
        return [passage for passage in retrieved_context.split("\n\n") if passage]

    def prompt_augmentation(self, passages: list[str]) -> str:
        return "\n\n".join(passages)
