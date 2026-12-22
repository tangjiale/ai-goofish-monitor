from src.services.hard_condition_service import normalize_hard_checks


def test_hard_condition_evidence_verifies_source_and_rejects_invented_quotes():
    record = {"商品信息": {"商品标题": "iPad Pro 2021 M1，128ＧＢ", "商品描述": "屏幕有更换记录。"}}
    result = normalize_hard_checks([
        {"condition": "容量 128GB", "status": "met", "source": "title", "evidence": "128GB"},
        {"condition": "未换屏", "status": "unmet", "source": "description", "evidence": "屏幕有更换记录"},
        {"condition": "电池 90%以上", "status": "met", "source": "description", "evidence": "健康度 95%"},
        {"condition": "序列号匹配", "status": "met", "source": "image", "image_index": 2, "evidence": "读到序列号"},
        {"condition": "Wi-Fi 版", "status": "met", "source": "image", "image_index": 1, "evidence": "系统信息显示 Wi-Fi"},
    ], record, image_count=1)
    assert [item["status"] for item in result] == ["met", "unmet", "unknown", "unknown", "met"]
    assert result[2] == {"condition": "电池 90%以上", "status": "unknown", "source": "none"}
    assert result[4]["image_index"] == 1


def test_hard_conditions_downgrade_conflicts_and_ignore_malformed_optional_payload():
    record = {"商品信息": {"商品标题": "iPad Pro", "商品描述": "卖家说保修中，也说已过保"}}
    result = normalize_hard_checks([
        None,
        {"condition": "仍有保修", "status": "met", "source": "description", "evidence": "保修中"},
        {"condition": "仍有保修", "status": "unmet", "source": "description", "evidence": "已过保"},
        {"condition": "原装", "status": {}, "source": [], "evidence": "原装"},
    ], record, image_count=0)
    assert [x["status"] for x in result] == ["unknown", "unknown"]
    assert normalize_hard_checks(None, record, image_count=0) == []


def test_seller_credit_requires_full_platform_label_and_known_credit():
    record = {"卖家信息": {"卖家信用等级": "卖家信用极好"}, "商品信息": {"商品描述": "卖家信用优秀"}}
    checks = [
        {"condition": "信用极好", "status": "met", "source": "seller_credit", "evidence": "卖家信用极好"},
        {"condition": "伪造信用", "status": "met", "source": "seller_credit", "evidence": "卖家信用优秀"},
        {"condition": "不完整信用", "status": "met", "source": "seller_credit", "evidence": "好"},
    ]
    assert [c["status"] for c in normalize_hard_checks(checks, record, image_count=0)] == ["met", "unknown", "unknown"]
    record["卖家信息"]["卖家信用等级"] = "暂无"
    assert normalize_hard_checks([{**checks[0], "evidence": "暂无"}], record, image_count=0)[0]["status"] == "unknown"
    record["卖家信息"]["卖家信用等级"] = "卖家信用较差"
    assert normalize_hard_checks([{**checks[0], "status": "unmet", "evidence": "卖家信用较差"}], record, image_count=0)[0]["status"] == "unmet"
