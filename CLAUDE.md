# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目快览

**CohorsAI** —— 面向小红书博主和个人用户的「AI 智囊团」群聊式对话产品。形态是用户在群聊式界面里召唤一个智囊团（3-5 个不同人设的 AI），主持人 AI 调度成员轮流发言、可调用搜索工具，团长 AI 反思并出总结卡片。

当前状态：**W1 收口完成（M1 后端 MVP 真正达成）**。鉴权 + 智囊团 CRUD + LangGraph 群聊编排（含动态 squad 接入 + SSE 流式 + 消息加密落库）全部跑通。剩余 W2 工作：LangGraph PostgresSaver checkpoint 续聊验证 + 会话/消息 CRUD + 联网搜索 + 团长反思（PRD §3.1 / §4.3）。详见 [PROGRESS.md](./docs/status/PROGRESS.md)。

## 必读文档（按顺序）

工作前先读完这三份，所有关键决策都在里面：

1. [PRD.md](./docs/product/PRD.md) —— 产品需求文档定稿，含 19 条决策表（第 12 节）
2. [ROADMAP.md](./docs/product/ROADMAP.md) —— V1 6 周路线图（M0-M6 里程碑）
3. [DEVELOPMENT_PROCESS.md](./docs/process/DEVELOPMENT_PROCESS.md) —— 研发流程规范（branch/PR/测试/发布）
4. [REQUIREMENT_LIFECYCLE.md](./docs/process/REQUIREMENT_LIFECYCLE.md) —— 需求生命周期规范（Inbox/Triage/验收/反模式）
5. [API_CONTRACT.md](./docs/process/API_CONTRACT.md) —— API 接口契约（命名/响应结构/错误码/SSE/鉴权）
6. [TESTING_GUIDE.md](./docs/process/TESTING_GUIDE.md) —— 测试规范（pytest/vitest/安全测试/LangGraph/eval）
7. [BACKEND_GUIDE.md](./docs/process/BACKEND_GUIDE.md) —— 后端开发规范（目录/异常/日志/加密/审计/Alembic）

## 关键决策（不要重新讨论）

这些已经和用户对齐过，**不要主动质疑或建议重做**——除非用户提出新信息：

- **编排框架**：LangGraph（不是自写编排），用 Custom Workflow 模式自己拼 StateGraph
- **多 agent 模式**：群聊式智囊团（多 agent 轮流发言 + 主持人动态路由 + 团长反思总结）
- **模型接入**：单一聚合网关 + OpenAI 协议 / Anthropic 协议双端点，启动时拉 `/v1/models` + 后台手动启用/分组。**不直连官方**
- **用户切模型**：V1 不开放，由智囊团配置锁定
- **故障策略**：不自动降级，直接报错给前端
- **登录方式**：V1 仅邮箱 + SMTP（管理员 web 配置 SMTP，密码加密存）
- **加密策略**：字段加密 + 后台 UI 不展示明文 + 审计日志（不是端到端加密）
- **用户主动删除**：立即逻辑删 + 30 天物理删（写死，不可配）
- **历史保留期**：按用户等级分级（免费/付费/VIP），管理员可配每个等级的天数。这是付费点
- **充值变现**：V1 完全免费；V1.x 接用户已有的卡网 + 兑换码系统（不在站内收款）
- **生成式 AI 备案**：V1 走灰度内测，**不公开拉新**。一旦想做小红书投流必须先补备案
- **服务器**：国内云
- **管理员**：单账号，`/admin` 路径

## 技术栈

| 层 | 选型 |
|---|---|
| 前端 | React + Vite + TypeScript + TailwindCSS + shadcn/ui + zustand |
| 后端 | Python 3.12 + FastAPI + uv（包管理） |
| 编排 | LangGraph + LangChain（`init_chat_model` 统一入口） |
| 数据库 | Postgres + pgvector（业务 + LangGraph checkpointer + 向量库一库搞定） |
| 联网搜索 | Tavily（V1） |
| 内容审核 | 阿里云内容安全 |
| 观测 | LangSmith（开发期） + Sentry（生产期） |

## 仓库结构

