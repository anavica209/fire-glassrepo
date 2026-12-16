from dataclasses import dataclass

@dataclass(frozen=True)
class EvaluationCase:
    id: str
    category: str
    question: str
    ideal_answer: str
    expected_page: int
    expected_keywords: tuple[str, ...]
