import io
import os
import sys
import unittest
from contextlib import redirect_stdout
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi import BackgroundTasks, HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# backend/ を import パスに追加
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("SECRET_KEY", "test-secret-key-for-unit-tests")
os.environ.setdefault("MAIL_MODE", "console")

from app.database import Base  # noqa: E402
from app.mailer import send_password_reset_email  # noqa: E402
from app.models import PasswordResetToken, User  # noqa: E402
from app.routers import auth as auth_router  # noqa: E402
from app.schemas.user import (  # noqa: E402
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    UserLogin,
)
from app.security import (  # noqa: E402
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
    hash_password,
    hash_reset_token,
    verify_password,
)


class PasswordResetFlowTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(
            autocommit=False, autoflush=False, bind=self.engine
        )
        self.db = self.SessionLocal()

        self.user = User(
            username="testuser",
            email="test@example.com",
            password_hash=hash_password("oldpass123"),
        )
        self.db.add(self.user)
        self.db.commit()
        self.db.refresh(self.user)

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def _run_background_tasks(self, background_tasks: BackgroundTasks):
        for task in background_tasks.tasks:
            task.func(*task.args, **task.kwargs)

    def test_legacy_direct_password_reset_endpoint_removed(self):
        paths = {route.path for route in auth_router.router.routes}
        self.assertNotIn("/api/auth/password-reset", paths)
        self.assertIn("/api/auth/password-reset/request", paths)
        self.assertIn("/api/auth/password-reset/confirm", paths)

    def test_default_token_expiry_is_10_minutes(self):
        self.assertEqual(PASSWORD_RESET_TOKEN_EXPIRE_MINUTES, 10)

    def test_request_returns_same_message_for_registered_and_unregistered_email(self):
        sent_calls = []

        def fake_send(to_email, raw_token, expire_minutes):
            sent_calls.append((to_email, raw_token, expire_minutes))

        with patch.object(auth_router, "send_password_reset_email", side_effect=fake_send):
            bg_registered = BackgroundTasks()
            res_registered = auth_router.request_password_reset(
                PasswordResetRequest(email="test@example.com"),
                bg_registered,
                self.db,
            )
            self._run_background_tasks(bg_registered)

            bg_unregistered = BackgroundTasks()
            res_unregistered = auth_router.request_password_reset(
                PasswordResetRequest(email="unknown@example.com"),
                bg_unregistered,
                self.db,
            )
            self._run_background_tasks(bg_unregistered)

        self.assertEqual(res_registered.message, res_unregistered.message)
        self.assertEqual(
            res_registered.message,
            auth_router.PASSWORD_RESET_REQUEST_MESSAGE,
        )
        # 登録済みメールにのみ1回送信され、未登録メールには送信されない
        self.assertEqual(len(sent_calls), 1)
        self.assertEqual(sent_calls[0][0], "test@example.com")
        self.assertEqual(sent_calls[0][2], 10)

        # DBには生トークンではなくSHA-256ハッシュが保存されていること
        raw_token = sent_calls[0][1]
        token_record = self.db.query(PasswordResetToken).one()
        self.assertNotEqual(token_record.token_hash, raw_token)
        self.assertEqual(token_record.token_hash, hash_reset_token(raw_token))
        self.assertIsNone(token_record.used_at)

    def test_confirm_reset_succeeds_once_and_rejects_reuse(self):
        captured = []

        def fake_send(to_email, raw_token, expire_minutes):
            captured.append(raw_token)

        with patch.object(auth_router, "send_password_reset_email", side_effect=fake_send):
            bg = BackgroundTasks()
            auth_router.request_password_reset(
                PasswordResetRequest(email="test@example.com"),
                bg,
                self.db,
            )
            self._run_background_tasks(bg)

        raw_token = captured[0]

        # 1回目: 有効トークンで再設定成功
        res = auth_router.confirm_password_reset(
            PasswordResetConfirmRequest(
                token=raw_token,
                new_password="newpassword123",
                new_password_confirm="newpassword123",
            ),
            self.db,
        )
        self.assertEqual(res.message, "パスワードを再設定しました")

        self.db.refresh(self.user)
        self.assertTrue(verify_password("newpassword123", self.user.password_hash))
        self.assertFalse(verify_password("oldpass123", self.user.password_hash))

        # 新パスワードでログインできること
        login_res = auth_router.login(
            UserLogin(email="test@example.com", password="newpassword123"),
            self.db,
        )
        self.assertTrue(login_res.access_token)

        # 2回目: 同じトークンの再利用は 400 で拒否
        with self.assertRaises(HTTPException) as ctx:
            auth_router.confirm_password_reset(
                PasswordResetConfirmRequest(
                    token=raw_token,
                    new_password="anotherpass123",
                    new_password_confirm="anotherpass123",
                ),
                self.db,
            )
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertEqual(ctx.exception.detail, auth_router.INVALID_RESET_TOKEN_MESSAGE)

    def test_re_request_invalidates_previous_token(self):
        captured = []

        def fake_send(to_email, raw_token, expire_minutes):
            captured.append(raw_token)

        with patch.object(auth_router, "send_password_reset_email", side_effect=fake_send):
            bg1 = BackgroundTasks()
            auth_router.request_password_reset(
                PasswordResetRequest(email="test@example.com"), bg1, self.db
            )
            self._run_background_tasks(bg1)

            bg2 = BackgroundTasks()
            auth_router.request_password_reset(
                PasswordResetRequest(email="test@example.com"), bg2, self.db
            )
            self._run_background_tasks(bg2)

        first_token, second_token = captured[0], captured[1]

        # 1回目のトークンは無効化されている
        with self.assertRaises(HTTPException) as ctx:
            auth_router.confirm_password_reset(
                PasswordResetConfirmRequest(
                    token=first_token,
                    new_password="newpassword123",
                    new_password_confirm="newpassword123",
                ),
                self.db,
            )
        self.assertEqual(ctx.exception.status_code, 400)

        # 2回目のトークンは有効
        res = auth_router.confirm_password_reset(
            PasswordResetConfirmRequest(
                token=second_token,
                new_password="newpassword123",
                new_password_confirm="newpassword123",
            ),
            self.db,
        )
        self.assertEqual(res.message, "パスワードを再設定しました")

    def test_expired_and_invalid_tokens_are_rejected_with_same_error(self):
        expired_raw = "expired-sample-token"
        self.db.add(
            PasswordResetToken(
                user_id=self.user.id,
                token_hash=hash_reset_token(expired_raw),
                expires_at=datetime.now(timezone.utc) - timedelta(seconds=1),
            )
        )
        self.db.commit()

        with self.assertRaises(HTTPException) as expired_ctx:
            auth_router.confirm_password_reset(
                PasswordResetConfirmRequest(
                    token=expired_raw,
                    new_password="newpassword123",
                    new_password_confirm="newpassword123",
                ),
                self.db,
            )

        with self.assertRaises(HTTPException) as invalid_ctx:
            auth_router.confirm_password_reset(
                PasswordResetConfirmRequest(
                    token="non-existent-token",
                    new_password="newpassword123",
                    new_password_confirm="newpassword123",
                ),
                self.db,
            )

        self.assertEqual(expired_ctx.exception.status_code, 400)
        self.assertEqual(invalid_ctx.exception.status_code, 400)
        self.assertEqual(expired_ctx.exception.detail, invalid_ctx.exception.detail)

        # パスワードは変更されていないこと
        self.db.refresh(self.user)
        self.assertTrue(verify_password("oldpass123", self.user.password_hash))

    def test_console_mailer_prints_reset_url(self):
        buf = io.StringIO()
        with patch.dict(
            os.environ,
            {"MAIL_MODE": "console", "FRONTEND_URL": "http://localhost:5173"},
        ):
            with redirect_stdout(buf):
                send_password_reset_email("test@example.com", "sample-token-123", 10)

        output = buf.getvalue()
        self.assertIn("http://localhost:5173/password-reset?token=sample-token-123", output)
        self.assertIn("10 minutes", output)


if __name__ == "__main__":
    unittest.main()
