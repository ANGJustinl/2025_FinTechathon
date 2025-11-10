from __future__ import annotations
from typing import Any, Dict
from .agents.registry import classify, build_messages
from .clients.qwen_client import chat_completion

class GraphExecutor:
    def __init__(self):
        pass

    async def ainvoke(self, inputs: Dict[str, Any]):
        user_input: str = inputs.get("input", "")
        history: list[dict[str, Any]] = inputs.get("history", [])
        specified_agent = inputs.get("agent")
        agent_key = specified_agent or classify(user_input)
        messages = await build_messages(agent_key, user_input, history)
        output_text = await chat_completion(messages)
        return {"agent": agent_key, "output": output_text}

executor = GraphExecutor()
