import asyncio
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from fastapi import HTTPException
from fastapi.exceptions import RequestValidationError
from google.genai import errors as genai_errors
from google.genai import types as genai_types
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from starlette.requests import Request

# backend/ を import パスに追加
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests")

from app import gemini_client  # noqa: E402
from app.database import Base  # noqa: E402
from app.error_handlers import validation_exception_handler  # noqa: E402
from app.models import Item, ItemHistory, User  # noqa: E402
from app.rate_limit import (  # noqa: E402
    SlidingWindowRateLimiter,
    ai_global_rate_limiter,
    ai_rate_limiter,
    enforce_ai_rate_limit,
    reset_all_ai_rate_limiters,
)
from app.routers import ai as ai_router  # noqa: E402
from app.schemas.ai import (  # noqa: E402
    AI_LIVING_ENV_MAX_LENGTH,
    AI_SEASON_MAX_LENGTH,
    AI_TASK_NAME_MAX_LENGTH,
    BreakdownGeminiOutput,
    BreakdownRequest,
    PredictRequest,
    ProposeRequest,
)
from app.schemas.task import TaskCreate  # noqa: E402
from app.schemas.user import UserRegister  # noqa: E402


class FakeClock:
    def __init__(self, start: float = 1000.0):
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class FakeHttpx2TransportError(Exception):
    pass


class ReadError(FakeHttpx2TransportError):
    """httpx2.ReadError と同じく ConnectionError/OSError を継承しない例外を模擬"""


