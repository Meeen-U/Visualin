from datetime import datetime, timedelta, timezone

from app.models import (
    Item,
    ItemHistory,
    PasswordResetToken,
    Task,
    TaskHistory,
    User,
    UserSetting,
)
from app.security import create_access_token, decode_access_token, hash_password, hash_reset_token


def test_get_me_returns_profile_and_settings_and_auto_creates_missing_settings(
    client, db_session, register_and_login
):
    """GET /api/users/me: 通常取得・未認証401・既存ユーザーの未作成設定自動生成を検証"""
    # 未認証は 401
    unauth = client.get("/api/users/me")
    assert unauth.status_code == 401

    # 新規登録ユーザーは既定設定が返ること
    user_a = register_and_login("プロフィール太郎", "profile-a@example.com")
    res = client.get("/api/users/me", headers=user_a["headers"])
    assert res.status_code == 200
    assert res.json() == {
        "user_id": user_a["user"]["user_id"],
        "name": "プロフィール太郎",
        "email": "profile-a@example.com",
        "settings": {
            "living_environment": "一人暮らし",
            "page_size": 20,
            "theme": "light",
        },
    }

    # 設定レコードを持たない既存ユーザーでも自動生成・永続化して返すこと
    legacy_user = User(
        username="レガシー花子",
        email="legacy-me@example.com",
        password_hash=hash_password("pass12345"),
    )
    db_session.add(legacy_user)
    db_session.commit()
    db_session.refresh(legacy_user)
    assert db_session.query(UserSetting).filter(UserSetting.user_id == legacy_user.id).first() is None

    legacy_token = create_access_token({"sub": str(legacy_user.id), "tv": legacy_user.token_version})
    legacy_res = client.get("/api/users/me", headers={"Authorization": f"Bearer {legacy_token}"})
    assert legacy_res.status_code == 200
    assert legacy_res.json() == {
        "user_id": legacy_user.id,
        "name": "レガシー花子",
        "email": "legacy-me@example.com",
        "settings": {
            "living_environment": "一人暮らし",
            "page_size": 20,
            "theme": "light",
        },
    }
    saved = db_session.query(UserSetting).filter(UserSetting.user_id == legacy_user.id).first()
    assert saved is not None


def test_patch_me_updates_profile_validates_duplicate_email_and_labels(
    client, register_and_login
):
    """PATCH /api/users/me: 名前・メール更新、自身同一メール許容、他者重複400、日本語422ラベルを検証"""
    user_a = register_and_login("更新前太郎", "update-a@example.com")
    register_and_login("他ユーザー", "other-b@example.com")

    # 名前のみ更新
    res_name = client.patch(
        "/api/users/me",
        headers=user_a["headers"],
        json={"name": "更新後太郎"},
    )
    assert res_name.status_code == 200
    assert res_name.json()["name"] == "更新後太郎"
    assert res_name.json()["email"] == "update-a@example.com"

    # 自身の同一メール送信は許可されること
    res_same = client.patch(
        "/api/users/me",
        headers=user_a["headers"],
        json={"email": "update-a@example.com"},
    )
    assert res_same.status_code == 200
    assert res_same.json()["email"] == "update-a@example.com"

    # 新しい未使用メール＋名前を同時更新できること
    res_both = client.patch(
        "/api/users/me",
        headers=user_a["headers"],
        json={"name": "最終太郎", "email": "updated-a@example.com"},
    )
    assert res_both.status_code == 200
    assert res_both.json()["name"] == "最終太郎"
    assert res_both.json()["email"] == "updated-a@example.com"

    # 他ユーザー登録済みメールへの変更は 400
    res_dup = client.patch(
        "/api/users/me",
        headers=user_a["headers"],
        json={"email": "other-b@example.com"},
    )
    assert res_dup.status_code == 400
    assert res_dup.json()["detail"] == "このメールアドレスは既に登録されています"

    # 明示 null・空文字は 422、エラーメッセージが「消耗品の名前」ではなく「ユーザー名」になること
    res_null = client.patch(
        "/api/users/me",
        headers=user_a["headers"],
        json={"name": None},
    )
    assert res_null.status_code == 422
    assert "ユーザー名" in res_null.json()["detail"]
    assert "消耗品" not in res_null.json()["detail"]

    res_blank = client.patch(
        "/api/users/me",
        headers=user_a["headers"],
        json={"name": "   "},
    )
    assert res_blank.status_code == 422
    assert "ユーザー名" in res_blank.json()["detail"]

    # 空オブジェクト送信は現状維持で 200
    res_empty = client.patch("/api/users/me", headers=user_a["headers"], json={})
    assert res_empty.status_code == 200
    assert res_empty.json()["name"] == "最終太郎"


