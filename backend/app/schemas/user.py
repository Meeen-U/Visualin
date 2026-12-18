from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.validators import PasswordStr, UsernameStr, reject_explicit_null

LivingEnvironmentLiteral = Literal["一人暮らし", "ファミリー世帯", "ペットあり"]
PageSizeLiteral = Literal[10, 20, 50]
ThemeLiteral = Literal["light", "dark"]


class UserRegister(BaseModel):
    """新規登録時にクライアントから受け取るデータ"""
    name: UsernameStr
    email: EmailStr
    password: PasswordStr
    password_confirm: Optional[str] = None

    @model_validator(mode="after")
    def validate_password_match(self) -> "UserRegister":
        if self.password_confirm is not None and self.password != self.password_confirm:
            raise PydanticCustomError(
                "password_mismatch",
                "パスワードが一致しません",
            )
        return self


class UserLogin(BaseModel):
    """ログイン時にクライアントから受け取るデータ"""
    email: EmailStr
    password: str = Field(min_length=1)


class UserResponse(BaseModel):
    """クライアントに返すユーザ情報（パスワードは含めない）"""
    model_config = ConfigDict(from_attributes=True)

    user_id: int
    name: str
    email: EmailStr


class RegisterResponse(BaseModel):
    """新規登録成功時のレスポンス全体"""
    message: str
    user: UserResponse
    access_token: str
    token_type: str = "bearer"


class LoginResponse(BaseModel):
    """ログイン成功時のレスポンス全体"""
    message: str
    user: UserResponse
    access_token: str
    token_type: str = "bearer"


class LogoutResponse(BaseModel):
    """ログアウト成功時のレスポンス"""
    message: str


class PasswordResetRequest(BaseModel):
    """パスワードリセット申請時にクライアントから受け取るデータ"""
    email: EmailStr


class PasswordResetConfirmRequest(BaseModel):
    """パスワード再設定確定時にクライアントから受け取るデータ"""
    token: str = Field(min_length=1, max_length=512)
    new_password: PasswordStr
    new_password_confirm: Optional[str] = None

    @model_validator(mode="after")
    def validate_confirm_fields(self) -> "PasswordResetConfirmRequest":
        self.token = self.token.strip()
        if not self.token:
            raise PydanticCustomError(
                "token_empty",
                "リセットトークンを指定してください",
            )
        if (
            self.new_password_confirm is not None
            and self.new_password != self.new_password_confirm
        ):
            raise PydanticCustomError(
                "password_mismatch",
                "新しいパスワードが一致しません",
            )
        return self


class PasswordResetResponse(BaseModel):
    """パスワードリセット申請・再設定時のレスポンス"""
    message: str


class UserSettingsResponse(BaseModel):
    """ユーザー設定レスポンス"""
    model_config = ConfigDict(from_attributes=True)

    living_environment: str
    page_size: int
    theme: str


class UserSettingsUpdate(BaseModel):
    """ユーザー設定の部分更新リクエスト"""
    living_environment: Optional[LivingEnvironmentLiteral] = None
    page_size: Optional[PageSizeLiteral] = None
    theme: Optional[ThemeLiteral] = None

    @field_validator("living_environment", "theme", mode="before")
    @classmethod
    def _prevent_explicit_null_str_fields(cls, v: object) -> object:
        return reject_explicit_null(v)

    @field_validator("page_size", mode="before")
    @classmethod
    def _validate_page_size_strict_int(cls, v: object) -> object:
        reject_explicit_null(v)
        if isinstance(v, bool) or not isinstance(v, int):
            raise PydanticCustomError("int_type", "整数を入力してください")
        return v


class UserMeResponse(BaseModel):
    """ログイン中ユーザーのプロフィール・設定レスポンス"""
    user_id: int
    name: str
    email: EmailStr
    settings: UserSettingsResponse


class UserProfileUpdate(BaseModel):
    """プロフィール更新リクエスト"""
    name: Optional[UsernameStr] = None
    email: Optional[EmailStr] = None

    @field_validator("name", "email", mode="before")
    @classmethod
    def _prevent_explicit_null(cls, v: object) -> object:
        return reject_explicit_null(v)


class PasswordChangeRequest(BaseModel):
    """ログイン中ユーザーのパスワード変更リクエスト"""
    current_password: str = Field(min_length=1)
    new_password: PasswordStr
    new_password_confirm: Optional[str] = None

    @model_validator(mode="after")
    def validate_password_match(self) -> "PasswordChangeRequest":
        if (
            self.new_password_confirm is not None
            and self.new_password != self.new_password_confirm
        ):
            raise PydanticCustomError(
                "password_mismatch",
                "新しいパスワードが一致しません",
            )
        return self


class PasswordChangeResponse(BaseModel):
    """パスワード変更成功時のレスポンス"""
    message: str
    access_token: str
    token_type: str = "bearer"


class AccountDeleteRequest(BaseModel):
    """アカウント削除（退会）リクエスト"""
    current_password: str = Field(min_length=1)


class AccountDeleteResponse(BaseModel):
    """アカウント削除（退会）レスポンス"""
    message: str