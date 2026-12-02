# Visualin（びじゅありん）

家事タスクと日用品・消耗品の在庫状況を**一覧で可視化**し、日々の「見えない・忘れる・気づいたら切れている」を防ぐための個人向けWebアプリケーションです。  
Google Gemini API との連携により、大まかな家事の細分化、季節・住環境に応じた家事提案、履歴に基づく消耗品の購入タイミング予測もサポートします。

---

## コンセプト・設計思想

Visualin のタスク・消耗品一覧は「完了／購入したら消える TODO リスト」ではありません。

- **常に一覧に残り続ける俯瞰管理**：登録した家事・日用品は一覧に残り続け、「何をやっていて何をやっていないか」「何が家にあって何が少なくなっているか」をひと目で把握できます。
- **優先度ベースの自動並び替え**：タスクは次回予定日が近い・過ぎているものが上位に、消耗品は在庫アラート対象のものが上位に表示されます。
- **ワンタップ操作と安心の取り消し**：完了・消費・補充などの日常操作はホーム画面からすぐ実行でき、誤操作時は直前の操作を取り消し（Undo）できます。

---

## 主な機能（実装済み）

### 認証・セキュリティ
- **アカウント登録・ログイン・ログアウト**：JWT（Bearer トークン）による認証、bcrypt によるパスワードハッシュ化。
- **パスワード再設定**：有効期限付き・1回限りのリセットトークンを発行し、メール（開発時はコンソール出力、本番時は SMTP）経由で安全に再設定可能。

### 家事タスク管理
- **一覧表示・検索・絞り込み**：次回予定日順ソート、カテゴリ絞り込み（自由入力＋履歴候補）、キーワード部分一致検索、ページネーション。
- **柔軟な繰り返しスケジュール**：
  - **日数間隔**（例：3日ごと、14日ごと）
  - **曜日指定・複合曜日**（例：毎週火・金のゴミ出しなど）
- **完了記録と次回予定日の自動再計算**：完了時に履歴を保存し、繰り返し設定から次回予定日を自動算出。
- **Undo・履歴確認**：直前の完了操作の取り消し、および詳細パネルからの完了履歴の確認。

### 日用品・消耗品管理
- **全件表示＆在庫アラート**：現在庫がアラート目安以下のアイテムを自動で上位表示し、アラート件数を表示。
- **検索・絞り込み**：カテゴリ絞り込み（自由入力＋履歴候補）、キーワード部分一致検索、ページネーション。
- **在庫操作・Undo・履歴確認**：一覧・詳細パネルからの消費（1つ使う）／購入補充、直前操作の取り消し、消費・補充履歴の確認。

### AI 連携（Google Gemini API）
- **家事の細分化（`breakdown`）**：大まかな家事名から具体的な「名前のない家事」のサブタスクと推奨頻度を提案し、そのままタスク登録パネルへ引き継ぎ可能。
- **季節・住環境からの提案（`propose`）**：季節と住環境に合わせて今やるべき家事を提案し、タスク登録パネルへ引き継ぎ可能。
- **購入タイミング予測（`predict`）**：消耗品の残量と消費・購入履歴（2件以上）から次回の購入目安をアドバイス。
- **安定性・保護機能**：構造化出力の検証・サニタイズ、タイムアウト制御、ユーザー単位・全体単位のレート制限。

### UI / UX
- **ヴィンテージ・手帳風デザイン**：カスタムフォント（木漏れ日ゴシック）を用いた親しみやすいデザイン。
- **フローティングパネル**：PC ではホーム画面上にドラッグ可能なパネルを表示し、一覧を見ながら登録・詳細・編集が可能。
- **モバイル対応**：スマートフォン幅ではタスク／消耗品／AI チャットのタブ切替とモーダル表示に対応。
- **トースト通知・確認モーダル**：OS ネイティブのダイアログを使わず、アプリ内 UI で統一。

---

## 技術スタック

