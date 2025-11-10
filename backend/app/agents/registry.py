"""Agent registry and simple classifier."""
from __future__ import annotations
from typing import Any
import re
from .prompts import AGENT_MAP

KEYWORD_ROUTING = [
    (re.compile(r"删除"), "data_delete"),
    (re.compile(r"(修改|更新)"), "data_update"),
    (re.compile(r"(新增|记录).*(收入|支出|预算)"), "data_record"),
    (re.compile(r"记录成功"), "record_confirm"),
    (re.compile(r"(分析|账单|周|月)"), "spending_advisor"),
]

FALLBACK_AGENT = "friendly_student"

def classify(user_input: str) -> str:
    for pattern, agent in KEYWORD_ROUTING:
        if pattern.search(user_input):
            return agent
    return FALLBACK_AGENT

def get_prompt(agent_key: str) -> str:
    return AGENT_MAP[agent_key]

async def build_messages(agent_key: str, user_input: str, history: list[dict[str, Any]] | None = None):
    """构建旧接口使用的消息格式。

    兼容新的 Prompt，占位统一：尝试同时提供 user_input 与 user_question。
    避免 KeyError：若格式化失败则退化为原文本。
    """
    history = history or []
    prompt_template = get_prompt(agent_key)
    try:
        filled = prompt_template.format(user_input=user_input, user_question=user_input, history=history)
    except Exception:
        filled = prompt_template + f"\n用户输入: {user_input}"
    return [
        {"role": "system", "content": "你是一个严格遵守格式的多智能体系统。"},
        {"role": "user", "content": filled},
    ]
