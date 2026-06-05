# CohorsAI 标准研发流程

> 适用于：全职单兵开发 + GitHub 协作工具
> 配套文档：[PRD.md](./PRD.md) · [ROADMAP.md](./ROADMAP.md)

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

```
main                  保护分支，只能通过 PR 合入
├── feat/xxx          新功能分支
├── fix/xxx           修复分支
├── chore/xxx         杂项分支
└── refactor/xxx      重构分支
```

**约定**：
- 分支名：`<类型>/<issue-id>-<简短描述>`，例：`feat/12-squad-list-page`
- 一个分支只解决一个 issue
- 每天结束前推到远程（避免本地丢失）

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
- 永远不直接 push 到 `main`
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

1. 在 GitHub 上把 `feat/xxx` 提 PR 到 `main`
2. PR 描述用模板（见 `.github/PULL_REQUEST_TEMPLATE.md`）
3. CI 必须全绿（lint、type、test）
4. 自我 Review Checklist 走一遍
5. **半小时冷静期** ☕
6. Merge（squash 合并，保持 main 历史干净）
7. 删除 feat 分支
8. 关联的 Issue 自动通过 `Closes #N` 关闭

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

| 环境 | 用途 | 数据 | 谁能访问 |
|---|---|---|---|
| `local` | 本地开发 | 本地 Postgres + 假数据 | 你 |
| `staging` | 上线前验证 | 国内云 Postgres + 脱敏数据 | 你 |
| `prod` | 用户使用 | 国内云 Postgres + 真实数据 | 灰度用户 |

**绝对禁止**：
- 把生产数据复制到本地或 staging（违反隐私承诺）
- 用 prod 的 API key 跑本地（误删数据风险）
- 直接 SSH 到 prod 改代码（改一次就回不来了）

### 6.2 发布前 Checklist

```
□ main 分支 CI 全绿
□ 关联 issue 全部 closed
□ Migration 已应用到 staging 并测试通过
□ 新增配置项已在 staging / prod 配好
□ 内容审核 / 加密 / 审计日志 等隐私相关功能跑过
□ Sentry / 日志告警没有新的 error 噪音
□ 数据库已备份（自动每日 + 发布前一次手动）
□ 准备好回滚预案
```

### 6.3 发布

V1 阶段用最简单的方式：
- 后端：`git pull && uv sync && alembic upgrade head && systemctl restart cohors-api`
- 前端：`pnpm build` + 上传 dist 到对象存储 / 静态托管
- 全部用一个 `deploy.sh` 包起来

V1.x 之后再考虑 GitHub Actions 自动化。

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

#### Branch Protection
GitHub 仓库 Settings → Branches → 给 `main` 加保护：
- ✅ Require pull request before merging
- ✅ Require status checks to pass before merging
- ❌ Require approvals（单兵不勾，否则自己也合并不了）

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

完整指引见 [ROADMAP.md](./ROADMAP.md) 的 W0/W1 章节。

简化清单：
1. 在 GitHub 上把 `.github/` 目录的模板和 CI 配置接进去（已经在仓库里了）
2. 给 `main` 加分支保护
3. 建 Project 看板
4. 把 ROADMAP 的 M0 任务全部建成 GitHub Issues，挂到 M0 milestone
5. 开第一个分支 `feat/0-bootstrap`，创建后端 / 前端项目脚手架
6. 提 PR，自我 review，合并
7. 第一个 commit 写进历史，正式开工
