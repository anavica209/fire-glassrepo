import re
import time
from typing import Callable, TypeVar

import httpx

from ..constants.constants import (
    DEFAULT_REQUEST_INTERVAL_SECONDS,
    MAX_RATE_LIMIT_RETRIES,
)
from .chatbot_completion import ChatbotCompletionLike

ResultType = TypeVar("ResultType")

class RateLimitedInvoker:
    def __init__(
        self,
        invoke: Callable[[list[dict[str, str]]], ChatbotCompletionLike],
        request_interval_seconds: float,
    ) -> None:
        self._invoke = invoke
        self._request_interval_seconds = request_interval_seconds
        self._last_request_started: float | None = None

    def wait_for_slot(self) -> None:
        if self._last_request_started is not None:
            elapsed = time.monotonic() - self._last_request_started
            delay = self._request_interval_seconds - elapsed
            if delay > 0:
                time.sleep(delay)
        self._last_request_started = time.monotonic()

    def run_with_retries(self, operation: Callable[[], ResultType]) -> ResultType:
        retry_number = 0
        while True:
            try:
                return operation()
            except (RuntimeError, httpx.HTTPStatusError) as exc:
                is_rate_limited = (
                    exc.response.status_code == 429
                    if isinstance(exc, httpx.HTTPStatusError)
                    else bool(re.search(r"\bHTTP\s*429\b", str(exc), re.IGNORECASE))
                )
                if (
                    not is_rate_limited
                    or retry_number >= MAX_RATE_LIMIT_RETRIES
                ):
                    raise
                retry_delay = max(
                    DEFAULT_REQUEST_INTERVAL_SECONDS,
                    self._request_interval_seconds,
                ) * (2**retry_number)
                print(
                    "Groq rate limit reached; retrying in "
                    f"{retry_delay:.1f} seconds "
                    f"({retry_number + 1}/{MAX_RATE_LIMIT_RETRIES})."
                )
                time.sleep(retry_delay)
                self._last_request_started = time.monotonic()
                retry_number += 1

    def __call__(
        self, messages: list[dict[str, str]]
    ) -> ChatbotCompletionLike:
        return self.run_with_retries(lambda: self._invoke(messages))
