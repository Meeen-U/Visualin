"""ワンタップ操作（タスク完了・消耗品消費・消耗品補充）の Undo API テスト"""


def _create_task(client, headers, title="洗濯", frequency_days=3, next_due_date="2026-12-01"):
    payload = {
        "title": title,
        "frequency_days": frequency_days,
        "next_due_date": next_due_date,
    }
    res = client.post("/api/tasks", json=payload, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()["task"]


def _create_item(client, headers, name="洗剤", current_stock=5, alert_threshold=2):
    payload = {
        "name": name,
        "current_stock": current_stock,
        "alert_threshold": alert_threshold,
    }
    res = client.post("/api/items", json=payload, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()["item"]


def test_task_complete_and_undo_restores_state_and_history(client, register_and_login):
    """タスク完了 → Undo で is_completed, next_due_date, 履歴件数が元に戻ること"""
    user = register_and_login("Undo太郎", "undo-task@example.com")
    headers = user["headers"]

    task = _create_task(client, headers, title="風呂掃除", frequency_days=7, next_due_date="2026-11-25")
    task_id = task["task_id"]
    assert task["is_completed"] is False
    assert task["next_due_date"] == "2026-11-25"

    # 完了操作
    complete_res = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert complete_res.status_code == 200, complete_res.text
    complete_data = complete_res.json()
    assert complete_data["task"]["is_completed"] is True
    assert complete_data["history_id"] >= 1
    assert complete_data["previous_is_completed"] is False
    assert complete_data["previous_next_due_date"] == "2026-11-25"

    # 履歴が1件増えていること
    hist_res = client.get(f"/api/tasks/{task_id}/histories", headers=headers)
    assert hist_res.status_code == 200
    assert hist_res.json()["total"] == 1

    # Undo 実行
    undo_res = client.post(
        f"/api/tasks/{task_id}/complete/undo",
        json={
            "history_id": complete_data["history_id"],
            "previous_is_completed": complete_data["previous_is_completed"],
            "previous_next_due_date": complete_data["previous_next_due_date"],
        },
        headers=headers,
    )
    assert undo_res.status_code == 200, undo_res.text
    undo_data = undo_res.json()
    assert undo_data["message"] == "完了を取り消しました"
    assert undo_data["task"]["is_completed"] is False
    assert undo_data["task"]["next_due_date"] == "2026-11-25"

    # 履歴が0件に戻っていること
    hist_after = client.get(f"/api/tasks/{task_id}/histories", headers=headers)
    assert hist_after.status_code == 200
    assert hist_after.json()["total"] == 0


def test_item_consume_and_restock_undo_restores_stock_and_history(client, register_and_login):
    """消耗品消費 → Undo、消耗品補充 → Undo で current_stock と履歴件数が元に戻ること"""
    user = register_and_login("Undo花子", "undo-item@example.com")
    headers = user["headers"]

    item = _create_item(client, headers, name="ティッシュ", current_stock=3, alert_threshold=2)
    item_id = item["item_id"]

    # 消費操作（3 -> 2、アラート状態になる）
    consume_res = client.post(f"/api/items/{item_id}/consume?quantity=1", headers=headers)
    assert consume_res.status_code == 200, consume_res.text
    consume_data = consume_res.json()
    assert consume_data["item"]["current_stock"] == 2
    assert consume_data["item"]["is_alert"] is True
    assert consume_data["previous_stock"] == 3
    assert consume_data["history_id"] >= 1

    hist_res = client.get(f"/api/items/{item_id}/histories", headers=headers)
    assert hist_res.status_code == 200
    assert hist_res.json()["total"] == 1

    # 消費の Undo（2 -> 3、アラート解除）
    undo_consume_res = client.post(
        f"/api/items/{item_id}/histories/{consume_data['history_id']}/undo",
        headers=headers,
    )
    assert undo_consume_res.status_code == 200, undo_consume_res.text
    undo_consume_data = undo_consume_res.json()
    assert undo_consume_data["message"] == "操作を取り消しました"
    assert undo_consume_data["item"]["current_stock"] == 3
    assert undo_consume_data["item"]["is_alert"] is False

    hist_after_consume_undo = client.get(f"/api/items/{item_id}/histories", headers=headers)
    assert hist_after_consume_undo.status_code == 200
    assert hist_after_consume_undo.json()["total"] == 0

    # 補充操作（3 -> 8）
    restock_res = client.post(f"/api/items/{item_id}/restock?restock_quantity=5", headers=headers)
    assert restock_res.status_code == 200, restock_res.text
    restock_data = restock_res.json()
    assert restock_data["item"]["current_stock"] == 8
    assert restock_data["previous_stock"] == 3
    assert restock_data["history_id"] >= 1

    # 補充の Undo（8 -> 3）
    undo_restock_res = client.post(
        f"/api/items/{item_id}/histories/{restock_data['history_id']}/undo",
        headers=headers,
    )
    assert undo_restock_res.status_code == 200, undo_restock_res.text
    assert undo_restock_res.json()["item"]["current_stock"] == 3

    hist_after_restock_undo = client.get(f"/api/items/{item_id}/histories", headers=headers)
    assert hist_after_restock_undo.status_code == 200
    assert hist_after_restock_undo.json()["total"] == 0


def test_undo_non_latest_history_returns_409(client, register_and_login):
    """連続操作後に1つ前の履歴を Undo しようとすると 409 になること"""
    user = register_and_login("連続操作", "undo-conflict@example.com")
    headers = user["headers"]

    # タスクの連続完了
    task = _create_task(client, headers)
    task_id = task["task_id"]
    first_complete = client.post(f"/api/tasks/{task_id}/complete", headers=headers).json()
    second_complete = client.post(f"/api/tasks/{task_id}/complete", headers=headers).json()
    assert first_complete["history_id"] != second_complete["history_id"]

    res_task_conflict = client.post(
        f"/api/tasks/{task_id}/complete/undo",
        json={
            "history_id": first_complete["history_id"],
            "previous_is_completed": first_complete["previous_is_completed"],
            "previous_next_due_date": first_complete["previous_next_due_date"],
        },
        headers=headers,
    )
    assert res_task_conflict.status_code == 409
    assert res_task_conflict.json()["detail"] == "直前の操作ではないため取り消せません"

    # 消耗品の連続操作
    item = _create_item(client, headers, current_stock=5)
    item_id = item["item_id"]
    first_consume = client.post(f"/api/items/{item_id}/consume?quantity=1", headers=headers).json()
    second_restock = client.post(f"/api/items/{item_id}/restock?restock_quantity=2", headers=headers).json()
    assert first_consume["history_id"] != second_restock["history_id"]

    res_item_conflict = client.post(
        f"/api/items/{item_id}/histories/{first_consume['history_id']}/undo",
        headers=headers,
    )
    assert res_item_conflict.status_code == 409
    assert res_item_conflict.json()["detail"] == "直前の操作ではないため取り消せません"


def test_undo_not_found_other_user_and_unauthenticated(client, register_and_login):
    """存在しない履歴・他ユーザーのリソースは 404、未認証は 401 になること"""
    owner = register_and_login("所有者", "undo-owner@example.com")
    other = register_and_login("他人", "undo-other@example.com")

    task = _create_task(client, owner["headers"])
    task_id = task["task_id"]
    complete_data = client.post(f"/api/tasks/{task_id}/complete", headers=owner["headers"]).json()

    item = _create_item(client, owner["headers"], current_stock=4)
    item_id = item["item_id"]
    consume_data = client.post(
        f"/api/items/{item_id}/consume?quantity=1",
        headers=owner["headers"],
    ).json()

    # 存在しない履歴 ID -> 404
    res_missing_task_hist = client.post(
        f"/api/tasks/{task_id}/complete/undo",
        json={
            "history_id": 99999,
            "previous_is_completed": False,
            "previous_next_due_date": None,
        },
        headers=owner["headers"],
    )
    assert res_missing_task_hist.status_code == 404
    assert res_missing_task_hist.json()["detail"] == "取り消す対象の履歴が見つかりません"

    res_missing_item_hist = client.post(
        f"/api/items/{item_id}/histories/99999/undo",
        headers=owner["headers"],
    )
    assert res_missing_item_hist.status_code == 404
    assert res_missing_item_hist.json()["detail"] == "取り消す対象の履歴が見つかりません"

    # 他ユーザーのリソース -> 404
    res_other_task = client.post(
        f"/api/tasks/{task_id}/complete/undo",
        json={
            "history_id": complete_data["history_id"],
            "previous_is_completed": complete_data["previous_is_completed"],
            "previous_next_due_date": complete_data["previous_next_due_date"],
        },
        headers=other["headers"],
    )
    assert res_other_task.status_code == 404

    res_other_item = client.post(
        f"/api/items/{item_id}/histories/{consume_data['history_id']}/undo",
        headers=other["headers"],
    )
    assert res_other_item.status_code == 404

    # 未認証 -> 401
    res_unauth_task = client.post(
        f"/api/tasks/{task_id}/complete/undo",
        json={
            "history_id": complete_data["history_id"],
            "previous_is_completed": complete_data["previous_is_completed"],
            "previous_next_due_date": complete_data["previous_next_due_date"],
        },
    )
    assert res_unauth_task.status_code == 401

    res_unauth_item = client.post(
        f"/api/items/{item_id}/histories/{consume_data['history_id']}/undo",
    )
    assert res_unauth_item.status_code == 401


def test_item_undo_out_of_range_stock_returns_400(client, register_and_login):
    """補充後に手動で在庫を減らして負の在庫になる場合は 400 になること"""
    user = register_and_login("境界テスト", "undo-bounds@example.com")
    headers = user["headers"]

    item = _create_item(client, headers, current_stock=2)
    item_id = item["item_id"]
    restock_data = client.post(
        f"/api/items/{item_id}/restock?restock_quantity=5",
        headers=headers,
    ).json()
    assert restock_data["item"]["current_stock"] == 7

    # 手動更新で在庫を 1 に減らす
    upd = client.put(f"/api/items/{item_id}", json={"current_stock": 1}, headers=headers)
    assert upd.status_code == 200

    # 補充(+5)を Undo しようとすると 1 - 5 = -4 < 0 のため 400
    undo_res = client.post(
        f"/api/items/{item_id}/histories/{restock_data['history_id']}/undo",
        headers=headers,
    )
    assert undo_res.status_code == 400
    assert undo_res.json()["detail"] == "在庫数を元に戻せません"
