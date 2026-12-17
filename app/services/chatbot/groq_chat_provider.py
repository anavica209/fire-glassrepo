import logging
from typing import Any

import httpx


class GroqChatProvider:
    def __init__(
        self,
        api_key: str,
        http_client: Any = httpx,
        url: str = "https://api.groq.com/openai/v1/chat/completions",
        model: str = "openai/gpt-oss-20b",
    ) -> None:
        self.api_key = api_key
        self.http_client = http_client
        self.url = url
        self.model = model
        self.logger = logging.getLogger("app.services.chatbot_service")

    def complete(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> tuple[str, dict[str, Any]]:
        return self.generate(system_prompt, messages)

    def generate(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> tuple[str, dict[str, Any]]:
        if not self.api_key:
            raise RuntimeError(
                "El chat todavía no está configurado. "
                "Añade GROQ_API_KEY al archivo .env."
            )
        payload = self._build_payload(system_prompt, messages)
        response = self._post(payload)
        result = self._parse_json(response)
        content = self._parse_content(result)
        usage = result.get("usage") if isinstance(result, dict) else None
        return content, usage if isinstance(usage, dict) else {}

    def _build_payload(
        self,
        system_prompt: str,
        messages: list[dict[str, str]],
    ) -> dict[str, Any]:
        return {
            "model": self.model,
            "temperature": 0.4,
            "reasoning_effort": "low",
            "messages": [
                {"role": "system", "content": system_prompt},
                *messages,
            ],
            "max_completion_tokens": 1024,
        }

    def _post(self, payload: dict[str, Any]) -> httpx.Response:
        try:
            response = self.http_client.post(
                self.url,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()
            return response
        except httpx.HTTPStatusError as exc:
            raise self._provider_status_error(exc) from exc
        except httpx.RequestError as exc:
            self.logger.exception("Could not reach the tarot chat provider.")
            raise RuntimeError(
                "No pudimos conectar con el chat. "
                "Comprueba tu conexión e inténtalo de nuevo."
            ) from exc

    def _provider_status_error(self, exc: httpx.HTTPStatusError) -> RuntimeError:
        provider_error = self._response_error(exc.response)
        code = provider_error.get("code") or provider_error.get("type")
        message = provider_error.get("message")
        message = " ".join(str(message).split())[:300] if isinstance(message, str) else ""
        self.logger.error(
            "Tarot chat provider returned status=%s code=%s message=%s",
            exc.response.status_code,
            code or "unknown",
            message or "No error message provided.",
        )
        if exc.response.status_code == 404:
            detail = (
                "Groq respondió con error 404. Consulta el mensaje detallado "
                "del proveedor en la terminal para identificar qué recurso no encontró."
            )
        else:
            detail = (
                f"Groq rechazó la solicitud (HTTP {exc.response.status_code}). "
                "Consulta el mensaje detallado del proveedor en la terminal."
            )
        return RuntimeError(detail)

    def _response_error(self, response: httpx.Response) -> dict[str, Any]:
        try:
            body = response.json()
        except ValueError:
            return {}
        error = body.get("error") if isinstance(body, dict) else None
        return error if isinstance(error, dict) else {}

    def _parse_json(self, response: httpx.Response) -> dict[str, Any]:
        try:
            result = response.json()
        except ValueError as exc:
            self.logger.exception("Tarot chat provider returned invalid JSON.")
            raise RuntimeError("El chat devolvió una respuesta inválida.") from exc
        return result if isinstance(result, dict) else {}

    def _parse_content(self, result: dict[str, Any]) -> str:
        choices = result.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str) and content.strip():
            return content.strip()
        finish_reason = choice.get("finish_reason") if isinstance(choice, dict) else None
        self.logger.error(
            "Tarot chat provider returned no message content finish_reason=%s",
            finish_reason or "unknown",
        )
        if finish_reason == "length":
            raise RuntimeError(
                "Groq agotó el límite de generación antes de terminar la respuesta. "
                "Inténtalo de nuevo."
            )
        raise RuntimeError(
            "Groq no generó texto para esta respuesta. Inténtalo de nuevo."
        )
