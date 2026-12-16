from dataclasses import dataclass

@dataclass
class EvaluationResult:
    id: str
    category: str
    question: str
    ideal_answer: str
    expected_page: int
    expected_keywords: list[str]
    answer: str | None
    retrieved_passages: list[dict[str, object]]
    retrieved_pages: list[int]
    passage_precision_metrics: list[dict[str, int | float]]
    lexical_precision_pct: float | None
    context_found: bool | None
    no_context_mode: bool | None
    context_hit: bool
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: float
    retrieval_correct: bool | None
    page_match: bool | None
    overall_correct: bool | None
    covered_keywords: list[str]
    keyword_coverage_pct: float | None
    within_character_limit: bool | None
    no_unnecessary_line_breaks: bool | None
    no_invented_cards: bool | None
    invented_cards: list[str]
    rules_compliant: bool | None
    judge_scores: dict[str, int] | None
    judge_error: str | None
    error: str | None
