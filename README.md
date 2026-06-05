# CohorsAI

面向小红书博主和个人用户的 AI 智囊团群聊式对话产品。

> 🚧 项目处于设计阶段，尚未开始编码。

## 文档

- [PRD.md](./docs/product/PRD.md) — 产品需求文档（v1 定稿）
- [ROADMAP.md](./docs/product/ROADMAP.md) — V1 项目时间线与里程碑
- [DEVELOPMENT_PROCESS.md](./docs/process/DEVELOPMENT_PROCESS.md) — 标准研发流程
- [PROGRESS.md](./docs/status/PROGRESS.md) — 当前进度

## 技术栈

- **前端**：React + Vite + TypeScript + TailwindCSS + shadcn/ui
- **后端**：Python 3.12 + FastAPI + LangGraph + LangChain
- **数据库**：Postgres + pgvector
- **模型**：单一聚合网关，OpenAI 协议 + Anthropic 协议
- **部署**：国内云

详细技术决策见 [PRD.md 第 10 节](./docs/product/PRD.md)。

## 当前状态

- ✅ PRD 定稿
- ✅ 开发流程定义
- ⏳ 设计阶段（数据模型 / 状态图 / API / 前端清单）
- ⏳ 实施阶段
