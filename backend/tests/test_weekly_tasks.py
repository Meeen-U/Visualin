"""Issue #43: 曜日指定・複合曜日の繰り返しタスクの自動テスト"""

from datetime import date, datetime, timezone

import pytest

from app.routers.tasks import _calculate_next_due_date, _parse_weekdays, _serialize_weekdays


def test_weekday_helpers():
    assert _parse_weekdays(None) == []
    assert _parse_weekdays("") == []
    assert _parse_weekdays("4,1,4") == [1, 4]
    assert _serialize_weekdays([4, 1, 4]) == "1,4"
    assert _serialize_weekdays([]) is None
    assert _serialize_weekdays(None) is None


def test_calculate_next_due_date_unit():
    # 2026-06-01=月(0), 06-02=火(1), 06-03=水(2), 06-04=木(3), 06-05=金(4), 06-08=翌月(0), 06-09=翌火(1)
    tue = date(2026, 6, 2)
    wed = date(2026, 6, 3)
    fri = date(2026, 6, 5)
    mon = date(2026, 6, 1)

    # 火・金 [1, 4]
    assert _calculate_next_due_date(tue, "weekly_days", 7, [1, 4], include_base_date=False) == fri
    assert _calculate_next_due_date(wed, "weekly_days", 7, [1, 4], include_base_date=False) == fri
    assert _calculate_next_due_date(fri, "weekly_days", 7, [1, 4], include_base_date=False) == date(2026, 6, 9)

    # include_base_date=True（登録時の直近曜日算出）
    assert _calculate_next_due_date(tue, "weekly_days", 7, [1, 4], include_base_date=True) == tue
    assert _calculate_next_due_date(wed, "weekly_days", 7, [1, 4], include_base_date=True) == fri

    # 単一曜日（毎週月曜 [0]）を月曜に完了 → 7日後の月曜
    assert _calculate_next_due_date(mon, "weekly_days", 7, [0], include_base_date=False) == date(2026, 6, 8)

    # interval_days 互換
    assert _calculate_next_due_date(tue, "interval_days", 3, [], include_base_date=False) == date(2026, 6, 5)


def test_weekly_task_crud_and_switch_repeat_type(client, register_and_login):
    """複合曜日（火・金）タスクの登録・取得・更新（interval_days <-> weekly_days 切替含む）"""
    user = register_and_login("週次ユーザー", "weekly-crud@example.com")
    headers = user["headers"]

    # 重複・順不同 [4, 1, 4] で登録しても [1, 4] に正規化され、frequency_days 未指定時は 7 になる
    create_res = client.post(
        "/api/tasks",
        json={
            "title": "燃えるゴミ出し",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [4, 1, 4],
            "next_due_date": "2026-06-02",
            "category": "ゴミ出し",
        },
        headers=headers,
    )
    assert create_res.status_code == 200, create_res.text
    created = create_res.json()["task"]
    task_id = created["task_id"]
    assert created["repeat_type"] == "weekly_days"
    assert created["repeat_weekdays"] == [1, 4]
    assert created["frequency_days"] == 7
    assert created["next_due_date"] == "2026-06-02"

    # 一覧取得で確認
    list_res = client.get("/api/tasks", headers=headers)
    assert list_res.status_code == 200
    tasks = list_res.json()["tasks"]
    assert len(tasks) == 1
    assert tasks[0]["repeat_type"] == "weekly_days"
    assert tasks[0]["repeat_weekdays"] == [1, 4]

    # weekly_days -> interval_days 切替（repeat_weekdays がクリアされる）
    to_interval_res = client.put(
        f"/api/tasks/{task_id}",
        json={"repeat_type": "interval_days", "frequency_days": 5},
        headers=headers,
    )
    assert to_interval_res.status_code == 200, to_interval_res.text
    updated_interval = to_interval_res.json()["task"]
    assert updated_interval["repeat_type"] == "interval_days"
    assert updated_interval["frequency_days"] == 5
    assert updated_interval["repeat_weekdays"] == []

    # interval_days -> weekly_days 切替（曜日なしは 422）
    missing_days_res = client.put(
        f"/api/tasks/{task_id}",
        json={"repeat_type": "weekly_days"},
        headers=headers,
    )
    assert missing_days_res.status_code == 422

    # interval_days -> weekly_days 切替（曜日指定あり）
    to_weekly_res = client.put(
        f"/api/tasks/{task_id}",
        json={"repeat_type": "weekly_days", "repeat_weekdays": [6, 2]},
        headers=headers,
    )
    assert to_weekly_res.status_code == 200, to_weekly_res.text
    updated_weekly = to_weekly_res.json()["task"]
    assert updated_weekly["repeat_type"] == "weekly_days"
    assert updated_weekly["repeat_weekdays"] == [2, 6]