def test_put_me_password_changes_password_revokes_old_tokens_and_invalidates_reset_tokens(
    client, db_session, register_and_login
):
    """PUT /api/users/me/password: 現パスワード誤り400、確認不一致422、変更後旧JWT失効＆新JWT有効＆リセットトークン無効化"""
    user_a = register_and_login("パス変更太郎", "pw-change@example.com", "oldpass123")
    old_headers = user_a["headers"]
    user_id = user_a["user"]["user_id"]

    # 未使用のパスワードリセットトークンを事前に1件仕込んでおく
    raw_reset = "unused-reset-before-pw-change"
    db_session.add(
        PasswordResetToken(
            user_id=user_id,
            token_hash=hash_reset_token(raw_reset),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
    )
    db_session.commit()

    # 現在のパスワード誤りは 401 ではなく 400 を返すこと（フロントの自動ログアウト誤発火防止）
    wrong_pw = client.put(
        "/api/users/me/password",
        headers=old_headers,
        json={
            "current_password": "wrongpass999",
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        },
    )
    assert wrong_pw.status_code == 400
    assert wrong_pw.json()["detail"] == "現在のパスワードが正しくありません"

    # 確認用パスワード不一致は 422
    mismatch = client.put(
        "/api/users/me/password",
        headers=old_headers,
        json={
            "current_password": "oldpass123",
            "new_password": "newpassword123",
            "new_password_confirm": "different123",
        },
    )
    assert mismatch.status_code == 422
    assert "一致しません" in mismatch.json()["detail"]

    # current_password 未指定は 422（「現在のパスワード」ラベルが使われること）
    missing_cur = client.put(
        "/api/users/me/password",
        headers=old_headers,
        json={"new_password": "newpassword123"},
    )
    assert missing_cur.status_code == 422
    assert "現在のパスワード" in missing_cur.json()["detail"]

    # 正常変更：新 access_token (tv=1) が返却され、旧トークンは即 401 失効すること
    ok = client.put(
        "/api/users/me/password",
        headers=old_headers,
        json={
            "current_password": "oldpass123",
            "new_password": "newpassword123",
            "new_password_confirm": "newpassword123",
        },
    )
    assert ok.status_code == 200
    body = ok.json()
    assert body["message"] == "パスワードを変更しました"
    assert body["token_type"] == "bearer"
    new_token = body["access_token"]
    assert decode_access_token(new_token)["tv"] == 1

    # 旧トークンは即 401
    assert client.get("/api/users/me", headers=old_headers).status_code == 401

    # 新トークンは即 200
    assert (
        client.get("/api/users/me", headers={"Authorization": f"Bearer {new_token}"}).status_code
        == 200
    )

    # 残存未使用リセットトークンも無効化されていること
    reset_record = (
        db_session.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == hash_reset_token(raw_reset))
        .one()
    )
    assert reset_record.used_at is not None

    # 旧パスワードログイン不可・新パスワードログイン可能
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "pw-change@example.com", "password": "oldpass123"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "pw-change@example.com", "password": "newpassword123"},
        ).status_code
        == 200
    )


