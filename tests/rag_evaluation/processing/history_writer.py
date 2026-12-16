import csv
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path

from dataclasses import asdict

from ..constants.constants import (
    HISTORY_ANSWERS_OBTAINED_COLUMN,
    HISTORY_AVG_INPUT_TOKENS_COLUMN,
    HISTORY_AVG_LATENCY_MS_COLUMN,
    HISTORY_AVG_OUTPUT_TOKENS_COLUMN,
    HISTORY_COLUMNS,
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
    JSONL_JUDGE_ENABLED_KEY,
    JSONL_RECORD_TYPE_KEY,
    LOG_DIRECTORY,
)
from ..model.evaluation_result import EvaluationResult
from ..model.run_summary import RunSummary


def _history_values(
    timestamp: str,
    tag: str,
    summary: RunSummary,
    judge_model: str | None,
) -> dict[str, str | int | float | None]:
    return {
        HISTORY_JUDGE_MODEL_COLUMN: judge_model,
        HISTORY_TIMESTAMP_COLUMN: timestamp,
        HISTORY_TAG_COLUMN: tag,
        HISTORY_OVERALL_ACCURACY_COLUMN: round(summary.total_accuracy_pct, 2),
        HISTORY_DIRECT_ACCURACY_COLUMN: round(summary.direct_accuracy_pct, 2),
        HISTORY_SYNONYM_ACCURACY_COLUMN: round(summary.synonym_accuracy_pct, 2),
        HISTORY_OUT_OF_CONTEXT_ACCURACY_COLUMN: round(
            summary.out_of_context_accuracy_pct, 2
        ),
        HISTORY_ANSWERS_OBTAINED_COLUMN: summary.answers_obtained,
        HISTORY_PROMPTS_TOTAL_COLUMN: summary.prompts_total,
        HISTORY_KEYWORD_PRECISION_COLUMN: (
            round(summary.avg_keyword_precision_pct, 2)
            if summary.avg_keyword_precision_pct is not None
            else None
        ),
        HISTORY_CONTEXT_HIT_RATE_COLUMN: round(summary.context_hit_rate_pct, 2),
        HISTORY_AVG_INPUT_TOKENS_COLUMN: (
            round(summary.avg_input_tokens, 2)
            if summary.avg_input_tokens is not None
            else None
        ),
        HISTORY_AVG_OUTPUT_TOKENS_COLUMN: (
            round(summary.avg_output_tokens, 2)
            if summary.avg_output_tokens is not None
            else None
        ),
        HISTORY_AVG_LATENCY_MS_COLUMN: round(summary.avg_latency_ms, 2),
    }


def _write_logs(
    results: list[EvaluationResult],
    summary: RunSummary,
    timestamp: str,
    tag: str,
    judge_enabled: bool,
    judge_model: str | None = None,
) -> Path:
    LOG_DIRECTORY.mkdir(parents=True, exist_ok=True)
    safe_tag = re.sub(r"[^A-Za-z0-9._-]+", "_", tag).strip("._-") or "run"
    filename_timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )
    detail_path = LOG_DIRECTORY / f"eval_{filename_timestamp}_{safe_tag}.jsonl"
    with detail_path.open("w", encoding="utf-8", newline="\n") as detail_file:
        for result in results:
            record = {
                HISTORY_JUDGE_MODEL_COLUMN: judge_model,
                JSONL_RECORD_TYPE_KEY: "result",
                **asdict(result),
            }
            detail_file.write(json.dumps(record, ensure_ascii=False) + "\n")
        detail_file.write(
            json.dumps(
                {
                    JSONL_RECORD_TYPE_KEY: "summary",
                    HISTORY_TIMESTAMP_COLUMN: timestamp,
                    HISTORY_TAG_COLUMN: tag,
                    JSONL_JUDGE_ENABLED_KEY: judge_enabled,
                    HISTORY_JUDGE_MODEL_COLUMN: judge_model,
                    **asdict(summary),
                },
                ensure_ascii=False,
            )
            + "\n"
        )

    history_values = _history_values(timestamp, tag, summary, judge_model)
    history_exists = HISTORY_PATH.is_file() and HISTORY_PATH.stat().st_size > 0
    if not history_exists:
        with HISTORY_PATH.open("a", encoding="utf-8", newline="") as history_file:
            writer = csv.DictWriter(history_file, fieldnames=HISTORY_COLUMNS)
            writer.writeheader()
            writer.writerow(history_values)
    else:
        with HISTORY_PATH.open("r", encoding="utf-8", newline="") as history_file:
            reader = csv.DictReader(history_file)
            existing_rows = list(reader)
            existing_columns = reader.fieldnames

        if existing_columns == list(HISTORY_COLUMNS):
            with HISTORY_PATH.open(
                "a", encoding="utf-8", newline=""
            ) as history_file:
                csv.DictWriter(
                    history_file, fieldnames=HISTORY_COLUMNS
                ).writerow(history_values)
        else:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="",
                dir=LOG_DIRECTORY,
                delete=False,
            ) as history_file:
                migrated_path = Path(history_file.name)
                writer = csv.DictWriter(
                    history_file, fieldnames=HISTORY_COLUMNS
                )
                writer.writeheader()
                for row in existing_rows:
                    writer.writerow(
                        {column: row.get(column, "") for column in HISTORY_COLUMNS}
                    )
                writer.writerow(history_values)
            os.replace(migrated_path, HISTORY_PATH)
    return detail_path
