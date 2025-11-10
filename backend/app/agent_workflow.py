from __future__ import annotations
from typing import Annotated, Dict, List, Optional, Any
import json

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage, ToolMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langgraph.graph import StateGraph, END

from .tools import TOOL_REGISTRY
from .intent_parse import parse_user_intent
from .storage import save_message
from .clients.qwen_client import chat_completion

# 状态：包含消息、工具意图、参数、用户与会话相关对象
class AgentState(dict):
    messages: List[BaseMessage]
    tool_name: Optional[str]
    tool_args: Optional[Dict[str, Any]]
    suggested_tool_name: Optional[str]
    suggested_tool_args: Optional[Dict[str, Any]]
    user_id: int
    db_session: Any


# 编排型系统提示：约定LLM输出JSON对象，选择调用工具或直接回答
system_prompt = (
    "你是一个多智能体编排助手(Orchestrator)。优先判断用户意图，若需要数据库或复杂分析，请输出JSON: "
    "{\"tool_name\": <工具名>, \"tool_args\": {参数...}}；若不需要工具，输出JSON: {\"final_answer\": \"...\"}。"
    "工具名可选: record_transaction,set_budget,analyze_bill,query_consumption,financial_advice,assets_liabilities,modify_transaction,delete_transaction。"
    "当需要记录、修改、查询特定日期的交易时，请确保在 tool_args 中包含 transaction_date 字段，格式为 'YYYY-MM-DD' 或 'YYYY-MM-DDTHH:MM:SS'。"
    "严禁输出除JSON以外的内容。"
)

agent_prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    MessagesPlaceholder(variable_name="messages"),
])


async def agent_node(state: AgentState) -> Dict[str, Any]:
    # 将 history 已经在 state.messages 中，直接让 LLM 决策
    rendered_msgs = []
    for m in state.get("messages", []):
        if isinstance(m, (HumanMessage, AIMessage, SystemMessage, ToolMessage)):
            rendered_msgs.append(m)
        else:
            # 容错：若是纯dict
            role = getattr(m, "role", None) or m.get("role")
            content = getattr(m, "content", None) or m.get("content")
            if role == "user":
                rendered_msgs.append(HumanMessage(content=content))
            elif role == "assistant":
                rendered_msgs.append(AIMessage(content=content))
            elif role == "system":
                rendered_msgs.append(SystemMessage(content=content))

    # 组装为OpenAI兼容消息
    openai_msgs = [{"role": "system", "content": system_prompt}]
    if state.get("suggested_tool_name"):
        openai_msgs.append({"role": "system", "content": f"建议的工具: {state['suggested_tool_name']} 参数: {json.dumps(state.get('suggested_tool_args', {}), ensure_ascii=False)}"})
    for m in rendered_msgs:
        role = "user" if isinstance(m, HumanMessage) else "assistant" if isinstance(m, AIMessage) else "system"
        openai_msgs.append({"role": role, "content": m.content})

    resp = await chat_completion(openai_msgs)  # type: ignore
    try:
        # 尝试解析JSON，增加更严格的检查，比如检查是否是字符串
        if isinstance(resp, str):
            cleaned_resp = resp.strip()
            if cleaned_resp.startswith("```json"):
                cleaned_resp = cleaned_resp[7:-3].strip()
            elif cleaned_resp.startswith("`"):
                cleaned_resp = cleaned_resp.strip("`")
            
            data = json.loads(cleaned_resp)
        else:
            # 如果返回的已经是dict（不太可能，但为了健壮性）
            data = resp if isinstance(resp, dict) else {}

    except (json.JSONDecodeError, TypeError, AttributeError):
        # 如果不是JSON或解析失败，包装为final_answer
        final_response = resp if isinstance(resp, str) else str(resp)
        data = {"final_answer": final_response}

    updates: Dict[str, Any] = {}
    if "tool_name" in data:
        updates["tool_name"] = data.get("tool_name")
        updates["tool_args"] = data.get("tool_args", {})
        # 将意图作为AI消息加入历史
        return {
            **updates,
            "messages": state.get("messages", []) + [AIMessage(content=f"TOOL_CALL: {json.dumps(updates, ensure_ascii=False)}")],
        }
    else:
        final_answer = data.get("final_answer", "")
        return {"messages": state.get("messages", []) + [AIMessage(content=final_answer)]}


async def execute_tools(state: AgentState) -> Dict[str, Any]:
    tool_name = state.get("tool_name")
    tool_args = state.get("tool_args", {}) or {}
    db_session = state.get("db_session")
    user_id = state.get("user_id")

    if not tool_name:
        return {"messages": state.get("messages", [])}

    func = TOOL_REGISTRY.get(tool_name)
    if not func:
        return {"messages": state.get("messages", []) + [ToolMessage(tool_call_id="tool", content=f"未找到工具 {tool_name}")]}

    try:
        result = func(db_session, user_id, **tool_args)
    except TypeError:
        # 允许无参
        result = func(db_session, user_id)
    except Exception as e:  # noqa: BLE001
        result = {"error": str(e)}

    # 保存工具消息
    try:
        save_message(db_session, user_id, "tool", json.dumps(result, ensure_ascii=False))
    except Exception:
        pass

    return {
        "messages": state.get("messages", []) + [ToolMessage(tool_call_id=tool_name, content=json.dumps(result, ensure_ascii=False))],
        "tool_name": None,
        "tool_args": None,
    }


def build_graph():
    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    g.add_node("tools", execute_tools)

    # 边：agent -> tools(当有工具) 或 agent -> END
    def decide_tool(state: AgentState):
        return "tools" if state.get("tool_name") else END

    g.set_entry_point("agent")
    g.add_conditional_edges("agent", decide_tool, {"tools": "tools", END: END})
    # 工具执行后回到agent产生最终回答
    g.add_edge("tools", "agent")
    return g.compile()

workflow = build_graph()