def test_delete_me_cascades_all_six_child_tables_and_preserves_other_users(
    client, db_session, register_and_login
):
    """DELETE /api/users/me: 現パスワード誤り400、正常退会で全6子テーブル削除＆他ユーザー無傷＆旧JWT401"""
    victim = register_and_login("退会ユーザー", "delete-me@example.com", "deletepass123")
    survivor = register_and_login("残存ユーザー", "survivor@example.com", "keeppass123")
    victim_id = victim["user"]["user_id"]
    survivor_id = survivor["user"]["user_id"]

    # 退会対象ユーザーと残存ユーザー双方に全6子テーブル分のデータを作成
    for u in (victim, survivor):
        t_res = client.post(
            "/api/tasks",
            headers=u["headers"],
            json={"title": "掃除", "frequency_days": 7},
        )
        assert t_res.status_code == 200
        task_id = t_res.json()["task"]["task_id"]
        assert client.post(f"/api/tasks/{task_id}/complete", headers=u["headers"]).status_code == 200

        i_res = client.post(
            "/api/items",
            headers=u["headers"],
            json={"name": "洗剤", "current_stock": 5, "alert_threshold": 1},
        )
        assert i_res.status_code == 200
        item_id = i_res.json()["item"]["item_id"]
        assert (
            client.post(
                f"/api/items/{item_id}/consume",
                headers=u["headers"],
                json={"quantity": 1},
            ).status_code
            == 200
        )

        uid = u["user"]["user_id"]
        db_session.add(
            PasswordResetToken(
                user_id=uid,
                token_hash=hash_reset_token(f"reset-token-{uid}"),
                expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
            )
        )
    db_session.commit()

    # 現パスワード誤りは 400（アカウントは削除されない）
    wrong_del = client.request(
        "DELETE",
        "/api/users/me",
        headers=victim["headers"],
        json={"current_password": "wrongpassword"},
    )
    assert wrong_del.status_code == 400
    assert wrong_del.json()["detail"] == "現在のパスワードが正しくありません"
    assert db_session.query(User).filter(User.id == victim_id).first() is not None

    # 正しいパスワードで退会成功
    ok_del = client.request(
        "DELETE",
        "/api/users/me",
        headers=victim["headers"],
        json={"current_password": "deletepass123"},
    )
    assert ok_del.status_code == 200
    assert ok_del.json() == {"message": "アカウントを削除しました"}

    # 対象ユーザー本体および全6子テーブルのデータが完全削除されていること
    assert db_session.query(User).filter(User.id == victim_id).first() is None
    assert db_session.query(UserSetting).filter(UserSetting.user_id == victim_id).count() == 0
    assert db_session.query(Task).filter(Task.user_id == victim_id).count() == 0
    assert db_session.query(Item).filter(Item.user_id == victim_id).count() == 0
    assert (
        db_session.query(PasswordResetToken)
        .filter(PasswordResetToken.user_id == victim_id)
        .count()
        == 0
    )

    # 残存ユーザーおよびその全6子テーブルのデータが無傷であること
    assert db_session.query(User).filter(User.id == survivor_id).first() is not None
    assert db_session.query(UserSetting).filter(UserSetting.user_id == survivor_id).count() == 1
    assert db_session.query(Task).filter(Task.user_id == survivor_id).count() == 1
    assert db_session.query(TaskHistory).count() == 1
    assert db_session.query(Item).filter(Item.user_id == survivor_id).count() == 1
    assert db_session.query(ItemHistory).count() == 1
    assert (
        db_session.query(PasswordResetToken)
        .filter(PasswordResetToken.user_id == survivor_id)
        .count()
        == 1
    )

    # 退会済みユーザーの旧 JWT は 401 になること
    assert client.get("/api/users/me", headers=victim["headers"]).status_code == 401
    # 残存ユーザーは引き続き正常動作すること
    assert client.get("/api/users/me", headers=survivor["headers"]).status_code == 200


def test_patch_me_settings_partial_update_and_legacy_auto_create(
    client, db_session, register_and_login
):
    """PATCH /api/users/me/settings: 部分更新・全許可値・空オブジェクト維持・未作成設定自動生成を検証"""
    # 未認証は 401
    assert client.patch("/api/users/me/settings", json={"theme": "dark"}).status_code == 401

    user_a = register_and_login("設定変更太郎", "settings-patch@example.com")

    # 単一項目更新（living_environment のみ）→ page_size / theme は既定値維持
    r1 = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"living_environment": "ファミリー世帯"},
    )
    assert r1.status_code == 200
    assert r1.json() == {
        "living_environment": "ファミリー世帯",
        "page_size": 20,
        "theme": "light",
    }

    # 単一項目更新（page_size のみ）→ 他項目維持
    r2 = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"page_size": 50},
    )
    assert r2.status_code == 200
    assert r2.json() == {
        "living_environment": "ファミリー世帯",
        "page_size": 50,
        "theme": "light",
    }

    # 単一項目更新（theme のみ）→ 他項目維持
    r3 = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"theme": "dark"},
    )
    assert r3.status_code == 200
    assert r3.json() == {
        "living_environment": "ファミリー世帯",
        "page_size": 50,
        "theme": "dark",
    }

    # GET /api/users/me にも反映されていること
    me_res = client.get("/api/users/me", headers=user_a["headers"])
    assert me_res.status_code == 200
    assert me_res.json()["settings"] == {
        "living_environment": "ファミリー世帯",
        "page_size": 50,
        "theme": "dark",
    }

    # 複数項目同時更新（ペットあり / 10 / light）
    r4 = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"living_environment": "ペットあり", "page_size": 10, "theme": "light"},
    )
    assert r4.status_code == 200
    assert r4.json() == {
        "living_environment": "ペットあり",
        "page_size": 10,
        "theme": "light",
    }

    # 空オブジェクト送信は現状維持で 200
    r_empty = client.patch("/api/users/me/settings", headers=user_a["headers"], json={})
    assert r_empty.status_code == 200
    assert r_empty.json() == {
        "living_environment": "ペットあり",
        "page_size": 10,
        "theme": "light",
    }

    # 設定未作成の既存ユーザーに対しても安全に自動作成して更新できること
    legacy_user = User(
        username="設定未作成ユーザー",
        email="legacy-settings@example.com",
        password_hash=hash_password("pass12345"),
    )
    db_session.add(legacy_user)
    db_session.commit()
    db_session.refresh(legacy_user)
    legacy_token = create_access_token(
        {"sub": str(legacy_user.id), "tv": legacy_user.token_version}
    )

    r_legacy = client.patch(
        "/api/users/me/settings",
        headers={"Authorization": f"Bearer {legacy_token}"},
        json={"theme": "dark"},
    )
    assert r_legacy.status_code == 200
    assert r_legacy.json() == {
        "living_environment": "一人暮らし",
        "page_size": 20,
        "theme": "dark",
    }


