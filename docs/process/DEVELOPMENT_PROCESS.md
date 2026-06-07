# CohorsAI 标准研发流程

> 适用于：全职单兵开发 + GitHub 协作工具
> 配套文档：[PRD.md](../product/PRD.md) · [ROADMAP.md](../product/ROADMAP.md) · [REQUIREMENT_LIFECYCLE.md](./REQUIREMENT_LIFECYCLE.md) · [API_CONTRACT.md](./API_CONTRACT.md) · [TESTING_GUIDE.md](./TESTING_GUIDE.md) · [BACKEND_GUIDE.md](./BACKEND_GUIDE.md)

> 本文档聚焦**开发侧**（分支 / commit / PR / 测试 / 部署）。**需求侧**（Inbox / Triage / 验收）见 [REQUIREMENT_LIFECYCLE.md](./REQUIREMENT_LIFECYCLE.md)。

---

## 0. 总览

```
┌──────────────┐   ┌────────────┐   ┌───────────┐   ┌────────┐   ┌────────┐   ┌────────┐
│  1. 想法/需求 │──▶│ 2. PRD/拆解 │──▶│ 3. 技术设计 │──▶│ 4. 开发 │──▶│ 5. 验收 │──▶│ 6. 发布 │
└──────────────┘   └────────────┘   └───────────┘   └────────┘   └────────┘   └────────┘
                                                                                   │
                                                                                   ▼
                                                                            ┌────────────┐
                                                                            │ 7. 复盘/迭代│
                                                                            └────────────┘
```

每个阶段都有产物。一个人做的关键不是「跳过流程」，而是**让流程足够轻、不让你想跳过**。

---

## 1. 想法 / 需求阶段

### 触发场景
- 用户反馈
- 新功能想法
- Bug 修复
- 技术优化

### 操作
**所有想法立即建 GitHub Issue**，不要让它们留在脑子里 / 微信收藏夹 / 备忘录里。

### Issue 类型（用 Label 区分）
- `feature` — 新功能
- `bug` — 缺陷
- `tech-debt` — 技术债
- `chore` — 杂项（依赖更新、文档等）
- `discussion` — 讨论性想法（暂不实施）

### 优先级 Label
- `P0` — 必须立刻（线上故障、阻塞）
- `P1` — 当前迭代必须做
- `P2` — 下个迭代再考虑
- `P3` — 想到了先记着

### 模板（自动套用）
见 `.github/ISSUE_TEMPLATE/`。

---

## 2. PRD / 拆解阶段

### 什么时候要走这一步
- 任何 `feature` 在动手前都要走（哪怕是你自己想的）
- `bug` 一般不需要，除非修复方案有歧义

### 产物
**Issue 正文**就是这次需求的迷你 PRD，至少包括：

```markdown
## 用户场景
用户在什么情况下需要这个？

## 核心诉求
做完之后用户能干什么、看到什么？

## 验收标准
- [ ] 列出 3-5 条可勾选的 checklist
- [ ] 必须能客观判断完成与否

## 非目标
明确这次「不做」什么，避免边界蔓延。
```

### 单兵约束
**不要跳过这一步。** 一个人做最容易的就是「想到就做」，结果做到一半发现方向错了。**写 5 分钟 issue 比返工 5 小时便宜。**

---

## 3. 技术设计阶段

### 什么时候要走
- 改 3 个以上文件 → 走
- 涉及数据库变更 → 走
- 涉及外部依赖（新加包、新接 API）→ 走
- 单文件改个文案 → 不走

### 产物
**在对应的 GitHub Issue 里加一条评论 `## Technical Design`**，至少包括：

```markdown
## Technical Design

### 方案概述
一段话说清楚怎么做。

### 涉及改动
- 数据库：xxx 表加字段 yyy
- 后端：新增 /api/zzz 接口
- 前端：xxx 页面加 yyy 组件

### 关键决策
有歧义的选择题，写下来 + 写为什么选这个。

### 风险
做错了什么会出问题？
```

### 当不确定时
**先问 Claude 再动手**——你正在用我做设计搭档，方案不清晰就让我帮你过一遍。

### 重大决策记录（ADR）
影响整个项目走向的决定，单独写到 `docs/adr/NNNN-xxx.md`：
- 例：「为什么用 LangGraph 不用自写编排」
- 例：「为什么字段加密而不是端到端加密」
- 一般 V1 阶段会有 5-10 条

模板：
```markdown
# ADR-001: 标题

- 状态：Accepted（或 Proposed / Deprecated / Superseded）
- 日期：YYYY-MM-DD

## 背景
为什么要做这个决策？

## 选项
- A：xxx
- B：yyy
- C：zzz

## 决定
选 X，因为 …

## 后果
正面：…
负面 / 妥协：…
```

