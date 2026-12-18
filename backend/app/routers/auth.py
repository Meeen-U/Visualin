from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.mailer import send_password_reset_email
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.models.user_setting import UserSetting
from app.schemas.user import (
    UserRegister,
    UserLogin,
    UserResponse,
    RegisterResponse,
    LoginResponse,
    LogoutResponse,
    PasswordResetRequest,
    PasswordResetConfirmRequest,
    PasswordResetResponse,
)
from app.security import (
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
    hash_password,
    verify_password,
    create_access_token,
    generate_password_reset_token,
    hash_reset_token,
)

router = APIRouter(prefix="/api/auth", tags=["認証"])

PASSWORD_RESET_REQUEST_MESSAGE = "登録されている場合は再設定用の案内を送信しました"
INVALID_RESET_TOKEN_MESSAGE = "無効または期限切れのリセットトークンです"


def _to_utc(dt: datetime) -> datetime:
    """SQLite等でnaive datetimeとして返る場合もUTCとして比較可能にする"""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


@router.post("/register", response_model=RegisterResponse)
def register(user_in: UserRegister, db: Session = Depends(get_db)):
    # メールアドレスの重複チェック
    existing_user = db.query(User).filter(User.email == user_in.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="このメールアドレスは既に登録されています",
        )
    
    new_user = User(
        username=user_in.name,
        email=user_in.email,
        password_hash=hash_password(user_in.password),
        settings=UserSetting(),
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    access_token = create_access_token(
        data={"sub": str(new_user.id), "tv": new_user.token_version}
    )

    return RegisterResponse(
        message="アカウントの登録が完了しました",
        user=UserResponse(
            user_id=new_user.id,
            name=new_user.username,
            email=new_user.email,
        ),
        access_token=access_token,
    )


@router.post("/login", response_model=LoginResponse)
def login(credentials: UserLogin, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == credentials.email).first()

    if not user or not verify_password(credentials.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="メールアドレスまたはパスワードが正しくありません",
        )
    
    access_token = create_access_token(
        data={"sub": str(user.id), "tv": user.token_version}
    )

    return LoginResponse(
        message="ログインに成功しました",
        user=UserResponse(
            user_id=user.id,
            name=user.username,
            email=user.email,
        ),
        access_token=access_token,
    )


@router.post("/logout", response_model=LogoutResponse)
def logout():
    """
    JWT方式ではサーバー側にセッション情報を持たないので、
    クライアント側でトークンを破棄することで実質的なログアウトとする
    """
    return LogoutResponse(message="ログアウトしました")

@router.post("/password-reset/request", response_model=PasswordResetResponse)
def request_password_reset(
    request: PasswordResetRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    パスワード再設定を申請する。
    User Enumeration対策として、メールアドレスの登録有無にかかわらず常に同一メッセージを返す。
    """
    user = db.query(User).filter(User.email == request.email).first()

    if user:
        now = datetime.now(timezone.utc)

        # 同一ユーザーの既存未使用トークンは無効化する
        (
            db.query(PasswordResetToken)
            .filter(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .update({PasswordResetToken.used_at: now}, synchronize_session=False)
        )

        raw_token = generate_password_reset_token()
        token_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_reset_token(raw_token),
            expires_at=now + timedelta(minutes=PASSWORD_RESET_TOKEN_EXPIRE_MINUTES),
        )
        db.add(token_record)
        db.commit()

        background_tasks.add_task(
            send_password_reset_email,
            user.email,
            raw_token,
            PASSWORD_RESET_TOKEN_EXPIRE_MINUTES,
        )

    return PasswordResetResponse(message=PASSWORD_RESET_REQUEST_MESSAGE)


@router.post("/password-reset/confirm", response_model=PasswordResetResponse)
def confirm_password_reset(
    request: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
):
    """
    有効期限内・未使用のワンタイムトークンを検証し、新しいパスワードを設定する。
    """
    now = datetime.now(timezone.utc)
    token_hash = hash_reset_token(request.token)

    token_record = (
        db.query(PasswordResetToken)
        .filter(PasswordResetToken.token_hash == token_hash)
        .first()
    )

    if (
        token_record is None
        or token_record.used_at is not None
        or _to_utc(token_record.expires_at) <= now
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_RESET_TOKEN_MESSAGE,
        )

    user = db.query(User).filter(User.id == token_record.user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_RESET_TOKEN_MESSAGE,
        )

    user.password_hash = hash_password(request.new_password)
    user.token_version = (user.token_version or 0) + 1

    # 使用したトークンおよび同一ユーザーの残存未使用トークンをすべて無効化
    (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .update({PasswordResetToken.used_at: now}, synchronize_session=False)
    )
    db.commit()

    return PasswordResetResponse(message="パスワードを再設定しました")