```
CohorsAI/
├── README.md
├── CLAUDE.md                    Claude 会话工作指南
├── .github/
│   ├── ISSUE_TEMPLATE/
│   ├── PULL_REQUEST_TEMPLATE.md
│   └── workflows/ci.yml
├── backend/                     FastAPI + LangGraph（已 bootstrap）
│   ├── app/
│   │   ├── auth/                注册 / 登录 / 登出
│   │   ├── squad/               智囊团 + AgentConfig models
│   │   ├── chat/                Session + Message models + SSE 路由 + LangGraph 编排
│   │   │   ├── engine/          StateGraph 定义 + 硬编码测试智囊团
│   │   │   ├── router.py        /api/v1/chat/stream SSE 接口
│   │   │   └── models.py
│   │   ├── admin/               AuditLog model
│   │   ├── core/                config / crypto / exceptions / handlers / audit / deps
│   │   ├── db/                  Base + UUIDMixin + TimestampMixin + AsyncSession
│   │   └── routers/             health 等公共路由
│   ├── alembic/versions/        DB 迁移
│   ├── tests/                   unit / integration / security / eval
│   └── run_dev.py               Windows 本机启动脚本（解 psycopg + ProactorEventLoop 兼容）
├── frontend/                    React + Vite（已 bootstrap，UI 待写）
└── docs/
    ├── product/                 PRD.md / ROADMAP.md
    ├── process/                 DEVELOPMENT_PROCESS / REQUIREMENT_LIFECYCLE / API_CONTRACT / TESTING_GUIDE / BACKEND_GUIDE
    ├── status/                  PROGRESS.md（每次会话切换前更新）
    ├── superpowers/             specs / plans
    ├── adr/                     架构决策记录
    └── retro/                   Milestone 复盘
```

## 工作约定

### 流程纪律

用户全职单兵开发 + GitHub Issues/Projects 工具。**每次写代码前确认走的是流程**：

- 任何 feature 先建 issue，issue 正文就是迷你 PRD（场景/诉求/验收/非目标）
- 三层主干分支：`dev`（日常集成）→ `test`（staging 验证）→ `main`（prod 发布）。feature 分支从 `dev` 拉，PR 合回 `dev`；hotfix 从 `main` 拉直接修回 `main`，再同步回 `test` 和 `dev`
- 永远不直接 push 到 `main` / `test` / `dev`，必须走 `feat/<id>-xxx` 分支 → PR → squash merge（feature → dev 用 squash；dev → test、test → main 用普通 merge 保留历史）
- PR 创建后**留 30 分钟冷静期再合并**（避免冲动合并）
- 改 3 个以上文件 / 涉及 DB / 涉及外部依赖时，先在 issue 里写 `## Technical Design` 评论
- 重大架构决策写到 `docs/adr/NNNN-xxx.md`

### 代码风格

- 后端：ruff format + ruff check + mypy（CI 强制）
- 前端：tsc strict + eslint
- 提交：Conventional Commits（`feat(backend): xxx`、`fix(frontend): xxx`）

### 单兵协作模式

用户把我（Claude）当开发搭档，**不当代码生成器**：

- 设计阶段先过方案（让我帮做权衡分析），再让我写代码
- 我写完的代码用户会自己 review，不要一次写一大坨让 ta 看不过来
- **不要替用户做产品决策**——可以分析利弊，决定权在用户
- 每个 issue 开始前过一次方案；卡壳超 2 小时就停下来重新讨论

### 中文优先

所有面向用户的文档、注释、commit message、错误信息都用中文。代码标识符按英文规范。

## 与用户沟通的注意事项

- **不要自作主张动手**——动手前先确认方案
- **简单问题给简单答案**，不要每次都长篇大论；只有产品决策、架构权衡这类问题才展开
- **承认不确定**——不知道就说不知道，去查文档（用 curl 拿 .md 后缀的 LangChain 文档很顺）
- **代理设置**：用户在 `127.0.0.1:7897` 有代理，git 已配。GitHub 直连会超时，必须走代理
- **SSH 凭证只在用户机器上**，我（运行在 root）拿不到。涉及 push 让用户自己执行

## 第一周（W1）的具体目标

参见 [ROADMAP.md](./docs/product/ROADMAP.md) 的 W1 章节。最小可验收形态：

```bash
curl -N http://localhost:8000/chat/stream -d '{"squad_id":1,"message":"你好"}'
```

能持续收到 token 流，会话结束消息已写入 DB（加密），LangGraph checkpoint 表有记录。

## 不在仓库里的东西

下面这些信息保存在用户脑子里 / 个人配置里，**不要写进仓库**：

- 模型聚合网关 base_url 和 api_key
- 阿里云内容安全 / Tavily / SMTP 等密钥
- 卡网链接和回调密钥
- 审计日志的解密密钥

它们都通过 `.env`（已 gitignore）或后台管理界面配置。
