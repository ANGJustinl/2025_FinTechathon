from __future__ import annotations
from pydantic import BaseModel, Field
from typing import Optional, List, Any, Dict

class ChatRequest(BaseModel):
    input: str = Field(..., description="用户输入")
    user_id: int = Field(..., description="用户ID")
    agent: Optional[str] = Field(None, description="可指定代理，不填则自动分类")
    history: Optional[List[Dict[str, Any]]] = Field(default_factory=list, description="当前会话的历史消息")

class ChatResponse(BaseModel):
    agent: str
    output: str


class ChatRequestCompat(BaseModel):
    input: str
    agent: Optional[str] = None
    history: Optional[List[Dict[str, Any]]] = Field(default_factory=list)
