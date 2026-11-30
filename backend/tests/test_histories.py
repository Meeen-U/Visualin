from datetime import datetime, timezone
from unittest.mock import patch


def _create_task(client, headers, title: str = "風呂掃除", frequency_days: int = 7) -> int:
    res = client.post(
        "/api/tasks",
        headers=headers,
        json={"title": title, "frequency_days": frequency_days},
    )
    assert res.status_code == 200, res.text
    return res.json()["task"]["task_id"]


def _create_item(
    client,
    headers,
    name: str = "トイレットペーパー",
    current_stock: int = 5,
    alert_threshold: int = 2,
) -> int:
    res = client.post(
        "/api/items",
        headers=headers,
        json={
            "name": name,
            "current_stock": current_stock,
            "alert_threshold": alert_threshold,
        },
    )
    assert res.status_code == 200, res.text
    return res.json()["item"]["item_id"]


# =========================================================================
# タスク完了履歴取得 API: GET /api/tasks/{task_id}/histories
# =========================================================================


def test_task_histories_empty_before_completion(client, register_and_login):
    """未完了タスクは履歴が空配列・total=0で返ること"""
    user = register_and_login("履歴ユーザー1", "hist_task_empty@example.com")
    task_id = _create_task(client, user["headers"])

    res = client.get(f"/api/tasks/{task_id}/histories", headers=user["headers"])
    assert res.status_code == 200
    assert res.json() == {"histories": [], "total": 0}


