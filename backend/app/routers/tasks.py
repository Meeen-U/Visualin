from datetime import timedelta
from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.task import Task, TaskHistory
from app.pagination import paginate, paging_query
from app.security import get_current_user
from app.time_utils import jst_today, to_jst, utc_now
from app.schemas.validators import CATEGORY_MAX_LENGTH, ENTITY_ID_MAX, OptionalIsoDate
from app.schemas.task import (
    TASK_FREQUENCY_MAX,
    TaskCreate,
    TaskUpdate,
    TaskResponse,
    TaskListResponse,
    TaskCreateResponse,
    TaskUpdateResponse,
    TaskDeleteResponse,
    TaskHistoryResponse,
    TaskHistoryListResponse,
    TaskCompleteResponse,
    TaskCompleteUndoRequest,
    TaskCompleteUndoResponse,
)

TaskIdPath = Annotated[int, Path(ge=1, le=ENTITY_ID_MAX, description="対象タスクのID")]

router = APIRouter(prefix="/api/tasks", tags=["家事タスク管理"])


def _to_task_response(task: Task) -> TaskResponse:
    """DBのTaksモデルをレスポンス用のスキーマに変換する"""
    return TaskResponse(
        task_id=task.id,
        title=task.title,
        description=task.description,
        frequency_days=task.frequency_days,
        is_completed=task.is_completed,
        next_due_date=task.next_due_date,
        category=task.category,
    )


@router.get("", response_model=TaskListResponse)
def get_tasks(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    paging: tuple[int, int] = Depends(paging_query),
    category: Optional[str] = Query(
        None,
        max_length=CATEGORY_MAX_LENGTH,
        description="カテゴリで絞り込む（未指定なら全件）",
    ),
    due_within_days: Optional[int] = Query(
        None,
        ge=0,
        le=TASK_FREQUENCY_MAX,
        description="今日から指定日数以内に期限が来るタスク（期限切れ含む）に絞り込む",
    ),
    due_before: Annotated[
        OptionalIsoDate,
        Query(description="指定日以前が次回予定日のタスクに絞り込む（YYYY-MM-DD）"),
    ] = None,
    overdue_only: bool = Query(
        False,
        description="期限切れ（今日より前）のタスクのみに絞り込む",
    ),
    is_completed: Optional[bool] = Query(
        None,
        description="完了状態で絞り込む（未指定なら全件）",
    ),
    q: Optional[str] = Query(
        None,
        max_length=100,
        description="タスク名・説明文の部分一致検索キーワード",
    ),
):
    """ログイン中ユーザーのタスク一覧を取得する（DB絞り込み・ページング対応）"""
    page, page_size = paging
    owned = db.query(Task).filter(Task.user_id == current_user.id)
    query = owned
    if isinstance(q, str):
        q_stripped = q.strip()
        if q_stripped:
            escaped = q_stripped.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            query = query.filter(
                or_(
                    Task.title.ilike(pattern, escape="\\"),
                    Task.description.ilike(pattern, escape="\\"),
                )
            )
    if category is not None:
        category_stripped = category.strip()
        if category_stripped:
            query = query.filter(Task.category == category_stripped)
    today = jst_today()
    if overdue_only:
        query = query.filter(
            Task.next_due_date.isnot(None),
            Task.next_due_date < today,
        )
    if due_within_days is not None:
        deadline = today + timedelta(days=due_within_days)
        query = query.filter(
            Task.next_due_date.isnot(None),
            Task.next_due_date <= deadline,
        )
    if due_before is not None:
        query = query.filter(
            Task.next_due_date.isnot(None),
            Task.next_due_date <= due_before,
        )
    if is_completed is not None:
        query = query.filter(Task.is_completed == is_completed)

    query = query.order_by(Task.next_due_date.asc().nulls_last(), Task.id.asc())
    tasks, total = paginate(query, page, page_size)

    categories = [
        name
        for (name,) in (
            owned.filter(Task.category.isnot(None), Task.category != "")
            .with_entities(Task.category)
            .distinct()
            .order_by(Task.category.asc())
            .all()
        )
    ]

    return TaskListResponse(
        tasks=[_to_task_response(t) for t in tasks],
        total=total,
        page=page,
        page_size=page_size,
        categories=categories,
    )


