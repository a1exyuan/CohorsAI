# 当前进度

> 每次会话切换前更新此文档。新会话从这里读起，能无缝接着干。
> 最后更新：2026-06-05

---

## 整体阶段

**当前处于：流程文档建设中（W0 准备期）**

未开始编码。仓库已上 GitHub，三主干分支已建好，工具链就绪，需求生命周期规范已定。正在按计划补全前后端 / 测试 / API / UI 等专项规范。

## 已完成

### 产品 / 设计阶段
- ✅ 产品定位讨论 → 群聊式 AI 智囊团（小红书博主 + 个人用户）
- ✅ 编排框架决策 → LangGraph（拉了官方文档 quickstart / multi-agent 验证能力匹配）
- ✅ 模型接入方案 → 单一聚合网关 + OpenAI/Anthropic 双协议
- ✅ 加密策略 → 字段加密 + 后台 UI 不展示 + 审计日志
- ✅ 商业模式 → 免费跑量 + 后期接卡网/兑换码（用户已有系统）
- ✅ 备案策略 → V1 灰度内测，不公开拉新
- ✅ PRD 定稿（[PRD.md](../product/PRD.md)，含 19 条决策表）
- ✅ V1 路线图（[ROADMAP.md](../product/ROADMAP.md)，6 周计划，M0-M6 里程碑）

### 流程规范
- ✅ 研发流程总纲（[DEVELOPMENT_PROCESS.md](../process/DEVELOPMENT_PROCESS.md)）
- ✅ 分支策略 → `dev` / `test` / `main` 三层主干 + feature 分支
- ✅ **需求生命周期规范**（[REQUIREMENT_LIFECYCLE.md](../process/REQUIREMENT_LIFECYCLE.md)）—— 7 阶段、6 列状态机、维持动力机制、反模式清单
- ✅ Issue 模板升级为 8 段（含画像、反向论证、依赖、工时、双 checklist）
- ✅ CLAUDE.md 撰写（新 Claude 会话的工作指南）

### 工具链
- ✅ Homebrew 升级到 5.1.15（适配 macOS 26）
- ✅ 镜像配置：brew git 主仓 USTC、API 域 USTC、bottle 域 USTC
- ✅ `gh` CLI 安装并完成 GitHub 认证
- ✅ git proxy 改正为 7897（之前误配 7890）
- ✅ Claude Code plugin 装齐（按需求 / 设计 / 开发 / 验收 各环节配套）：
  - `frontend-design`（反 AI slop）
  - `interview`（Socratic 需求访谈）
  - `commit` / `github`（提交 / PR / babysit）
  - `langchain-community`（LangGraph / RAG 脚手架）
  - `superpowers`（TDD / debugging / writing-plans 等）

### 仓库基建
- ✅ 本地 git 仓库初始化（`main` / `dev` / `test` 三条主干）
- ✅ git identity 配置（`a1exyuan` / `alexyuan1999@gmail.com`）
- ✅ remote：`git@github.com:a1exyuan/CohorsAI.git`
- ✅ `.gitignore`、`README.md`
- ✅ `.github/ISSUE_TEMPLATE/`（feature.md 升级版、bug.md）
- ✅ `.github/PULL_REQUEST_TEMPLATE.md`
- ✅ `.github/workflows/ci.yml` 雏形
- ✅ SSH key + GitHub 认证通过
- ✅ 文档目录重组为 `docs/{product,process,status,adr,retro}`
- ✅ 第一个 PR（#1）按规范走通：从 dev 拉 feature 分支 → squash merge → 删除分支

### 提交历史
- `a21d2c1` 初始化规划文档
- `ae89b71` CLAUDE.md + PROGRESS.md
- `5579a98` 三主干分支策略
- `83d1e4b` 清理分支保护配置
- `82cfda2` 文档目录重组为 docs/{product,process,status,adr,retro}
- `f1b4fd4` 需求生命周期规范（PR #1）
- `58d85a0` Merge PR #1 → dev

## 进行中

### 流程文档系列（按需写）
- ⏳ **API_CONTRACT.md** —— 接口契约（命名 / 分页 / 错误码 / 时间格式）。**下一份要写**
- ⏳ TESTING_GUIDE.md —— 测试规范（单元 / 接口 / E2E / 手测）
- ⏳ BACKEND_GUIDE.md —— 后端开发规范（W1 启动前补）
- ⏳ FRONTEND_GUIDE.md —— 前端开发规范（W2 启动前补）
- ⏳ UI_GUIDE.md —— UI 设计规范（W2 启动前补）
- ⏳ RELEASE_GUIDE.md —— 发布与回滚规范（W6 灰度前补）

