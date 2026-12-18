import hashlib
import os
import secrets
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
from passlib.context import CryptContext
from jose import jwt, JWTError

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from app.database import get_db
from app.models.user import User

# .envファイルの内容を読み込む
load_dotenv()

# パスワードハッシュ化の設定
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# JWTの設定
SECRET_KEY = (os.getenv("SECRET_KEY") or "").strip()
if not SECRET_KEY:
    raise RuntimeError(
        "環境変数 SECRET_KEY が設定されていません。backend/.env に SECRET_KEY を設定してください。"
    )
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 1440))

# パスワードリセットトークンの有効期限（分）: デフォルト10分
_raw_reset_expire = int(os.getenv("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES", 10))
PASSWORD_RESET_TOKEN_EXPIRE_MINUTES = _raw_reset_expire if _raw_reset_expire > 0 else 10


def generate_password_reset_token() -> str:
    """暗号学的に安全なランダムなパスワードリセットトークンを生成"""
    return secrets.token_urlsafe(32)


def hash_reset_token(raw_token: str) -> str:
    """パスワードリセットトークンをSHA-256でハッシュ化（DB保存・照合用）"""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def hash_password(password: str) -> str:
    """生のパスワードをハッシュ化"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """入力されたパスワードとハッシュ化済みパスワードを比較"""
    if len(plain_password.encode("utf-8")) > 72:
        return False
    try:
        return pwd_context.verify(plain_password, hashed_password)
    except ValueError:
        return False


def create_access_token(data: dict) -> str:
    """ログイン成功時にJWTを発行"""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_access_token(token: str) -> dict | None:
    """トークンを検証しペイロードを取り出す。"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None


# クライアントが送るトークンを "Authorization: Bearer xxxx" の形式で受け取る設定
# auto_error=False にすることで、未添付時も確実に 401 Unauthorized を返す
security_scheme = HTTPBearer(auto_error=False)


def get_current_user(
        credentials: HTTPAuthorizationCredentials | None = Depends(security_scheme),
        db: Session = Depends(get_db)
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="認証情報が無効です",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None or not credentials.credentials:
        raise credentials_exception

    token = credentials.credentials
    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    raw_user_id = payload.get("sub")
    if raw_user_id is None or isinstance(raw_user_id, bool):
        raise credentials_exception

    try:
        user_id = int(raw_user_id)
    except (ValueError, TypeError):
        raise credentials_exception

    raw_tv = payload.get("tv")
    if isinstance(raw_tv, bool) or not isinstance(raw_tv, int):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or user.token_version != raw_tv:
        raise credentials_exception

    return user