def test_patch_me_settings_validation_and_japanese_error_messages(
    client, register_and_login
):
    """PATCH /api/users/me/settings: 明示null・許可値外・不正型を422拒否し日本語メッセージを返すこと"""
    user_a = register_and_login("設定検証太郎", "settings-val@example.com")

    # 明示 null は各フィールドとも 422
    for field, expected_label in [
        ("living_environment", "住環境"),
        ("page_size", "表示件数"),
        ("theme", "テーマ"),
    ]:
        res = client.patch(
            "/api/users/me/settings",
            headers=user_a["headers"],
            json={field: None},
        )
        assert res.status_code == 422, f"{field}=None should be 422"
        assert expected_label in res.json()["detail"]

    # 許可値外は 422 ＋ 日本語ラベルと許可値案内を含むこと
    res_env = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"living_environment": "シェアハウス"},
    )
    assert res_env.status_code == 422
    assert "住環境" in res_env.json()["detail"]
    assert "一人暮らし" in res_env.json()["detail"]

    res_size = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"page_size": 15},
    )
    assert res_size.status_code == 422
    assert "表示件数" in res_size.json()["detail"]
    assert "10 / 20 / 50" in res_size.json()["detail"]

    res_theme = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"theme": "sepia"},
    )
    assert res_theme.status_code == 422
    assert "テーマ" in res_theme.json()["detail"]
    assert "light / dark" in res_theme.json()["detail"]

    # 不正型（bool・文字列数値・浮動小数・前後空白付き・非文字列）もすべて 422
    invalid_payloads = [
        {"page_size": True},
        {"page_size": False},
        {"page_size": "20"},
        {"page_size": 20.0},
        {"living_environment": " 一人暮らし "},
        {"living_environment": 123},
        {"theme": 123},
        {"theme": ["dark"]},
    ]
    for payload in invalid_payloads:
        res = client.patch(
            "/api/users/me/settings",
            headers=user_a["headers"],
            json=payload,
        )
        assert res.status_code == 422, f"payload={payload} should be 422"

    # 有効項目と不正項目を混在送信した場合は 422 となり、有効項目も部分反映されないこと
    mixed_res = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"theme": "dark", "page_size": 99},
    )
    assert mixed_res.status_code == 422
    me_after_mixed = client.get("/api/users/me", headers=user_a["headers"])
    assert me_after_mixed.status_code == 200
    assert me_after_mixed.json()["settings"]["theme"] == "light"
    assert me_after_mixed.json()["settings"]["page_size"] == 20


def test_users_endpoints_require_authentication_and_cors_allows_patch(client):
    """全 /api/users/me* エンドポイントの未認証401と CORS PATCH 許可プリフライトを検証"""
    assert client.get("/api/users/me").status_code == 401
    assert client.patch("/api/users/me", json={"name": "無認証"}).status_code == 401
    assert (
        client.put(
            "/api/users/me/password",
            json={"current_password": "a", "new_password": "newpassword123"},
        ).status_code
        == 401
    )
    assert (
        client.request("DELETE", "/api/users/me", json={"current_password": "a"}).status_code
        == 401
    )
    assert client.patch("/api/users/me/settings", json={"theme": "dark"}).status_code == 401

    preflight = client.options(
        "/api/users/me",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "PATCH",
        },
    )
    assert preflight.status_code == 200
    allow_methods = preflight.headers.get("access-control-allow-methods", "")
    assert "PATCH" in allow_methods


