from __future__ import annotations
import re
from typing import Dict, Any, Optional

# 轻量正则意图解析，覆盖常见句式；复杂情况交给 Orchestrator LLM 决策
CATEGORY_HINTS = {
    "餐饮": ["食堂", "外卖", "奶茶", "聚餐", "早餐", "午餐", "晚餐"],
    "学习": ["打印", "教材", "资料", "考证", "报名"],
    "生活": ["超市", "日用品", "衣物", "洗护", "校园网"],
    "娱乐": ["电影", "游戏", "社团", "活动"],
    "兼职收入": ["兼职", "发工资", "打工"],
}

PERIOD_HINTS = {
    "今天": "today",
    "昨日": "yesterday",
    "昨天": "yesterday",
    "本周": "week",
    "这周": "week",
    "本月": "month",
    "这个月": "month",
    "这学期": "term",
}

_amount_re = re.compile(r"(?P<amt>\d+(?:\.\d+)?)\s*(?:元|rmb|人民币)?")


def _guess_category(text: str) -> str:
    for cat, kws in CATEGORY_HINTS.items():
        for kw in kws:
            if kw in text:
                return cat
    return "餐饮"  # 默认


def parse_user_intent(text: str) -> Dict[str, Any]:
    t = text.strip()

    # 删除
    m = re.search(r"删除.*?(?:交易|记录)?\s*(?P<id>\d+)", t)
    if m:
        return {"tool_name": "delete_transaction", "tool_args": {"transaction_id": int(m.group("id"))}}

    # 修改金额或描述
    m = re.search(r"修改.*?(?:交易|记录)?\s*(?P<id>\d+).*?(?:(?:到|为)\s*(?P<amt>\d+(?:\.\d+)?))?", t)
    if m:
        args: Dict[str, Any] = {"transaction_id": int(m.group("id"))}
        if m.group("amt"):
            args["new_amount"] = float(m.group("amt"))
        return {"tool_name": "modify_transaction", "tool_args": args}

    # 记录支出/收入
    if re.search(r"(记录|新增).*(支出|消费)", t):
        amt_m = _amount_re.search(t)
        amt = float(amt_m.group("amt")) if amt_m else 0.0
        cat = _guess_category(t)
        return {"tool_name": "record_transaction", "tool_args": {"amount": amt, "category": cat, "description": t, "direction": "expense"}}
    if re.search(r"(记录|新增).*(收入)", t):
        amt_m = _amount_re.search(t)
        amt = float(amt_m.group("amt")) if amt_m else 0.0
        return {"tool_name": "record_transaction", "tool_args": {"amount": amt, "category": "兼职收入", "description": t, "direction": "income"}}

    # 设置预算
    if "预算" in t:
        amt_m = _amount_re.search(t)
        amt = float(amt_m.group("amt")) if amt_m else 0.0
        cat = _guess_category(t)
        period = "monthly"
        if "周" in t:
            period = "weekly"
        return {"tool_name": "set_budget", "tool_args": {"category": cat, "amount": amt, "period": period, "note": t}}

    # 分析账单
    if "分析" in t or "账单" in t:
        per = None
        for k, v in PERIOD_HINTS.items():
            if k in t:
                per = v
                break
        return {"tool_name": "analyze_bill", "tool_args": {"period_type": per or "week"}}

    # 查询消费
    if "查询" in t or "花了" in t:
        cat = ""
        kw = ""
        for c, kws in CATEGORY_HINTS.items():
            if any(kwd in t for kwd in kws):
                cat = c
                break
        # 模糊关键词抓取一个词（简单策略）
        m = re.search(r"查询(.*)", t)
        if m:
            kw = m.group(1).strip()
        return {"tool_name": "query_consumption", "tool_args": {"category": cat, "keyword": kw}}

    # 资产负债
    if "资产" in t or "负债" in t:
        return {"tool_name": "assets_liabilities", "tool_args": {}}

    # 金钱建议
    if "建议" in t or "怎么花" in t:
        return {"tool_name": "financial_advice", "tool_args": {"question": t}}

    return {}