def test_weekly_task_complete_tue_wed_fri_jst(client, register_and_login, monkeypatch):
    """火・金タスクを火曜・水曜（1日遅れ）・金曜に完了したときの next_due_date 検証（JST 基準）"""
    user = register_and_login("火金ユーザー", "tue-fri@example.com")
    headers = user["headers"]

    create_res = client.post(
        "/api/tasks",
        json={
            "title": "可燃ごみ",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [1, 4],
            "next_due_date": "2026-06-02",
        },
        headers=headers,
    )
    assert create_res.status_code == 200
    task_id = create_res.json()["task"]["task_id"]

    # 1) 火曜（2026-06-01 16:00 UTC = 2026-06-02 01:00 JST）に完了 -> 金曜 2026-06-05
    monkeypatch.setattr(
        "app.routers.tasks.utc_now",
        lambda: datetime(2026, 6, 1, 16, 0, tzinfo=timezone.utc),
    )
    res_tue = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert res_tue.status_code == 200, res_tue.text
    assert res_tue.json()["task"]["next_due_date"] == "2026-06-05"

    # 2) 水曜（1日遅れ: 2026-06-03 10:00 JST = 01:00 UTC）に完了 -> 金曜 2026-06-05
    monkeypatch.setattr(
        "app.routers.tasks.utc_now",
        lambda: datetime(2026, 6, 3, 1, 0, tzinfo=timezone.utc),
    )
    res_wed = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert res_wed.status_code == 200, res_wed.text
    assert res_wed.json()["task"]["next_due_date"] == "2026-06-05"

    # 3) 金曜（2026-06-05 22:00 JST = 13:00 UTC）に完了 -> 翌火曜 2026-06-09
    monkeypatch.setattr(
        "app.routers.tasks.utc_now",
        lambda: datetime(2026, 6, 5, 13, 0, tzinfo=timezone.utc),
    )
    res_fri = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert res_fri.status_code == 200, res_fri.text
    assert res_fri.json()["task"]["next_due_date"] == "2026-06-09"


def test_single_weekday_complete_returns_next_week(client, register_and_login, monkeypatch):
    """単一曜日（毎週月曜 [0]）を月曜に完了すると7日後の月曜になること"""
    user = register_and_login("月曜ユーザー", "mon-only@example.com")
    headers = user["headers"]

    create_res = client.post(
        "/api/tasks",
        json={
            "title": "資源ゴミ",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [0],
            "next_due_date": "2026-06-01",
        },
        headers=headers,
    )
    assert create_res.status_code == 200
    task_id = create_res.json()["task"]["task_id"]

    # 2026-06-01（月曜）に完了 -> 2026-06-08（翌月曜）
    monkeypatch.setattr(
        "app.routers.tasks.utc_now",
        lambda: datetime(2026, 6, 1, 0, 0, tzinfo=timezone.utc),
    )
    res = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert res.status_code == 200, res.text
    assert res.json()["task"]["next_due_date"] == "2026-06-08"


def test_weekly_task_auto_sets_nearest_next_due_date(client, register_and_login, monkeypatch):
    """next_due_date 未指定で weekly_days を登録したとき、直近の指定曜日が自動設定される"""
    user = register_and_login("自動日付ユーザー", "auto-date@example.com")
    headers = user["headers"]

    # 今日 = 2026-06-03（水曜: weekday=2）
    monkeypatch.setattr("app.routers.tasks.jst_today", lambda now=None: date(2026, 6, 3))

    # 水曜を含まない [1, 4]（火・金） -> 直近の金曜 2026-06-05
    res1 = client.post(
        "/api/tasks",
        json={
            "title": "火金タスク",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [1, 4],
        },
        headers=headers,
    )
    assert res1.status_code == 200, res1.text
    assert res1.json()["task"]["next_due_date"] == "2026-06-05"

    # 水曜を含む [2, 5]（水・土） -> 今日（水曜）2026-06-03
    res2 = client.post(
        "/api/tasks",
        json={
            "title": "水土タスク",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [2, 5],
        },
        headers=headers,
    )
    assert res2.status_code == 200, res2.text
    assert res2.json()["task"]["next_due_date"] == "2026-06-03"

    # next_due_date を明示指定した場合は明示指定が優先される
    res3 = client.post(
        "/api/tasks",
        json={
            "title": "明示指定タスク",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [1, 4],
            "next_due_date": "2026-06-12",
        },
        headers=headers,
    )
    assert res3.status_code == 200, res3.text
    assert res3.json()["task"]["next_due_date"] == "2026-06-12"


