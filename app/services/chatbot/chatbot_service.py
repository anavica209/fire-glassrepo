"""
Stage 2 - Retrieval & Generation Pipeline.

This module represents the query and generation flow:
1. Query Embedding: RagEvaluation.embed_query()
2. Retrieval: RagEvaluation.retrieve()
3. Reranking: RagEvaluation.rerank()
4. Prompt Augmentation: ChatBotService.prompt_augmentation()
5. Generation: ChatBotService.generation()

Stage 1 - Indexing Pipeline is implemented in app/services/pdf_ingest.py.
"""

from typing import Any

from .chatbot_completion import ChatbotCompletion
from .groq_chat_provider import GroqChatProvider
from .rag_evaluation import RagEvaluation
from .reply_formatter import ReplyFormatter
from .system_prompt import SYSTEM_PROMPT


_OUT_OF_SCOPE_REPLY = (
    "Lo siento, esa pregunta está fuera del alcance de la guía de tarot. "
    "Puedo ayudarte con sus conceptos básicos, arcanos y símbolos."
)


class ChatBotService:
    def __init__(
        self,
        rag_evaluation: RagEvaluation,
        provider: GroqChatProvider,
        reply_formatter: ReplyFormatter,
    ) -> None:
        self.rag_evaluation = rag_evaluation
        self.provider = provider
        self.reply_formatter = reply_formatter

    def invoke(self, messages: list[dict[str, str]]) -> ChatbotCompletion:
        # Stage 2.1 - Query Embedding and retrieval stages.
        # RagEvaluation.evaluate() runs Query Embedding, Retrieval, and Reranking.
        prompt, context, passages, metrics, precision = (
            self.rag_evaluation.evaluate(messages)
        )

        if not passages:
            return ChatbotCompletion(
                prompt=prompt,
                reply=self.reply_formatter.format(_OUT_OF_SCOPE_REPLY),
                context_found=False,
                context_passage_count=0,
                context_precision=precision,
                context_passage_metrics=metrics,
                input_tokens=0,
                output_tokens=0,
                retrieved_passages=[],
            )

        # Stage 2.4 - Prompt Augmentation:
        # combines the system prompt with the retrieved context.
        system_prompt = self.prompt_augmentation(context)

        # Stage 2.5 - Generation:
        # sends the augmented prompt to the LLM provider.
        content, usage = self.generation(system_prompt, messages)
        return ChatbotCompletion(
            prompt=prompt,
            reply=self.reply_formatter.format(content),
            context_found=bool(passages),
            context_passage_count=len(passages),
            context_precision=precision,
            context_passage_metrics=metrics,
            input_tokens=self._reported_token_count(usage, "prompt_tokens"),
            output_tokens=self._reported_token_count(usage, "completion_tokens"),
            retrieved_passages=passages,
        )

    def prompt_augmentation(self, context: str) -> str:
        if not context:
            return SYSTEM_PROMPT
        return (
            f"{SYSTEM_PROMPT}\n\n"
            f"Material de referencia de la guía de tarot:\n{context}"
        )

    def generation(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> tuple[str, dict[str, Any]]:
        return self.provider.generate(system_prompt, messages)

    def _reported_token_count(
        self, usage: dict[str, Any], field: str
    ) -> int | None:
        value = usage.get(field)
        if isinstance(value, int) and not isinstance(value, bool) and value >= 0:
            return value
        return None
