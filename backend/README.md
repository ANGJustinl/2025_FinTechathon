# 后端（FastAPI + LangGraph）

## 功能概览

- 多智能体编排工作流：Orchestrator (agent 节点) 读取上下文与历史，严格输出 JSON 决策 `{"tool_name": ..., "tool_args": {...}}` 或 `{"final_answer": "..."}`，执行工具后循环直到得到最终回答。
- 工具集合（当前）：
  - 记账：`record_transaction_tool`
  - 设置预算：`set_budget_tool`
  - 账单/消费分析：`analyze_bill_tool`
  - 查询区间消费：`query_consumption_tool`
  - 理财建议：`get_financial_advice_tool`
  - 资产负债管理：`manage_assets_liabilities_tool`
  - 修改交易：`modify_transaction_tool`
  - 删除交易：`delete_transaction_tool`
  - （内部辅助）当前时间：`get_current_datetime_tool`（不直接暴露给前端）
- 数据持久化：SQLite + SQLAlchemy，表：用户 / 交易 / 预算 / 资产 / 负债 / 消息。
- 模型调用：DashScope 通义千问 (默认 `qwen-plus`) OpenAI 兼容接口统一封装。
- 意图解析：`intent_parse.py` 将自然语言区间（今天/昨天/本周/本月/这学期）与潜在工具名解析为建议输入。
- Prompt：`agents/prompts.py` 多角色长提示词，规范输出格式与安全边界。

## 快速开始 (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
./.venv/Scripts/Activate.ps1
pip install -r requirements.txt
copy .env.example .env  # 或手动创建 .env
# 编辑 .env 填入真实 DASHSCOPE_API_KEY
python -c "from app.database import init_db; init_db(); print('DB initialized')"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

访问与测试:

- 健康检查: http://127.0.0.1:8000/health
- 智能体列表: http://127.0.0.1:8000/agents
- 工作流对话 POST http://127.0.0.1:8000/chat/workflow JSON: `{ "input": "分析本周账单", "user_id": 1 }`

## 主要文件

| 文件                           | 说明                                        |
| ------------------------------ | ------------------------------------------- |
| `app/main.py`                | FastAPI 入口与 `/chat/workflow` 接口      |
| `app/agent_workflow.py`      | LangGraph 编排：agent 节点 + tools 节点循环 |
| `app/tools.py`               | 工具实现与 LLM 子调用反馈                   |
| `app/agents/prompts.py`      | 全量多智能体 Prompt 文本                    |
| `app/intent_parse.py`        | 简易规则意图/期间解析                       |
| `app/clients/qwen_client.py` | 通义千问(OpenAI兼容)客户端封装              |
| `app/database.py`            | SQLAlchemy 模型 +`init_db()`              |
| `app/storage.py`             | 消息保存与读取                              |

## 运行逻辑简述

1. 前端调用 `/chat/workflow`，传入用户输入与 `user_id`。
2. 后端加载最近 N 条消息（默认 30）与意图解析建议，构建初始状态。
3. LangGraph StateGraph：`agent` 节点产出 JSON。若含 `tool_name` → 转到 `tools` 节点执行；若含 `final_answer` → 结束。
4. 工具执行结果追加为 `tool` 类型消息；再次返回 `agent` 节点继续推理（可多轮）。
5. 最终回答入库并返回前端。
6. 前端四个 Tab（Chat / Transactions / Budget / Analysis）使用相应 REST 接口拉取最新数据。

## REST 接口一览（核心）

| 方法   | 路径                                    | 描述                             |
| ------ | --------------------------------------- | -------------------------------- |
| GET    | `/health`                             | 服务健康检查                     |
| GET    | `/agents`                             | 可用智能体别名列表（供调试）     |
| POST   | `/chat`                               | 旧版兼容简单对话（不推荐）       |
| POST   | `/chat/workflow`                      | 编排式多轮对话入口               |
| GET    | `/transactions?user_id=1&limit=50`    | 最近交易列表（可扩展过滤）       |
| GET    | `/budgets?user_id=1[&period=monthly]` | 预算列表                         |
| POST   | `/budgets`                            | 新增预算                         |
| PATCH  | `/budgets/{id}`                       | 修改预算（金额/周期/备注）       |
| DELETE | `/budgets/{id}`                       | 删除预算                         |
| GET    | `/analysis/overview?user_id=1`        | 消费分析：类别汇总 + 最近7天趋势 |

### `/chat/workflow` 请求示例

```json
{ "input": "帮我记录一笔今天食堂早餐 8.5 元", "user_id": 1 }
```

返回（示例）：

```json
{ "agent": "workflow", "output": "已记录：早餐 8.5 元，祝你今天学习愉快！" }
```

### `/analysis/overview` 响应示例（简化）

```json
{
	"categories": [ {"category": "餐饮", "total": 123.4} ],
	"trend": [ {"date": "2025-11-04", "total": 25.6} ],
	"total_spend": 123.4,
	"avg_daily": 17.63
}
```

## 测试

```powershell
pytest -q
```

## 常见问题

| 问题                         | 处理建议                                                                         |
| ---------------------------- | -------------------------------------------------------------------------------- |
| 未配置 `DASHSCOPE_API_KEY` | 在根或 `backend/` 目录创建 `.env` 并写入密钥；参考 `.env.example`          |
| 输出不是合法 JSON            | 查看 `agent_workflow.py` 中解析逻辑；必要时加强正则或使用 JSON Schema 验证重试 |
| 工具选择不符合预期           | 检查 `intent_parse.py` 规则是否过度命中；调试打印建议参数                      |
| 数据时区偏差                 | 默认使用 `datetime.utcnow()`；若需本地时区可在工具层统一转换                   |
| 类别统计不含收入             | 当前分析聚焦 `direction == "expense"`，可拓展含收入对比                        |

## 后续可扩展

- 收入与支出双趋势对比（添加收入聚合）。
- 交易筛选参数（start_date / end_date / category / direction）。
- WebSocket / SSE Streaming 输出，前端实时 token 流式展示。
- JSON Schema + ReAsk 机制提高可靠性。
- 分页与归档（老消息冷存储）。
- 用户鉴权（JWT / OAuth）与多租户隔离。
- 自动生成财务健康评分与风险提示。

前端 (Expo React Native Web) 相关说明见项目根 `README.md`。
