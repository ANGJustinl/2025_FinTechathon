# 前端（Expo / React Native）

## 运行
```powershell
cd frontend
npm install
# 可选：设置后端地址
# $env:EXPO_PUBLIC_API_BASE="http://127.0.0.1:8000"
npm run web
```

默认调用 `http://127.0.0.1:8000` 的后端 `/chat/workflow` 接口，使用 `user_id=1`。

## 主要文件
- `App.js` 对话界面（消息列表、Agent 选择、Markdown 渲染）
- `theme.js` 主题配色
- `app.json` Expo 配置

## 常见问题
- 若请求失败，请确认后端已启动、CORS 允许（已在后端开启）、以及 EXPO_PUBLIC_API_BASE 是否指向正确地址。
