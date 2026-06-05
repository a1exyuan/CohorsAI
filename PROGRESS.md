# 当前进度

> 每次会话切换前更新此文档。新会话从这里读起，能无缝接着干。
> 最后更新：2026-06-05

---

## 整体阶段

**当前处于：设计完成，准备进入实施阶段（W0 准备）**

未开始编码。仓库目前只有规划文档。

## 已完成

### 产品 / 设计阶段
- ✅ 产品定位讨论 → 群聊式 AI 智囊团（小红书博主 + 个人用户）
- ✅ 编排框架决策 → LangGraph（拉了官方文档 quickstart / multi-agent 验证能力匹配）
- ✅ 模型接入方案 → 单一聚合网关 + OpenAI/Anthropic 双协议
- ✅ 加密策略 → 字段加密 + 后台 UI 不展示 + 审计日志
- ✅ 商业模式 → 免费跑量 + 后期接卡网/兑换码（用户已有系统）
- ✅ 备案策略 → V1 灰度内测，不公开拉新
- ✅ PRD 定稿（[PRD.md](./PRD.md)，含 19 条决策表）
- ✅ V1 路线图（[ROADMAP.md](./ROADMAP.md)，6 周计划，M0-M6 里程碑）
- ✅ 研发流程规范（[DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md)）
- ✅ CLAUDE.md 撰写（新 Claude 会话的工作指南）

### 仓库基建
- ✅ 本地 git 仓库初始化（`main` 分支）
- ✅ git identity 配置（`a1exyuan` / `alexyuan1999@gmail.com`）
- ✅ remote 已加：`git@github.com:a1exyuan/CohorsAI.git`
- ✅ `.gitignore`、`README.md`
- ✅ `.github/ISSUE_TEMPLATE/`（feature.md、bug.md）
- ✅ `.github/PULL_REQUEST_TEMPLATE.md`
- ✅ `.github/workflows/ci.yml` 雏形
- ✅ 第一个 commit 完成：`a21d2c1 docs: 初始化项目规划与流程文档`（9 文件 / 1214 行）

## 待用户执行（紧迫）

这些必须在用户自己的终端做（涉及 SSH 凭证）：

### 1. 配置 SSH key
```bash
ssh-keygen -t ed25519 -C "alexyuan1999@gmail.com"   # 一路回车留空密码
pbcopy < ~/.ssh/id_ed25519.pub                       # 复制公钥
```
打开 https://github.com/settings/keys → New SSH key → 粘贴。

### 2. 在 GitHub 创建仓库
https://github.com/new
- Owner: `a1exyuan`
- Repository name: `CohorsAI`
- Visibility: **Private**
- 全部初始化项**不勾**

### 3. push 第一个 commit
```bash
cd /Users/juehu/Code/CohorsAI
git push -u origin main
```

### 4. 推上去后做两件配置
- 给 `main` 分支加 branch protection（Require PR + Require status checks）
- 建 Projects 看板（4 列：Backlog / To Do / In Progress / Done）

## 紧接着的事（W0 启动）

按 [ROADMAP.md](./ROADMAP.md) W0 章节：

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

### 把 W0 任务建成 GitHub Issues
推上去后建 milestone `M0 - 准备就绪`，把上面每条 checkbox 拆成 issue。
**用户已说要让 Claude 帮忙列 issue 标题 + 描述，下次会话可以直接做。**

## 进入 W1（M1: 后端 MVP）的入口

W0 通过后开始 W1。第一个 PR 应该是：
- 分支：`feat/0-bootstrap`
- 内容：后端项目脚手架（FastAPI + uv + ruff + mypy）+ 前端脚手架（Vite + React + TS + Tailwind + shadcn/ui）
- 暂时不用接 LLM，先把目录结构 + lint + CI 跑通

## 重要的待解决项 / 技术债 / 待确认

目前没有重大待解决项。所有需求决策都已对齐。

唯一的隐性风险点：

- **LangGraph 学习曲线**：W1 末才能验证我们对它的理解是否到位。如果到 W1 末发现群聊式编排在 LangGraph 里写得不顺，立刻评估是否降级到自写编排。
- **生成式 AI 备案**：V1 走灰度避开。但用户一旦想做小红书投流，要立即停下补备案，否则风险极大。
- **智囊团 prompt 调优**：W5 整周做这件事。如果 W4 末发现效果差，提前进入 prompt 调优。

## 上下文/环境状态

- 工作目录：`/Users/juehu/Code/CohorsAI`
- 平台：darwin（macOS）
- 网络代理：`127.0.0.1:7897`（git 已配 http/https proxy）
- GitHub 仓库：`a1exyuan/CohorsAI`（待用户创建为 private）
- LangChain 文档抓取技巧：URL 加 `.md` 后缀直接拿到 markdown 版（如 `https://docs.langchain.com/oss/python/langgraph/quickstart.md`）

## 给下一个 Claude 会话的建议

1. **先读 [CLAUDE.md](./CLAUDE.md) + 本文件**，再读 PRD / ROADMAP / DEVELOPMENT_PROCESS
2. 用户已和我（前一个 Claude）对齐过 19 项产品决策，**不要主动重新讨论这些**
3. 用户期待你按 [DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md) 的协作模式工作（先讨论方案、不擅自动手）
4. 默认下一步任务：检查用户是否完成了「待用户执行」清单；完成了就帮 ta 把 W0 的 issues 全部草拟好（标题 + 描述），用户复制到 GitHub 即可
5. 用户偏好直接、简短、有判断力的回复，不喜欢绕圈子和过度免责
