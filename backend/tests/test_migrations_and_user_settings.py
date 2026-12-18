import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

from app.database import _build_alembic_config, enable_sqlite_foreign_keys, init_db
from app.models import User, UserSetting


def test_user_token_version_and_user_setting_defaults(db_session):
    """User.token_version と UserSetting の既定値・リレーション・カスケード削除を検証"""
    user = User(
        username="設定テストユーザー",
        email="settings-test@example.com",
        password_hash="hashed-password",
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    assert user.token_version == 0

    setting = UserSetting(user_id=user.id)
    db_session.add(setting)
    db_session.commit()
    db_session.refresh(setting)
    db_session.refresh(user)

    assert setting.living_environment == "一人暮らし"
    assert setting.page_size == 20
    assert setting.theme == "light"
    assert setting.updated_at is not None
    assert user.settings is not None
    assert user.settings.id == setting.id

    # 同一 user_id の重複登録は UNIQUE 制約違反になること
    duplicate = UserSetting(user_id=user.id)
    db_session.add(duplicate)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # User 削除時に UserSetting もカスケード削除されること
    db_session.delete(user)
    db_session.commit()
    assert db_session.query(UserSetting).filter(UserSetting.user_id == user.id).first() is None


def test_alembic_upgrade_and_downgrade_on_empty_sqlite(tmp_path):
    """空のSQLiteファイルDBで upgrade head -> downgrade -1 -> upgrade head が通ること"""
    db_path = tmp_path / "fresh.db"
    target_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    enable_sqlite_foreign_keys(target_engine)
    try:
        cfg = _build_alembic_config(target_engine)
        command.upgrade(cfg, "head")

        with target_engine.connect() as conn:
            inspector = inspect(conn)
            assert "user_settings" in inspector.get_table_names()
            user_cols = {c["name"] for c in inspector.get_columns("users")}
            assert "token_version" in user_cols
            setting_cols = {c["name"] for c in inspector.get_columns("user_settings")}
            assert {
                "id",
                "user_id",
                "living_environment",
                "page_size",
                "theme",
                "updated_at",
            }.issubset(setting_cols)

        command.downgrade(cfg, "-1")
        with target_engine.connect() as conn:
            inspector = inspect(conn)
            assert "user_settings" not in inspector.get_table_names()
            user_cols = {c["name"] for c in inspector.get_columns("users")}
            assert "token_version" not in user_cols

        command.upgrade(cfg, "head")
        with target_engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert version == "0c8f60f9d563"
    finally:
        target_engine.dispose()


def test_init_db_migrates_legacy_e7494a3a8940_sqlite_with_existing_data(tmp_path):
    """alembic_version無しのe7494a3a8940相当DB（既存データあり）をinit_dbで安全に最新化できること"""
    db_path = tmp_path / "legacy_initial.db"
    target_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    enable_sqlite_foreign_keys(target_engine)
    try:
        cfg = _build_alembic_config(target_engine)
        command.upgrade(cfg, "e7494a3a8940")

        # 既存ユーザー・既存タスクを投入し、alembic_version を削除してレガシーDBを再現
        with target_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, username, email, password_hash) "
                    "VALUES (1, 'legacy', 'legacy@example.com', 'hash')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO tasks (id, user_id, title, frequency_days, is_completed) "
                    "VALUES (1, 1, '掃除', 7, 0)"
                )
            )
            conn.execute(text("DROP TABLE alembic_version"))

        # init_db を2回呼んでマイグレーションと冪等性を確認
        init_db(target_engine)
        init_db(target_engine)

        with target_engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert version == "0c8f60f9d563"

            token_version = conn.execute(
                text("SELECT token_version FROM users WHERE id = 1")
            ).scalar()
            assert token_version == 0

            repeat_type = conn.execute(
                text("SELECT repeat_type FROM tasks WHERE id = 1")
            ).scalar()
            assert repeat_type == "interval_days"

            inspector = inspect(conn)
            assert "user_settings" in inspector.get_table_names()
    finally:
        target_engine.dispose()


def test_init_db_migrates_legacy_651b64bd2de3_sqlite_with_existing_data(tmp_path):
    """alembic_version無しの651b64bd2de3相当DB（既存データあり）をinit_dbで安全に最新化できること"""
    db_path = tmp_path / "legacy_v2.db"
    target_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False},
    )
    enable_sqlite_foreign_keys(target_engine)
    try:
        cfg = _build_alembic_config(target_engine)
        command.upgrade(cfg, "651b64bd2de3")

        with target_engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO users (id, username, email, password_hash) "
                    "VALUES (1, 'v2user', 'v2@example.com', 'hash')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO tasks (id, user_id, title, frequency_days, repeat_type, is_completed) "
                    "VALUES (1, 1, '洗濯', 3, 'weekly', 0)"
                )
            )
            conn.execute(text("DROP TABLE alembic_version"))

        init_db(target_engine)

        with target_engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
            assert version == "0c8f60f9d563"
            token_version = conn.execute(
                text("SELECT token_version FROM users WHERE id = 1")
            ).scalar()
            assert token_version == 0
            repeat_type = conn.execute(
                text("SELECT repeat_type FROM tasks WHERE id = 1")
            ).scalar()
            assert repeat_type == "weekly"
    finally:
        target_engine.dispose()


def test_init_db_handles_in_memory_sqlite():
    """インメモリSQLiteではcreate_allで安全に初期化できること"""
    mem_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    enable_sqlite_foreign_keys(mem_engine)
    try:
        init_db(mem_engine)
        with mem_engine.connect() as conn:
            inspector = inspect(conn)
            tables = set(inspector.get_table_names())
            assert {"users", "user_settings", "tasks", "items", "password_reset_tokens"}.issubset(
                tables
            )
    finally:
        mem_engine.dispose()
