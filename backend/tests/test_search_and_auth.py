# =========================================================================
# Issue #42: ログインレスポンスのユーザー情報付与 & タスク・消耗品のキーワード検索テスト
# =========================================================================


def test_login_response_includes_user_info(client, register_and_login):
    """ログイン成功時のレスポンスに user (user_id, name, email) が含まれること"""
    registered = register_and_login("検索テスト花子", "hanako@example.com", "pass12345")

    res = client.post(
        "/api/auth/login",
        json={"email": "hanako@example.com", "password": "pass12345"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["message"] == "ログインに成功しました"
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert "user" in body
    assert body["user"] == {
        "user_id": registered["user"]["user_id"],
        "name": "検索テスト花子",
        "email": "hanako@example.com",
    }


def test_tasks_keyword_search_title_description_and_filters(client, register_and_login):
    """GET /api/tasks?q=... で title / description 部分一致検索・他フィルタ併用・categories 全件維持を検証"""
    user_a = register_and_login("ユーザーA", "task_search_a@example.com")
    user_b = register_and_login("ユーザーB", "task_search_b@example.com")

    tasks_to_create = [
        {
            "title": "エアコンフィルター掃除",
            "description": None,  # description が NULL でも title 一致でヒットすること
            "frequency_days": 30,
            "category": "リビング",
        },
        {
            "title": "排水口クリーニング",
            "description": "キッチンのフィルターとゴミ受けを洗う",
            "frequency_days": 7,
            "category": "キッチン",
        },
        {
            "title": "玄関の掃き掃除",
            "description": "ほうきで砂を掃き出す",
            "frequency_days": 7,
            "category": "玄関",
        },
    ]
    for payload in tasks_to_create:
        r = client.post("/api/tasks", headers=user_a["headers"], json=payload)
        assert r.status_code == 200

    # 他ユーザーの同名キーワードタスクはヒットしないことの確認用
    r_other = client.post(
        "/api/tasks",
        headers=user_b["headers"],
        json={
            "title": "別ユーザーのフィルター掃除",
            "description": "他人のデータ",
            "frequency_days": 14,
            "category": "寝室",
        },
    )
    assert r_other.status_code == 200

    # 1) 「フィルター」で検索 → title 一致(description=None) と description 一致の2件がヒット、不一致と他ユーザー分は除外
    res = client.get(
        "/api/tasks",
        params={"q": "フィルター"},
        headers=user_a["headers"],
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
    titles = {t["title"] for t in data["tasks"]}
    assert titles == {"エアコンフィルター掃除", "排水口クリーニング"}
    # categories は絞り込み前のユーザー全タスク基準を維持すること
    assert data["categories"] == ["キッチン", "リビング", "玄関"]

    # 2) category フィルタとの併用
    res_combined = client.get(
        "/api/tasks",
        params={"q": "フィルター", "category": "キッチン"},
        headers=user_a["headers"],
    )
    assert res_combined.status_code == 200
    combined_data = res_combined.json()
    assert combined_data["total"] == 1
    assert combined_data["tasks"][0]["title"] == "排水口クリーニング"
    assert combined_data["categories"] == ["キッチン", "リビング", "玄関"]

    # 3) 空白のみの q はフィルタなし（全件取得）として扱うこと
    res_blank = client.get(
        "/api/tasks",
        params={"q": "   "},
        headers=user_a["headers"],
    )
    assert res_blank.status_code == 200
    assert res_blank.json()["total"] == 3

    # 4) max_length=100 を超える q は 422 となること
    res_too_long = client.get(
        "/api/tasks",
        params={"q": "あ" * 101},
        headers=user_a["headers"],
    )
    assert res_too_long.status_code == 422


def test_tasks_keyword_search_escapes_like_wildcards(client, register_and_login):
    """GET /api/tasks?q=... で % / _ / \\ がワイルドカードとして誤動作しないこと"""
    user = register_and_login("ワイルドカード検証", "task_escape@example.com")

    samples = [
        {"title": "湿度100%対策", "description": "除湿機を回す", "frequency_days": 7},
        {"title": "湿度1000対策", "description": "ダミー", "frequency_days": 7},
        {"title": "型番A_B点検", "description": None, "frequency_days": 30},
        {"title": "型番AXB点検", "description": "A_Bではない", "frequency_days": 30},
        {"title": "通常タスク", "description": "C:\\temp\\log の整理", "frequency_days": 14},
    ]
    # 4番目の description に "A_B" を含めないように調整
    samples[3]["description"] = "別型番の点検"

    for payload in samples:
        r = client.post("/api/tasks", headers=user["headers"], json=payload)
        assert r.status_code == 200

    # '%' のエスケープ検証: "100%" で "湿度1000対策" がヒットしないこと
    res_pct = client.get("/api/tasks", params={"q": "100%"}, headers=user["headers"])
    assert res_pct.status_code == 200
    assert [t["title"] for t in res_pct.json()["tasks"]] == ["湿度100%対策"]

    # '_' のエスケープ検証: "A_B" で "型番AXB点検" がヒットしないこと
    res_under = client.get("/api/tasks", params={"q": "A_B"}, headers=user["headers"])
    assert res_under.status_code == 200
    assert [t["title"] for t in res_under.json()["tasks"]] == ["型番A_B点検"]

    # '\\' のエスケープ検証
    res_bs = client.get("/api/tasks", params={"q": "C:\\temp"}, headers=user["headers"])
    assert res_bs.status_code == 200
    assert [t["title"] for t in res_bs.json()["tasks"]] == ["通常タスク"]


def test_items_keyword_search_preserves_alert_count_and_escapes_wildcards(
    client, register_and_login
):
    """GET /api/items?q=... で name 部分一致検索・alert_count/categories 全件基準維持・%/_ エスケープを検証"""
    user = register_and_login("消耗品検索ユーザー", "item_search@example.com")

    items_to_create = [
        {
            "name": "食器用洗剤 詰め替え",
            "current_stock": 3,
            "alert_threshold": 1,  # 非アラート
            "category": "キッチン",
        },
        {
            "name": "洗濯洗剤 100%天然",
            "current_stock": 1,
            "alert_threshold": 2,  # アラート対象 (1)
            "category": "洗面所",
        },
        {
            "name": "洗濯ネット 1000枚組",
            "current_stock": 5,
            "alert_threshold": 1,  # 非アラート
            "category": "洗面所",
        },
        {
            "name": "トイレットペーパー_ダブル",
            "current_stock": 0,
            "alert_threshold": 2,  # アラート対象 (2)
            "category": "トイレ",
        },
        {
            "name": "トイレットペーパーXダブル",
            "current_stock": 4,
            "alert_threshold": 1,  # 非アラート
            "category": "トイレ",
        },
    ]
    for payload in items_to_create:
        r = client.post("/api/items", headers=user["headers"], json=payload)
        assert r.status_code == 200

    # 1) 「洗剤」で部分一致検索 → 2件ヒットし、alert_count は全件基準(2件)、categories も全件基準を維持
    res = client.get("/api/items", params={"q": "洗剤"}, headers=user["headers"])
    assert res.status_code == 200
    data = res.json()
    assert data["total"] == 2
    assert {i["name"] for i in data["items"]} == {
        "食器用洗剤 詰め替え",
        "洗濯洗剤 100%天然",
    }
    assert data["alert_count"] == 2
    assert data["categories"] == ["キッチン", "トイレ", "洗面所"]

    # 2) アラート対象を含まない検索結果でも alert_count が 2 のまま維持されること
    res_kitchen = client.get(
        "/api/items", params={"q": "食器用"}, headers=user["headers"]
    )
    assert res_kitchen.status_code == 200
    kitchen_data = res_kitchen.json()
    assert kitchen_data["total"] == 1
    assert kitchen_data["items"][0]["name"] == "食器用洗剤 詰め替え"
    assert kitchen_data["alert_count"] == 2

    # 3) '%' のエスケープ検証: "100%" で "洗濯ネット 1000枚組" がヒットしないこと
    res_pct = client.get("/api/items", params={"q": "100%"}, headers=user["headers"])
    assert res_pct.status_code == 200
    assert [i["name"] for i in res_pct.json()["items"]] == ["洗濯洗剤 100%天然"]

    # 4) '_' のエスケープ検証: "ペーパー_ダブル" で "トイレットペーパーXダブル" がヒットしないこと
    res_under = client.get(
        "/api/items", params={"q": "ペーパー_ダブル"}, headers=user["headers"]
    )
    assert res_under.status_code == 200
    assert [i["name"] for i in res_under.json()["items"]] == [
        "トイレットペーパー_ダブル"
    ]
