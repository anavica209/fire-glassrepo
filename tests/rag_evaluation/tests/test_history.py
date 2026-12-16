import csv
import json

from tests.rag_evaluation.constants.constants import DIRECT_CATEGORY
from tests.rag_evaluation.model.evaluation_case import EvaluationCase
from tests.rag_evaluation.processing.history_table import (
    _format_answer_count,
    print_history_table,
)
from tests.rag_evaluation.processing.history_writer import _write_logs
from tests.rag_evaluation.processing.result_builder import _build_result
from tests.rag_evaluation.processing.summary import summarize


def test_history_table_shows_answer_count_and_migrates_existing_rows(
    monkeypatch, tmp_path, capsys
):
    history_path = tmp_path / "eval_history.csv"
    history_path.write_text(
        "timestamp,tag,overall_accuracy_pct,direct_accuracy_pct,"
        "synonym_accuracy_pct,out_of_context_accuracy_pct,avg_input_tokens,"
        "avg_output_tokens,avg_latency_ms\n"
        "2026-12-16T19:39:14+00:00,previous,33.33,66.67,0,0,10,5,100\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "tests.rag_evaluation.processing.history_writer.LOG_DIRECTORY", tmp_path
    )
    monkeypatch.setattr(
        "tests.rag_evaluation.processing.history_writer.HISTORY_PATH", history_path
    )
    monkeypatch.setattr(
        "tests.rag_evaluation.processing.history_table.HISTORY_PATH", history_path
    )
    case = EvaluationCase(
        id="1",
        category=DIRECT_CATEGORY,
        question="¿Qué significa el pasado?",
        ideal_answer="El pasado señala experiencias.",
        expected_page=3,
        expected_keywords=(),
    )
    result = _build_result(
        case,
        "El pasado señala experiencias.",
        ["[Página 3] El pasado señala experiencias."],
        True,
        12,
        4,
        100,
        [
            {
                "passage_number": 1,
                "matched_terms": 2,
                "query_terms": 4,
                "precision_estimate": 0.5,
            }
        ],
    )

    detail_path = _write_logs(
        [result],
        summarize([result]),
        "2026-12-16T20:00:00+00:00",
        "new",
        True,
        judge_model="qwen/qwen3.8-27b",
    )
    print_history_table()
    with history_path.open(encoding="utf-8", newline="") as history_file:
        rows = list(csv.DictReader(history_file))

    assert rows[0]["answers_obtained"] == ""
    assert rows[0]["judge_model"] == ""
    assert rows[1]["answers_obtained"] == "1"
    assert rows[1]["prompts_total"] == "1"
    assert rows[1]["judge_model"] == "qwen/qwen3.8-27b"
    assert rows[1]["keyword_precision_pct"] == "50.0"
    assert rows[1]["context_hit_rate_pct"] == "100.0"
    detail_record = json.loads(
        detail_path.read_text(encoding="utf-8").splitlines()[0]
    )
    assert detail_record["judge_model"] == "qwen/qwen3.8-27b"
    output = capsys.readouterr().out
    assert output.index("Judge Model") < output.index("Timestamp")
    assert "qwen/qwen3.8-27b" in output
    assert "Answers/prompts" in output
    assert "Keyword Precision / Match Score" in output
    assert "Context Hit Rate" in output
    assert "50.0%" in output
    assert "100.0%" in output
    assert _format_answer_count("1", "30") == "1/30"
    assert _format_answer_count(None, None) == "--/--"
