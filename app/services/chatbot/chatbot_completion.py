from dataclasses import dataclass, field


@dataclass(frozen=True)
class ChatbotCompletion:
    prompt: str
    reply: str
    context_found: bool
    context_passage_count: int
    context_precision: float | None
    context_passage_metrics: list[dict[str, int | float]]
    input_tokens: int | None
    output_tokens: int | None
    retrieved_passages: list[str] = field(default_factory=list)
