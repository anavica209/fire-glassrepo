from dataclasses import dataclass

@dataclass
class FakeCompletion:
    reply: str
    context_found: bool
    input_tokens: int | None
    output_tokens: int | None
    retrieved_passages: list[str] | None = None
    context_passage_metrics: list[dict[str, int | float]] | None = None
