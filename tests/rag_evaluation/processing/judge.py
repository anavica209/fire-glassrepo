import json
import os
import re
from typing import Callable

import httpx

from ..constants.constants import DEFAULT_JUDGE_MODEL, GROQ_API_URL
from ..model.chatbot_completion import ChatbotCompletionLike

def _load_rag_dependencies() -> tuple[
    Callable[[str], str],
    Callable[[list[dict[str, str]]], ChatbotCompletionLike],
    Callable[[str, list[str]], list[dict[str, int | float]]],
]:
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql://rag-evaluator:unused@localhost/rag-evaluator",
    )
    from app.services.chatbot_service import invoke_chatbot_with_metrics
    from app.services.pdf_ingest import (
        estimate_passage_precision,
        find_relevant_passages,
    )

    return (
        find_relevant_passages,
        invoke_chatbot_with_metrics,
        estimate_passage_precision,
    )


def get_judge_model() -> str:
    return os.getenv("RAG_JUDGE_MODEL", DEFAULT_JUDGE_MODEL)


def _build_judge_payload(
    pregunta: str, respuesta_ideal: str, respuesta_real: str
) -> dict[str, object]:
    return {
        "model": get_judge_model(),
        "temperature": 0,
        "max_completion_tokens": 160,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Evaluate the real answer against the ideal answer for "
                    "fidelity and relevance to the question. Return only a "
                    'JSON object with integer fields "fidelity" and '
                    '"relevance", each from 1 to 5.'
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Question: {pregunta}\n"
                    f"Ideal answer: {respuesta_ideal}\n"
                    f"Real answer: {respuesta_real}"
                ),
            },
        ],
    }


def _extract_judge_content(payload: object) -> str:
    choices = payload.get("choices") if isinstance(payload, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices else None
    message = choice.get("message") if isinstance(choice, dict) else None
    content = message.get("content") if isinstance(message, dict) else None
    if not isinstance(content, str) or not content:
        raise ValueError("The judge returned no text content.")
    return content


def _validate_judge_scores(content: str) -> dict[str, int]:
    json_match = re.search(r"\{.*\}", content, re.DOTALL)
    if json_match is None:
        raise ValueError("The judge response did not contain a JSON object.")

    scores = json.loads(json_match.group())
    if not isinstance(scores, dict):
        raise ValueError("The judge response must be a JSON object.")
    validated_scores: dict[str, int] = {}
    for metric in ("fidelity", "relevance"):
        score = scores.get(metric)
        if type(score) is not int or not 1 <= score <= 5:
            raise ValueError(f"The judge returned an invalid {metric} score.")
        validated_scores[metric] = score
    return validated_scores


def llm_as_a_judge(
    pregunta: str, respuesta_ideal: str, respuesta_real: str
) -> dict[str, int]:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is required when --judge is enabled.")

    response = httpx.post(
        GROQ_API_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        json=_build_judge_payload(pregunta, respuesta_ideal, respuesta_real),
        timeout=30.0,
    )
    response.raise_for_status()
    content = _extract_judge_content(response.json())
    return _validate_judge_scores(content)