@router.post("", response_model= TaskCreateResponse)
def create_task(
    task_in: TaskCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """新しい家事タスクを登録する"""
    new_task = Task(
        user_id=current_user.id,
        title=task_in.title,
        description=task_in.description,
        frequency_days=task_in.frequency_days,
        next_due_date=task_in.next_due_date,
        category=task_in.category,
        is_completed=False,
    )
    db.add(new_task)
    db.commit()
    db.refresh(new_task)

    return TaskCreateResponse(
        message="タスクを登録しました",
        task=_to_task_response(new_task),
    )


def _get_owned_task(task_id: int, current_user: User, db: Session) -> Task:
    """指定IDかつログイン中ユーザー所有のタスクを取得する共通処理"""
    task = (
        db.query(Task)
        .filter(Task.id == task_id, Task.user_id == current_user.id)
        .first()
    )
    if task is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="タスクが見つかりません")
    return task


@router.put("/{task_id}", response_model=TaskUpdateResponse)
def update_task(
    task_id: TaskIdPath,
    task_in: TaskUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """タスク内容を更新する"""
    task = _get_owned_task(task_id, current_user, db)

    update_data = task_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(task, key, value)

    db.commit()
    db.refresh(task)

    return TaskUpdateResponse(
        message="タスクを更新しました",
        task=_to_task_response(task),
    )


@router.delete("/{task_id}", response_model=TaskDeleteResponse)
def delete_task(
    task_id: TaskIdPath,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """タスクを削除する"""
    task = _get_owned_task(task_id, current_user, db)
    db.delete(task)
    db.commit()
    return TaskDeleteResponse(message="タスクを削除しました")


@router.post("/{task_id}/complete", response_model=TaskCompleteResponse)
def complete_task(
    task_id: TaskIdPath,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    タスクを「完了」にする
    実行履歴を保存し、frequency_daysに基づいて次回予定日を再計算する
    """
    task = _get_owned_task(task_id, current_user, db)

    previous_is_completed = bool(task.is_completed)
    previous_next_due_date = task.next_due_date

    now = utc_now()

    history = TaskHistory(task_id=task.id, status="completed", executed_at=now)
    db.add(history)

    task.is_completed = True
    task.next_due_date = jst_today(now) + timedelta(days=task.frequency_days)

    db.commit()
    db.refresh(task)
    db.refresh(history)

    return TaskCompleteResponse(
        message="タスクを完了として記録しました",
        task=_to_task_response(task),
        history_id=history.id,
        previous_is_completed=previous_is_completed,
        previous_next_due_date=previous_next_due_date,
    )


@router.post("/{task_id}/complete/undo", response_model=TaskCompleteUndoResponse)
def undo_complete_task(
    task_id: TaskIdPath,
    body: TaskCompleteUndoRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """直前のタスク完了操作を取り消し、完了状態・次回予定日・履歴を元に戻す"""
    task = _get_owned_task(task_id, current_user, db)

    history = (
        db.query(TaskHistory)
        .filter(TaskHistory.task_id == task.id, TaskHistory.id == body.history_id)
        .first()
    )
    if history is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="取り消す対象の履歴が見つかりません",
        )

    latest_history = (
        db.query(TaskHistory)
        .filter(TaskHistory.task_id == task.id)
        .order_by(TaskHistory.executed_at.desc(), TaskHistory.id.desc())
        .first()
    )
    if latest_history is None or latest_history.id != history.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="直前の操作ではないため取り消せません",
        )

    db.delete(history)
    task.is_completed = body.previous_is_completed
    task.next_due_date = body.previous_next_due_date
    db.commit()
    db.refresh(task)

    return TaskCompleteUndoResponse(
        message="完了を取り消しました",
        task=_to_task_response(task),
    )


def _to_task_history_response(history: TaskHistory) -> TaskHistoryResponse:
    """DBのTaskHistoryモデルをJST付きレスポンススキーマに変換する"""
    return TaskHistoryResponse(
        id=history.id,
        status=history.status,
        executed_at=to_jst(history.executed_at),
    )


@router.get("/{task_id}/histories", response_model=TaskHistoryListResponse)
def get_task_histories(
    task_id: TaskIdPath,
    limit: int = Query(10, ge=1, le=50, description="取得する直近履歴の最大件数"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """指定タスクの完了履歴を新しい順に取得する"""
    task = _get_owned_task(task_id, current_user, db)

    base_query = db.query(TaskHistory).filter(TaskHistory.task_id == task.id)
    histories = (
        base_query.order_by(TaskHistory.executed_at.desc(), TaskHistory.id.desc())
        .limit(limit)
        .all()
    )
    total = len(histories) if len(histories) < limit else base_query.count()

    return TaskHistoryListResponse(
        histories=[_to_task_history_response(h) for h in histories],
        total=total,
    )