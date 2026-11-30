from datetime import date, datetime, timedelta, timezone, tzinfo
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def _load_app_timezone() -> tzinfo:
    """アプリ基準のタイムゾーン（Asia/Tokyo）を取得する。"""
    try:
        return ZoneInfo("Asia/Tokyo")
    except ZoneInfoNotFoundError:
        # Windows等でtzdata未導入の環境でも安全に動作するようJST(UTC+9)へフォールバック
        return timezone(timedelta(hours=9), name="JST")


APP_TIMEZONE: tzinfo = _load_app_timezone()


def utc_now() -> datetime:
    """タイムゾーン付きの現在UTC時刻を返す（DB保存用）。"""
    return datetime.now(timezone.utc)


def to_jst(dt: datetime) -> datetime:
    """datetimeを日本時間（Asia/Tokyo）へ変換する。naiveな場合はUTCとみなす。"""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(APP_TIMEZONE)


def jst_now(base_time: datetime | None = None) -> datetime:
    """日本時間（Asia/Tokyo）の現在日時を返す。"""
    current = base_time if base_time is not None else utc_now()
    return to_jst(current)


def jst_today(base_time: datetime | None = None) -> date:
    """日本時間（Asia/Tokyo）基準の今日の日付を返す。"""
    return jst_now(base_time).date()
