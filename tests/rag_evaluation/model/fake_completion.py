from dataclasses import dataclass

@dataclass
class FakeCompletion:
    reply: str
    context_found: bool
    input_tokens: int | None
    output_tokens: int | None
