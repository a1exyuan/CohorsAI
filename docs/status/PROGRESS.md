# 当前进度

> 每次会话切换前更新此文档。新会话从这里读起，能无缝接着干。
> 最后更新：2026-06-06

---

## 整体阶段

**当前处于：流程文档建设完成，准备进入 W1 开发**

三份核心流程文档已合并到 dev。工具链就绪。下一步是 bootstrap（后端 + 前端脚手架）。

## 已完成

### 产品 / 设计阶段
- ✅ 产品定位讨论 → 群聊式 AI 智囊团（小红书博主 + 个人用户）
- ✅ 编排框架决策 → LangGraph
- ✅ 模型接入方案 → 单一聚合网关 + OpenAI/Anthropic 双协议
- ✅ 加密策略 → 字段加密 + 后台 UI 不展示 + 审计日志
- ✅ 商业模式 → 免费跑量 + 后期接卡网/兑换码
- ✅ 备案策略 → V1 灰度内测，先开发到 1.0 可上线再做备案
- ✅ PRD 定稿（[PRD.md](../product/PRD.md)，含 19 条决策表）
- ✅ V1 路线图（[ROADMAP.md](../product/ROADMAP.md)，6 周计划，M0-M6 里程碑）

### 流程规范（全部在 dev 分支，未提升到 main）
- ✅ 研发流程总纲（[DEVELOPMENT_PROCESS.md](../process/DEVELOPMENT_PROCESS.md)）
- ✅ 分支策略 → `dev` / `test` / `main` 三层主干 + feature 分支
- ✅ **需求生命周期规范**（[REQUIREMENT_LIFECYCLE.md](../process/REQUIREMENT_LIFECYCLE.md)）—— PR #1
- ✅ **API 接口契约**（[API_CONTRACT.md](../process/API_CONTRACT.md)）—— PR #3，19 项决策
- ✅ **测试规范**（[TESTING_GUIDE.md](../process/TESTING_GUIDE.md)）—— PR #4，含 LangGraph/SSE/安全测试/eval
- ✅ Issue 模板升级（8 段，含画像/反向论证/双 checklist/工时预估）
- ✅ CLAUDE.md 撰写（新 Claude 会话的工作指南）

### 工具链
- ✅ Homebrew 5.1.15（适配 macOS 26）+ USTC 镜像
- ✅ gh CLI 2.93.0，已认证（`a1exyuan`）
- ✅ git proxy 7897，SSH 推拉正常
- ✅ Claude Code plugins：frontend-design / interview / commit / github / langchain-community / superpowers
- ✅ **SessionStart hook**：新会话启动时自动读取 CLAUDE.md + PROGRESS.md 并给出任务建议（`.claude/settings.json`）

### 仓库基建
- ✅ GitHub 仓库：`a1exyuan/CohorsAI`（private）
- ✅ 三主干：`main`（`82cfda2`）/ `dev`（`ebe28f2`）/ `test`（`82cfda2`）
- ✅ `dev` 领先 `main` 6 个 commit（3 份流程文档 + 进度更新）
- ✅ 文档目录：`docs/{product,process,status,adr,retro}`
- ✅ PR 流程跑通：PR #1 / #3 / #4 均已 squash merge 到 dev

## 进行中

### 待写流程文档（按 Milestone 触发）
- ⏳ BACKEND_GUIDE.md —— W1 启动前写（下一个要写的）
- ⏳ FRONTEND_GUIDE.md + UI_GUIDE.md —— W2 启动前写
- ⏳ RELEASE_GUIDE.md —— W6 灰度前写

## 下一步（W1 启动）

### 立刻要做的事

**第一步：建 GitHub Issues + Projects 看板**（在开始写代码前）
- 建 Projects 看板：6 列（Inbox / Triaged / Designed / In Progress / Acceptance / Done）
- 建 11 个 label（见 [REQUIREMENT_LIFECYCLE.md §8](../process/REQUIREMENT_LIFECYCLE.md)）
- 建 Milestone `M1 - 后端 MVP`
- 建第一个 issue：`feat: bootstrap 后端 + 前端脚手架`

**第二步：bootstrap PR**
- 分支：`feat/<id>-bootstrap`（从 `dev` 拉）
- 后端：FastAPI + uv + ruff + mypy + pytest + 目录结构
- 前端：Vite + React + TS + Tailwind + shadcn/ui + Vitest
- CI：让 lint + type check + 测试全跑通
- **不接 LLM，先跑通目录结构 + CI**

**第三步：写 BACKEND_GUIDE.md**（bootstrap PR 合并后）

## W1 整体目标（来自 ROADMAP.md）

```
最小可验收形态：
curl -N http://localhost:8000/chat/stream -d '{"squad_id":1,"message":"你好"}'
能持续收到 token 流，会话结束消息已写入 DB（加密），LangGraph checkpoint 表有记录。
```

## 重要的待解决项 / 隐性风险

- **LangGraph 学习曲线**：W1 末验证编排理解是否到位，装了 `langchain-community` plugin 辅助
- **生成式 AI 备案**：用户决定先开发到 1.0 可上线再做备案，V1 走灰度内测
- **智囊团 prompt 调优**：W5 整周，届时启动 LangSmith eval framework
- **三主干无强制保护**：依赖自觉走 PR 流程

## 上下文 / 环境状态

- 工作目录：`/Users/juehu/Code/CohorsAI`（用户 `juehu`，组 `staff`）
- 平台：darwin（macOS 26 / Darwin 25.5，x86_64 Intel Mac）
- 网络代理：`127.0.0.1:7897`
- GitHub 仓库：`a1exyuan/CohorsAI`（private），SSH 已认证
- 远程分支：`main` / `test` 在 `82cfda2`，`dev` 在 `ebe28f2`
- Homebrew 5.1.15 + USTC 镜像（brew/bottle/api）
- gh CLI 2.93.0，token scopes: gist / read:org / repo

## 给下一个 Claude 会话的建议

1. **SessionStart hook 已配置**，会话开始时已自动读取本文档，直接给出任务建议
2. 用户已对齐 19 项产品决策 + 10 项需求生命周期决策 + 19 项 API 契约决策 + 15 项测试策略，**不要重新讨论**
3. 分支策略：`dev` 日常集成 / `test` staging / `main` prod；feature 从 `dev` 拉、合回 `dev` 用 squash
4. **下一步任务**：建 GitHub Projects 看板 + label + Milestone，然后开始 bootstrap PR
5. 用户偏好：直接、简短、有判断力；不喜欢绕圈子；先讨论方案再动手
6. 流程文档齐全，动手前先读对应文档（REQUIREMENT_LIFECYCLE / API_CONTRACT / TESTING_GUIDE）
