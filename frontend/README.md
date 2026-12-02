# Visualin Frontend

家事・日用品可視化アプリ **Visualin（びじゅありん）** のフロントエンドアプリケーションです。  
プロジェクト全体の概要やバックエンドの起動手順は、ルートの [README.md](../README.md) を参照してください。

---

## 技術スタック

- **React 19** / **React DOM 19**
- **Vite 8**（ビルド・開発サーバー）
- **React Router 7**（クライアントサイドルーティング）
- **ESLint 10**（`eslint-plugin-react-hooks`, `eslint-plugin-react-refresh`）

---

## セットアップ・コマンド

```bash
# 依存パッケージのインストール
npm install

# 環境変数ファイルの作成（デフォルトの http://127.0.0.1:8000 を使う場合は省略可）
cp .env.example .env

# 開発サーバーの起動（http://localhost:5173）
npm run dev
```

### 利用可能なスクリプト

| コマンド | 説明 |
| --- | --- |
| `npm run dev` | Vite 開発サーバーを起動（HMR 対応） |
| `npm run build` | 本番用アセットを `dist/` にビルド |
| `npm run preview` | ビルド済み `dist/` のローカルプレビュー |
| `npm run lint` | ESLint によるコードチェック |

---

## 環境変数

`frontend/.env`（テンプレート: [`.env.example`](./.env.example)）で以下を設定できます。

| 変数名 | 説明 | デフォルト値 |
| --- | --- | --- |
| `VITE_API_BASE_URL` | バックエンド API のベース URL | `http://127.0.0.1:8000` |

---

## 画面・ルーティング構成

ルーティングは [`src/App.jsx`](./src/App.jsx) で定義しています。

| パス | 画面 | アクセス制御 |
| --- | --- | --- |
| `/` | `/login` へリダイレクト | - |
| `/login` | ログイン画面 | 未ログインのみ（`PublicOnlyRoute`） |
| `/register` | アカウント新規登録画面 | 未ログインのみ（`PublicOnlyRoute`） |
| `/register-complete` | 登録完了画面 | 公開 |
| `/password-reset` | パスワード再設定画面（申請・確定） | 公開 |
| `/home` | ホーム画面（タスク・消耗品・AI チャット） | ログイン必須（`ProtectedRoute`） |

---

## ディレクトリ構成

```text
frontend/
├── public/                     # 静的ファイル（favicon 等）
├── src/
│   ├── api/
│   │   └── client.js           # fetch ラッパー・JWT 自動付与・401 自動ログアウト・エラー整形
│   ├── components/
│   │   ├── home/               # ホーム画面の各カラム（TaskColumn, ItemColumn, AiChatColumn, ListPager）
│   │   ├── panels/             # 登録・詳細・編集フローティングパネル群
│   │   ├── FloatingPanel.jsx   # PC ドラッグ可能パネル / モバイルモーダル共通ラッパー
│   │   ├── Header.jsx          # 共通ヘッダー
│   │   ├── PasswordInput.jsx   # 表示切替付きパスワード入力
│   │   ├── ProtectedRoute.jsx  # 要認証ルートガード
│   │   └── PublicOnlyRoute.jsx # 未ログイン専用ルートガード
│   ├── contexts/               # ToastContext（通知）/ ConfirmContext（確認モーダル）
│   ├── fonts/                  # カスタムフォント（木漏れ日ゴシック）
│   ├── hooks/                  # useTasks, useItems, useEntityHistories, useAiChat
│   ├── pages/                  # Login, Register, RegisterComplete, PasswordReset, Home
│   ├── utils/                  # dateFormat.js, validation.js
│   ├── App.jsx                 # ルーティング定義
│   ├── main.jsx                # エントリーポイント（Provider 設定）
│   └── style.css               # 全体スタイル（ヴィンテージ・手帳風テーマ）
├── .env.example
├── eslint.config.js
├── index.html
├── package.json
└── vite.config.js
```

---

## 主な実装ポイント

- **認証・エラーハンドリング（`src/api/client.js`）**：`localStorage` に保存した JWT の有効期限チェックと `Authorization: Bearer` の自動付与、401 応答時のトークン破棄＆ログイン画面リダイレクト、FastAPI バリデーションエラーの日本語整形を共通化しています。
- **状態管理・カスタムフック（`src/hooks/`）**：タスク一覧・消耗品一覧・履歴取得・AI チャットの通信と状態をカスタムフックへ分離し、Undo 操作やページネーション・検索を管理しています。
- **UI コンポーネント設計**：PC ではドラッグ可能な `FloatingPanel`、モバイル幅ではタブ切替とモーダル表示に自動対応しています。通知・確認ダイアログは OS ネイティブではなく `ToastContext` / `ConfirmContext` を使用しています。