---

## 4. 开发阶段

### 4.1 分支策略

采用三层主干 + 短生命周期 feature 分支：

```
main      生产稳定版本，对应 prod 环境
 ▲
 │  PR（test → main，发版时）
 │
test      待发布验证版本，对应 staging 环境
 ▲
 │  PR（dev → test，迭代收尾时）
 │
dev       日常集成分支，对应 dev 环境
 ▲
 │  PR（feat/fix/chore/refactor → dev，每个 issue 一次）
 │
feat/<issue-id>-<描述>     新功能分支
fix/<issue-id>-<描述>      修复分支
chore/<issue-id>-<描述>    杂项分支
refactor/<issue-id>-<描述> 重构分支
```

**分支与环境的对应**：

| 分支 | 环境 | 触发 | 用途 |
|---|---|---|---|
| `dev` | dev | 合入即部署 | 自己日常验证 |
| `test` | staging | 合入即部署 | 上线前验证（含数据迁移、灰度配置） |
| `main` | prod | 合入即部署 | 用户实际访问 |

**提升路径（永远单向，不要反向）**：

```
feat/xxx ──PR──▶ dev ──PR──▶ test ──PR──▶ main
```

- 紧急 hotfix：从 `main` 拉 `fix/xxx`，修完直接 PR 回 `main`，**合并后立刻 merge 回 `test` 和 `dev`**，否则三条线分叉
- `dev` → `test` 的 PR：迭代尾声整体提升，PR 描述列出本批包含的 issues
- `test` → `main` 的 PR：发布前提升，对应一个版本 tag（见 §6.3）

**约定**：
- 分支名：`<类型>/<issue-id>-<简短描述>`，例：`feat/12-squad-list-page`
- feature 分支从 `dev` 拉，合回 `dev`
- 一个 feature 分支只解决一个 issue
- feature 分支生命周期 ≤ 3 天，超了就拆
- 每天结束前推到远程（避免本地丢失）
- `main` / `test` / `dev` 三条主干都不允许直接 push，只能 PR 合入

### 4.2 提交规范

