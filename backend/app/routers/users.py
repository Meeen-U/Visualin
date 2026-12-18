from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User
from app.models.user_setting import UserSetting
from app.schemas.user import (
    AccountDeleteRequest,
    AccountDeleteResponse,
    PasswordChangeRequest,
    PasswordChangeResponse,
    UserMeResponse,
    UserProfileUpdate,
    UserSettingsResponse,
    UserSettingsUpdate,
)
from app.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/users", tags=["ユーザー管理"])

INVALID_CURRENT_PASSWORD_MESSAGE = "現在のパスワードが正しくありません"
DUPLICATE_EMAIL_MESSAGE = "このメールアドレスは既に登録されています"


def _get_or_create_user_settings(user: User, db: Session) -> UserSetting:
    """ユーザー設定を取得する（未作成の既存ユーザーは既定値で自動作成・並行競合も安全に処理）"""
    if user.settings is not None:
        return user.settings

    setting = db.query(UserSetting).filter(UserSetting.user_id == user.id).first()
    if setting is not None:
        return setting

    setting = UserSetting(user_id=user.id)
    db.add(setting)
    try:
        db.commit()
        db.refresh(setting)
        return setting
    except IntegrityError:
        db.rollback()
        return db.query(UserSetting).filter(UserSetting.user_id == user.id).one()


def _build_user_me_response(user: User, setting: UserSetting) -> UserMeResponse:
    return UserMeResponse(
        user_id=user.id,
        name=user.username,
        email=user.email,
        settings=UserSettingsResponse.model_validate(setting),
    )


@router.get("/me", response_model=UserMeResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """ログイン中ユーザーのプロフィールと設定を取得する"""
    setting = _get_or_create_user_settings(current_user, db)
    return _build_user_me_response(current_user, setting)


@router.patch("/me", response_model=UserMeResponse)
def update_profile(
    profile_in: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """ログイン中ユーザーのプロフィール（ユーザー名・メールアドレス）を更新する"""
    update_data = profile_in.model_dump(exclude_unset=True)

    if "email" in update_data:
        new_email = update_data["email"]
        existing_user = (
            db.query(User)
            .filter(User.email == new_email, User.id != current_user.id)
            .first()
        )
        if existing_user is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=DUPLICATE_EMAIL_MESSAGE,
            )
        current_user.email = new_email

    if "name" in update_data:
        current_user.username = update_data["name"]

    if update_data:
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=DUPLICATE_EMAIL_MESSAGE,
            )
        db.refresh(current_user)

    setting = _get_or_create_user_settings(current_user, db)
    return _build_user_me_response(current_user, setting)


@router.patch("/me/settings", response_model=UserSettingsResponse)
def update_user_settings(
    settings_in: UserSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """ログイン中ユーザーのアプリ設定（住環境・表示件数・テーマ）を部分更新する"""
    setting = _get_or_create_user_settings(current_user, db)
    update_data = settings_in.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        setattr(setting, key, value)

    if update_data:
        db.commit()
        db.refresh(setting)

    return UserSettingsResponse.model_validate(setting)


@router.put("/me/password", response_model=PasswordChangeResponse)
def change_password(
    request: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """ログイン中ユーザーのパスワードを変更し、旧トークンを即時失効して新トークンを返す"""
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_CURRENT_PASSWORD_MESSAGE,
        )

    now = datetime.now(timezone.utc)
    current_user.password_hash = hash_password(request.new_password)
    current_user.token_version = (current_user.token_version or 0) + 1

    # 残存する未使用パスワードリセットトークンも同一トランザクションで無効化する
    (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.user_id == current_user.id,
            PasswordResetToken.used_at.is_(None),
        )
        .update({PasswordResetToken.used_at: now}, synchronize_session=False)
    )

    db.commit()
    db.refresh(current_user)

    new_access_token = create_access_token(
        data={"sub": str(current_user.id), "tv": current_user.token_version}
    )
    return PasswordChangeResponse(
        message="パスワードを変更しました",
        access_token=new_access_token,
    )


@router.delete("/me", response_model=AccountDeleteResponse)
def delete_account(
    request: AccountDeleteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """現在のパスワードを確認したうえでアカウントおよび関連全データを削除する"""
    if not verify_password(request.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=INVALID_CURRENT_PASSWORD_MESSAGE,
        )

    db.delete(current_user)
    db.commit()
    return AccountDeleteResponse(message="アカウントを削除しました")
