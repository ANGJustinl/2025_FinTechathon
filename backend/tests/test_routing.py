from app.agents.registry import classify


def test_classify_delete():
    assert classify("请删除这一条记录") == "data_delete"


def test_classify_update():
    assert classify("修改一下昨天的支出") == "data_update"


def test_classify_record():
    assert classify("新增一笔支出 午饭 12 元") == "data_record"


def test_classify_analysis():
    assert classify("请分析本周账单") == "spending_advisor"


def test_classify_fallback():
    assert classify("随便聊聊") == "friendly_student"