def test_patch_me_edge_cases_boundaries_invalid_emails_and_relogin(
    client, register_and_login
):
    """PATCH /api/users/me: 文字数境界(50/51)・制御文字・不正メール・email=null・メール変更後再ログインを検証"""
    user = register_and_login("境界テスト", "boundary-old@example.com", "pass12345")

    # ユーザー名 50文字は成功、51文字・空文字・改行入りは 422
    name_50 = "あ" * 50
    ok_50 = client.patch("/api/users/me", headers=user["headers"], json={"name": name_50})
    assert ok_50.status_code == 200
    assert ok_50.json()["name"] == name_50

    for invalid_name in ["", "あ" * 51, "改行\nあり", "タブ\tあり"]:
        res = client.patch("/api/users/me", headers=user["headers"], json={"name": invalid_name})
        assert res.status_code == 422, f"name={invalid_name!r} should be 422"
        assert "ユーザー名" in res.json()["detail"]

    # メール null・空文字・形式不正はすべて 422
    for invalid_email in [None, "", "   ", "no-at-sign.com", "a@nodomain", "a b@example.com"]:
        res = client.patch(
            "/api/users/me",
            headers=user["headers"],
            json={"email": invalid_email},
        )
        assert res.status_code == 422, f"email={invalid_email!r} should be 422"

    # メール変更後も既存 JWT は失効せず有効維持、旧メールログイン不可・新メールログイン可能
    changed = client.patch(
        "/api/users/me",
        headers=user["headers"],
        json={"email": "boundary-new@example.com"},
    )
    assert changed.status_code == 200
    assert client.get("/api/users/me", headers=user["headers"]).status_code == 200

    assert (
        client.post(
            "/api/auth/login",
            json={"email": "boundary-old@example.com", "password": "pass12345"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "boundary-new@example.com", "password": "pass12345"},
        ).status_code
        == 200
    )


def test_put_me_password_edge_cases_and_multi_session_revocation(
    client, db_session, register_and_login
):
    """PUT /api/users/me/password: 文字数/バイト数境界・失敗時非破壊・confirm省略・複数セッション同時失効を検証"""
    user = register_and_login("多端末ユーザー", "multi-dev@example.com", "initpass123")
    device1_headers = user["headers"]
    user_id = user["user"]["user_id"]

    # 別端末ログインで2つ目のトークンを発行
    login_res = client.post(
        "/api/auth/login",
        json={"email": "multi-dev@example.com", "password": "initpass123"},
    )
    assert login_res.status_code == 200
    device2_headers = {"Authorization": f"Bearer {login_res.json()['access_token']}"}

    # 未使用リセットトークンを仕込む（失敗時に誤って無効化されないことを確認するため）
    raw_reset = "preserve-on-failed-pw-change"
    db_session.add(
        PasswordResetToken(
            user_id=user_id,
            token_hash=hash_reset_token(raw_reset),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
    )
    db_session.commit()

    # 1) new_password 7文字・73バイト超・current_password 空文字は 422
    for payload in [
        {"current_password": "initpass123", "new_password": "short77"},
        {"current_password": "initpass123", "new_password": "a" * 73},
        {"current_password": "", "new_password": "validpass123"},
    ]:
        res = client.put("/api/users/me/password", headers=device1_headers, json=payload)
        assert res.status_code == 422, f"payload={payload} should be 422"

    # 2) current_password 73バイト超は bcrypt 例外(500)にならず 400 で拒否
    long_cur_res = client.put(
        "/api/users/me/password",
        headers=device1_headers,
        json={"current_password": "x" * 73, "new_password": "validpass123"},
    )
    assert long_cur_res.status_code == 400
    assert long_cur_res.json()["detail"] == "現在のパスワードが正しくありません"

    # 失敗後、token_version・既存両セッション・未使用リセットトークンがすべて無傷であること
    db_user = db_session.query(User).filter(User.id == user_id).one()
    assert db_user.token_version == 0
    assert client.get("/api/users/me", headers=device1_headers).status_code == 200
    assert client.get("/api/users/me", headers=device2_headers).status_code == 200
    reset_rec = (
        db_session.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == hash_reset_token(raw_reset))
        .one()
    )
    assert reset_rec.used_at is None

    # 3) new_password_confirm 省略でも正常変更でき、device1/device2 双方の旧トークンが即 401 失効
    changed = client.put(
        "/api/users/me/password",
        headers=device1_headers,
        json={"current_password": "initpass123", "new_password": "updatedpass123"},
    )
    assert changed.status_code == 200
    new_headers = {"Authorization": f"Bearer {changed.json()['access_token']}"}

    assert client.get("/api/users/me", headers=device1_headers).status_code == 401
    assert client.get("/api/users/me", headers=device2_headers).status_code == 401
    assert client.get("/api/users/me", headers=new_headers).status_code == 200