@pytest.mark.parametrize(
    "payload",
    [
        # 曜日が空
        {"title": "空曜日", "repeat_type": "weekly_days", "repeat_weekdays": []},
        # 曜日が None / 未指定
        {"title": "未指定曜日", "repeat_type": "weekly_days"},
        # 範囲外（7, -1）
        {"title": "範囲外上限", "repeat_type": "weekly_days", "repeat_weekdays": [7]},
        {"title": "範囲外下限", "repeat_type": "weekly_days", "repeat_weekdays": [-1]},
        # bool 混入
        {"title": "真偽値混入", "repeat_type": "weekly_days", "repeat_weekdays": [True]},
        # interval_days で frequency_days 未指定
        {"title": "間隔未指定", "repeat_type": "interval_days"},
        # 不正な repeat_type
        {"title": "不正タイプ", "repeat_type": "monthly", "frequency_days": 30},
    ],
)
def test_weekly_task_validation_errors(client, register_and_login, payload):
    user = register_and_login("検証ユーザー", f"val-{hash(str(payload)) % 100000}@example.com")
    res = client.post("/api/tasks", json=payload, headers=user["headers"])
    assert res.status_code == 422, res.text


def test_interval_days_backward_compatibility_and_update_null_guards(client, register_and_login):
    """既存の interval_days 登録（repeat_type 省略）との互換性と更新時バリデーション"""
    user = register_and_login("互換ユーザー", "compat@example.com")
    headers = user["headers"]

    # repeat_type を省略して従来通り登録できる
    res = client.post(
        "/api/tasks",
        json={"title": "お風呂掃除", "frequency_days": 3, "next_due_date": "2026-06-01"},
        headers=headers,
    )
    assert res.status_code == 200, res.text
    task = res.json()["task"]
    assert task["repeat_type"] == "interval_days"
    assert task["frequency_days"] == 3
    assert task["repeat_weekdays"] == []

    # repeat_type に明示的な null は 422
    null_type_res = client.put(
        f"/api/tasks/{task['task_id']}",
        json={"repeat_type": None},
        headers=headers,
    )
    assert null_type_res.status_code == 422


def test_weekly_task_complete_and_undo_restores_next_due_date(
    client, register_and_login, monkeypatch
):
    """曜日指定タスクの完了 → Undo で next_due_date が元に戻ること"""
    user = register_and_login("Undoユーザー", "weekly-undo@example.com")
    headers = user["headers"]

    create_res = client.post(
        "/api/tasks",
        json={
            "title": "燃えるゴミ",
            "repeat_type": "weekly_days",
            "repeat_weekdays": [1, 4],
            "next_due_date": "2026-06-02",
        },
        headers=headers,
    )
    assert create_res.status_code == 200
    task_id = create_res.json()["task"]["task_id"]

    monkeypatch.setattr(
        "app.routers.tasks.utc_now",
        lambda: datetime(2026, 6, 2, 1, 0, tzinfo=timezone.utc),
    )
    complete_res = client.post(f"/api/tasks/{task_id}/complete", headers=headers)
    assert complete_res.status_code == 200, complete_res.text
    comp_data = complete_res.json()
    assert comp_data["task"]["next_due_date"] == "2026-06-05"
    assert comp_data["previous_next_due_date"] == "2026-06-02"
    assert comp_data["previous_is_completed"] is False

    undo_res = client.post(
        f"/api/tasks/{task_id}/complete/undo",
        json={
            "history_id": comp_data["history_id"],
            "previous_is_completed": comp_data["previous_is_completed"],
            "previous_next_due_date": comp_data["previous_next_due_date"],
        },
        headers=headers,
    )
    assert undo_res.status_code == 200, undo_res.text
    restored = undo_res.json()["task"]
    assert restored["next_due_date"] == "2026-06-02"
    assert restored["is_completed"] is False
    assert restored["repeat_type"] == "weekly_days"
    assert restored["repeat_weekdays"] == [1, 4]