## 紧接着的事（W0 启动）

按 [ROADMAP.md](../product/ROADMAP.md) W0 章节：

### 关键路径（卡时间的）
- [ ] 公司 / 个体工商户主体确认（如未注册，启动注册）
- [ ] 域名购买 + ICP 备案提交（备案要 3-15 个工作日）
- [ ] 国内云服务器购置
- [ ] Postgres 实例

### 第三方服务（注册账号 + 拿 key）
- [ ] 模型聚合网关 key（OpenAI 协议 + Anthropic 协议两端点）
- [ ] Tavily 搜索 API key
- [ ] 阿里云内容安全 key
- [ ] LangSmith 账号
- [ ] Sentry 账号

### 本地开发环境
- [ ] Python 3.12 + uv
- [ ] Node.js 20+ + pnpm
- [ ] Postgres 17 + pgvector

### GitHub 基建
- [ ] 建 Projects 看板（**6 列**：Inbox / Triaged / Designed / In Progress / Acceptance / Done）
- [ ] 建 11 个 label（详见 [REQUIREMENT_LIFECYCLE.md §8](../process/REQUIREMENT_LIFECYCLE.md)）
- [ ] 建 Milestone `M0 - 准备就绪`
- [ ] 把上面每条 checkbox 拆成 issue，挂到 M0 milestone

## 进入 W1（M1: 后端 MVP）的入口

W0 通过后开始 W1。第一个 PR 应该是：
- 分支：`feat/<id>-bootstrap`（从 `dev` 拉）
- 目标分支：合到 `dev`
- 内容：后端项目脚手架（FastAPI + uv + ruff + mypy）+ 前端脚手架（Vite + React + TS + Tailwind + shadcn/ui）
- 暂时不用接 LLM，先把目录结构 + lint + CI 跑通

## 重要的待解决项 / 技术债 / 待确认

目前没有重大待解决项。所有需求决策都已对齐。

隐性风险点：

- **LangGraph 学习曲线**：W1 末才能验证理解是否到位。装了 `langchain-community` plugin 辅助，但仍需提前评估降级方案
- **生成式 AI 备案**：V1 走灰度避开。一旦想做小红书投流，立即停下补备案
- **智囊团 prompt 调优**：W5 整周做。W4 末发现效果差则提前进入
- **三主干分支无强制保护**：依赖自觉走 PR 流程。如发现自己直推主干，要么重启保护，要么降级回单 main

## 上下文 / 环境状态

- 工作目录：`/Users/juehu/Code/CohorsAI`（用户 `juehu`，组 `staff`）
- 平台：darwin（macOS 26 / Darwin 25.5，x86_64 Intel Mac）
- 网络代理：`127.0.0.1:7897`（git http/https proxy 已配为 7897）
- GitHub 仓库：`a1exyuan/CohorsAI`（private）
- SSH 公钥已加到 GitHub
- 远程分支：`main` / `test` 在 `82cfda2`，`dev` 在 `58d85a0`（领先 main 2 个 commit，等迭代收尾时整体提升）
- Homebrew 5.1.15 + USTC 镜像（brew/bottle/api 全部 USTC）
- gh CLI 2.93.0，已认证，token scopes: gist / read:org / repo
- LangChain 文档抓取技巧：URL 加 `.md` 后缀直接拿 markdown（如 `https://docs.langchain.com/oss/python/langgraph/quickstart.md`）

## 给下一个 Claude 会话的建议

1. **先读 [CLAUDE.md](../../CLAUDE.md) + 本文件**，再读 PRD / ROADMAP / DEVELOPMENT_PROCESS / REQUIREMENT_LIFECYCLE
2. 用户已和我（前一个 Claude）对齐过 19 项产品决策 + 10 项需求生命周期决策，**不要主动重新讨论这些**
3. 用户期待你按 [DEVELOPMENT_PROCESS.md](../process/DEVELOPMENT_PROCESS.md) 和 [REQUIREMENT_LIFECYCLE.md](../process/REQUIREMENT_LIFECYCLE.md) 的协作模式工作（先讨论方案、不擅自动手）
4. **下一份待写文档：`docs/process/API_CONTRACT.md`**——接口契约规范，必须在 W1 后端动手前定下来
5. 用户偏好直接、简短、有判断力的回复，不喜欢绕圈子和过度免责
6. 分支策略：`dev` 日常集成 / `test` staging / `main` prod；feature 分支从 `dev` 拉、合回 `dev` 用 squash；dev → test → main 用普通 merge
7. 工具链：gh CLI 已装并认证，发 PR 用 `gh pr create --base dev`；plugin 装齐（interview / commit / github / langchain-community / frontend-design / superpowers）
