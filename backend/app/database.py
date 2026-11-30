import os
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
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


def init_db():
    """テーブルとモデル定義済みのインデックスを作成する（既存テーブルの不足インデックスも補完）"""
    Base.metadata.create_all(bind=engine)
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            index.create(bind=engine, checkfirst=True)
