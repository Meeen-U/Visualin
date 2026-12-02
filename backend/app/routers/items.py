from typing import Annotated, Optional
from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.item import Item, ItemHistory
from app.pagination import paginate, paging_query
from app.security import get_current_user
from app.time_utils import to_jst, utc_now
from app.schemas.validators import CATEGORY_MAX_LENGTH, ENTITY_ID_MAX
from app.schemas.item import (
    ITEM_QUANTITY_MAX,
    ITEM_QUANTITY_MIN,
    ITEM_STOCK_MAX,
    ItemCreate,
    ItemUpdate,
    ItemResponse,
    ItemListResponse,
    ItemCreateResponse,
    ItemUpdateResponse,
    ItemDeleteResponse,
    ItemHistoryResponse,
    ItemHistoryListResponse,
    ItemStockUpdateResponse,
    ItemRestockResponse,
    ItemUndoResponse,
)

ItemIdPath = Annotated[int, Path(ge=1, le=ENTITY_ID_MAX, description="対象消耗品のID")]

router = APIRouter(prefix="/api/items", tags=["日用品・消耗品管理"])


def _to_item_response(item: Item) -> ItemResponse:
    """DBのItemモデルをレスポンス用のスキーマに変換する"""
    return ItemResponse(
        item_id=item.id,
        name=item.name,
        current_stock=item.current_stock,
        alert_threshold=item.alert_threshold,
        purchase_cycle=item.purchase_cycle,
        category=item.category,
        is_alert=item.is_alert,
    )


