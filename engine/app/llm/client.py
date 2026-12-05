"""OpenAI-compatible chat client for OpenRouter or Gemini.

The API key comes from settings and is never logged or put in error messages.
"""

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Protocol

from app.config import Settings

BASE_URLS = {
    "openrouter": "https://openrouter.ai/api/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
}


class LLMError(RuntimeError):
    """The LLM could not be reached or answered badly; callers fall back to the rules."""


class ChatClient(Protocol):
    def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
    ) -> dict[str, Any]: ...


@dataclass
class OpenAICompatibleClient:
    base_url: str
    api_key: str
    model: str
    timeout: float = 90

    def chat(self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> dict[str, Any]:
        body = {
            "model": self.model,
            "messages": messages,
            "tools": tools,
            "tool_choice": "auto",
            "temperature": 0.2,
        }
        request = urllib.request.Request(  # noqa: S310 - https enforced in client_from_settings
            f"{self.base_url}/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:  # noqa: S310
                payload = json.loads(response.read())
        except urllib.error.HTTPError as error:
            raise LLMError(f"LLM API returned HTTP {error.code}") from None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            raise LLMError(f"LLM request failed ({type(error).__name__})") from None
        try:
            message = payload["choices"][0]["message"]
        except (KeyError, IndexError, TypeError):
            raise LLMError("LLM returned no message") from None
        if not isinstance(message, dict):
            raise LLMError("LLM returned no message")
        return message


def client_from_settings(settings: Settings) -> ChatClient | None:
    """None when no key/model is configured: the platform then runs rule-based."""
    key = settings.llm_api_key.get_secret_value()
    base_url = settings.llm_base_url or BASE_URLS.get(settings.llm_provider, "")
    if not key or not settings.llm_model or not base_url.startswith("https://"):
        return None
    return OpenAICompatibleClient(
        base_url.rstrip("/"), key, settings.llm_model, settings.llm_timeout_seconds
    )
