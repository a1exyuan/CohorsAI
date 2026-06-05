# 当前进度

> 每次会话切换前更新此文档。新会话从这里读起，能无缝接着干。
> 最后更新：2026-06-06

---

## 整体阶段

**当前处于：W1 开发中（bootstrap 完成，准备进入 LangGraph 编排）**

脚手架已合并到 dev，后端 + 前端 CI 全绿。所有流程文档就绪。下一步是 M1 核心：LangGraph 群聊编排 + SSE 流式接口。

## 已完成

### 产品 / 设计阶段
- ✅ PRD 定稿（[PRD.md](../product/PRD.md)，含 19 条决策表）
- ✅ V1 路线图（[ROADMAP.md](../product/ROADMAP.md)，6 周计划，M0-M6 里程碑）
- ✅ 备案策略 → V1 灰度内测，先开发到 1.0 可上线再做备案

### 流程规范（全部在 dev 分支）
- ✅ [DEVELOPMENT_PROCESS.md](../process/DEVELOPMENT_PROCESS.md)（三主干分支策略）
- ✅ [REQUIREMENT_LIFECYCLE.md](../process/REQUIREMENT_LIFECYCLE.md)（PR #1）
- ✅ [API_CONTRACT.md](../process/API_CONTRACT.md)（PR #3，19 项决策）
- ✅ [TESTING_GUIDE.md](../process/TESTING_GUIDE.md)（PR #4）
- ✅ [BACKEND_GUIDE.md](../process/BACKEND_GUIDE.md)（PR #8，13 项决策）

### 仓库基建
- ✅ GitHub 仓库：`a1exyuan/CohorsAI`（private）
- ✅ 三主干：`main`（`82cfda2`）/ `dev`（最新）/ `test`（`82cfda2`）
- ✅ 11 个 GitHub label（inbox / cooling / status:* / discussion / needs-info / stale）
- ✅ Milestone M1（`M1 - 后端 MVP`，截止 2026-06-13）
- ✅ GitHub Projects 看板（6 列）
- ✅ SessionStart hook（新会话自动读文档并给出任务建议）

### 工具链
- ✅ Python 3.12.13 + uv 0.11.19
- ✅ Node 22 + pnpm 11.5.2
- ✅ Homebrew 5.1.15 + USTC 镜像
- ✅ gh CLI 2.93.0，已认证（`a1exyuan`）
- ✅ Claude Code plugins：frontend-design / interview / commit / github / superpowers

### W1 开发进度
- ✅ **Issue #5：bootstrap PR #6 已合**
  - 后端：FastAPI + uv + ruff + mypy + pytest，`/api/v1/health` 返回 200
  - 前端：Vite + React 19 + TS + Tailwind v4 + framer-motion + vitest
  - CI 全绿（backend 13s + frontend 29s）
- ✅ **Issue #7：BACKEND_GUIDE.md PR #8 已合**

## 进行中

### 待写流程文档（按 Milestone 触发）
- ⏳ FRONTEND_GUIDE.md + UI_GUIDE.md —— W2 启动前写
- ⏳ RELEASE_GUIDE.md —— W6 灰度前写

## 下一步（M1 核心任务）

**W1 最小可验收形态：**
```bash
curl -N http://localhost:8000/chat/stream -d '{"squad_id":1,"message":"你好"}'
# 能持续收到 token 流
```

**接下来要做的 issues（按顺序）：**

1. **数据库初始化**（issue 待建）
   - 接入 asyncpg + SQLAlchemy 2.0
   - 建 User / Squad / Session / Message 等基础表
   - Alembic 迁移配置
   - 接加密字段（EncryptedStr）

2. **鉴权接口**（issue 待建）
   - 邮箱注册 / 登录 / 登出
   - Cookie session 管理
   - 安全测试（TESTING_GUIDE.md §1.8）

3. **LangGraph 群聊编排**（issue 待建，M1 难点）
   - LangGraph StateGraph 定义
   - 主持人 → 成员 → 团长 路由
   - SSE 流式推送（API_CONTRACT.md §9）
   - streaming fixture 测试（TESTING_GUIDE.md §1.7）

## W1 整体目标（来自 ROADMAP.md）

```
curl -N http://localhost:8000/chat/stream -d '{"squad_id":1,"message":"你好"}'
能持续收到 token 流，会话结束消息已写入 DB（加密），LangGraph checkpoint 表有记录。
```

## 重要的待解决项 / 隐性风险

- **LangGraph 学习曲线**：下一个 issue 才能验证理解是否到位
- **生成式 AI 备案**：V1 走灰度内测，先开发到可上线再做
- **智囊团 prompt 调优**：W5 整周，届时启动 LangSmith eval framework
- **三主干无强制保护**：依赖自觉走 PR 流程

## 上下文 / 环境状态

- 工作目录：`/Users/juehu/Code/CohorsAI`（用户 `juehu`）
- 平台：macOS 26 / Darwin 25.5，x86_64 Intel Mac
- 网络代理：`127.0.0.1:7897`
- GitHub 仓库：`a1exyuan/CohorsAI`（private），SSH 已认证
- `dev` 最新（含 bootstrap + 所有流程文档），`main` / `test` 在 `82cfda2`
- 后端工作目录：`backend/`，前端工作目录：`frontend/`

## 给下一个 Claude 会话的建议

1. **SessionStart hook 已配置**，会话开始时已自动读取本文档，直接给出任务建议
2. 所有流程文档已齐，动手前必读：BACKEND_GUIDE / API_CONTRACT / TESTING_GUIDE
3. 下一步任务：建数据库初始化 issue → 鉴权 issue → LangGraph 编排 issue
4. 建 issue 前先建迷你 PRD（REQUIREMENT_LIFECYCLE.md §3），不要跳过
5. 用户偏好：直接、简短、有判断力；先方案后动手；严格按流程
6. 分支策略：从 `dev` 拉 `feat/<id>-xxx`，合回 `dev` 用 squash
7. 工具：`gh pr create --base dev` 发 PR；langchain-community plugin 已卸载（MCP 工具名太长），LangGraph 文档用 curl 直接拉 `.md` 后缀
