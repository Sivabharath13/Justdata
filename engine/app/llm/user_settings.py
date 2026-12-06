"""A user's LLM choice from the Settings page (table user_llm_settings).

The key is AES-256-GCM encrypted by the web app (LlmSettingsService.php) with LLM_SETTINGS_KEY and
the associated data "user:{id}". Format: "v1:" + base64(nonce[12] + ciphertext + tag[16]).
"""

import base64
import binascii
from dataclasses import dataclass

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import Engine, text

from app.config import Settings
from app.llm.client import BASE_URLS, ChatClient, OpenAICompatibleClient, client_from_settings


@dataclass(frozen=True)
class UserLlm:
    enabled: bool
    provider: str
    model: str
    base_url: str | None
    api_key: str | None


def decrypt_key(token: str, user_id: int, settings_key_b64: str) -> str | None:
    try:
        key = base64.b64decode(settings_key_b64, validate=True)
        if len(key) != 32 or not token.startswith("v1:"):
            return None
        raw = base64.b64decode(token[3:], validate=True)
        if len(raw) < 29:
            return None
        plain = AESGCM(key).decrypt(raw[:12], raw[12:], f"user:{user_id}".encode())
        return plain.decode()
    except (binascii.Error, InvalidTag, UnicodeDecodeError, ValueError):
        return None


def load_user_llm(engine: Engine, user_id: int, settings: Settings) -> UserLlm | None:
    query = text(
        "SELECT enabled, provider, model, base_url, api_key_encrypted FROM user_llm_settings"
        " WHERE user_id = :user"
    )
    with engine.connect() as connection:
        row = connection.execute(query, {"user": user_id}).mappings().first()
    if row is None:
        return None
    token = row["api_key_encrypted"]
    secret = settings.llm_settings_key.get_secret_value()
    api_key = decrypt_key(token, user_id, secret) if token and secret else None
    return UserLlm(bool(row["enabled"]), row["provider"], row["model"], row["base_url"], api_key)


def client_for_user(user: UserLlm | None, settings: Settings) -> ChatClient | None:
    """User's own model when set and enabled; a disabled setting means 'use the built-in rules'."""
    if user is None:
        return client_from_settings(settings)  # server default from engine/.env
    if not user.enabled or not user.api_key or not user.model:
        return None
    base_url = (user.base_url or BASE_URLS.get(user.provider, "")).rstrip("/")
    if not base_url.startswith("https://"):
        return None
    return OpenAICompatibleClient(
        base_url, user.api_key, user.model, settings.llm_timeout_seconds, settings.llm_max_tokens
    )
