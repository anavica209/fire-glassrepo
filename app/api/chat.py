import logging
from datetime import datetime, timezone
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import insert
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.core.database import chatbot_turn_events, engine
from app.domain.core import require_user
from app.services.chatbot_service import ChatbotCompletion, invoke_chatbot_with_metrics

router = APIRouter()
logger = logging.getLogger(__name__)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=1200)

    @model_validator(mode="after")
    def validate_content(self):
        if not self.content.strip():  # pylint: disable=no-member
            raise ValueError("El mensaje no puede estar vacío.")
        return self


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=12)

    @model_validator(mode="after")
    def validate_latest_message(self):
        if self.messages[-1].role != "user":
            raise ValueError("El último mensaje debe ser una pregunta del usuario.")
        return self


async def _store_chatbot_turn(completion: ChatbotCompletion) -> None:
    async with engine.begin() as connection:
        await connection.execute(
            insert(chatbot_turn_events).values(
                prompt=completion.prompt,
                answer=completion.reply,
                context_found=completion.context_found,
                context_passage_count=completion.context_passage_count,
                context_precision=completion.context_precision,
                context_passage_metrics=completion.context_passage_metrics,
                input_tokens=completion.input_tokens,
                output_tokens=completion.output_tokens,
                recorded_at=datetime.now(timezone.utc),
            )
        )


@router.post("/api/chat")
async def chat(
    request: ChatRequest,
    _: Annotated[dict[str, str], Depends(require_user)],
):
    messages = [
        {"role": message.role, "content": message.content.strip()}
        for message in request.messages
    ]
    try:
        completion = await run_in_threadpool(invoke_chatbot_with_metrics, messages)
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    try:
        await _store_chatbot_turn(completion)
    except SQLAlchemyError as exc:
        logger.exception("Could not save chatbot analytics for a completed turn.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No pudimos registrar las métricas de esta respuesta.",
        ) from exc

    return {"reply": completion.reply}
