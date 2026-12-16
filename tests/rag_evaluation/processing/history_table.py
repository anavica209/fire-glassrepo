import csv

from ..constants.constants import (
    DIRECT_CATEGORY,
    HISTORY_ANSWERS_OBTAINED_COLUMN,
    HISTORY_AVG_INPUT_TOKENS_COLUMN,
    HISTORY_AVG_LATENCY_MS_COLUMN,
    HISTORY_AVG_OUTPUT_TOKENS_COLUMN,
    HISTORY_CONTEXT_HIT_RATE_COLUMN,
    HISTORY_DIRECT_ACCURACY_COLUMN,
    HISTORY_JUDGE_MODEL_COLUMN,
    HISTORY_KEYWORD_PRECISION_COLUMN,
    HISTORY_OUT_OF_CONTEXT_ACCURACY_COLUMN,
    HISTORY_OVERALL_ACCURACY_COLUMN,
    HISTORY_PATH,
    HISTORY_PROMPTS_TOTAL_COLUMN,
    HISTORY_SYNONYM_ACCURACY_COLUMN,
    HISTORY_TAG_COLUMN,
    HISTORY_TIMESTAMP_COLUMN,
    OUT_OF_CONTEXT_CATEGORY,
    SYNONYM_CATEGORY,
)


def _format_percentage(value: str | float | None) -> str:
    if value is None or value == "":
        return "--"
    return f"{float(value):.1f}%"


def _format_answer_count(answers: str | None, prompts: str | None) -> str:
    if not answers or not prompts:
        return "--/--"
    return f"{answers}/{prompts}"


def print_history_table() -> None:
    with HISTORY_PATH.open("r", encoding="utf-8", newline="") as history_file:
        rows = list(csv.DictReader(history_file))[-10:]
    headers = (
        "Judge Model",
        "Timestamp",
        "Tag",
        "Total",
        DIRECT_CATEGORY,
        SYNONYM_CATEGORY,
        OUT_OF_CONTEXT_CATEGORY,
        "Answers/prompts",
        "Keyword Precision / Match Score",
        "Context Hit Rate",
        "Input tokens",
        "Output tokens",
        "Latency ms",
    )
    table_rows = [
        [
            row.get(HISTORY_JUDGE_MODEL_COLUMN) or "--",
            row[HISTORY_TIMESTAMP_COLUMN],
            row[HISTORY_TAG_COLUMN],
            _format_percentage(row[HISTORY_OVERALL_ACCURACY_COLUMN]),
            _format_percentage(row[HISTORY_DIRECT_ACCURACY_COLUMN]),
            _format_percentage(row[HISTORY_SYNONYM_ACCURACY_COLUMN]),
            _format_percentage(row[HISTORY_OUT_OF_CONTEXT_ACCURACY_COLUMN]),
            _format_answer_count(
                row.get(HISTORY_ANSWERS_OBTAINED_COLUMN),
                row.get(HISTORY_PROMPTS_TOTAL_COLUMN),
            ),
            _format_percentage(row.get(HISTORY_KEYWORD_PRECISION_COLUMN)),
            _format_percentage(row.get(HISTORY_CONTEXT_HIT_RATE_COLUMN)),
            row[HISTORY_AVG_INPUT_TOKENS_COLUMN] or "--",
            row[HISTORY_AVG_OUTPUT_TOKENS_COLUMN] or "--",
            row[HISTORY_AVG_LATENCY_MS_COLUMN] or "--",
        ]
        for row in rows
    ]
    widths = [
        max(len(header), *(len(row[index]) for row in table_rows))
        for index, header in enumerate(headers)
    ]
    print("\nRecent evaluation runs:")
    print(
        " | ".join(
            header.ljust(widths[index]) for index, header in enumerate(headers)
        )
    )
    print("-+-".join("-" * width for width in widths))
    for row in table_rows:
        print(" | ".join(value.ljust(widths[index]) for index, value in enumerate(row)))