按 [Conventional Commits](https://www.conventionalcommits.org/zh-hans/v1.0.0/)：

```
<type>(<scope>): <subject>

[可选 body]

Closes #<issue-id>
```

**type**：`feat` / `fix` / `docs` / `style` / `refactor` / `test` / `chore`
**scope**：`backend` / `frontend` / `infra` / `prompt` / `db` 等

例：
```
feat(backend): 新增智囊团群聊 SSE 流式接口

实现 /chat/stream 接口，包装 LangGraph astream_events 为 SSE。
事件 payload 含当前 agent_id 用于前端区分气泡。

Closes #15
```

### 4.3 单兵 Code Review

一个人不能让别人 review，但**自己 review 的环节绝不能省**。

**约束**：
- 永远不直接 push 到 `main` / `test` / `dev`
- 即使是单人项目，也走 `feat/xxx` → PR → 合并的流程
- PR 创建后**先放半小时再合并**（避免冲动合并写错的代码；这半小时去喝咖啡或做别的）
- 合并前自己照 [Self-Review Checklist](#自我-review-checklist) 走一遍

#### 自我 Review Checklist

```
□ 这次改动只解决了对应 issue 的问题，没顺手干别的
□ 代码命名能让 3 个月后的我看懂
□ 没有写死的 secrets / api_key / 测试用 token
□ 没有 console.log / print 调试残留
□ 没有 // TODO 写完没做的（要么写完，要么开新 issue 跟踪）
□ 改了数据库 → 有 migration 文件
□ 改了 API → 自己手动 curl / 浏览器测过
□ 加了新依赖 → 必要 + 维护活跃
□ 关键路径有 error handling，不会 panic / 500 给用户看
□ 涉及用户数据 → 加密 / 审计逻辑没漏
```

### 4.4 测试策略

**不追求高覆盖率，但关键路径必须有**：

| 类型 | 何时写 | 跑在哪 |
|---|---|---|
| 单元测试 | 业务逻辑 / 工具函数 | 本地 + CI |
| 接口测试 | 每个 API 至少一条 happy path | 本地 + CI |
| 端到端测试 | V1 不强求，V1.x 接 Playwright | 本地 |
| 手工测试 | 每个 issue 合并前自测 | 本地 + staging |

**单兵约束**：
- 修 bug 之前**先写一个失败的测试**，再修 bug 让它通过。否则 3 个月后这个 bug 大概率会回归。
- prompt 类改动测试不了，但要**手工跑 5 个场景验证**，并把效果记录到 Issue 评论里。

### 4.5 PR 流程

#### 4.5.1 feature 分支 → `dev`（最常见，每个 issue 一次）

1. 在 GitHub 上把 `feat/xxx` 提 PR 到 `dev`
2. PR 描述用模板（见 `.github/PULL_REQUEST_TEMPLATE.md`）
3. **CI 必须全绿（lint、type、test）。CI red 不许合——这是红线，无例外。** hotfix 走 §4.5.4 独立流程，也不放过 CI red
4. 自我 Review Checklist 走一遍
5. **半小时冷静期** ☕
6. Merge（squash 合并，保持 dev 历史干净）
7. 删除 feat 分支
8. 关联的 Issue 自动通过 `Closes #N` 关闭

#### 4.5.2 `dev` → `test`（迭代收尾时）

1. PR 标题：`release(staging): <版本号或日期>`
2. PR 描述列出本批包含的 issues（GitHub 会自动收集 squash merge 的标题，整理一下即可）
3. CI 全绿 + staging 环境冒烟通过
4. **merge 合并**（不 squash，保留每个 feature 的 commit 便于追溯）

#### 4.5.3 `test` → `main`（发布时）

1. PR 标题：`release(prod): vX.Y.Z`
2. PR 描述：本次发布的功能列表 + 风险点 + 回滚预案
3. 走 §6.2 发布前 Checklist
4. **merge 合并** + 在 `main` 打 tag `vX.Y.Z`

#### 4.5.4 hotfix（线上紧急修复）

1. 从 `main` 拉 `fix/xxx`
2. 修完 PR 到 `main`，CI 全绿即合并（跳过冷静期）
3. 合并后**立刻**：`main` → `test`、`main` → `dev` 各发一个 merge PR，把热修同步回去
4. 否则三条主干分叉，下次 dev → test → main 提升时一定会冲突

---

## 5. 验收阶段

### 谁验收
**你自己**——既是开发又是产品。但要切换身份。

### 怎么切换
- 关掉编辑器
- 在浏览器 / 终端**像真实用户**那样跑一遍
- 拿手机测一次（小红书博主主要用手机）
- 故意输错的 / 边界的 / 恶意的输入各试一次

### 不通过怎么办
**不要重开 PR 直接补**——重开 issue 或 follow-up issue，留痕。否则 3 个月后看不出当初哪些是补丁。

---

## 6. 发布阶段

### 6.1 环境分层

| 环境 | 对应分支 | 数据 | 谁能访问 |
|---|---|---|---|
| `dev` | `dev` | dev Postgres + 假数据 | 你 |
| `staging` | `test` | 国内云 staging Postgres + 脱敏数据 | 你 |
| `prod` | `main` | 国内云 prod Postgres + 真实数据 | 灰度用户 |

本地随时可以拉任意分支自己跑（连本地 Postgres + 假数据），不在上表。

**绝对禁止**：
- 把生产数据复制到 dev / staging / 本地（违反隐私承诺）
- 用 prod 的 API key 跑本地（误删数据风险）
- 直接 SSH 到 prod 改代码（改一次就回不来了）

### 6.2 发布前 Checklist

适用于 `test` → `main` 的发布 PR：

```
□ test 分支 CI 全绿
□ staging 环境冒烟测试通过
□ 关联 issue 全部 closed
□ Migration 已应用到 staging 并测试通过
□ 新增配置项已在 staging / prod 配好
□ 内容审核 / 加密 / 审计日志 等隐私相关功能跑过
□ Sentry / 日志告警没有新的 error 噪音
□ 数据库已备份（自动每日 + 发布前一次手动）
□ 准备好回滚预案（保留上一个 tag，能一键回退）
```

### 6.3 发布

V1 阶段用最简单的方式：

**部署触发**：CI 检测到 `dev` / `test` / `main` 分支有新 commit，自动部署到对应环境。

**部署脚本**（`deploy.sh`，由 CI 调用，也可手动跑）：
- 后端：`git pull && uv sync && alembic upgrade head && systemctl restart cohors-api`
- 前端：`pnpm build` + 上传 dist 到对象存储 / 静态托管

**版本 tag**：每次合并 `test` → `main`，在 `main` 打一个 `vX.Y.Z` tag，回滚时直接 `git checkout vX.Y.<前一个>` 重跑部署脚本。

V1.x 之后再考虑更精细的 GitHub Actions 自动化（蓝绿、灰度切流等）。

### 6.4 发布后

- 发布后**留 30 分钟**监控日志和 Sentry
- 告诉灰度用户（微信群发一句「v1.x 已上线，xx 功能已上 / 已修」）

### 6.5 出问题怎么办
- 用户能用 → 修 bug，正常迭代
- 用户用不了 → **立即回滚**，再排查
- 数据出问题 → 启用备份恢复，写事故报告（见复盘）

---

## 7. 复盘 / 迭代

### Milestone 复盘
每个 Milestone（M1-M6）结束后，写一份复盘，存到 `docs/retro/MX-YYYY-MM-DD.md`：

```markdown
# Milestone X 复盘

## 完成情况
- 计划 N 个任务，完成 M 个，未完成 K 个（原因）

## 做得好的
- ...

## 没做好的
- ...

## 下个 milestone 调整
- ...

## 关键数字
- 用了多少天 vs 计划多少天
- 写了多少行代码（git diff 统计）
- 遇到几次卡壳超过 2 小时（卡壳原因记录）
```

**作用**：单兵最大的敌人是自我感觉良好。强制写复盘是抵抗这个的唯一办法。

### 事故报告
线上出 P0 事故必写：

```markdown
# 事故 - YYYY-MM-DD

## 影响
- 多少用户受影响
- 持续多长时间
- 什么功能不可用

## 时间线
- HH:MM 发现
- HH:MM 定位
- HH:MM 缓解
- HH:MM 恢复

## 根因
真正的原因是什么。

## 修复
临时缓解 + 长期修复。

## 改进项
- 监控加什么
- 流程改什么
- 测试加什么
```

---

## 8. 工具栈与配置

### 必装
- **GitHub Issues + Projects**：需求 / Bug / 看板
- **GitHub Actions**：CI（lint + test + type check）
- **Sentry**：生产错误监控
- **LangSmith**：开发期 LangGraph 跟踪（可选）

### 单兵配置建议

#### GitHub Projects 看板
建一个 Project，4 列：
```
Backlog → To Do（本周做）→ In Progress（正在做）→ Done
```
每天开工先看 To Do，每天结束更新进度。

#### Milestone
对应 ROADMAP 里的 M0-M6，把 issue 挂到对应 Milestone。

---

## 9. 单兵纪律（最重要的部分）

一个人做最容易的失败模式：

| 失败模式 | 对策 |
|---|---|
| 想到啥做啥，越做越乱 | **强制走 issue + branch + PR**，给自己一个仪式感 |
| 不写测试，bug 反复回归 | **修 bug 先写测试**（红→绿） |
| 觉得自己一个人不需要复盘 | **每个 milestone 强制复盘**，30 分钟也要写 |
| 长时间憋着憋出大需求一次性提交 | **PR 不要超过 500 行 diff**，超了就拆 |
| 没节奏感，做着做着就丧 | **每周一定休一天**，强制留出抽离思考的时间 |
| 关键决策口述带过，3 个月后忘了为啥这么做 | **写 ADR**（5 分钟的事，几个月后救命） |
| 灰度上线后不收反馈 | **每天看一次内测群** + **每周整理一次反馈** |
| **CI red 留给"以后再说"** | **CI red 当场修，不留后患——一次合错就污染整条 dev** |

---

## 10. 与 Claude 协作的方式

你正在用 Claude 做开发搭档。建议如下：

### 让 Claude 做的事
- 设计阶段过方案、做权衡分析
- 写 / 改单个文件的代码（边写边问）
- Review 你写的代码（给 Claude 看 diff，让它指出问题）
- 写测试用例
- 写文档
- 复盘时帮你梳理时间线
- 调试时帮你分析报错

### 不要让 Claude 做的事
- 不熟的领域不要一次让它写一大坨（你看不出对错）
- 不要让它直接动 prod 环境
- 不要让它生成 commit 然后不看就推（即使是流程文档也要过一遍）
- 不要让它替你做产品决策（它可以分析，决定权在你）

### 协作节奏
- 每个 issue 开始前过一次方案
- 每天结束前让它帮你写一句「今天进度记录」到 issue
- 每周末让它帮你写本周总结 + 下周计划

---

## 附录：第一周如何启动

完整指引见 [ROADMAP.md](../product/ROADMAP.md) 的 W0/W1 章节。

简化清单：
1. 在 GitHub 上把 `.github/` 目录的模板和 CI 配置接进去（已经在仓库里了）
2. 在 `main` 之外创建 `dev` 和 `test` 两条主干分支并推到远程
3. 建 Project 看板
4. 把 ROADMAP 的 M0 任务全部建成 GitHub Issues，挂到 M0 milestone
5. 从 `dev` 拉第一个分支 `feat/0-bootstrap`，创建后端 / 前端项目脚手架
6. 提 PR 到 `dev`，自我 review，合并
7. 第一个 commit 写进历史，正式开工
