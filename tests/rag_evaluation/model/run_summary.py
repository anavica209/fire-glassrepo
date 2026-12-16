from dataclasses import dataclass

@dataclass(frozen=True)
class RunSummary:
    total_accuracy_pct: float
    direct_accuracy_pct: float
    synonym_accuracy_pct: float
    out_of_context_accuracy_pct: float
    answers_obtained: int
    prompts_total: int
    avg_keyword_precision_pct: float | None
    context_hit_rate_pct: float
    avg_input_tokens: float | None
    avg_output_tokens: float | None
    avg_latency_ms: float