class AiStabilityAndRateLimitTest(unittest.TestCase):
    def setUp(self):
        gemini_client.reset_gemini_client()
        reset_all_ai_rate_limiters()
        self.user = User(id=1, username="tester", email="ai@example.com", password_hash="x")

    def tearDown(self):
        gemini_client.reset_gemini_client()
        reset_all_ai_rate_limiters()

    def test_backend_imports_cleanly_without_gemini_api_key(self):
        env = os.environ.copy()
        env["SECRET_KEY"] = "test-secret-key-for-unit-tests"
        env["GEMINI_API_KEY"] = ""
        check_code = (
            "from app.main import app; "
            "paths = set(app.openapi()['paths'].keys()); "
            "assert '/api/auth/login' in paths; "
            "assert '/api/tasks' in paths; "
            "assert '/api/items' in paths; "
            "assert '/api/ai/breakdown' in paths; "
            "print('BOOT_OK')"
        )
        completed = subprocess.run(
            [sys.executable, "-c", check_code],
            cwd=str(BACKEND_DIR),
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(
            completed.returncode,
            0,
            msg=f"stderr={completed.stderr}\nstdout={completed.stdout}",
        )
        self.assertIn("BOOT_OK", completed.stdout)

        # APIキー未設定やプレースホルダ時は503を返し、内部設定詳細を露出せず、レート制限枠も消費しない
        for invalid_key in ("", "your-gemini-api-key-here"):
            with patch.dict(os.environ, {"GEMINI_API_KEY": invalid_key}, clear=False):
                gemini_client.reset_gemini_client()
                with self.assertRaises(HTTPException) as ctx:
                    ai_router.breakdown_task(
                        BreakdownRequest(task_name="お風呂掃除"),
                        current_user=self.user,
                        db=MagicMock(),
                    )
                self.assertEqual(ctx.exception.status_code, 503)
                self.assertIn("AI機能", ctx.exception.detail)
                self.assertNotIn("APIキー", ctx.exception.detail)
                # 503失敗ではレート制限枠が消費されていないこと
                self.assertEqual(ai_rate_limiter.check_only(self.user.id), (True, 0))

    def test_structured_output_uses_system_instruction_and_sanitizes_for_task_create(self):
        mock_client = MagicMock()
        long_multiline_title = "排水口の\nぬめり取り\t" + ("あ" * 120)
        mock_client.models.generate_content.return_value = SimpleNamespace(
            parsed=None,
            text=json.dumps(
                {
                    "subtasks": [
                        {"title": long_multiline_title, "frequency_days": 0},
                    ]
                },
                ensure_ascii=False,
            ),
        )
        mock_db = MagicMock()

        with patch.dict(os.environ, {"GEMINI_API_KEY": "valid-test-key"}, clear=False):
            with patch.object(gemini_client, "get_gemini_client", return_value=mock_client):
                res = ai_router.breakdown_task(
                    BreakdownRequest(task_name="お風呂掃除"),
                    current_user=self.user,
                    db=mock_db,
                )

        # 外部API呼び出し前にDBセッションが解放されること
        mock_db.close.assert_called_once()

        # 生成されたサブタスクがそのまま TaskCreate のバリデーションを通ること
        self.assertEqual(len(res.subtasks), 1)
        subtask = res.subtasks[0]
        self.assertLessEqual(len(subtask.title), 100)
        self.assertEqual(subtask.frequency_days, 1)
        created = TaskCreate(title=subtask.title, frequency_days=subtask.frequency_days)
        self.assertEqual(created.title, subtask.title)

        # system_instruction / response_schema / JSON入力の検証
        _, kwargs = mock_client.models.generate_content.call_args
        self.assertEqual(json.loads(kwargs["contents"]), {"task_name": "お風呂掃除"})
        config = kwargs["config"]
        self.assertIsInstance(config, genai_types.GenerateContentConfig)
        self.assertEqual(config.response_mime_type, "application/json")
        self.assertIs(config.response_schema, BreakdownGeminiOutput)
        self.assertTrue(config.system_instruction)
        self.assertFalse(config.automatic_continuation)

    def test_malformed_or_blank_ai_response_returns_friendly_502_error(self):
        invalid_payloads = [
            '{"unexpected_key": "invalid_type"}',
            '{"subtasks": []}',
            '{"subtasks": [{"title": "   ", "frequency_days": 7}]}',
        ]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "valid-test-key"}, clear=False):
            for text_payload in invalid_payloads:
                reset_all_ai_rate_limiters()
                mock_client = MagicMock()
                mock_client.models.generate_content.return_value = SimpleNamespace(
                    parsed=None,
                    text=text_payload,
                )
                with patch.object(gemini_client, "get_gemini_client", return_value=mock_client):
                    with self.assertRaises(HTTPException) as ctx:
                        ai_router.breakdown_task(
                            BreakdownRequest(task_name="キッチン掃除"),
                            current_user=self.user,
                            db=MagicMock(),
                        )
                self.assertEqual(ctx.exception.status_code, 502)
                self.assertIn("正しく読み取れませんでした", ctx.exception.detail)
                self.assertNotIn("ValidationError", ctx.exception.detail)

    def test_error_mapping_for_429_timeout_httpx2_network_and_invalid_key(self):
        cases = [
            (
                genai_errors.APIError(
                    429,
                    {"error": {"message": "Quota exceeded", "status": "RESOURCE_EXHAUSTED"}},
                ),
                429,
                "利用上限",
            ),
            (
                genai_errors.APIError(
                    400,
                    {"error": {"message": "API key not valid. Please pass a valid API key.", "status": "INVALID_ARGUMENT"}},
                ),
                503,
                "一時的に利用できません",
            ),
            (TimeoutError("read timed out"), 504, "タイムアウト"),
            (ReadError("peer closed connection without sending complete message body"), 502, "接続に失敗"),
        ]

        with patch.dict(os.environ, {"GEMINI_API_KEY": "valid-test-key"}, clear=False):
            for raw_exc, expected_status, expected_keyword in cases:
                reset_all_ai_rate_limiters()
                mock_client = MagicMock()
                mock_client.models.generate_content.side_effect = raw_exc

                with patch.object(gemini_client, "get_gemini_client", return_value=mock_client):
                    with self.assertRaises(HTTPException) as ctx:
                        ai_router.breakdown_task(
                            BreakdownRequest(task_name="洗濯"),
                            current_user=self.user,
                            db=MagicMock(),
                        )

                self.assertEqual(ctx.exception.status_code, expected_status)
                self.assertIn(expected_keyword, ctx.exception.detail)
                self.assertNotIn("Quota exceeded", ctx.exception.detail)
                self.assertNotIn("API key not valid", ctx.exception.detail)
                self.assertNotIn("peer closed", ctx.exception.detail)

    def test_predict_404_and_400_do_not_consume_ai_rate_limit(self):
        engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=engine)
        SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
        db = SessionLocal()
        try:
            user = User(username="u", email="u@example.com", password_hash="h")
            db.add(user)
            db.commit()
            db.refresh(user)

            # 1. 存在しないアイテム -> 404（レート制限は未消費）
            with self.assertRaises(HTTPException) as ctx_404:
                ai_router.predict_purchase_timing(
                    PredictRequest(item_id=999),
                    current_user=user,
                    db=db,
                )
            self.assertEqual(ctx_404.exception.status_code, 404)
            self.assertEqual(ai_rate_limiter.check_only(user.id), (True, 0))

            # 2. 履歴1件のみのアイテム -> 400（レート制限は未消費）
            item = Item(
                user_id=user.id,
                name="洗剤",
                current_stock=2,
                alert_threshold=1,
                purchase_cycle=None,
            )
            db.add(item)
            db.commit()
            db.refresh(item)
            db.add(
                ItemHistory(
                    item_id=item.id,
                    action_type="consume",
                    quantity_changed=-1,
                )
            )
            db.commit()

            with self.assertRaises(HTTPException) as ctx_400:
                ai_router.predict_purchase_timing(
                    PredictRequest(item_id=item.id),
                    current_user=user,
                    db=db,
                )
            self.assertEqual(ctx_400.exception.status_code, 400)
            self.assertEqual(ai_rate_limiter.check_only(user.id), (True, 0))
        finally:
            db.close()
            engine.dispose()

    def test_input_length_limits_reject_oversized_text(self):
        ok_req = BreakdownRequest(task_name="あ" * AI_TASK_NAME_MAX_LENGTH)
        self.assertEqual(len(ok_req.task_name), AI_TASK_NAME_MAX_LENGTH)

        with self.assertRaises(ValidationError):
            BreakdownRequest(task_name="あ" * (AI_TASK_NAME_MAX_LENGTH + 1))

        with self.assertRaises(ValidationError):
            ProposeRequest(
                season="春" * (AI_SEASON_MAX_LENGTH + 1),
                living_environment="一人暮らし",
            )

        with self.assertRaises(ValidationError):
            ProposeRequest(
                season="春",
                living_environment="あ" * (AI_LIVING_ENV_MAX_LENGTH + 1),
            )

    def test_rate_limiter_blocks_rapid_calls_window_burst_and_evicts_keys(self):
        clock = FakeClock()
        limiter = SlidingWindowRateLimiter(
            min_interval_seconds=3.0,
            window_seconds=60.0,
            max_requests=3,
            max_keys=3,
            clock=clock,
        )

        allowed, _ = limiter.check_and_record(user_id := 1)
        self.assertTrue(allowed)

        # 1秒後の連打は拒否
        clock.advance(1.0)
        allowed, retry_after = limiter.check_and_record(user_id)
        self.assertFalse(allowed)
        self.assertEqual(retry_after, 2)

        # 別ユーザーは影響を受けない＆max_keys上限を超えないこと
        for uid in (2, 3, 4, 5):
            self.assertEqual(limiter.check_and_record(uid), (True, 0))
        self.assertLessEqual(len(limiter._history), 3)

        # user_id=1 はエビクトされたので再記録から3回まで許可、4回目は拒否
        clock.advance(5.0)
        self.assertEqual(limiter.check_and_record(user_id), (True, 0))
        clock.advance(3.0)
        self.assertEqual(limiter.check_and_record(user_id), (True, 0))
        clock.advance(3.0)
        self.assertEqual(limiter.check_and_record(user_id), (True, 0))
        clock.advance(3.0)
        allowed, retry_after = limiter.check_and_record(user_id)
        self.assertFalse(allowed)
        self.assertGreater(retry_after, 0)

        clock.advance(60.0)
        self.assertEqual(limiter.check_and_record(user_id), (True, 0))

    def test_enforce_ai_rate_limit_checks_user_and_global_limits(self):
        enforce_ai_rate_limit(self.user)
        with self.assertRaises(HTTPException) as ctx:
            enforce_ai_rate_limit(self.user)
        self.assertEqual(ctx.exception.status_code, 429)
        self.assertIn("Retry-After", ctx.exception.headers)

        # グローバル上限に達している場合、新規ユーザーの枠を無駄に消費せず429を返す
        reset_all_ai_rate_limiters()
        with patch.object(ai_global_rate_limiter, "check_only", return_value=(False, 12)):
            other_user = User(id=99, username="u2", email="u2@example.com", password_hash="x")
            with self.assertRaises(HTTPException) as global_ctx:
                enforce_ai_rate_limit(other_user)
            self.assertEqual(global_ctx.exception.status_code, 429)
            self.assertEqual(global_ctx.exception.headers["Retry-After"], "12")
            self.assertEqual(ai_rate_limiter.check_only(other_user.id), (True, 0))

    def test_validation_error_handler_strips_sensitive_raw_input(self):
        secret_pw = "MySuperSecretPass123"
        try:
            UserRegister(
                name="tester",
                email="tester@example.com",
                password=secret_pw,
                password_confirm="DifferentPass123",
            )
            self.fail("Expected ValidationError")
        except ValidationError as ve:
            req_exc = RequestValidationError(ve.errors())

        scope = {"type": "http", "method": "POST", "path": "/api/auth/register", "headers": []}
        request = Request(scope)
        response = asyncio.run(validation_exception_handler(request, req_exc))
        body_text = response.body.decode("utf-8")

        self.assertEqual(response.status_code, 422)
        self.assertNotIn(secret_pw, body_text)
        self.assertIn("パスワードが一致しません", body_text)


if __name__ == "__main__":
    unittest.main()
