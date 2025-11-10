# 学生财务多智能体助手（FastAPI + LangGraph + Expo React Native）

一个端到端的多智能体财务管家应用：后端使用 FastAPI 与 LangGraph 协同通义千问（DashScope OpenAI 兼容），前端使用 Expo（React Native + Web）实现移动优先的聊天与可视化分析体验。支持记账、预算管理、消费分析与资产/负债管理，并持久化到 SQLite。

## 功能亮点
- 主脑编排（Orchestrator）：由 LangGraph 驱动的 agent→tools 循环，严格 JSON 决策（选择工具或给出最终回答）。
- 工具能力：记账、设置预算、账单分析、查询消费、理财建议、资产负债管理、修改/删除交易。
- 数据持久化：SQLite + SQLAlchemy，记录用户、交易、预算、资产、负债与多轮消息。
- 模型与提示词：统一通义千问（默认 qwen-plus），多角色 Prompt 规范输出格式。
- 前端移动优先：底部 Tab（Chat / Transactions / Budget / Analysis），适配手机/Pad/Web。

## 仓库结构
```
backend/            # FastAPI 服务端与 LangGraph 工作流
  app/
    main.py         # API 入口与路由（/chat/workflow, /transactions, /budgets, /analysis/...）
    agent_workflow.py
    tools.py
    database.py
    intent_parse.py
    agents/prompts.py
  requirements.txt
  README.md
frontend/           # Expo React Native (Web)
  App.js            # React Navigation 底部 Tab
  screens/
    ChatScreen.js
    TransactionsScreen.js
    BudgetScreen.js
    AnalysisScreen.js
  theme.js
package.json        # 根级别脚本（可根据需要扩展）
```

## 快速开始（Windows PowerShell）

### 1) 后端（FastAPI）
```powershell
cd backend
python -m venv .venv
./.venv/Scripts/Activate.ps1
pip install -r requirements.txt
copy .env.example .env  # 或手动创建 .env
# 编辑 .env，填入 DASHSCOPE_API_KEY=你的真实Key
python -c "from app.database import init_db; init_db(); print('DB initialized')"
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
- 健康检查: http://127.0.0.1:8000/health

### 2) 前端（Expo RN + Web）
```powershell
cd ..\frontend
npm install
# 可选：在 .env 或系统环境中设置前端 API 地址
# $Env:EXPO_PUBLIC_API_BASE="http://127.0.0.1:8000"
# 或编辑代码中的默认值
npx expo start
```
- 手机扫码或在浏览器中打开 Web 端。

## 后端 API（核心）
- POST `/chat/workflow`：编排式对话入口；Body: `{ input, user_id }`
- GET `/transactions?user_id=1&limit=50`：近期交易
- 预算：
  - GET `/budgets?user_id=1[&period=monthly]`
  - POST `/budgets`
  - PATCH `/budgets/{id}`
  - DELETE `/budgets/{id}`
- GET `/analysis/overview?user_id=1`：消费类别汇总与最近 7 天趋势

更多细节见 `backend/README.md`。

## 前端界面
- Chat：与主脑交互，自动选择工具并给出答案。
- Transactions：拉取后端交易，下拉刷新、空状态与错误提示。
- Budget：预算列表、新增、删除、汇总（周期）展示。
- Analysis：简单条形/柱状图可视化（无三方图表库，RN/Web 兼容）。

## 环境变量
- 后端（见 `backend/app/config.py`）
  - `DASHSCOPE_API_KEY`：通义千问密钥（必填）
  - `MODEL_NAME`：默认 `qwen-plus`
  - `API_BASE`：默认 DashScope 兼容地址
  - `DATABASE_URL`：默认 `sqlite:///./finance.db`
- 前端
  - `EXPO_PUBLIC_API_BASE`：后端 API 根地址，默认 `http://127.0.0.1:8000`

## 常见问题
- 500 错误：检查是否已设置 `DASHSCOPE_API_KEY`；确认后端已启动且前端指向正确 API 地址。
- 模型输出非 JSON：后端已做稳健解析，如仍异常，可在 `agent_workflow.py` 增加更严格的清洗与校验。
- 时间与统计不符：交易默认 `created_at = utcnow()`；可在工具层或查询层进行时区转换与过滤。

## 发展路线（Roadmap）
- 交易筛选（start_date/end_date/category/direction）与编辑/删除 UI
- 收入/支出对比趋势、类别占比图
- Streaming 输出与打字动画
- JSON Schema + ReAsk 稳健化
- 登录鉴权与多租户隔离

---
安全提示：请勿提交真实密钥到仓库。使用 `.env.example` 作为占位模板。