| レイヤー | 技術・ライブラリ |
| --- | --- |
| **フロントエンド** | React 19, Vite 8, React Router 7, ESLint |
| **バックエンド** | FastAPI, Uvicorn, SQLAlchemy 2, Pydantic v2 |
| **データベース / マイグレーション** | SQLite（開発デフォルト） / PostgreSQL 対応, Alembic |
| **認証・セキュリティ** | python-jose (JWT), passlib / bcrypt |
| **AI 連携** | Google GenAI SDK (`google-genai`, デフォルトモデル: `gemini-3.8-flash`) |
| **テスト** | pytest, httpx (FastAPI TestClient) |

---

## ディレクトリ構成

```text
Visualin/
├── backend/                 # FastAPI バックエンド
│   ├── alembic/             # DB マイグレーションスクリプト
│   ├── app/
│   │   ├── models/          # SQLAlchemy モデル (User, Task, Item, History, PasswordResetToken)
│   │   ├── routers/         # API ルーター (auth, tasks, items, ai)
│   │   ├── schemas/         # Pydantic スキーマ・共通バリデータ
│   │   ├── database.py      # DB 接続・セッション管理
│   │   ├── gemini_client.py # Gemini API クライアント・エラー制御
│   │   ├── mailer.py        # パスワード再設定メール送信 (console / smtp)
│   │   ├── main.py          # FastAPI アプリ本体・CORS・例外ハンドラ
│   │   ├── pagination.py    # 共通ページネーション
│   │   ├── rate_limit.py    # AI API レート制限
│   │   ├── security.py      # JWT・パスワードハッシュ・リセットトークン生成
│   │   └── time_utils.py    # UTC / JST 日時ユーティリティ
│   ├── tests/               # pytest 自動テスト群
│   ├── .env.example         # バックエンド環境変数テンプレート
│   ├── alembic.ini          # Alembic 設定
│   └── requirements.txt     # Python 依存パッケージ
├── frontend/                # React + Vite フロントエンド
│   ├── src/
│   │   ├── api/             # API クライアント・JWT トークン管理
│   │   ├── components/      # 共通 UI・ホームカラム・フローティングパネル群
│   │   ├── contexts/        # Toast / Confirm コンテキスト
│   │   ├── hooks/           # タスク・消耗品・履歴・AI チャットのカスタムフック
│   │   ├── pages/           # 画面コンポーネント (Login, Register, PasswordReset, Home 等)
│   │   ├── utils/           # 日付整形・入力バリデーション
│   │   ├── App.jsx          # ルーティング定義
│   │   └── style.css        # アプリ全体スタイル
│   ├── .env.example         # フロントエンド環境変数テンプレート
│   └── package.json
├── docs/                    # 要件定義・API設計・ER図・ユースケース・状態遷移図・引き継ぎメモ
└── frontEnd_designs/        # 初期 HTML/CSS デザインプロトタイプ
```

---

## セットアップ・起動手順

### 前提条件
- Python 3.11 以上推奨
- Node.js 20 以上推奨
- （任意）Google Gemini API キー  
  ※ `GEMINI_API_KEY` が未設定でも、認証・タスク・消耗品管理機能はすべて動作します。

### 1. バックエンドの起動

```bash
cd backend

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

# 開発サーバーの起動
uvicorn app.main:app --reload
```

起動後、以下の URL で確認できます。
- API ヘルスチェック: `http://127.0.0.1:8000/`
- Swagger UI（API ドキュメント）: `http://127.0.0.1:8000/docs`

### 2. フロントエンドの起動

別のターミナルで以下を実行します。

```bash
cd frontend

# 依存パッケージのインストール
npm install

# 環境変数ファイルの作成（デフォルトの http://127.0.0.1:8000 を使う場合は省略可）
cp .env.example .env

# 開発サーバーの起動
npm run dev
```

起動後、ブラウザで `http://localhost:5173` を開いてください。

---

## 環境変数

### バックエンド（`backend/.env`）

`backend/.env.example` をコピーして設定します。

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

### フロントエンド（`frontend/.env`）

| 変数名 | 説明 | デフォルト値 |
| --- | --- | --- |
| `VITE_API_BASE_URL` | バックエンド API のベース URL | `http://127.0.0.1:8000` |

---

## API エンドポイント概要

詳細なリクエスト／レスポンス仕様は、バックエンド起動後の Swagger UI（`http://127.0.0.1:8000/docs`）を参照してください。

