import logging
import os
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)


def _parse_bool_env(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def get_frontend_base_url() -> str:
    return (os.getenv("FRONTEND_URL") or "http://localhost:5173").strip().rstrip("/")


def build_password_reset_url(raw_token: str) -> str:
    base_url = get_frontend_base_url()
    encoded_token = quote(raw_token, safe="")
    return f"{base_url}/password-reset?token={encoded_token}"


def send_password_reset_email(
    to_email: str,
    raw_token: str,
    expire_minutes: int,
) -> None:
    """
    パスワード再設定案内を送信する。
    MAIL_MODE=console（デフォルト）の場合は開発向けにコンソール出力し、
    MAIL_MODE=smtp の場合は SMTP サーバー経由でメール送信する。
    """
    reset_url = build_password_reset_url(raw_token)
    mail_mode = (os.getenv("MAIL_MODE") or "console").strip().lower()

    subject = "【びじゅありん】パスワード再設定のご案内"
    body = (
        "パスワード再設定のリクエストを受け付けました。\n"
        f"以下のURLから{expire_minutes}分以内に新しいパスワードを設定してください。\n\n"
        f"{reset_url}\n\n"
        "このリンクは1回限り有効です。\n"
        "心当たりがない場合は、このメールを破棄してください。\n"
    )

    if mail_mode != "smtp":
        message_lines = [
            "========================================",
            "[Password Reset Mail (Console Mode)]",
            f"To: {to_email}",
            f"Expires in: {expire_minutes} minutes",
            f"Reset URL: {reset_url}",
            "========================================",
        ]
        output = "\n".join(message_lines)
        print(output, flush=True)
        logger.info("Password reset mail printed to console for %s", to_email)
        return

    smtp_host = (os.getenv("SMTP_HOST") or "").strip()
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_username = (os.getenv("SMTP_USERNAME") or "").strip()
    smtp_password = os.getenv("SMTP_PASSWORD") or ""
    from_email = (os.getenv("SMTP_FROM_EMAIL") or smtp_username).strip()
    use_ssl = _parse_bool_env("SMTP_USE_SSL", False)
    use_tls = _parse_bool_env("SMTP_USE_TLS", not use_ssl)

    if not smtp_host or not from_email:
        logger.error(
            "SMTP設定が不完全なためパスワードリセットメールを送信できませんでした "
            "(SMTP_HOST / SMTP_FROM_EMAIL を確認してください)"
        )
        return

    email_msg = EmailMessage()
    email_msg["Subject"] = subject
    email_msg["From"] = from_email
    email_msg["To"] = to_email
    email_msg.set_content(body)

    try:
        if use_ssl:
            with smtplib.SMTP_SSL(smtp_host, smtp_port, timeout=10) as server:
                if smtp_username:
                    server.login(smtp_username, smtp_password)
                server.send_message(email_msg)
        else:
            with smtplib.SMTP(smtp_host, smtp_port, timeout=10) as server:
                server.ehlo()
                if use_tls:
                    server.starttls()
                    server.ehlo()
                if smtp_username:
                    server.login(smtp_username, smtp_password)
                server.send_message(email_msg)
    except Exception:
        logger.exception("パスワードリセットメールの送信に失敗しました")
