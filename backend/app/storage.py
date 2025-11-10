from __future__ import annotations
from datetime import datetime
from sqlalchemy.orm import Session
from .database import Message, User


def save_message(db: Session, user_id: int, role: str, content: str) -> int:
    # ensure user exists
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        user = User(id=user_id, name=f"user_{user_id}")
        db.add(user)
        db.commit()
        db.refresh(user)
    m = Message(user_id=user_id, role=role, content=content, created_at=datetime.utcnow())
    db.add(m)
    db.commit()
    db.refresh(m)
    return m.id


def get_recent_messages(db: Session, user_id: int, limit: int = 30):
    q = db.query(Message).filter(Message.user_id == user_id).order_by(Message.created_at.asc())
    if limit:
        q = q.limit(limit)
    return q.all()
