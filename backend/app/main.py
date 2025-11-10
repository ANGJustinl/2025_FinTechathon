from __future__ import annotations
from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from fastapi.middleware.cors import CORSMiddleware
from .schemas import ChatRequest, ChatResponse, ChatRequestCompat
from .graph import executor  # 保留原简单执行器以兼容旧接口
from .agents.prompts import AGENT_MAP
from .agent_workflow import workflow
from .database import init_db, SessionLocal
from .database import Transaction, Budget
from sqlalchemy import func
from .storage import save_message, get_recent_messages
from .intent_parse import parse_user_intent
from .config import get_settings

settings = get_settings()

app = FastAPI(title="Student Finance Multi-Agent API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health")
async def health():
    return {"status": "ok", "model": settings.model_name}

@app.get("/agents")
async def agents():
    return {"agents": list(AGENT_MAP.keys())}

@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequestCompat):
    """旧简单路由接口：保留兼容，不使用新工作流。"""
    try:
        result = await executor.ainvoke(req.model_dump())
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    return ChatResponse(**result)


@app.post("/chat/workflow")
async def chat_workflow(req: ChatRequest):
    """新LangGraph工作流入口，支持多轮与工具调用。"""
    db = SessionLocal()
    try:
        init_db()  # 确保表存在
        # 加载历史并注入
        history_msgs = []
        for m in get_recent_messages(db, req.user_id, limit=30):
            history_msgs.append({"role": m.role, "content": m.content})

        # 先写入本次用户消息
        save_message(db, req.user_id, "user", req.input)

        intent = parse_user_intent(req.input)
        initial_state = {
            "messages": history_msgs + [{"role": "user", "content": req.input}],
            "user_id": req.user_id,
            "db_session": db,
            "suggested_tool_name": intent.get("tool_name"),
            "suggested_tool_args": intent.get("tool_args"),
        }
        result = await workflow.ainvoke(initial_state)
        # 从结果中提取最后一条AI消息内容
        messages = result.get("messages", [])
        final_content = ""
        for m in reversed(messages):
            if hasattr(m, "content"):
                final_content = m.content
                break
            elif isinstance(m, dict) and "content" in m:
                final_content = m["content"]
                break
        if final_content:
            save_message(db, req.user_id, "assistant", final_content)
        return ChatResponse(agent="workflow", output=final_content)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()


@app.get("/transactions")
async def list_transactions(user_id: int, limit: int = 50):
    """列出最近的交易记录（默认50条）。未来可扩展时间过滤。"""
    db = SessionLocal()
    try:
        init_db()
        q = db.query(Transaction).filter(Transaction.user_id == user_id).order_by(Transaction.created_at.desc()).limit(limit)
        rows = []
        for t in q.all():
            rows.append({
                "id": t.id,
                "amount": t.amount,
                "category": t.category,
                "sub_type": t.sub_type,
                "place": t.place,
                "description": t.description,
                "direction": t.direction,
                "created_at": t.created_at.isoformat(),
            })
        return {"items": rows, "count": len(rows)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()

# ==== Budget API Models ====
class BudgetCreate(BaseModel):
    user_id: int = Field(..., description="用户ID")
    category: str = Field(..., description="预算类别")
    amount: float = Field(..., description="预算金额")
    period: str = Field("monthly", description="周期: monthly/week/term")
    note: str | None = Field(None, description="备注")

class BudgetUpdate(BaseModel):
    amount: float | None = None
    note: str | None = None
    period: str | None = None

@app.get("/budgets")
async def list_budgets(user_id: int, period: str | None = None):
    """列出用户的预算，可按周期过滤"""
    db = SessionLocal()
    try:
        init_db()
        q = db.query(Budget).filter(Budget.user_id == user_id).order_by(Budget.created_at.desc())
        if period:
            q = q.filter(Budget.period == period)
        rows = []
        for b in q.all():
            rows.append({
                "id": b.id,
                "category": b.category,
                "amount": b.amount,
                "period": b.period,
                "note": b.note,
                "created_at": b.created_at.isoformat(),
            })
        return {"items": rows, "count": len(rows)}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()

@app.post("/budgets")
async def create_budget(payload: BudgetCreate):
    db = SessionLocal()
    try:
        init_db()
        budget = Budget(user_id=payload.user_id, category=payload.category, amount=payload.amount, period=payload.period, note=payload.note)
        db.add(budget)
        db.commit()
        db.refresh(budget)
        return {"id": budget.id}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()

@app.patch("/budgets/{budget_id}")
async def update_budget(budget_id: int, payload: BudgetUpdate):
    db = SessionLocal()
    try:
        init_db()
        b = db.query(Budget).filter(Budget.id == budget_id).first()
        if not b:
            raise HTTPException(status_code=404, detail="budget not found")
        if payload.amount is not None:
            b.amount = payload.amount
        if payload.note is not None:
            b.note = payload.note
        if payload.period is not None:
            b.period = payload.period
        db.commit()
        db.refresh(b)
        return {"id": b.id, "updated": True}
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()

@app.delete("/budgets/{budget_id}")
async def delete_budget(budget_id: int):
    db = SessionLocal()
    try:
        init_db()
        b = db.query(Budget).filter(Budget.id == budget_id).first()
        if not b:
            raise HTTPException(status_code=404, detail="budget not found")
        db.delete(b)
        db.commit()
        return {"deleted": True}
    except HTTPException:
        raise
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()

@app.get("/analysis/overview")
async def analysis_overview(user_id: int):
    """基础消费分析：按类别汇总总额 + 最近7天每日支出趋势。"""
    db = SessionLocal()
    try:
        init_db()
        # 类别汇总（仅支出）
        category_rows = db.query(Transaction.category, func.sum(Transaction.amount).label("total")).filter(Transaction.user_id == user_id, Transaction.direction == "expense").group_by(Transaction.category).all()
        categories = [{"category": c, "total": float(t)} for c, t in category_rows]

        # 最近7天趋势
        from datetime import datetime, timedelta
        end = datetime.utcnow()
        start = end - timedelta(days=6)
        trend_rows = db.query(func.date(Transaction.created_at).label("d"), func.sum(Transaction.amount).label("total")).filter(Transaction.user_id == user_id, Transaction.direction == "expense", Transaction.created_at >= start, Transaction.created_at <= end).group_by(func.date(Transaction.created_at)).order_by(func.date(Transaction.created_at)).all()
        # 补齐空日期
        trend_map = {str(d): float(t) for d, t in trend_rows}
        trend = []
        for i in range(7):
            day = (start + timedelta(days=i)).date()
            trend.append({"date": day.isoformat(), "total": trend_map.get(str(day), 0.0)})

        # 总支出 & 平均
        total_spend = sum(r["total"] for r in categories)
        avg_daily = sum(d["total"] for d in trend) / 7.0 if trend else 0.0
        return {"categories": categories, "trend": trend, "total_spend": total_spend, "avg_daily": avg_daily}
    except Exception as e:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(e)) from e
    finally:
        db.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=True)
