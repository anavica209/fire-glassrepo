import httpx

from app.core.config import GROQ_API_KEY
from app.services.chatbot.chatbot_completion import ChatbotCompletion
from app.services.chatbot.chatbot_service import ChatBotService
from app.services.chatbot.groq_chat_provider import GroqChatProvider
from app.services.chatbot.rag_evaluation import RagEvaluation
from app.services.chatbot.reply_formatter import ReplyFormatter
from app.services.chatbot.system_prompt import SYSTEM_PROMPT
from app.services.pdf_ingest import (
    estimate_passage_precision,
    find_relevant_passages,
)

CHAT_API_URL = "https://api.groq.com/openai/v1/chat/completions"
CHAT_MODEL = "openai/gpt-oss-20b"


def _format_reply(content: str) -> str:
    return ReplyFormatter().format(content)


def _build_chatbot_service() -> ChatBotService:
    rag_evaluation = RagEvaluation(
        retrieve=find_relevant_passages,
        estimate_precision=estimate_passage_precision,
    )
    provider = GroqChatProvider(
        api_key=GROQ_API_KEY,
        http_client=httpx,
        url=CHAT_API_URL,
        model=CHAT_MODEL,
    )
    return ChatBotService(rag_evaluation, provider, ReplyFormatter())


def invoke_chatbot_with_metrics(
    messages: list[dict[str, str]],
) -> ChatbotCompletion:
    return _build_chatbot_service().invoke(messages)


def invoke_chatbot(messages: list[dict[str, str]]) -> str:
    return invoke_chatbot_with_metrics(messages).reply