def test_patch_me_settings_persists_across_relogin_and_isolates_users(
    client, register_and_login
):
    """PATCH /api/users/me/settings: 再ログイン後の永続化および他ユーザー設定の独立性を検証"""
    user_a = register_and_login("設定A", "persist-a@example.com", "pass12345")
    user_b = register_and_login("設定B", "persist-b@example.com", "pass12345")

    upd = client.patch(
        "/api/users/me/settings",
        headers=user_a["headers"],
        json={"living_environment": "ペットあり", "page_size": 50, "theme": "dark"},
    )
    assert upd.status_code == 200

    # ユーザーA が再ログインして取得した新トークンでも更新設定が永続化されていること
    relogin = client.post(
        "/api/auth/login",
        json={"email": "persist-a@example.com", "password": "pass12345"},
    )
    assert relogin.status_code == 200
    relogin_headers = {"Authorization": f"Bearer {relogin.json()['access_token']}"}
    me_a = client.get("/api/users/me", headers=relogin_headers)
    assert me_a.status_code == 200
    assert me_a.json()["settings"] == {
        "living_environment": "ペットあり",
        "page_size": 50,
        "theme": "dark",
    }

    # ユーザーB の設定は既定値のまま影響を受けないこと
    me_b = client.get("/api/users/me", headers=user_b["headers"])
    assert me_b.status_code == 200
    assert me_b.json()["settings"] == {
        "living_environment": "一人暮らし",
        "page_size": 20,
        "theme": "light",
    }


def test_delete_me_edge_cases_validation_relogin_reregister_and_zero_children(
    client, db_session, register_and_login
):
    """DELETE /api/users/me: 入力422・退会後ログイン不可＆同一メール再登録可・子データ0件ユーザーの退会を検証"""
    user = register_and_login("退会エッジ", "re-register@example.com", "deletepass123")
    user_id = user["user"]["user_id"]

    # current_password 欠落・空文字は 422 で削除されないこと
    for payload in [{}, {"current_password": ""}]:
        res = client.request("DELETE", "/api/users/me", headers=user["headers"], json=payload)
        assert res.status_code == 422
    assert db_session.query(User).filter(User.id == user_id).first() is not None

    # 正常退会
    ok = client.request(
        "DELETE",
        "/api/users/me",
        headers=user["headers"],
        json={"current_password": "deletepass123"},
    )
    assert ok.status_code == 200

    # 退会後は旧認証情報でログイン不可 (401)
    assert (
        client.post(
            "/api/auth/login",
            json={"email": "re-register@example.com", "password": "deletepass123"},
        ).status_code
        == 401
    )

    # DB に残骸がないため同一メールアドレスで新規再登録できること
    rereg = client.post(
        "/api/auth/register",
        json={
            "name": "再登録ユーザー",
            "email": "re-register@example.com",
            "password": "newpass12345",
            "password_confirm": "newpass12345",
        },
    )
    assert rereg.status_code == 200

    # 子データ0件（UserSetting すら未作成のレガシーユーザー）でもエラーなく退会できること
    bare_user = User(
        username="子なしレガシー",
        email="bare-legacy@example.com",
        password_hash=hash_password("barepass123"),
    )
    db_session.add(bare_user)
    db_session.commit()
    db_session.refresh(bare_user)
    bare_token = create_access_token({"sub": str(bare_user.id), "tv": bare_user.token_version})

    bare_del = client.request(
        "DELETE",
        "/api/users/me",
        headers={"Authorization": f"Bearer {bare_token}"},
        json={"current_password": "barepass123"},
    )
    assert bare_del.status_code == 200
    assert db_session.query(User).filter(User.id == bare_user.id).first() is None


