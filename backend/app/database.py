import os
from pathlib import Path
from alembic import command
from alembic.config import Config
from dotenv import load_dotenv
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.engine import Engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

load_dotenv()

# データベース接続URL（未設定時はローカル開発用のSQLiteを使用）
SQLALCHEMY_DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./visualin.db")

# SQLite使用時のみ check_same_thread=False を付与する
connect_args = (
    {"check_same_thread": False}
    if SQLALCHEMY_DATABASE_URL.startswith("sqlite")
    else {}
)

# データベースエンジンの作成
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args=connect_args)


def _set_sqlite_pragma(dbapi_connection, connection_record) -> None:
    """SQLite接続時に外部キー制約を有効化する"""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def enable_sqlite_foreign_keys(target_engine: Engine) -> None:
    """指定されたSQLiteエンジンに外部キー制約有効化リスナーを登録する"""
    if target_engine.dialect.name == "sqlite":
        event.listen(target_engine, "connect", _set_sqlite_pragma)


enable_sqlite_foreign_keys(engine)

# DBセッションを作るためのセッションローカル
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# モデルのベースクラス
Base = declarative_base()


# 各APIエンドポイントでDBセッションを使うための依存関係
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _is_in_memory_sqlite(target: Engine) -> bool:
    """インメモリ SQLite エンジンかどうかを判定する"""
    if target.dialect.name != "sqlite":
        return False
    return (
        target.url.database in (None, "", ":memory:")
        or target.url.query.get("mode") == "memory"
    )


def _create_missing_tables_and_indexes(target: Engine) -> None:
    """未作成のテーブルおよびモデル定義済みインデックスを補完する"""
    Base.metadata.create_all(bind=target)
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            index.create(bind=target, checkfirst=True)


def _build_alembic_config(target: Engine) -> Config:
    """対象エンジン向けの Alembic Config を絶対パスで構築する"""
    backend_dir = Path(__file__).resolve().parent.parent
    alembic_cfg = Config(str(backend_dir / "alembic.ini"))
    alembic_cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    alembic_cfg.attributes["sqlalchemy_url"] = target.url.render_as_string(
        hide_password=False
    )
    alembic_cfg.attributes["configure_logger"] = False
    return alembic_cfg


def _detect_legacy_stamp_revision(target: Engine) -> str | None:
    """alembic_version 未管理の既存DBに対して stamp すべきリビジョンを判定する"""
    with target.connect() as conn:
        inspector = inspect(conn)
        table_names = set(inspector.get_table_names())

        if "alembic_version" in table_names:
            has_version = conn.execute(
                text("SELECT version_num FROM alembic_version LIMIT 1")
            ).first()
            if has_version is not None:
                return None

        if "users" not in table_names:
            return None

        user_columns = {col["name"] for col in inspector.get_columns("users")}
        task_columns = (
            {col["name"] for col in inspector.get_columns("tasks")}
            if "tasks" in table_names
            else set()
        )
        has_repeat_columns = {"repeat_type", "repeat_weekdays"}.issubset(task_columns)
        has_user_settings_schema = (
            "token_version" in user_columns and "user_settings" in table_names
        )

        if has_repeat_columns and has_user_settings_schema:
            return "0c8f60f9d563"
        if has_repeat_columns:
            return "651b64bd2de3"
        return "e7494a3a8940"


def init_db(target_engine: Engine | None = None):
    """DBスキーマを最新化する（インメモリSQLiteはcreate_all、それ以外はAlembic適用）"""
    import app.models  # noqa: F401

    target = target_engine or engine

    if _is_in_memory_sqlite(target):
        _create_missing_tables_and_indexes(target)
        return

    alembic_cfg = _build_alembic_config(target)
    stamp_revision = _detect_legacy_stamp_revision(target)
    if stamp_revision is not None:
        command.stamp(alembic_cfg, stamp_revision)
    command.upgrade(alembic_cfg, "head")

    # 超旧DB等で不足しているテーブル・インデックスがあれば安全に補完する
    _create_missing_tables_and_indexes(target)
