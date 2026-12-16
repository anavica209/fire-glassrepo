from typing import Protocol

class ChatbotCompletionLike(Protocol):
    reply: str
    context_found: bool
    input_tokens: int | None
    output_tokens: int | None