@router.get("", response_model=ItemListResponse)
def get_items(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    paging: tuple[int, int] = Depends(paging_query),
    category: Optional[str] = Query(
        None,
        max_length=CATEGORY_MAX_LENGTH,
        description="カテゴリで絞り込む（未指定なら全件）",
    ),
    is_alert: Optional[bool] = Query(
        None,
        description="在庫アラート状態で絞り込む（true: アラート品のみ, false: 通常品のみ, 未指定: 全件）",
    ),
    q: Optional[str] = Query(
        None,
        max_length=100,
        description="消耗品名の部分一致検索キーワード",
    ),
):
    """ログイン中ユーザーの消耗品一覧・在庫を取得する（DB絞り込み・ページング対応）"""
    page, page_size = paging
    owned = db.query(Item).filter(Item.user_id == current_user.id)
    query = owned
    if isinstance(q, str):
        q_stripped = q.strip()
        if q_stripped:
            escaped = q_stripped.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            pattern = f"%{escaped}%"
            query = query.filter(Item.name.ilike(pattern, escape="\\"))
    if category is not None:
        category_stripped = category.strip()
        if category_stripped:
            query = query.filter(Item.category == category_stripped)
    if is_alert is True:
        query = query.filter(Item.is_alert)
    elif is_alert is False:
        query = query.filter(~Item.is_alert)

    query = query.order_by(
        Item.is_alert.desc(),
        Item.id.asc(),
    )
    items, total = paginate(query, page, page_size)

    categories = [
        name
        for (name,) in (
            owned.filter(Item.category.isnot(None), Item.category != "")
            .with_entities(Item.category)
            .distinct()
            .order_by(Item.category.asc())
            .all()
        )
    ]
    alert_count = owned.filter(Item.is_alert).count()

    return ItemListResponse(
        items=[_to_item_response(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        categories=categories,
        alert_count=alert_count,
    )


@router.post("", response_model=ItemCreateResponse)
def create_item(
    item_in: ItemCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """新しい消耗品を登録する"""
    new_item = Item(
        user_id=current_user.id,
        name=item_in.name,
        current_stock=item_in.current_stock,
        alert_threshold=item_in.alert_threshold,
        purchase_cycle=item_in.purchase_cycle,
        category=item_in.category,
    )
    db.add(new_item)
    db.commit()
    db.refresh(new_item)

    return ItemCreateResponse(
        message="消耗品を登録しました",
        item=_to_item_response(new_item),
    )


def _get_owned_item(item_id: int, current_user: User, db: Session) -> Item:
    """指定IDかつログイン中ユーザー所有の消耗品を取得する共通処理"""
    item = (
        db.query(Item)
        .filter(Item.id == item_id, Item.user_id == current_user.id)
        .first()
    )
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="消耗品が見つかりません")
    return item

@router.put("/{item_id}", response_model=ItemUpdateResponse)
def update_item(
    item_id: ItemIdPath,
    item_in: ItemUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """消耗品の残量・情報を更新する（汎用更新）"""
    item = _get_owned_item(item_id, current_user, db)

    update_data = item_in.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(item, key, value)
    
    db.commit()
    db.refresh(item)

    return ItemUpdateResponse(
        message="消耗品情報を更新しました",
        item=_to_item_response(item),
    )


@router.delete("/{item_id}", response_model=ItemDeleteResponse)
def delete_item(
    item_id: ItemIdPath,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """消耗品を削除する"""
    item = _get_owned_item(item_id, current_user, db)
    db.delete(item)
    db.commit()
    return ItemDeleteResponse(message="消耗品を削除しました")


@router.post("/{item_id}/consume", response_model=ItemStockUpdateResponse)
def consume_item(
    item_id: ItemIdPath,
    quantity: int = Query(
        1,
        ge=ITEM_QUANTITY_MIN,
        le=ITEM_QUANTITY_MAX,
        description="消費する数量（1以上）",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    消耗品を使用して残量を減らす
    """
    item = _get_owned_item(item_id, current_user, db)

    if item.current_stock - quantity < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="残量が不足しているため、その数量は減らせません",
        )
    
    previous_stock = item.current_stock
    item.current_stock -= quantity

    history = ItemHistory(
        item_id=item.id,
        action_type="consume",
        quantity_changed=-quantity,
        executed_at=utc_now(),
    )
    db.add(history)
    db.commit()
    db.refresh(item)
    db.refresh(history)

    return ItemStockUpdateResponse(
        message="残量を更新しました",
        item=_to_item_response(item),
        history_id=history.id,
        previous_stock=previous_stock,
    )


@router.post("/{item_id}/restock", response_model=ItemRestockResponse)
def restock_item(
    item_id: ItemIdPath,
    restock_quantity: int = Query(
        ...,
        ge=ITEM_QUANTITY_MIN,
        le=ITEM_QUANTITY_MAX,
        description="補充する数量（1以上）",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    消耗品の購入完了を記録し、残量を補充する
    """
    item = _get_owned_item(item_id, current_user, db)

    if item.current_stock + restock_quantity > ITEM_STOCK_MAX:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"在庫数の上限（{ITEM_STOCK_MAX}）を超えるため補充できません",
        )

    previous_stock = item.current_stock
    item.current_stock += restock_quantity

    history = ItemHistory(
        item_id=item.id,
        action_type="restock",
        quantity_changed=restock_quantity,
        executed_at=utc_now(),
    )
    db.add(history)
    db.commit()
    db.refresh(item)
    db.refresh(history)

    return ItemRestockResponse(
        message="購入を記録し、残量を更新しました",
        item=_to_item_response(item),
        history_id=history.id,
        previous_stock=previous_stock,
    )


@router.post("/{item_id}/histories/{history_id}/undo", response_model=ItemUndoResponse)
def undo_item_history(
    item_id: ItemIdPath,
    history_id: int = Path(ge=1, le=ENTITY_ID_MAX, description="取り消す履歴のID"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """直前の消耗品操作（消費・補充）を取り消し、在庫数と履歴を元に戻す"""
    item = _get_owned_item(item_id, current_user, db)

    history = (
        db.query(ItemHistory)
        .filter(ItemHistory.item_id == item.id, ItemHistory.id == history_id)
        .first()
    )
    if history is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="取り消す対象の履歴が見つかりません",
        )

    latest_history = (
        db.query(ItemHistory)
        .filter(ItemHistory.item_id == item.id)
        .order_by(ItemHistory.executed_at.desc(), ItemHistory.id.desc())
        .first()
    )
    if latest_history is None or latest_history.id != history.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="直前の操作ではないため取り消せません",
        )

    restored_stock = item.current_stock - history.quantity_changed
    if restored_stock < 0 or restored_stock > ITEM_STOCK_MAX:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="在庫数を元に戻せません",
        )

    item.current_stock = restored_stock
    db.delete(history)
    db.commit()
    db.refresh(item)

    return ItemUndoResponse(
        message="操作を取り消しました",
        item=_to_item_response(item),
    )


def _to_item_history_response(history: ItemHistory) -> ItemHistoryResponse:
    """DBのItemHistoryモデルをJST付きレスポンススキーマに変換する"""
    return ItemHistoryResponse(
        id=history.id,
        action_type=history.action_type,
        quantity_changed=history.quantity_changed,
        executed_at=to_jst(history.executed_at),
    )


@router.get("/{item_id}/histories", response_model=ItemHistoryListResponse)
def get_item_histories(
    item_id: ItemIdPath,
    limit: int = Query(10, ge=1, le=50, description="取得する直近履歴の最大件数"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """指定消耗品の消費・補充履歴を新しい順に取得する"""
    item = _get_owned_item(item_id, current_user, db)

    base_query = db.query(ItemHistory).filter(ItemHistory.item_id == item.id)
    histories = (
        base_query.order_by(ItemHistory.executed_at.desc(), ItemHistory.id.desc())
        .limit(limit)
        .all()
    )
    total = len(histories) if len(histories) < limit else base_query.count()

    return ItemHistoryListResponse(
        histories=[_to_item_history_response(h) for h in histories],
        total=total,
    )