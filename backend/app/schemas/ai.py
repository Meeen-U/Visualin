from pydantic import BaseModel, Field

from app.schemas.validators import (
    ENTITY_ID_MAX,
    bounded_int,
    non_empty_single_line_str,
)

AI_TASK_NAME_MAX_LENGTH = 100
AI_SEASON_MAX_LENGTH = 20
AI_LIVING_ENV_MAX_LENGTH = 50


class BreakdownRequest(BaseModel):
    """家事の細分化リクエスト"""
    task_name: non_empty_single_line_str(AI_TASK_NAME_MAX_LENGTH)


class SubtaskItem(BaseModel):
    title: str
    frequency_days: int


class BreakdownGeminiOutput(BaseModel):
    """Gemini response_schema 用の家事細分化出力モデル"""
    subtasks: list[SubtaskItem] = Field(min_length=1, max_length=5)


class BreakdownResponse(BaseModel):
    message: str
    subtasks: list[SubtaskItem]


class ProposeRequest(BaseModel):
    """家事の提案リクエスト"""
    season: non_empty_single_line_str(AI_SEASON_MAX_LENGTH)
    living_environment: non_empty_single_line_str(AI_LIVING_ENV_MAX_LENGTH)


class ProposedTaskItem(BaseModel):
    title: str
    description: str
    frequency_days: int


class ProposeGeminiOutput(BaseModel):
    """Gemini response_schema 用の家事提案出力モデル"""
    proposed_tasks: list[ProposedTaskItem] = Field(min_length=1, max_length=5)


class ProposeResponse(BaseModel):
    message: str
    proposed_tasks: list[ProposedTaskItem]


class PredictRequest(BaseModel):
    """消耗品の購入タイミング予測リクエスト"""
    item_id: bounded_int(ge=1, le=ENTITY_ID_MAX)


class PredictGeminiOutput(BaseModel):
    """Gemini response_schema 用の購入時期予測出力モデル"""
    advice: str = Field(min_length=1)


class PredictResponse(BaseModel):
    message: str
    advice: str
