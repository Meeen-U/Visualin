# Visualin Backend

家事・日用品可視化アプリ **Visualin（びじゅありん）** のバックエンド API サーバーです。  
プロジェクト全体の概要やフロントエンドの起動手順は、ルートの [README.md](../README.md) を参照してください。

---

## 技術スタック

- **FastAPI** / **Uvicorn**（Web API フレームワーク・ASGI サーバー）
- **SQLAlchemy 2** / **Alembic**（ORM・DB マイグレーション）
- **Pydantic v2**（リクエスト／レスポンスの型検証）
- **python-jose** / **passlib (bcrypt)**（JWT 認証・パスワードハッシュ化）
- **Google GenAI SDK (`google-genai`)**（Gemini API 連携）
- **pytest** / **httpx**（自動テスト）

---

## セットアップ・コマンド

```bash
# 仮想環境の作成・有効化（Windows PowerShell の例）
python -m venv venv
.\venv\Scripts\Activate.ps1

# macOS / Linux の場合:
# source venv/bin/activate

# 依存パッケージのインストール
pip install -r requirements.txt

# 環境変数ファイルの作成（必要に応じて値を編集）
cp .env.example .env

# データベースマイグレーションの適用
alembic upgrade head

# 開発サーバーの起動（http://127.0.0.1:8000）
uvicorn app.main:app --reload
```

起動後、以下の URL で確認できます。
- ヘルスチェック：`http://127.0.0.1:8000/`
- Swagger UI（API ドキュメント）：`http://127.0.0.1:8000/docs`

### 主なコマンド

| コマンド | 説明 |
| --- | --- |
| `uvicorn app.main:app --reload` | 開発サーバーの起動（ホットリロード有効） |
| `alembic upgrade head` | 最新の DB マイグレーションを適用 |
| `alembic revision --autogenerate -m "..."` | モデル変更からマイグレーションファイルを自動生成 |
| `pytest` | 自動テスト一式の実行 |

---

## 環境変数

`backend/.env`（テンプレート: [`.env.example`](./.env.example)）で以下を設定できます。

| 変数名 | 説明 | デフォルト値 / 例 |
| --- | --- | --- |
| `SECRET_KEY` | JWT 署名用のシークレットキー | 任意のランダム文字列を設定 |
| `ALGORITHM` | JWT 署名アルゴリズム | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | アクセストークン有効期限（分） | `1440` |
| `DATABASE_URL` | DB 接続 URL（SQLite / PostgreSQL） | `sqlite:///./visualin.db` |
| `CORS_ORIGINS` | 許可するフロントエンドオリジン（カンマ区切り） | `http://localhost:5173,http://127.0.0.1:5173` |
| `GEMINI_API_KEY` | Google Gemini API キー（未設定時は AI 機能のみ無効） | `your-gemini-api-key-here` |
| `GEMINI_MODEL` | 使用する Gemini モデル名 | `gemini-3.8-flash` |
| `GEMINI_TIMEOUT_SECONDS` | Gemini API 呼び出しタイムアウト（秒） | `30` |
| `AI_RATE_LIMIT_MIN_INTERVAL_SECONDS` | ユーザー単位の最小連続リクエスト間隔（秒） | `3` |
| `AI_RATE_LIMIT_WINDOW_SECONDS` | レート制限の集計ウィンドウ（秒） | `60` |
| `AI_RATE_LIMIT_MAX_REQUESTS` | ウィンドウ内のユーザーあたり最大リクエスト数 | `5` |
| `AI_GLOBAL_RATE_LIMIT_MAX_REQUESTS` | ウィンドウ内のシステム全体最大リクエスト数 | `30` |
| `FRONTEND_URL` | パスワード再設定メール内の遷移先ベース URL | `http://localhost:5173` |
| `PASSWORD_RESET_TOKEN_EXPIRE_MINUTES` | リセットトークン有効期限（分） | `10` |
| `MAIL_MODE` | メール送信モード（`console` / `smtp`） | `console` |
| `SMTP_*` | `MAIL_MODE=smtp` 時の SMTP 接続設定 | `SMTP_HOST`, `SMTP_PORT` 等 |

> ※ `GEMINI_API_KEY` が未設定でも、認証・タスク管理・消耗品管理の API はそのまま動作します。

---

## API ルーター構成

各ルーターは [`app/main.py`](./app/main.py) で登録しています。

| プレフィックス | ファイル | 概要 |
| --- | --- | --- |
| `/api/auth` | [`app/routers/auth.py`](./app/routers/auth.py) | 登録・ログイン・ログアウト・パスワード再設定（申請／確定） |
| `/api/tasks` | [`app/routers/tasks.py`](./app/routers/tasks.py) | タスク CRUD・検索・完了・Undo・履歴取得 |
| `/api/items` | [`app/routers/items.py`](./app/routers/items.py) | 消耗品 CRUD・検索・消費／補充・Undo・履歴取得 |
| `/api/ai` | [`app/routers/ai.py`](./app/routers/ai.py) | 家事細分化・季節提案・購入タイミング予測 |

---

## ディレクトリ構成

```text
backend/
├── alembic/
│   ├── versions/               # DB マイグレーションスクリプト
│   └── env.py                  # Alembic 環境設定
├── app/
│   ├── models/                 # SQLAlchemy モデル
│   │   ├── user.py             # User
│   │   ├── task.py             # Task, TaskHistory
│   │   ├── item.py             # Item, ItemHistory
│   │   └── password_reset_token.py
│   ├── routers/                # API エンドポイント定義
│   │   ├── auth.py
│   │   ├── tasks.py
│   │   ├── items.py
│   │   └── ai.py
│   ├── schemas/                # Pydantic スキーマ・共通バリデータ
│   ├── database.py             # DB 接続・セッション管理・SQLite FK 有効化
│   ├── error_handlers.py       # バリデーションエラーの日本語整形
│   ├── gemini_client.py        # Gemini API クライアント・構造化出力・エラー制御
│   ├── mailer.py               # パスワード再設定メール送信 (console / smtp)
│   ├── main.py                 # FastAPI アプリ本体・CORS・例外ハンドラ
│   ├── pagination.py           # 共通ページネーション
│   ├── rate_limit.py           # AI API レート制限
│   ├── security.py             # JWT・パスワードハッシュ・リセットトークン生成
│   └── time_utils.py           # UTC / JST 日時ユーティリティ
├── tests/                      # pytest 自動テスト群
├── .env.example
├── alembic.ini
└── requirements.txt
```

---

## テスト

`backend/` ディレクトリで `pytest` を実行します。

```bash
pytest
```

### テストスイート概要

| ファイル | 主な対象 |
| --- | --- |
| `tests/test_api_integration.py` | 認証・タスク・消耗品の基本 CRUD・結合動作 |
| `tests/test_search_and_auth.py` | 検索・絞り込み・認可境界 |
| `tests/test_timezone_and_sorting.py` | JST/UTC 日時扱い・一覧ソート順 |
| `tests/test_histories.py` | タスク／消耗品の履歴記録・取得 |
| `tests/test_undo.py` | 完了・消費・補充の直前操作 Undo |
| `tests/test_weekly_tasks.py` | 曜日指定・複合曜日の繰り返しタスク |
| `tests/test_password_reset.py` | パスワード再設定トークンの発行・検証・失効 |
| `tests/test_ai_stability.py` | AI 出力検証・サニタイズ・レート制限・エラー処理 |