### 認証 (`/api/auth`)
| メソッド | パス | 概要 |
| --- | --- | --- |
| `POST` | `/api/auth/register` | ユーザー新規登録 |
| `POST` | `/api/auth/login` | ログイン（JWT 発行） |
| `POST` | `/api/auth/logout` | ログアウト |
| `POST` | `/api/auth/password-reset/request` | パスワード再設定トークンの発行・案内送信 |
| `POST` | `/api/auth/password-reset/confirm` | トークン検証と新パスワードの確定 |

### 家事タスク管理 (`/api/tasks`)
| メソッド | パス | 概要 |
| --- | --- | --- |
| `GET` | `/api/tasks` | タスク一覧取得（検索・カテゴリ・期限絞り込み・ページング） |
| `POST` | `/api/tasks` | タスク新規登録（日数間隔 / 曜日指定対応） |
| `PUT` | `/api/tasks/{task_id}` | タスク更新 |
| `DELETE` | `/api/tasks/{task_id}` | タスク削除 |
| `POST` | `/api/tasks/{task_id}/complete` | タスク完了記録・次回予定日の自動再計算 |
| `POST` | `/api/tasks/{task_id}/complete/undo` | 直前のタスク完了操作の取り消し |
| `GET` | `/api/tasks/{task_id}/histories` | タスク完了履歴の取得 |

### 日用品・消耗品管理 (`/api/items`)
| メソッド | パス | 概要 |
| --- | --- | --- |
| `GET` | `/api/items` | 消耗品一覧取得（アラート優先ソート・検索・カテゴリ絞り込み・ページング） |
| `POST` | `/api/items` | 消耗品新規登録 |
| `PUT` | `/api/items/{item_id}` | 消耗品情報更新 |
| `DELETE` | `/api/items/{item_id}` | 消耗品削除 |
| `POST` | `/api/items/{item_id}/consume` | 消耗品の使用（在庫減算・履歴記録） |
| `POST` | `/api/items/{item_id}/restock` | 購入完了・在庫補充（履歴記録） |
| `POST` | `/api/items/{item_id}/histories/{history_id}/undo` | 直前の消費・補充操作の取り消し |
| `GET` | `/api/items/{item_id}/histories` | 消費・補充履歴の取得 |

### AI 連携 (`/api/ai`)
| メソッド | パス | 概要 |
| --- | --- | --- |
| `POST` | `/api/ai/breakdown` | 大まかな家事名からのサブタスク細分化 |
| `POST` | `/api/ai/propose` | 季節・住環境に応じた家事の提案 |
| `POST` | `/api/ai/predict` | 消費・購入履歴に基づく購入タイミング予測 |

---

## テスト・品質チェック

### バックエンド（pytest）

```bash
cd backend
pytest
```

認証・CRUD・ページネーション・検索・タイムゾーン／並び替え・履歴・Undo・パスワードリセット・AI 安定性・曜日指定繰り返しタスクの自動テストが含まれています。

### フロントエンド（Lint / Build）

```bash
cd frontend
npm run lint
npm run build
```

---

## 設計ドキュメント

`docs/` ディレクトリに要件定義書・API 設計書・ER 図・ユースケース記述・状態遷移図・引き継ぎメモなどを格納しています。

---

## 今後の予定（本実装に向けたロードマップ）

基本機能・日常利用の基盤が一通り整ったため、今後は本実装・実運用に向けた以下の機能群（GitHub Issues）に取り組む予定です。

- **アカウント管理・ユーザー設定・セキュリティ強化**（#53〜#61）
  - ユーザー設定モデル・JWT `token_version` 導入によるパスワード変更／再設定時の旧トークン即時失効
  - プロフィール更新・パスワード変更・退会 API およびユーザー別アプリ設定 API
  - 専用設定画面（`/settings`）とダークテーマ（`data-theme=dark`）対応
  - 一覧表示件数・AI 住環境デフォルト設定のホーム画面連動および自動テスト拡充
- **フロントエンド構成リファクタリング**（#66）
  - `Home.jsx` のコンポーネント分割・責務整理
