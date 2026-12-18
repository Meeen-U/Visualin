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

