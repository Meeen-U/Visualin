from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.database import enable_sqlite_foreign_keys
from app.models.task import TaskHistory
from app.models.item import ItemHistory
from app.time_utils import jst_today


# =========================================================================
# 1. Alembic マイグレーション & SQLite 外部キー制約
# =========================================================================


def test_alembic_upgrade_head_creates_all_tables_on_empty_db(tmp_path: Path):
    db_file = tmp_path / "empty_migrated.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))

    with patch.dict("os.environ", {"DATABASE_URL": db_url}, clear=False):
        command.upgrade(alembic_cfg, "head")

    engine = create_engine(db_url)
    try:
        table_names = set(inspect(engine).get_table_names())
        expected_tables = {
            "users",
            "tasks",
            "task_histories",
            "items",
            "item_histories",
            "password_reset_tokens",
            "alembic_version",
        }
        assert expected_tables.issubset(table_names)
    finally:
        engine.dispose()


def test_sqlite_foreign_key_constraint_is_enforced(db_session):
    pragma_row = db_session.execute(text("PRAGMA foreign_keys")).fetchone()
    assert pragma_row is not None and pragma_row[0] == 1

    # 存在しない user_id を指定した挿入が外部キー制約で拒否されること
    import pytest
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "INSERT INTO tasks (user_id, title, frequency_days) "
                "VALUES (99999, '不正タスク', 7)"
            )
        )
        db_session.commit()
    db_session.rollback()


# =========================================================================
# 2. 認証 API（登録・ログイン・未認証拒否・重複登録）
# =========================================================================


def test_auth_register_login_and_unauthorized_access(client):
    # 未認証で保護エンドポイントへアクセスすると 401
    unauth_res = client.get("/api/tasks")
    assert unauth_res.status_code == 401

    # 新規登録
    reg_res = client.post(
        "/api/auth/register",
        json={
            "name": "テスト太郎",
            "email": "taro@example.com",
            "password": "password123",
            "password_confirm": "password123",
        },
    )
    assert reg_res.status_code == 200
    reg_data = reg_res.json()
    assert reg_data["user"]["email"] == "taro@example.com"
    assert reg_data["access_token"]

    # 同一メールアドレスの重複登録は 400
    dup_res = client.post(
        "/api/auth/register",
        json={
            "name": "別名",
            "email": "taro@example.com",
            "password": "password123",
            "password_confirm": "password123",
        },
    )
    assert dup_res.status_code == 400

    # 誤ったパスワードでのログインは 401
    bad_login = client.post(
        "/api/auth/login",
        json={"email": "taro@example.com", "password": "wrongpassword"},
    )
    assert bad_login.status_code == 401

    # 正しいログインは 200
    ok_login = client.post(
        "/api/auth/login",
        json={"email": "taro@example.com", "password": "password123"},
    )
    assert ok_login.status_code == 200
    assert ok_login.json()["access_token"]


# =========================================================================
# 3. タスク CRUD・完了時次回予定日計算・他ユーザーアクセス拒否
# =========================================================================


def test_task_crud_complete_calculation_and_ownership_isolation(
    client, db_session, register_and_login
):
    user_a = register_and_login("ユーザーA", "user_a@example.com")
    user_b = register_and_login("ユーザーB", "user_b@example.com")

    # 作成（正常系）
    create_res = client.post(
        "/api/tasks",
        headers=user_a["headers"],
        json={
            "title": "エアコンフィルター掃除",
            "description": "月1回の掃除",
            "frequency_days": 30,
            "next_due_date": "2026-05-01",
            "category": "リビング",
        },
    )
    assert create_res.status_code == 200
    task = create_res.json()["task"]
    task_id = task["task_id"]
    assert task["title"] == "エアコンフィルター掃除"
    assert task["is_completed"] is False

    # 作成（異常系: frequency_days=0 は 422）
    invalid_res = client.post(
        "/api/tasks",
        headers=user_a["headers"],
        json={"title": "不正タスク", "frequency_days": 0},
    )
    assert invalid_res.status_code == 422

    # 一覧取得（ユーザーAには見え、ユーザーBには見えない）
    list_a = client.get("/api/tasks", headers=user_a["headers"])
    assert list_a.status_code == 200
    assert list_a.json()["total"] == 1
    assert list_a.json()["tasks"][0]["task_id"] == task_id

    list_b = client.get("/api/tasks", headers=user_b["headers"])
    assert list_b.status_code == 200
    assert list_b.json()["total"] == 0

    # 更新（正常系）
    update_res = client.put(
        f"/api/tasks/{task_id}",
        headers=user_a["headers"],
        json={"title": "エアコンフィルター水洗い", "frequency_days": 14},
    )
    assert update_res.status_code == 200
    assert update_res.json()["task"]["title"] == "エアコンフィルター水洗い"
    assert update_res.json()["task"]["frequency_days"] == 14

    # 完了処理（UTC 16:00 = JST 翌日 01:00 境界でも JST 基準 + frequency_days で計算）
    fixed_utc = datetime(2026, 5, 1, 16, 0, 0, tzinfo=timezone.utc)
    expected_next_due = (jst_today(fixed_utc) + timedelta(days=14)).isoformat()
    with patch("app.routers.tasks.utc_now", return_value=fixed_utc):
        complete_res = client.post(
            f"/api/tasks/{task_id}/complete",
            headers=user_a["headers"],
        )
    assert complete_res.status_code == 200
    completed_task = complete_res.json()["task"]
    assert completed_task["is_completed"] is True
    assert completed_task["next_due_date"] == expected_next_due
    assert db_session.query(TaskHistory).filter(TaskHistory.task_id == task_id).count() == 1

    # 他ユーザー所有データへのアクセス拒否（更新・完了・削除すべて 404）
    assert (
        client.put(
            f"/api/tasks/{task_id}",
            headers=user_b["headers"],
            json={"title": "乗っ取り"},
        ).status_code
        == 404
    )
    assert (
        client.post(f"/api/tasks/{task_id}/complete", headers=user_b["headers"]).status_code
        == 404
    )
    assert (
        client.delete(f"/api/tasks/{task_id}", headers=user_b["headers"]).status_code
        == 404
    )

    # 本人による削除は成功し、再取得でも消えている
    del_res = client.delete(f"/api/tasks/{task_id}", headers=user_a["headers"])
    assert del_res.status_code == 200
    assert client.get("/api/tasks", headers=user_a["headers"]).json()["total"] == 0


