"""Keys saved by the web Settings page decrypt here; the user's model choice picks the client."""

import base64

from app.config import Settings
from app.llm.client import OpenAICompatibleClient
from app.llm.user_settings import UserLlm, client_for_user, decrypt_key

# Made by LlmSettingsService::encrypt("sk-test-1234567890", 7) with a throwaway test key.
TEST_KEY = base64.b64encode(b"k" * 32).decode()
VECTOR = "v1:NCm6GQopt604L8mGWcuibE5fjp6y1PrhK4eRVnCGXK8YfMJGuq/UEFN2xlockQ=="


def test_php_ciphertext_decrypts_for_its_user_only() -> None:
    assert decrypt_key(VECTOR, 7, TEST_KEY) == "sk-test-1234567890"
    assert decrypt_key(VECTOR, 8, TEST_KEY) is None
    assert decrypt_key(VECTOR, 7, base64.b64encode(b"x" * 32).decode()) is None
    assert decrypt_key("v1:not-base64!", 7, TEST_KEY) is None
    assert decrypt_key(VECTOR, 7, "") is None


def test_user_choice_builds_the_client() -> None:
    settings = Settings(llm_api_key="", llm_model="")
    user = UserLlm(True, "gemini", "gemini-2.5-flash", None, "secret")
    client = client_for_user(user, settings)
    assert isinstance(client, OpenAICompatibleClient)
    assert client.base_url.startswith("https://generativelanguage.googleapis.com")
    assert client.model == "gemini-2.5-flash"


def test_disabled_missing_key_or_http_endpoint_means_rules() -> None:
    settings = Settings(llm_api_key="server-key", llm_model="m")
    assert client_for_user(UserLlm(False, "openrouter", "m", None, "k"), settings) is None
    assert client_for_user(UserLlm(True, "openrouter", "m", None, None), settings) is None
    assert client_for_user(UserLlm(True, "custom", "m", "http://x", "k"), settings) is None


def test_no_user_setting_falls_back_to_server_default() -> None:
    settings = Settings(llm_api_key="server-key", llm_model="m", llm_provider="openrouter")
    assert client_for_user(None, settings) is not None
