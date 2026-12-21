from typing import Protocol

class ChatbotCompletionLike(Protocol):
    reply: str
    context_found: bool
    input_tokens: int | None
    output_tokens: int | None
    retrieved_passages: list[str]
    context_passage_metrics: list[dict[str, int | float]]