# =========================================================================
# 4. 消耗品 CRUD・消費／補充・在庫上限/不足・他ユーザーアクセス拒否
# =========================================================================


def test_item_crud_consume_restock_and_ownership_isolation(
    client, db_session, register_and_login
):
    user_a = register_and_login("消耗品A", "item_a@example.com")
    user_b = register_and_login("消耗品B", "item_b@example.com")

    # 作成（正常系）
    create_res = client.post(
        "/api/items",
        headers=user_a["headers"],
        json={
            "name": "食器用洗剤",
            "current_stock": 2,
            "alert_threshold": 1,
            "purchase_cycle": 30,
            "category": "キッチン",
        },
    )
    assert create_res.status_code == 200
    item = create_res.json()["item"]
    item_id = item["item_id"]
    assert item["is_alert"] is False

    # 消費（2 -> 1 でアラート状態になる）
    consume_res = client.post(
        f"/api/items/{item_id}/consume?quantity=1",
        headers=user_a["headers"],
    )
    assert consume_res.status_code == 200
    assert consume_res.json()["item"]["current_stock"] == 1
    assert consume_res.json()["item"]["is_alert"] is True

    # 在庫不足の消費は 400
    over_consume_res = client.post(
        f"/api/items/{item_id}/consume?quantity=5",
        headers=user_a["headers"],
    )
    assert over_consume_res.status_code == 400

    # 補充（1 -> 4 でアラート解除）
    restock_res = client.post(
        f"/api/items/{item_id}/restock?restock_quantity=3",
        headers=user_a["headers"],
    )
    assert restock_res.status_code == 200
    assert restock_res.json()["item"]["current_stock"] == 4
    assert restock_res.json()["item"]["is_alert"] is False

    # 補充上限（9999）超過は 400
    over_restock_res = client.post(
        f"/api/items/{item_id}/restock?restock_quantity=9996",
        headers=user_a["headers"],
    )
    assert over_restock_res.status_code == 400

    # 履歴が consume + restock の2件記録されていること
    assert db_session.query(ItemHistory).filter(ItemHistory.item_id == item_id).count() == 2

    # 他ユーザーからの一覧・更新・消費・補充・削除はすべて拒否（一覧は0件、個別操作は404）
    assert client.get("/api/items", headers=user_b["headers"]).json()["total"] == 0
    assert (
        client.put(
            f"/api/items/{item_id}",
            headers=user_b["headers"],
            json={"name": "改ざん"},
        ).status_code
        == 404
    )
    assert (
        client.post(f"/api/items/{item_id}/consume?quantity=1", headers=user_b["headers"]).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/items/{item_id}/restock?restock_quantity=1",
            headers=user_b["headers"],
        ).status_code
        == 404
    )
    assert (
        client.delete(f"/api/items/{item_id}", headers=user_b["headers"]).status_code
        == 404
    )

    # 本人による更新・削除
    upd_res = client.put(
        f"/api/items/{item_id}",
        headers=user_a["headers"],
        json={"alert_threshold": 2},
    )
    assert upd_res.status_code == 200
    assert upd_res.json()["item"]["alert_threshold"] == 2

    del_res = client.delete(f"/api/items/{item_id}", headers=user_a["headers"])
    assert del_res.status_code == 200
    assert client.get("/api/items", headers=user_a["headers"]).json()["total"] == 0
