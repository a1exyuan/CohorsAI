# CohorsAI

面向小红书博主和个人用户的 AI 智囊团群聊式对话产品。

> 当前阶段：W4 联调中。W1 全部收口，W2 联网搜索+反思+安全测试完成，W3 前端骨架完成（M3 达成），W4 前后端联调已启动（决策校验器 + 5 个前端 bug 修复已合入）。详见 [PROGRESS.md](./docs/status/PROGRESS.md)。

## 文档

- [PRD.md](./docs/product/PRD.md) — 产品需求文档（v1 定稿，含 19 条决策）
- [ROADMAP.md](./docs/product/ROADMAP.md) — V1 路线图（6 周，M0-M6）
- [PROGRESS.md](./docs/status/PROGRESS.md) — 当前进度（每会话切换前更新）
- [DEVELOPMENT_PROCESS.md](./docs/process/DEVELOPMENT_PROCESS.md) — 标准研发流程（branch / PR / 测试 / 发布）
- [REQUIREMENT_LIFECYCLE.md](./docs/process/REQUIREMENT_LIFECYCLE.md) — 需求生命周期（Inbox/Triage/验收）
- [API_CONTRACT.md](./docs/process/API_CONTRACT.md) — API 接口契约
- [BACKEND_GUIDE.md](./docs/process/BACKEND_GUIDE.md) — 后端开发规范
- [TESTING_GUIDE.md](./docs/process/TESTING_GUIDE.md) — 测试规范
- [CLAUDE.md](./CLAUDE.md) — Claude 协作工作指南

## 技术栈（已落地）

- **前端**：React 19 + Vite + TypeScript + TailwindCSS v4 + framer-motion（已 bootstrap，UI 待写）
- **后端**：Python 3.12 + FastAPI + uv（已落地）
- **编排**：LangGraph + LangChain（StateGraph + SSE 流式 + 三 agent 路由）
- **模型**：单一聚合网关，OpenAI 协议 + Anthropic 协议；DeepSeek 当前承担 host / member / leader 三角色
- **数据库**：阿里云 RDS Postgres 18 + pgvector（pgvector 扩展待 W2 启用）
- **部署**：国内云（W6 灰度上线）

详细技术决策见 [PRD 第 10 节](./docs/product/PRD.md)。

## 当前状态

- ✅ PRD 定稿
- ✅ 流程文档齐套（开发 / 需求 / API / 后端 / 测试）
- ✅ 后端 M1 MVP：脚手架 + 鉴权 + 智囊团 CRUD + LangGraph 群聊（动态 squad + SSE + 加密落库）
- ✅ W2：联网搜索 + 团长反思 + chat 安全测试
- ✅ W3：前端骨架（路由 + 登录 + 智囊团列表 + 群聊 SSE 流式 UI）
- ⏳ W4：前后端联调
- ⏳ W2 补漏：ReAct（member 工具调用 + 反思循环）
