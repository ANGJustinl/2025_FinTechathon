from __future__ import annotations
from typing import Any, List, Optional
from datetime import datetime, timedelta, date
from sqlalchemy.orm import Session

from .clients.qwen_client import chat_completion_sync
from .agents.prompts import (
    FULL_STUDENT_FINANCE_ASSISTANT_PROMPT,
    FULL_CONSUMPTION_ANALYST_PROMPT,
    FULL_DATA_RECORDING_PROMPT,
    FULL_DATA_UPDATE_PROMPT,
    FULL_DATA_DELETE_PROMPT,
)
from .database import Transaction, Budget, Asset, Liability, User

# 工具函数均返回 dict，LangGraph 可再包装为消息。


def get_current_datetime_tool() -> str:
    """获取当前时间字符串。"""
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')


def _ensure_user(db: Session, user_id: int) -> User:
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id, name=f"user_{user_id}")
        db.add(user)
        db.commit()
        db.refresh(user)
    return user


def record_transaction_tool(db: Session, user_id: int, amount: float, category: str, description: str = "", sub_type: str = "", place: str = "", direction: str = "expense", transaction_date: Optional[str] = None):
    _ensure_user(db, user_id)
    
    # 优先使用传入的日期，否则使用当前时间
    created_time = datetime.fromisoformat(transaction_date) if transaction_date else datetime.now()

    tx = Transaction(
        user_id=user_id,
        amount=amount,
        category=category,
        description=description,
        sub_type=sub_type,
        place=place,
        direction=direction,
        created_at=created_time, # 显式设置时间
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)

    prompt = FULL_DATA_RECORDING_PROMPT.format(
        user_question=f"新增记录: {category} {amount}",
        context_snapshot=f"amount={amount}, category={category}, description={description}, date={created_time.strftime('%Y-%m-%d')}",
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"请确认并判断合理性: 金额={amount}, 类型={category}, 描述={description}, 日期={created_time.strftime('%Y-%m-%d')}"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "record_transaction_tool", "status": "ok", "transaction_id": tx.id, "llm_feedback": reply}


def set_budget_tool(db: Session, user_id: int, category: str, amount: float, period: str = "monthly", note: str = ""):
    _ensure_user(db, user_id)
    budget = Budget(user_id=user_id, category=category, amount=amount, period=period, note=note)
    db.add(budget)
    db.commit()
    db.refresh(budget)

    prompt = FULL_STUDENT_FINANCE_ASSISTANT_PROMPT.format(
        user_question=f"设置预算 {category} {amount}/{period}",
        user_financial_data=f"budget category={category} amount={amount} period={period}",
        transaction_details="",
        budget_details=f"[{category}:{amount}]",
        asset_liability_details="",
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"给我一些预算管理建议: {category} {amount}/{period}"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "set_budget_tool", "status": "ok", "budget_id": budget.id, "llm_feedback": reply}


def _compute_range(period_type: str):
    now = datetime.now()
    today = date.today()
    if period_type == "today":
        start = datetime.combine(today, datetime.min.time())
    elif period_type == "yesterday":
        y = today - timedelta(days=1)
        start = datetime.combine(y, datetime.min.time())
        now = datetime.combine(y, datetime.max.time())
    elif period_type == "week":
        start = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time())
    elif period_type == "month":
        start = datetime.combine(today.replace(day=1), datetime.min.time())
    elif period_type == "term":
        # 简单学期逻辑：若月份在 3-8 认为春夏学期从3月1；否则秋冬学期从9月1
        if today.month in range(3, 9):
            start = datetime(today.year, 3, 1)
        else:
            start = datetime(today.year, 9, 1)
    else:  # 默认一周
        start = datetime.combine(today - timedelta(days=today.weekday()), datetime.min.time())
    return start, now

def analyze_bill_tool(db: Session, user_id: int, period_type: str = "week"):
    _ensure_user(db, user_id)
    start, end = _compute_range(period_type or "week")
    txs = db.query(Transaction).filter(Transaction.user_id == user_id, Transaction.created_at >= start, Transaction.created_at <= end).order_by(Transaction.created_at.desc()).all()
    rows = [f"{t.created_at} | {t.amount} | {t.category} | {t.sub_type} | {t.place} | {t.description}" for t in txs]
    formatted = "\n" + "\n".join(rows) if rows else "(无记录)"

    prompt = FULL_CONSUMPTION_ANALYST_PROMPT.format(
        transaction_details=formatted,
        user_question=f"分析 {period_type} 账单",
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"请输出表格与建议, period={period_type}"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "analyze_bill_tool", "status": "ok", "analysis": reply}


def query_consumption_tool(db: Session, user_id: int, keyword: str = "", category: str = "", limit: int = 50, period_type: str | None = None):
    _ensure_user(db, user_id)
    q = db.query(Transaction).filter(Transaction.user_id == user_id)
    if period_type:
        start, end = _compute_range(period_type)
        q = q.filter(Transaction.created_at >= start, Transaction.created_at <= end)
    if category:
        q = q.filter(Transaction.category == category)
    if keyword:
        q = q.filter(Transaction.description.contains(keyword))
    txs = q.order_by(Transaction.created_at.desc()).limit(limit).all()
    total = sum(t.amount for t in txs if t.direction == "expense")
    formatted = "\n".join([f"{t.created_at} | {t.amount} | {t.category} | {t.description}" for t in txs])

    prompt = FULL_STUDENT_FINANCE_ASSISTANT_PROMPT.format(
        user_question=f"查询消费: keyword={keyword} category={category}",
        user_financial_data=formatted,
        transaction_details=formatted,
        budget_details="",
        asset_liability_details="",
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"总额={total}, 请格式化并给建议"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "query_consumption_tool", "status": "ok", "total": total, "result": reply}


