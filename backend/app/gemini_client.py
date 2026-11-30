import json
import logging
import math
import os
import threading
from typing import TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import BaseModel, ValidationError

load_dotenv()

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL_NAME = "gemini-3.8-flash"
DEFAULT_TIMEOUT_SECONDS = 30
DEFAULT_MAX_OUTPUT_TOKENS = 1024
PLACEHOLDER_API_KEYS = {"your-gemini-api-key-here", "changeme", "dummy"}

UNAVAILABLE_USER_MESSAGE = (
    "現在AI機能を一時的に利用できません。しばらく時間をおいてから再度お試しください。"
)


class GeminiClientError(Exception):
    """AI連携エラーの基底クラス（ユーザー向け日本語メッセージとHTTPステータスを保持）"""

    def __init__(self, user_message: str, status_code: int = 502):
        super().__init__(user_message)
        self.user_message = user_message
        self.status_code = status_code


class GeminiNotConfiguredError(GeminiClientError):
    def __init__(self):
        super().__init__(
            user_message=UNAVAILABLE_USER_MESSAGE,
            status_code=503,
        )


class GeminiRateLimitError(GeminiClientError):
    def __init__(self):
        super().__init__(
            user_message="AIの利用上限に達しました。しばらく時間をおいてから再度お試しください。",
            status_code=429,
        )


class GeminiTimeoutError(GeminiClientError):
    def __init__(self):
        super().__init__(
            user_message="AIからの応答がタイムアウトしました。時間をおいて再度お試しください。",
            status_code=504,
        )


class GeminiNetworkError(GeminiClientError):
    def __init__(self):
        super().__init__(
            user_message="AIサービスへの接続に失敗しました。しばらくしてから再度お試しください。",
            status_code=502,
        )


class GeminiResponseFormatError(GeminiClientError):
    def __init__(self):
        super().__init__(
            user_message="AIからの応答を正しく読み取れませんでした。もう一度お試しください。",
            status_code=502,
        )


_client_lock = threading.Lock()
_cached_client: genai.Client | None = None
_cached_api_key: str | None = None
_cached_timeout_ms: int | None = None


def _get_valid_api_key() -> str | None:
    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key.lower() in PLACEHOLDER_API_KEYS:
        return None
    if not api_key.isascii():
        return None
    return api_key


def ensure_gemini_configured() -> None:
    """
    GEMINI_API_KEY が有効に設定されているか事前確認する。
    レート制限枠を消費する前に呼び出すことで、設定不備時に枠を消費しないようにする。
    """
    if _get_valid_api_key() is None:
        logger.error("GEMINI_API_KEY is missing or invalid placeholder")
        raise GeminiNotConfiguredError()


