import math
import os
import threading
import time
from collections import OrderedDict, deque

from dotenv import load_dotenv
from fastapi import Depends, HTTPException, status

from app.models.user import User
from app.security import get_current_user

load_dotenv()

DEFAULT_MIN_INTERVAL_SECONDS = 3.0
DEFAULT_WINDOW_SECONDS = 60.0
DEFAULT_MAX_REQUESTS = 5
DEFAULT_GLOBAL_MAX_REQUESTS = 30
DEFAULT_MAX_TRACKED_KEYS = 10_000


def _parse_non_negative_float(env_name: str, default: float) -> float:
    raw = os.getenv(env_name)
    if raw is None:
        return default
    try:
        value = float(raw)
        return value if math.isfinite(value) and value >= 0 else default
    except ValueError:
        return default


def _parse_positive_float(env_name: str, default: float) -> float:
    raw = os.getenv(env_name)
    if raw is None:
        return default
    try:
        value = float(raw)
        return value if math.isfinite(value) and value > 0 else default
    except ValueError:
        return default


def _parse_positive_int(env_name: str, default: int) -> int:
    raw = os.getenv(env_name)
    if raw is None:
        return default
    try:
        value = int(raw)
        return value if value > 0 else default
    except ValueError:
        return default


class SlidingWindowRateLimiter:
    """
    ユーザー単位・グローバル単位で短時間の連続呼び出し・バーストを抑止する
    メモリ上限付きインメモリレート制限器。
    """

    def __init__(
        self,
        *,
        min_interval_seconds: float = DEFAULT_MIN_INTERVAL_SECONDS,
        window_seconds: float = DEFAULT_WINDOW_SECONDS,
        max_requests: int = DEFAULT_MAX_REQUESTS,
        max_keys: int = DEFAULT_MAX_TRACKED_KEYS,
        clock=time.monotonic,
    ):
        if not math.isfinite(min_interval_seconds) or min_interval_seconds < 0:
            min_interval_seconds = DEFAULT_MIN_INTERVAL_SECONDS
        if not math.isfinite(window_seconds) or window_seconds <= 0:
            window_seconds = DEFAULT_WINDOW_SECONDS
        if max_requests <= 0:
            max_requests = DEFAULT_MAX_REQUESTS

        self.min_interval_seconds = min_interval_seconds
        self.window_seconds = window_seconds
        self.max_requests = max_requests
        self.max_keys = max(1, max_keys)
        self._clock = clock
        self._lock = threading.Lock()
        self._history: OrderedDict[object, deque[float]] = OrderedDict()

    def _prune_key(self, key: object, cutoff: float) -> deque[float] | None:
        timestamps = self._history.get(key)
        if timestamps is None:
            return None
        while timestamps and timestamps[0] <= cutoff:
            timestamps.popleft()
        if not timestamps:
            del self._history[key]
            return None
        return timestamps

    def _evict_if_needed(self, cutoff: float) -> None:
        if len(self._history) < self.max_keys:
            return
        expired_keys = [
            k for k, dq in self._history.items() if not dq or dq[-1] <= cutoff
        ]
        for k in expired_keys:
            del self._history[k]
        while len(self._history) >= self.max_keys:
            self._history.popitem(last=False)

    def check_only(self, key: object, now: float | None = None) -> tuple[bool, int]:
        """記録せずに呼び出し可否のみ判定する"""
        current = self._clock() if now is None else now
        cutoff = current - self.window_seconds
        with self._lock:
            timestamps = self._prune_key(key, cutoff)
            if not timestamps:
                return True, 0

            if self.min_interval_seconds > 0:
                elapsed = current - timestamps[-1]
                if elapsed < self.min_interval_seconds:
                    retry_after = max(1, math.ceil(self.min_interval_seconds - elapsed))
                    return False, retry_after

            if len(timestamps) >= self.max_requests:
                oldest = timestamps[0]
                retry_after = max(1, math.ceil(self.window_seconds - (current - oldest)))
                return False, retry_after

            return True, 0

    def check_and_record(self, key: object) -> tuple[bool, int]:
        """
        呼び出し可否を判定し、許可する場合は記録する。
        Returns: (allowed, retry_after_seconds)
        """
        now = self._clock()
        cutoff = now - self.window_seconds
        with self._lock:
            timestamps = self._prune_key(key, cutoff)

            if timestamps:
                if self.min_interval_seconds > 0:
                    elapsed = now - timestamps[-1]
                    if elapsed < self.min_interval_seconds:
                        retry_after = max(1, math.ceil(self.min_interval_seconds - elapsed))
                        return False, retry_after

                if len(timestamps) >= self.max_requests:
                    oldest = timestamps[0]
                    retry_after = max(1, math.ceil(self.window_seconds - (now - oldest)))
                    return False, retry_after

                timestamps.append(now)
                self._history.move_to_end(key)
                return True, 0

            self._evict_if_needed(cutoff)
            self._history[key] = deque([now])
            return True, 0

    def reset(self) -> None:
        with self._lock:
            self._history.clear()


ai_rate_limiter = SlidingWindowRateLimiter(
    min_interval_seconds=_parse_non_negative_float(
        "AI_RATE_LIMIT_MIN_INTERVAL_SECONDS", DEFAULT_MIN_INTERVAL_SECONDS
    ),
    window_seconds=_parse_positive_float(
        "AI_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_WINDOW_SECONDS
    ),
    max_requests=_parse_positive_int(
        "AI_RATE_LIMIT_MAX_REQUESTS", DEFAULT_MAX_REQUESTS
    ),
)

ai_global_rate_limiter = SlidingWindowRateLimiter(
    min_interval_seconds=0.0,
    window_seconds=_parse_positive_float(
        "AI_RATE_LIMIT_WINDOW_SECONDS", DEFAULT_WINDOW_SECONDS
    ),
    max_requests=_parse_positive_int(
        "AI_GLOBAL_RATE_LIMIT_MAX_REQUESTS", DEFAULT_GLOBAL_MAX_REQUESTS
    ),
    max_keys=4,
)

_rate_check_lock = threading.Lock()


def reset_all_ai_rate_limiters() -> None:
    ai_rate_limiter.reset()
    ai_global_rate_limiter.reset()


def enforce_ai_rate_limit(
    current_user: User = Depends(get_current_user),
) -> User:
    """
    AIエンドポイント用のレート制限チェック。
    ユーザー単位制限とシステム全体のグローバル制限の両方を通過した場合のみカウントを記録する。
    """
    with _rate_check_lock:
        user_ok, user_retry = ai_rate_limiter.check_only(current_user.id)
        if not user_ok:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"AI機能の連続呼び出し制限に達しました。{user_retry}秒ほど待ってから再度お試しください。",
                headers={"Retry-After": str(user_retry)},
            )

        global_ok, global_retry = ai_global_rate_limiter.check_only("global")
        if not global_ok:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"現在AI機能へのアクセスが集中しています。{global_retry}秒ほど待ってから再度お試しください。",
                headers={"Retry-After": str(global_retry)},
            )

        ai_rate_limiter.check_and_record(current_user.id)
        ai_global_rate_limiter.check_and_record("global")

    return current_user
