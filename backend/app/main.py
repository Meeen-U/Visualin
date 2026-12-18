import logging
import os
from dotenv import load_dotenv

# 各モジュールのimportより先に環境変数を読み込む
load_dotenv()

from fastapi import FastAPI, Request, status  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from app.database import init_db  # noqa: E402
from app import models  # noqa: E402, F401
from app.error_handlers import (  # noqa: E402
    format_validation_error as _format_validation_error,  # noqa: F401
    validation_exception_handler,
)
from app.routers import auth, tasks, items, ai, users  # noqa: E402

logger = logging.getLogger(__name__)

DEFAULT_CORS_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]

# テーブルとインデックスがまだ存在しなければ作成する
init_db()

app = FastAPI(title="Visualin API")
app.add_exception_handler(RequestValidationError, validation_exception_handler)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "detail": "サーバー内部でエラーが発生しました。しばらくしてから再度お試しください。"
        },
    )


def _get_cors_origins() -> list[str]:
    """環境変数 CORS_ORIGINS（カンマ区切り）から許可オリジン一覧を取得する"""
    raw = os.getenv("CORS_ORIGINS", ",".join(DEFAULT_CORS_ORIGINS))
    origins = [origin.strip() for origin in raw.split(",") if origin.strip() and origin.strip() != "*"]
    return origins or DEFAULT_CORS_ORIGINS


# フロントエンドからのアクセスを許可する
app.add_middleware(
    CORSMiddleware,
    allow_origins=_get_cors_origins(),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After"],
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(tasks.router)
app.include_router(items.router)
app.include_router(ai.router)


@app.get("/")
def read_root():
    return {"message": "Visualin API is running"}