def get_financial_advice_tool(db: Session, user_id: int, question: str):
    _ensure_user(db, user_id)
    txs = db.query(Transaction).filter(Transaction.user_id == user_id).order_by(Transaction.created_at.desc()).limit(100).all()
    budgets = db.query(Budget).filter(Budget.user_id == user_id).all()
    assets = db.query(Asset).filter(Asset.user_id == user_id).all()
    liabilities = db.query(Liability).filter(Liability.user_id == user_id).all()

    tx_lines = [f"{t.created_at}|{t.amount}|{t.category}" for t in txs]
    budget_lines = [f"{b.category}:{b.amount}/{b.period}" for b in budgets]
    asset_lines = [f"{a.name}:{a.amount}" for a in assets]
    liability_lines = [f"{l.name}:{l.amount}" for l in liabilities]

    prompt = FULL_STUDENT_FINANCE_ASSISTANT_PROMPT.format(
        user_question=question,
        user_financial_data="\n".join(tx_lines),
        transaction_details="\n".join(tx_lines),
        budget_details="\n".join(budget_lines),
        asset_liability_details="资产:" + ",".join(asset_lines) + " 负债:" + ",".join(liability_lines),
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"请基于所有数据回答: {question}"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "get_financial_advice_tool", "status": "ok", "advice": reply}


def manage_assets_liabilities_tool(db: Session, user_id: int):
    _ensure_user(db, user_id)
    assets = db.query(Asset).filter(Asset.user_id == user_id).all()
    liabilities = db.query(Liability).filter(Liability.user_id == user_id).all()
    asset_lines = [f"{a.name}:{a.amount}" for a in assets]
    liability_lines = [f"{l.name}:{l.amount}" for l in liabilities]

    prompt = FULL_STUDENT_FINANCE_ASSISTANT_PROMPT.format(
        user_question="资产负债管理分析",
        user_financial_data="",
        transaction_details="",
        budget_details="",
        asset_liability_details="资产:" + ",".join(asset_lines) + " 负债:" + ",".join(liability_lines),
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": "请生成资产负债表与管理建议"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "manage_assets_liabilities_tool", "status": "ok", "report": reply}


def modify_transaction_tool(db: Session, user_id: int, transaction_id: int, new_amount: float | None = None, new_desc: str | None = None):
    _ensure_user(db, user_id)
    tx = db.query(Transaction).filter(Transaction.user_id == user_id, Transaction.id == transaction_id).first()
    if not tx:
        return {"tool": "modify_transaction_tool", "status": "not_found"}
    before = f"{tx.id}|{tx.amount}|{tx.description}"
    if new_amount is not None:
        tx.amount = new_amount
    if new_desc is not None:
        tx.description = new_desc
    db.commit()
    db.refresh(tx)
    after = f"{tx.id}|{tx.amount}|{tx.description}"

    prompt = FULL_DATA_UPDATE_PROMPT.format(
        user_question=f"修改交易 {transaction_id}",
        existing_records=before,
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"修改后数据: {after}"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "modify_transaction_tool", "status": "ok", "transaction_id": tx.id, "llm_feedback": reply}


def delete_transaction_tool(db: Session, user_id: int, transaction_id: int):
    _ensure_user(db, user_id)
    tx = db.query(Transaction).filter(Transaction.user_id == user_id, Transaction.id == transaction_id).first()
    if not tx:
        return {"tool": "delete_transaction_tool", "status": "not_found"}
    snapshot = f"{tx.id}|{tx.amount}|{tx.category}|{tx.description}"
    db.delete(tx)
    db.commit()

    prompt = FULL_DATA_DELETE_PROMPT.format(
        user_question=f"删除交易 {transaction_id}",
        existing_records=snapshot,
    )
    messages = [
        {"role": "system", "content": prompt},
        {"role": "user", "content": f"已删除记录: {snapshot}"},
    ]
    reply = chat_completion_sync(messages)
    return {"tool": "delete_transaction_tool", "status": "ok", "deleted_id": transaction_id, "llm_feedback": reply}


TOOL_REGISTRY = {
    "record_transaction": record_transaction_tool,
    "set_budget": set_budget_tool,
    "analyze_bill": analyze_bill_tool,
    "query_consumption": query_consumption_tool,
    "financial_advice": get_financial_advice_tool,
    "assets_liabilities": manage_assets_liabilities_tool,
    "modify_transaction": modify_transaction_tool,
    "delete_transaction": delete_transaction_tool,
    "get_now": lambda db, user_id: {"tool": "get_now", "now": get_current_datetime_tool()}, # 保留以防万一
}

__all__ = ["TOOL_REGISTRY"]
