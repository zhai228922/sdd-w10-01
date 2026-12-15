"""0B 測試：專門測 service.py 的規則。
不測資料庫細節（那是 0A 的事）、不測 AI 提示詞（那是 0C 的事），只驗證 service 層的回傳格式 {"ok": ..., "message": ..., "data": ...} 與判斷邏輯。
"""
import pytest

import service

# ---------------- 基礎功能測試（正常路徑） ----------------
def test_report_found_normal(db):
    assert service.report_found(db, "雨傘", "圖書館")["ok"] is True

@pytest.mark.parametrize("item_id, claimer, expected_ok", [
    (1, "王小明", True),      # 存在且未認領的 1 號物品
    (99, "王小明", False),    # 不存在的物品編號 99
])
def test_claim(sample_db, item_id, claimer, expected_ok):
    assert service.claim(sample_db, item_id, claimer)["ok"] is expected_ok

# ---------------- 邊界條件與參數驗證測試 ----------------
@pytest.mark.parametrize("category, location, expected_ok", [
    ("雨傘", "圖書館", True),
    ("學生證", "餐廳", True),
    ("不存在的分類", "圖書館", False),
    ("雨傘", "火星", False),
    (None, "圖書館", False),
])
def test_report_found_cases(db, category, location, expected_ok):
    res = service.report_found(db, category, location, "黑色折疊傘")
    assert res["ok"] is expected_ok
    if expected_ok:
        assert "id" in res["data"]

def test_claim_without_item_id_fails(db):
    res = service.claim(db, None, "王小明")
    assert res["ok"] is False
    assert "編號" in res["message"]

def test_search_returns_matching_count(db):
    service.report_found(db, "雨傘", "圖書館", "藍色長柄雨傘")
    service.report_found(db, "學生證", "餐廳", "學生證")

    res_umbrella = service.search(db, category="雨傘")
    assert res_umbrella["ok"] is True
    assert len(res_umbrella["data"]["items"]) == 1

    res_lib = service.search(db, location="圖書館")
    assert res_lib["ok"] is True
    assert len(res_lib["data"]["items"]) == 1

# ---------------- 業務邏輯與認領限制測試 ----------------
from config import MAX_CLAIMS_PER_PERSON

def test_search_requires_filter(db):
    res = service.search(db)
    assert res["ok"] is False

def test_search_no_match_returns_empty_list(db):
    res = service.search(db, category="雨傘", location="圖書館")
    assert res["ok"] is True
    assert res["data"]["items"] == []

@pytest.mark.parametrize("bad_claimer", [None, "", "   "])
def test_claim_empty_claimer_fails(db, bad_claimer):
    r = service.report_found(db, "雨傘", "圖書館", "紅傘")
    res = service.claim(db, r["data"]["id"], bad_claimer)
    assert res["ok"] is False

def test_claim_already_claimed_fails(db):
    r = service.report_found(db, "雨傘", "圖書館", "紅傘")
    item_id = r["data"]["id"]
    assert service.claim(db, item_id, "王小明")["ok"] is True
    res2 = service.claim(db, item_id, "李小華")
    assert res2["ok"] is False
    assert "已經被認領" in res2["message"]

def test_claim_exceeds_max_limit(db):
    for i in range(MAX_CLAIMS_PER_PERSON):
        r = service.report_found(db, "雨傘", "圖書館", f"傘{i}")
        assert service.claim(db, r["data"]["id"], "王小明")["ok"] is True

    extra = service.report_found(db, "學生證", "餐廳", "多出來的一張卡")
    res = service.claim(db, extra["data"]["id"], "王小明")
    assert res["ok"] is False
    assert "上限" in res["message"]

def test_stats_returns_rows(db):
    service.report_found(db, "雨傘", "圖書館", "藍傘")
    res = service.stats(db)
    assert res["ok"] is True
    assert "rows" in res["data"]

@pytest.mark.parametrize("empty_text", [None, "", "   "])
def test_handle_message_empty_input_fails(db, empty_text):
    res = service.handle_message(db, empty_text, "王小明", lambda p: "")
    assert res["ok"] is False

def test_handle_message_routes_with_mock_ai(db):
    # 1. 登記路線
    r1 = service.handle_message(db, "我在圖書館撿到一把雨傘", "王小明", lambda p: "登記|雨傘|圖書館")
    assert r1["ok"] is True
    item_id = r1["data"]["id"]

    # 2. 查詢路線
    r2 = service.handle_message(db, "我想找雨傘", "王小明", lambda p: "查詢|雨傘|未知")
    assert r2["ok"] is True
    assert len(r2["data"]["items"]) == 1

    # 3. 認領路線
    r3 = service.handle_message(db, f"我要認領 {item_id} 號", "王小明", lambda p: "認領|未知|未知")
    assert r3["ok"] is True

    # 4. 無法辨識路線
    r4 = service.handle_message(db, "今天天氣真好", "王小明", lambda p: "未知|未知|未知")
    assert r4["ok"] is False
 # ---------------- W12 第一輪 ----------------
def test_w12_count_waiting(sample_db):
   assert service.count_waiting(sample_db) == 3
   # ---------------- W12 第二輪 ----------------
@pytest.mark.parametrize("claim_ids, expected", [
    ([], 3),
    ([1], 2),
    ([1, 2], 1),
])
def test_w12_count_waiting_after_claims(sample_db, claim_ids, expected):
    for item_id in claim_ids:
        service.claim(sample_db, item_id, "小明")
    assert service.count_waiting(sample_db) == expected


# ---------------- W14 第一輪 ----------------
def test_w14_report_message_has_office_hours(db):
    result = service.report_found(db, "雨傘", "圖書館")
    assert result["ok"] is True
    assert "9:00" in result["message"]


