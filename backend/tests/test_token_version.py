from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from app.models import PasswordResetToken, User, UserSetting
from app.routers import auth as auth_router
from app.security import create_access_token, decode_access_token, hash_reset_token


def test_register_creates_default_user_setting_and_embeds_tv_in_jwt(client, db_session):
    """新規登録時に UserSetting が既定値で同時作成され、JWT に tv=0 が埋め込まれること"""
    res = client.post(
        "/api/auth/register",
        json={
            "name": "初期設定ユーザー",
            "email": "init-setting@example.com",
            "password": "password123",
            "password_confirm": "password123",
        },
    )
    assert res.status_code == 200, res.text
    body = res.json()
    user_id = body["user"]["user_id"]
    token = body["access_token"]

    payload = decode_access_token(token)
    assert payload is not None
    assert payload["sub"] == str(user_id)
    assert payload["tv"] == 0
    assert type(payload["tv"]) is int

    setting = db_session.query(UserSetting).filter(UserSetting.user_id == user_id).first()
    assert setting is not None
    assert setting.living_environment == "一人暮らし"
    assert setting.page_size == 20
    assert setting.theme == "light"

    # 発行された JWT で認証必須 API にアクセスできること
    tasks_res = client.get("/api/tasks", headers={"Authorization": f"Bearer {token}"})
    assert tasks_res.status_code == 200


def test_password_reset_confirm_revokes_old_tokens_immediately(
    client, db_session, register_and_login
):
    """
    - password-reset/request や失敗した confirm では token_version が変化せず既存トークンが有効
    - password-reset/confirm 成功で token_version がインクリメントされ旧トークンが即 401 失効
    - 新パスワードで再ログインした新トークン（tv=1）は有効になること
    """
    registered = register_and_login("失効テストユーザー", "revoke@example.com", "oldpass123")
    register_headers = registered["headers"]
    user_id = registered["user"]["user_id"]

    # ログインして別トークンも取得（どちらも tv=0）
    login_res = client.post(
        "/api/auth/login",
        json={"email": "revoke@example.com", "password": "oldpass123"},
    )
    assert login_res.status_code == 200
    old_login_token = login_res.json()["access_token"]
    old_login_headers = {"Authorization": f"Bearer {old_login_token}"}
    assert decode_access_token(old_login_token)["tv"] == 0

    # パスワード再設定申請（未認証エンドポイント）だけでは既存トークンは失効しないこと
    captured_tokens: list[str] = []

    def fake_send(to_email, raw_token, expire_minutes):
        captured_tokens.append(raw_token)

    with patch.object(auth_router, "send_password_reset_email", side_effect=fake_send):
        req_res = client.post(
            "/api/auth/password-reset/request",
            json={"email": "revoke@example.com"},
        )
    assert req_res.status_code == 200
    assert len(captured_tokens) == 1

    user = db_session.query(User).filter(User.id == user_id).one()
    assert user.token_version == 0
    assert client.get("/api/tasks", headers=register_headers).status_code == 200
    assert client.get("/api/tasks", headers=old_login_headers).status_code == 200

    # 無効なリセットトークンで confirm 失敗しても token_version は変わらないこと
    bad_confirm = client.post(
        "/api/auth/password-reset/confirm",
        json={
            "token": "invalid-reset-token",
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        },
    )
    assert bad_confirm.status_code == 400
    db_session.refresh(user)
    assert user.token_version == 0
    assert client.get("/api/tasks", headers=old_login_headers).status_code == 200

    # 正しいリセットトークンで confirm 成功 -> token_version が +1 され旧トークン即 401
    confirm_res = client.post(
        "/api/auth/password-reset/confirm",
        json={
            "token": captured_tokens[0],
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        },
    )
    assert confirm_res.status_code == 200

    db_session.refresh(user)
    assert user.token_version == 1

    assert client.get("/api/tasks", headers=register_headers).status_code == 401
    assert client.get("/api/tasks", headers=old_login_headers).status_code == 401

    # 新パスワードで再ログイン -> tv=1 の新トークンで認証成功すること
    relogin_res = client.post(
        "/api/auth/login",
        json={"email": "revoke@example.com", "password": "newpassword123"},
    )
    assert relogin_res.status_code == 200
    new_token = relogin_res.json()["access_token"]
    assert decode_access_token(new_token)["tv"] == 1
    assert (
        client.get("/api/tasks", headers={"Authorization": f"Bearer {new_token}"}).status_code
        == 200
    )


