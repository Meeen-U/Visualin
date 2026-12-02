from datetime import date, datetime
from typing import Annotated, Literal, Optional
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator, model_validator
from pydantic_core import PydanticCustomError

from app.schemas.validators import (
    ENTITY_ID_MAX,
    OptionalCategoryStr,
    OptionalIsoDate,
    StrictBoolField,
    bounded_int,
    non_empty_single_line_str,
    optional_multiline_str,
    reject_explicit_null,
)

TASK_TITLE_MAX_LENGTH = 100
TASK_DESCRIPTION_MAX_LENGTH = 1000
TASK_FREQUENCY_MIN = 1
TASK_FREQUENCY_MAX = 3650

TaskTitleStr = non_empty_single_line_str(TASK_TITLE_MAX_LENGTH)
OptionalTaskDescriptionStr = optional_multiline_str(TASK_DESCRIPTION_MAX_LENGTH)
TaskFrequencyDays = bounded_int(ge=TASK_FREQUENCY_MIN, le=TASK_FREQUENCY_MAX)
RepeatType = Literal["interval_days", "weekly_days"]


def _validate_optional_weekdays(v: object) -> Optional[list[int]]:
    """曜日配列を検証し、0..6（0=月..6=日）の昇順・重複除去済みリストに正規化する"""
    if v is None:
        return None
    if not isinstance(v, list):
        raise PydanticCustomError("weekdays_type", "曜日は0〜6の整数配列で指定してください")
    normalized: set[int] = set()
    for item in v:
        if isinstance(item, bool) or not isinstance(item, int):
            raise PydanticCustomError("weekday_int_type", "曜日は0〜6の整数で指定してください")
        if item < 0 or item > 6:
            raise PydanticCustomError("weekday_range", "曜日は0〜6の整数で指定してください")
        normalized.add(item)
    return sorted(normalized)


OptionalRepeatWeekdays = Annotated[Optional[list[int]], BeforeValidator(_validate_optional_weekdays)]


class TaskCreate(BaseModel):
    """タスク新規登録時のリクエスト"""
    title: TaskTitleStr
    description: OptionalTaskDescriptionStr = None
    repeat_type: RepeatType = "interval_days"
    frequency_days: Optional[TaskFrequencyDays] = None
    repeat_weekdays: OptionalRepeatWeekdays = None
    next_due_date: OptionalIsoDate = None
    category: OptionalCategoryStr = None

    @model_validator(mode="after")
    def _validate_repeat_settings(self) -> "TaskCreate":
        if self.repeat_type == "weekly_days":
            if not self.repeat_weekdays:
                raise PydanticCustomError(
                    "repeat_weekdays_required",
                    "曜日を1つ以上選択してください",
                )
            if self.frequency_days is None:
                self.frequency_days = 7
        else:
            if self.frequency_days is None:
                raise PydanticCustomError(
                    "frequency_days_required",
                    "繰り返し間隔（日）を入力してください",
                )
            self.repeat_weekdays = None
        return self


class TaskUpdate(BaseModel):
    """タスク更新時のリクエスト（すべて任意項目）"""
    title: Optional[TaskTitleStr] = None
    description: OptionalTaskDescriptionStr = None
    repeat_type: Optional[RepeatType] = None
    frequency_days: Optional[TaskFrequencyDays] = None
    repeat_weekdays: OptionalRepeatWeekdays = None
    next_due_date: OptionalIsoDate = None
    category: OptionalCategoryStr = None
    is_completed: Optional[StrictBoolField] = None

    @field_validator("title", "frequency_days", "repeat_type", "is_completed", mode="before")
    @classmethod
    def _prevent_explicit_null(cls, v: object) -> object:
        return reject_explicit_null(v)


class TaskResponse(BaseModel):
    """タスク情報のレスポンス"""
    model_config = ConfigDict(from_attributes=True)

    task_id: int
    title: str
    description: Optional[str] = None
    repeat_type: RepeatType = "interval_days"
    frequency_days: int
    repeat_weekdays: list[int] = []
    is_completed: bool
    next_due_date: Optional[date] = None
    category: Optional[str] = None


class TaskListResponse(BaseModel):
    """タスク一覧レスポンス"""
    tasks: list[TaskResponse]
    total: int
    page: int
    page_size: int
    categories: list[str] = []


class TaskCreateResponse(BaseModel):
    message: str
    task: TaskResponse


class TaskUpdateResponse(BaseModel):
    message: str
    task: TaskResponse


class TaskDeleteResponse(BaseModel):
    message: str


class TaskHistoryResponse(BaseModel):
    """タスク完了履歴のレスポンス"""
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    executed_at: datetime


class TaskHistoryListResponse(BaseModel):
    """タスク完了履歴一覧のレスポンス"""
    histories: list[TaskHistoryResponse]
    total: int


class TaskCompleteResponse(BaseModel):
    message: str
    task: TaskResponse
    history_id: int
    previous_is_completed: bool
    previous_next_due_date: Optional[date] = None


class TaskCompleteUndoRequest(BaseModel):
    """タスク完了取り消し時のリクエスト"""
    history_id: int = Field(..., ge=1, le=ENTITY_ID_MAX)
    previous_is_completed: bool
    previous_next_due_date: Optional[date] = None


class TaskCompleteUndoResponse(BaseModel):
    """タスク完了取り消し時のレスポンス"""
    message: str
    task: TaskResponse