def _get_timeout_ms() -> int:
    raw = os.getenv("GEMINI_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS))
    try:
        seconds = float(raw)
        if not math.isfinite(seconds) or seconds <= 0:
            seconds = DEFAULT_TIMEOUT_SECONDS
    except ValueError:
        seconds = DEFAULT_TIMEOUT_SECONDS
    return max(1000, int(seconds * 1000))


def _get_model_name() -> str:
    return (os.getenv("GEMINI_MODEL") or DEFAULT_MODEL_NAME).strip() or DEFAULT_MODEL_NAME


def reset_gemini_client() -> None:
    """キャッシュされたGeminiクライアントをクリアする（主にテスト用）"""
    global _cached_client, _cached_api_key, _cached_timeout_ms
    with _client_lock:
        _cached_client = None
        _cached_api_key = None
        _cached_timeout_ms = None


def get_gemini_client() -> genai.Client:
    """
    呼び出し時に遅延初期化して Gemini Client を返す。
    GEMINI_API_KEY が未設定の場合はバックエンド起動自体は阻害せず、
    AI機能呼び出し時のみ GeminiNotConfiguredError を送出する。
    """
    global _cached_client, _cached_api_key, _cached_timeout_ms

    api_key = _get_valid_api_key()
    if api_key is None:
        logger.error("GEMINI_API_KEY is missing or invalid placeholder")
        raise GeminiNotConfiguredError()

    timeout_ms = _get_timeout_ms()

    with _client_lock:
        if (
            _cached_client is not None
            and _cached_api_key == api_key
            and _cached_timeout_ms == timeout_ms
        ):
            return _cached_client

        # JSONモード・response_schema は v1beta を明示し、暗黙のVertexAI切替も防ぐ
        _cached_client = genai.Client(
            vertexai=False,
            api_key=api_key,
            http_options=types.HttpOptions(
                api_version="v1beta",
                timeout=timeout_ms,
            ),
        )
        _cached_api_key = api_key
        _cached_timeout_ms = timeout_ms
        return _cached_client


def _classify_exception(exc: Exception) -> GeminiClientError:
    """SDK例外・httpx/httpx2ネットワーク例外・タイムアウトをユーザー向けエラーへ分類する"""
    if isinstance(exc, GeminiClientError):
        return exc

    if isinstance(exc, (json.JSONDecodeError, ValidationError, genai_errors.UnknownApiResponseError)):
        logger.warning("Gemini API returned invalid response payload: %s", type(exc).__name__)
        return GeminiResponseFormatError()

    if isinstance(exc, genai_errors.APIError):
        code = getattr(exc, "code", None)
        status_str = str(getattr(exc, "status", "") or "").upper()
        details_str = str(getattr(exc, "details", "") or "").lower()
        message_lower = str(exc).lower()

        if code == 429 or "RESOURCE_EXHAUSTED" in status_str or "quota" in message_lower:
            logger.warning("Gemini API rate limit reached: code=%s status=%s", code, status_str)
            return GeminiRateLimitError()

        if code in (401, 403) or (
            code == 400
            and ("api_key_invalid" in details_str or "api key not valid" in message_lower)
        ):
            logger.error("Gemini API authentication/key error: code=%s status=%s", code, status_str)
            return GeminiClientError(
                user_message=UNAVAILABLE_USER_MESSAGE,
                status_code=503,
            )

        if code == 404:
            logger.error("Gemini model not found (check GEMINI_MODEL): status=%s", status_str)
            return GeminiClientError(
                user_message=UNAVAILABLE_USER_MESSAGE,
                status_code=503,
            )

        if code == 504 or "DEADLINE_EXCEEDED" in status_str:
            logger.warning("Gemini API deadline exceeded: code=%s", code)
            return GeminiTimeoutError()

        if code in (500, 502, 503):
            logger.warning("Gemini API temporary server error: code=%s", code)
            return GeminiClientError(
                user_message="現在AIサービスが混み合っているか一時的に利用できません。しばらくしてから再度お試しください。",
                status_code=503,
            )

        logger.warning("Gemini API returned error: code=%s status=%s", code, status_str)
        return GeminiClientError(
            user_message="AIとの通信中にエラーが発生しました。しばらくしてから再度お試しください。",
            status_code=502,
        )

    mro_names = {cls.__name__.lower() for cls in type(exc).__mro__}
    exc_message = str(exc).lower()

    if (
        isinstance(exc, TimeoutError)
        or any("timeout" in name for name in mro_names)
        or "timed out" in exc_message
    ):
        logger.warning("Gemini API request timed out: %s", type(exc).__name__)
        return GeminiTimeoutError()

    if (
        isinstance(exc, (ConnectionError, OSError))
        or bool(
            mro_names
            & {
                "transporterror",
                "networkerror",
                "connecterror",
                "readerror",
                "writeerror",
                "closeerror",
                "proxyerror",
                "protocolerror",
                "localprotocolerror",
                "remoteprotocolerror",
                "requesterror",
            }
        )
    ):
        logger.warning("Gemini API network/transport error: %s", type(exc).__name__)
        return GeminiNetworkError()

    if "resource_exhausted" in exc_message or "quota exceeded" in exc_message:
        logger.warning("Gemini API quota error detected from exception message")
        return GeminiRateLimitError()

    logger.exception("Unexpected error while calling Gemini API")
    return GeminiClientError(
        user_message="AIとの通信中にエラーが発生しました。しばらくしてから再度お試しください。",
        status_code=502,
    )


def _log_empty_or_blocked_response(response: object) -> None:
    prompt_feedback = getattr(response, "prompt_feedback", None)
    block_reason = getattr(prompt_feedback, "block_reason", None) if prompt_feedback else None
    candidates = getattr(response, "candidates", None) or []
    finish_reason = getattr(candidates[0], "finish_reason", None) if candidates else None
    logger.warning(
        "Gemini returned unusable response: block_reason=%s finish_reason=%s",
        block_reason,
        finish_reason,
    )


def ask_gemini_structured(
    prompt: str,
    response_schema: type[T],
    *,
    system_instruction: str | None = None,
    max_output_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
) -> T:
    """
    Geminiにプロンプトを送り、Pydanticスキーマ（response_schema）に沿った
    構造化JSONレスポンスを受け取って検証済みモデルとして返す。
    """
    try:
        client = get_gemini_client()
        config_kwargs: dict[str, object] = {
            "response_mime_type": "application/json",
            "response_schema": response_schema,
            "max_output_tokens": max_output_tokens,
            "automatic_continuation": False,
        }
        if system_instruction:
            config_kwargs["system_instruction"] = system_instruction

        response = client.models.generate_content(
            model=_get_model_name(),
            contents=prompt,
            config=types.GenerateContentConfig(**config_kwargs),
        )
    except Exception as exc:
        raise _classify_exception(exc) from exc

    parsed = getattr(response, "parsed", None)
    if isinstance(parsed, response_schema):
        return parsed

    raw_text = getattr(response, "text", None)
    if not isinstance(raw_text, str) or not raw_text.strip():
        _log_empty_or_blocked_response(response)
        raise GeminiResponseFormatError()

    try:
        return response_schema.model_validate_json(raw_text)
    except (ValidationError, ValueError) as exc:
        _log_empty_or_blocked_response(response)
        logger.warning("Gemini response failed schema validation: %s", exc)
        raise GeminiResponseFormatError() from exc