def test_get_current_user_rejects_missing_invalid_type_and_mismatched_tv(
    client, db_session, register_and_login
):
    """tv 欠落・None・bool・文字列・float・不一致整数および sub=bool をすべて 401 拒否すること"""
    registered = register_and_login("型検証ユーザー", "tv-type@example.com", "pass12345")
    user_id = registered["user"]["user_id"]
    assert user_id == 1  # sub=True が id==1 と誤一致しないことを検証する前提

    # token_version == 0 のユーザーに対する不正ペイロード群（tv=False は 0 と等価になり得る罠を検証）
    invalid_payloads_v0 = [
        {"sub": str(user_id)},  # tv 欠落（旧仕様トークン）
        {"sub": str(user_id), "tv": None},
        {"sub": str(user_id), "tv": False},
        {"sub": str(user_id), "tv": "0"},
        {"sub": str(user_id), "tv": 0.0},
        {"sub": str(user_id), "tv": 1},  # 不一致
        {"sub": True, "tv": 0},  # sub=True (int(True) == 1 の罠を検証)
    ]
    for payload in invalid_payloads_v0:
        token = create_access_token(payload)
        res = client.get("/api/tasks", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401, f"expected 401 for payload={payload}"

    # token_version == 1 のユーザーに対して tv=True (True == 1 の罠) と tv=0 (旧バージョン) を拒否
    user = db_session.query(User).filter(User.id == user_id).one()
    user.token_version = 1
    db_session.commit()

    invalid_payloads_v1 = [
        {"sub": str(user_id), "tv": True},
        {"sub": str(user_id), "tv": 0},
        {"sub": str(user_id), "tv": "1"},
        {"sub": str(user_id), "tv": 1.0},
    ]
    for payload in invalid_payloads_v1:
        token = create_access_token(payload)
        res = client.get("/api/tasks", headers={"Authorization": f"Bearer {token}"})
        assert res.status_code == 401, f"expected 401 for payload={payload}"

    # 正しい tv=1 のトークンは通ること
    valid_v1_token = create_access_token({"sub": str(user_id), "tv": 1})
    ok_res = client.get("/api/tasks", headers={"Authorization": f"Bearer {valid_v1_token}"})
    assert ok_res.status_code == 200


def test_password_reset_http_privacy_expired_reused_and_validation(
    client, db_session, register_and_login
):
    """HTTP統合: 未登録メール秘匿性・期限切れ/使用済み/不正トークンの同一400拒否・confirmバリデーションを検証"""
    registered = register_and_login("リセット統合太郎", "reset-http@example.com", "oldpass123")
    user_id = registered["user"]["user_id"]
    old_headers = registered["headers"]

    sent_calls: list[tuple[str, str, int]] = []

    def fake_send(to_email, raw_token, expire_minutes):
        sent_calls.append((to_email, raw_token, expire_minutes))

    with patch.object(auth_router, "send_password_reset_email", side_effect=fake_send):
        res_reg = client.post(
            "/api/auth/password-reset/request",
            json={"email": "reset-http@example.com"},
        )
        res_unreg = client.post(
            "/api/auth/password-reset/request",
            json={"email": "does-not-exist@example.com"},
        )

    assert res_reg.status_code == 200
    assert res_unreg.status_code == 200
    assert res_reg.json() == res_unreg.json()
    # 登録済みメールにのみ送信されること
    assert len(sent_calls) == 1
    assert sent_calls[0][0] == "reset-http@example.com"
    valid_raw_token = sent_calls[0][1]

    # confirm の入力バリデーション（短すぎるパスワード・確認不一致 → 422）
    assert (
        client.post(
            "/api/auth/password-reset/confirm",
            json={"token": valid_raw_token, "new_password": "short77"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/auth/password-reset/confirm",
            json={
                "token": valid_raw_token,
                "new_password": "newpassword123",
                "new_password_confirm": "mismatch123",
            },
        ).status_code
        == 422
    )

    # 期限切れトークンと不正トークンは同一 400・同一メッセージで拒否され、既存 JWT は有効維持
    expired_raw = "expired-http-reset-token"
    db_session.add(
        PasswordResetToken(
            user_id=user_id,
            token_hash=hash_reset_token(expired_raw),
            expires_at=datetime.now(timezone.utc) - timedelta(seconds=10),
        )
    )
    db_session.commit()

    res_expired = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": expired_raw, "new_password": "newpassword123"},
    )
    res_invalid = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": "completely-invalid-token", "new_password": "newpassword123"},
    )
    assert res_expired.status_code == 400
    assert res_invalid.status_code == 400
    assert res_expired.json()["detail"] == res_invalid.json()["detail"]
    assert client.get("/api/users/me", headers=old_headers).status_code == 200

    # 有効トークンで確定成功 → 旧 JWT 即 401 失効、同一トークン再利用は同一 400 で拒否
    res_ok = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": valid_raw_token, "new_password": "newpassword123"},
    )
    assert res_ok.status_code == 200
    assert client.get("/api/users/me", headers=old_headers).status_code == 401

    res_reuse = client.post(
        "/api/auth/password-reset/confirm",
        json={"token": valid_raw_token, "new_password": "anotherpass123"},
    )
    assert res_reuse.status_code == 400
    assert res_reuse.json()["detail"] == res_invalid.json()["detail"]