def test_task_histories_ordering_limit_and_jst_timezone(client, register_and_login):
    """タスク完了履歴が新しい順・limit/total正常・JST(+09:00)付きで返ること"""
    user = register_and_login("履歴ユーザー2", "hist_task_order@example.com")
    task_id = _create_task(client, user["headers"])

    # 3回完了（UTC 15:00, 16:00, 17:00 -> JST 翌日 00:00, 01:00, 02:00）
    timestamps = [
        datetime(2026, 5, 1, 15, 0, 0, tzinfo=timezone.utc),
        datetime(2026, 5, 1, 16, 0, 0, tzinfo=timezone.utc),
        datetime(2026, 5, 1, 17, 0, 0, tzinfo=timezone.utc),
    ]
    for ts in timestamps:
        with patch("app.routers.tasks.utc_now", return_value=ts):
            comp_res = client.post(
                f"/api/tasks/{task_id}/complete",
                headers=user["headers"],
            )
            assert comp_res.status_code == 200

    # 全件取得（デフォルト limit=10）
    res = client.get(f"/api/tasks/{task_id}/histories", headers=user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 3
    assert len(data["histories"]) == 3

    # 新しい順（executed_at 降順）かつ JST (+09:00) が付与されていること
    executed_ats = [h["executed_at"] for h in data["histories"]]
    assert executed_ats == [
        "2026-05-02T02:00:00+09:00",
        "2026-05-02T01:00:00+09:00",
        "2026-05-02T00:00:00+09:00",
    ]
    for h in data["histories"]:
        assert h["status"] == "completed"
        assert h["executed_at"].endswith("+09:00")

    # limit=2 指定時は最新2件のみ返り、total は全件数(3)のまま
    limited_res = client.get(
        f"/api/tasks/{task_id}/histories?limit=2",
        headers=user["headers"],
    )
    assert limited_res.status_code == 200
    limited_data = limited_res.json()
    assert limited_data["total"] == 3
    assert len(limited_data["histories"]) == 2
    assert [h["executed_at"] for h in limited_data["histories"]] == [
        "2026-05-02T02:00:00+09:00",
        "2026-05-02T01:00:00+09:00",
    ]

    # limit の範囲外は 422
    assert (
        client.get(f"/api/tasks/{task_id}/histories?limit=0", headers=user["headers"]).status_code
        == 422
    )
    assert (
        client.get(f"/api/tasks/{task_id}/histories?limit=51", headers=user["headers"]).status_code
        == 422
    )


def test_task_histories_ownership_and_not_found(client, register_and_login):
    """他ユーザーのタスクおよび存在しないタスクIDは 404、未認証は 401 になること"""
    user_a = register_and_login("履歴A", "hist_task_a@example.com")
    user_b = register_and_login("履歴B", "hist_task_b@example.com")
    task_id = _create_task(client, user_a["headers"])

    # 未認証 -> 401
    assert client.get(f"/api/tasks/{task_id}/histories").status_code == 401
    # 他ユーザー -> 404
    assert client.get(f"/api/tasks/{task_id}/histories", headers=user_b["headers"]).status_code == 404
    # 存在しないID -> 404
    assert client.get("/api/tasks/999999/histories", headers=user_a["headers"]).status_code == 404


# =========================================================================
# 消耗品操作履歴取得 API: GET /api/items/{item_id}/histories
# =========================================================================


def test_item_histories_empty_before_actions(client, register_and_login):
    """操作前の消耗品は履歴が空配列・total=0で返ること"""
    user = register_and_login("消耗品履歴1", "hist_item_empty@example.com")
    item_id = _create_item(client, user["headers"])

    res = client.get(f"/api/items/{item_id}/histories", headers=user["headers"])
    assert res.status_code == 200
    assert res.json() == {"histories": [], "total": 0}


def test_item_histories_consume_restock_ordering_limit_and_jst(client, register_and_login):
    """消費・補充履歴が新しい順・action_type/quantity_changed正確・limit/total正常・JST(+09:00)付きで返ること"""
    user = register_and_login("消耗品履歴2", "hist_item_order@example.com")
    item_id = _create_item(client, user["headers"], current_stock=5)

    t1 = datetime(2026, 6, 10, 1, 0, 0, tzinfo=timezone.utc)  # JST 10:00
    t2 = datetime(2026, 6, 10, 2, 0, 0, tzinfo=timezone.utc)  # JST 11:00
    t3 = datetime(2026, 6, 10, 3, 0, 0, tzinfo=timezone.utc)  # JST 12:00

    with patch("app.routers.items.utc_now", return_value=t1):
        assert (
            client.post(f"/api/items/{item_id}/consume?quantity=2", headers=user["headers"]).status_code
            == 200
        )
    with patch("app.routers.items.utc_now", return_value=t2):
        assert (
            client.post(
                f"/api/items/{item_id}/restock?restock_quantity=4",
                headers=user["headers"],
            ).status_code
            == 200
        )
    with patch("app.routers.items.utc_now", return_value=t3):
        assert (
            client.post(f"/api/items/{item_id}/consume?quantity=1", headers=user["headers"]).status_code
            == 200
        )

    # 全件取得
    res = client.get(f"/api/items/{item_id}/histories", headers=user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 3
    assert len(data["histories"]) == 3

    assert [
        (h["action_type"], h["quantity_changed"], h["executed_at"])
        for h in data["histories"]
    ] == [
        ("consume", -1, "2026-06-10T12:00:00+09:00"),
        ("restock", 4, "2026-06-10T11:00:00+09:00"),
        ("consume", -2, "2026-06-10T10:00:00+09:00"),
    ]

    # limit=2 指定時は最新2件のみ返り、total は全件数(3)のまま
    limited_res = client.get(
        f"/api/items/{item_id}/histories?limit=2",
        headers=user["headers"],
    )
    assert limited_res.status_code == 200
    limited_data = limited_res.json()
    assert limited_data["total"] == 3
    assert len(limited_data["histories"]) == 2
    assert [
        (h["action_type"], h["quantity_changed"])
        for h in limited_data["histories"]
    ] == [
        ("consume", -1),
        ("restock", 4),
    ]

    # limit の範囲外は 422
    assert (
        client.get(f"/api/items/{item_id}/histories?limit=0", headers=user["headers"]).status_code
        == 422
    )
    assert (
        client.get(f"/api/items/{item_id}/histories?limit=51", headers=user["headers"]).status_code
        == 422
    )


def test_item_histories_ownership_and_not_found(client, register_and_login):
    """他ユーザーの消耗品および存在しない消耗品IDは 404、未認証は 401 になること"""
    user_a = register_and_login("消耗品履歴A", "hist_item_a@example.com")
    user_b = register_and_login("消耗品履歴B", "hist_item_b@example.com")
    item_id = _create_item(client, user_a["headers"])

    # 未認証 -> 401
    assert client.get(f"/api/items/{item_id}/histories").status_code == 401
    # 他ユーザー -> 404
    assert client.get(f"/api/items/{item_id}/histories", headers=user_b["headers"]).status_code == 404
    # 存在しないID -> 404
    assert client.get("/api/items/999999/histories", headers=user_a["headers"]).status_code == 404
