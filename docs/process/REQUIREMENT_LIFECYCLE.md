# 需求生命周期

> 适用于：CohorsAI 单兵开发
> 配套文档：[DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md) · [PRD.md](../product/PRD.md) · [ROADMAP.md](../product/ROADMAP.md)

本文档只描述**需求侧**——从一个想法冒出来到这件事真正结束的全过程。**开发侧**（分支 / commit / PR / 部署）在 [DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md) 里。

---

## 0. 总览

```
┌────────┐   ┌────────┐   ┌────────┐   ┌─────────┐   ┌─────────┐   ┌────────────┐   ┌─────┐
│ Inbox  │──▶│ Triage │──▶│Defined │──▶│Designed │──▶│ In Prog │──▶│Acceptance  │──▶│ Done│
└────────┘   └────────┘   └────────┘   └─────────┘   └─────────┘   └────────────┘   └─────┘
   │            │            │             │             │              │
   │            │            │             │             │              ▼
   │            │            │             │             │       ┌─────────────┐
   │            │            │             │             │       │ 上线后追踪   │
   │            │            │             │             │       │ (Milestone  │
   │            │            │             │             │       │  末批量做)  │
   ▼            ▼            ▼             ▼             ▼       └─────────────┘
 收集池      每周分流      迷你 PRD     技术设计       开发        工程+产品
                                       (按需)                      双 checklist
```

每个阶段对应 GitHub Project 看板的一列。状态切换 = 拖卡片 / 改 label。

**单兵纪律的核心**：流程不是为了"显得专业"。流程是用来对抗你最大的失败模式——**冲劲涣散**。每个阶段都设计了让你"看见进展"的反馈点，不是为了卡你，而是为了让你愿意一直做下去。

---

## 1. Inbox（需求收集池）

### 来源（三种全部走这里）

1. **微信群反馈**：内测群里用户的吐槽 / 抱怨 / 建议。看到就立刻转成 issue，不要让它停留在群消息里
2. **产品内反馈入口**（V1 内置）：用户在产品里点"反馈"提交。后台导出后逐条转 issue
3. **自己拍脑袋**：你自己想到的功能 / 优化 / 重构

### 操作

**所有需求一律建 GitHub Issue，打 `inbox` label**，立刻进 Inbox 列。

**Inbox 阶段不做任何判断**。这是收集池，不是决策池。哪怕你觉得这是个烂主意也照样建——理由后面 Triage 时再写下来，比烂在脑子里好。

```markdown
# Issue 标题（动词开头）
比如：「博主能在群聊里@特定智囊召唤」、「修复 SSE 流偶尔断流」

# 正文（Inbox 阶段最少信息）
## 来源
[ ] 微信群（@用户名 / 群名 / 时间）
[ ] 产品内反馈
[ ] 自己拍脑袋

## 一句话描述
是什么 / 谁会用 / 解决什么问题。先写一句，后面 Defined 阶段再展开。
```

### 冷静期（防冲动）

**只对「自己拍脑袋」的需求生效**：

- 在 issue 上额外加 `cooling` label
- 创建后 **48h 内不能进入 Triage**——你脑子热的那 48 小时里，不允许给自己开口子
- 用户反馈 / bug / hotfix **不闷**，可以即时 triage

**为什么只闷自己拍脑袋的**：用户反馈和 bug 是外部约束，闷它没意义；自己拍脑袋的最容易错（无验证、纯臆想），冷静期能筛掉一半。

### 反模式

- ❌ "这个想法我先记在便签 / 微信收藏夹 / 备忘录" —— **永远不要**。所有想法立刻进 Inbox
- ❌ "这个明显该做，跳过 Inbox 直接干" —— 跳过 = 失去筛选机会，等于把"是否做"和"怎么做"两件事混在一起做

---

## 2. Triage（分流）

### 时机

**固定每周一上午**做一次 Triage。其他时间不做（避免随时被 Inbox 打断节奏）。

如果某条 issue 是 **P0**（线上故障 / 安全），不等周一，立即 triage。

### 操作

逐条过 Inbox 列里的 issue，做以下判断：

| 判断 | 操作 |
|---|---|
| 这个值得做 | 移除 `inbox` 加 `status:triaged`，挂 milestone（M0-M6 或 backlog），列拖到 Triaged |
| 这个想法有意思但现在不做 | 加 label `discussion`，移出 Triaged 列，永久泡在那等以后 |
| 这个不该做 | 关闭 issue，**写一句为什么**（这就是反向论证的雏形） |
| 信息不够判断 | 加 label `needs-info`，去微信群追问反馈者 |

### 拒绝标准

以下情况**应该被拒绝**（关闭 + 注明原因）：

- **空词需求**："让产品变好"、"提升体验"、"优化流程"——拒。要求重新描述具体动作
- **臆想的需求**：没有任何用户证据、纯属"我觉得"。要求要么补证据，要么转 discussion
- **超出 V1 范围的需求**：和 [PRD.md](../product/PRD.md) 的非目标冲突——直接关闭，挂 V1.x label

### 输出

Triage 之后，每条 issue 应该处于以下状态之一：

- `status:triaged` + milestone（要做）
- `discussion` label（不做但留着）
- closed（明确不做）

---

## 3. Defined（迷你 PRD）

### 时机

issue 进入 In Progress 之前必须完成 Defined。**冷启动时也可以一周一批做**——把 Triaged 列里准备做的全部一次写完，比每次零散写更省脑力。

### Issue 正文模板（升级版）

由 `.github/ISSUE_TEMPLATE/feature.md` 自动套用。包含 8 段：

```markdown
## 来源
（Inbox 阶段已写）

## 用户场景
什么时候 / 在什么情境下 / 谁会触发这个需求？
具体到一个真实的用户行为画面。

## 目标用户画像
不要写"用户"。写：
- 是「小红书博主」还是「个人用户」？
- 哪个体量段（1k / 1w / 10w 粉）？
- 在什么阶段（选题 / 撰写 / 发布 / 复盘）？

## 核心诉求
做完之后用户能干什么、看到什么？
1-3 句话，**用户视角**，不写技术。

## 预期指标 + 反向论证
**预期指标**（即使 V1 不接埋点也写）：
- 假设有埋点，这个需求会让什么数字变化？
- 例：完成选题率 30% → 50%

**反向论证**：
- 如果这个需求不做，用户会怎么解决？替代方案是什么？
- 如果回答是"自己用 ChatGPT"或"忍着"——那就要重新评估这个需求是否值得做

## 验收 checklist

### 工程验收
- [ ] CI 全绿（lint / type / test）
- [ ] 单元测试覆盖关键逻辑（具体到函数名）
- [ ] 接口测试 happy path 通过（具体到 endpoint）
- [ ] 数据库迁移已应用 staging（如有）
- [ ] 文档同步更新（API / README / CLAUDE.md 等）

### 产品验收
- [ ] 用户场景在 staging 上跑通（用真实账号 / 真实数据）
- [ ] 边界情况各试一次：[列具体边界]
- [ ] 真机测试通过（手机端必须真机，不只浏览器响应式）
- [ ] 错误情况用户看到的提示是中文 / 不暴露技术细节

## 非目标
明确这次「不做」什么。每条至少一句话说明为什么不做。

## 依赖项
- [ ] 前置 issue：#XX（必须先完成）
- [ ] 三方服务：Tavily key / 阿里云内容安全等
- [ ] DB 变更：xx 表加 yy 字段
- [ ] 配置项：.env 加 ZZ

## 工时预估
以**半天**为单位估。
- 后端：N 个半天
- 前端：N 个半天
- 联调 / 自测：N 个半天

> 单 issue 估算超过 **4 个半天（2 天）** 必须拆分。
```

### 验收 checklist 反模式

| 反模式 | 例子 | 怎么救 |
|---|---|---|
| 写成技术词 | "调通接口"、"写完 API"、"实现 schema" | 改成"用户在 X 页面能看到 Y" |
| 不可观测 | "用户体验提升" | 改成"按钮在 200ms 内响应" |
| 一刀切 | "测试通过" | 拆成具体哪些 endpoint / 哪些 happy path |

### 反向论证为什么重要

**单兵最容易做的烂事是"为做而做"**——做出来才发现没人需要。反向论证逼你回答：

> "如果这个需求不做，会怎样？"

回答出来如果发现"也行 / 用户自己想办法 / 用 ChatGPT"，那这个需求就不该做。

---

## 4. Designed（技术设计，按需）

### 何时需要

按 [DEVELOPMENT_PROCESS.md §3](./DEVELOPMENT_PROCESS.md) 的规则：

- 改 ≥3 个文件 → 走
- 涉及 DB → 走
- 涉及外部依赖（新加包 / 新接 API）→ 走
- 单文件改文案 → 跳

### 输出

在 issue 下加一条评论 `## Technical Design`，格式见 [DEVELOPMENT_PROCESS.md §3](./DEVELOPMENT_PROCESS.md#3-技术设计阶段)。

影响项目走向的决策另外写到 `docs/adr/NNNN-xxx.md`。

### 状态切换

完成技术设计 → label 改为 `status:designed`，列拖到 Designed。

### 配套 skill

- 不确定方案：用 [`interview:interview`](../../README.md) skill 先和我（Claude）走一轮访谈再写
- 写计划：用 `superpowers:writing-plans` skill

---

## 5. In Progress（开发）

### 入口前提

- 状态是 `status:designed`（如果跳过技术设计，至少是 `status:triaged`）
- 当前没有其他 issue 处于 In Progress（**强制单 WIP**——同时只能做一件事）

### 操作

按 [DEVELOPMENT_PROCESS.md §4](./DEVELOPMENT_PROCESS.md#4-开发阶段) 走完整开发流程。

切换状态：label 改为 `status:in-progress`，列拖到 In Progress。

### 单 WIP 的理由

**冲劲涣散最大的诱因就是同时做 3 件事，每件都没做完，每件都不爽**。强制单 WIP 之后：
- 每天起来能直接接着昨天的事
- 完成时有清晰的"完成感"，能给下一件事充电
- PR 不会无限拖着

例外：等 review / 等 CI / 等三方服务的 issue 可以挂 `status:blocked`，不占 In Progress 槽位。

---

## 6. Acceptance（验收中）

### 时机

PR 合入 `dev` 之后，issue **不立即关闭**——拖到 Acceptance 列，状态改为 `status:acceptance`。

### 操作

按 issue 里的双 checklist 逐条勾。

**关键动作**：切换"用户身份"。
- 关掉编辑器
- 用浏览器 + 真机各跑一遍
- 故意输错的、边界的、恶意的输入各试一次
- 把过程截屏 / 录屏，评论到 issue 里（也是给将来的自己留证据）

### 通不过怎么办

| 情况 | 怎么办 |
|---|---|
| 工程 checklist 漏勾 | 立即补，commit 直接打到原分支（如果 PR 已合，开 fix issue） |
| 产品 checklist 漏勾 | **不要重开 PR 偷偷改**——开 follow-up issue。否则 3 个月后看不出补丁脉络 |
| 测下来效果完全不对 | 评估是不是设计阶段就错了。如果是 → 关闭原 issue，重新走 Triage |

### 关闭

双 checklist 全勾完 → commit 关联 `Closes #N` → issue 自动 close → 状态切换到 `status:done`，列拖到 Done。

---

## 7. Done + 上线后追踪

### Milestone 末批量复盘

不为单个 issue 单独追踪。每个 Milestone（W1-W6）结束时统一做一次：

1. 拉出本 milestone 关闭的所有 issue
2. 对每条做 1 分钟判断：
   - 用户用了吗？（看微信群有没有提到 / 产品内反馈有没有提及）
   - 用起来了吗？（数据 V1 没有，先靠观察）
   - **如果没人用 → 在复盘文档（`docs/retro/MX-YYYY-MM-DD.md`）里记一条"无效投入"**
3. 累计 ≥3 条无效投入 → 下个 milestone 调整 triage 标准

### 复盘 issue 提醒（防遗忘）

为每个 milestone 创建一个**专属复盘 issue**：
- 标题：`复盘 M1 - 后端 MVP`
- Due：milestone 截止日 + 3 天
- 正文是上面"批量复盘"的 checklist 模板

milestone 结束自动提醒，不会忘。

---

## 8. 状态机（GitHub Project 看板配置）

### 6 列布局

```
┌──────────┬──────────┬──────────┬─────────┬───────────┬──────┐
│  Inbox   │ Triaged  │Designed  │  In     │Acceptance │ Done │
│          │          │          │ Progress│           │      │
├──────────┼──────────┼──────────┼─────────┼───────────┼──────┤
│ inbox    │ triaged  │ designed │  in-    │acceptance │done  │
│ label    │ label    │ label    │ progress│ label     │label │
└──────────┴──────────┴──────────┴─────────┴───────────┴──────┘
```

### Label 完整列表

需要在 GitHub 仓库 Settings → Labels 添加：

| Label | 颜色 | 用途 |
|---|---|---|
| `inbox` | 灰色 | 待 triage |
| `cooling` | 浅灰 | 冷静期内（48h，自己拍脑袋类） |
| `status:triaged` | 蓝 | 已分流，待 Defined |
| `status:designed` | 紫 | 技术设计完成 |
| `status:in-progress` | 黄 | 正在开发 |
| `status:blocked` | 橙 | 被阻塞（等外部） |
| `status:acceptance` | 青 | 验收中 |
| `status:done` | 绿 | 已完成 |
| `discussion` | 浅紫 | 不做但留着讨论 |
| `needs-info` | 红 | 信息不足无法 triage |
| `stale` | 深灰 | 长期未动（见 §10） |

类型 label 保留原有的：`feature` / `bug` / `tech-debt` / `chore`。
优先级 label 保留：`P0` / `P1` / `P2` / `P3`。

---

## 9. 维持动力机制

针对你最大的失败模式（冲劲涣散），三件套：

### 9.1 看板 + 仪式感

每天开工**先看 Project 看板**——不是看 issue 列表，是看可视化的卡片。每关闭一个 issue 把卡片拖到 Done 列，是一次小型仪式。

理由：抽象的"完成"很难给单兵正反馈，看到卡片**物理位移**到 Done 才有感觉。

### 9.2 每日进展记录

每天结束前，**用 1 分钟**在当前 In Progress 的 issue 下加一条评论：

```markdown
## 2026-MM-DD 进展
- 完成：XXX
- 卡点：YYY
- 明天：ZZZ
```

3 行就够。作用是给**明天的你**一个"上次我在做什么"的钉子，避免明早花 30 分钟回忆昨天到哪了。

### 9.3 周计划 + 周复盘

**周一上午**（和 Triage 一起做）：
1. 看本周准备做哪几个 issue（从 Triaged 列挑）
2. 写在 PROGRESS.md 顶部的"本周计划"段
3. 估算半天数总和——超过本周可用半天数（一般 8-10 个）→ 砍

**周五下午**（30 分钟）：
1. 检查本周计划完成几个
2. 没完成的写**为什么**：估错了 / 卡 bug / 摸鱼 / 改方向
3. 累计 3 周"摸鱼"为主因 → 启动复盘机制重整

---

## 10. 反模式清单

### 10.1 需求溜车

**症状**：一个 issue 开了 2 周以上还在 Triaged / Designed 列，没动过。

**为什么有害**：要么是这个需求其实不重要（占看板心智）、要么是你在逃避（上瘾的拖延）。

**机制**：
- issue **超 14 天未变更状态** → 自动加 `stale` label（GitHub Action 配置）
- 收到 stale 通知后必须 24h 内做出选择：
  - 删（关闭）
  - 移（转 discussion）
  - 拆（拆成更小的可执行项）
  - 推（明确放进下个 milestone，重置时间戳）

### 10.2 空词需求

**症状**：issue 描述里出现"变好"、"优化"、"提升"、"完善"。

**反例**：
> ❌ "优化群聊体验"
> ❌ "完善智囊团交互"

**怎么救**：
> ✅ "群聊滚动到新消息时自动加 80ms 缓冲，避免打字断流"
> ✅ "团长卡片默认折叠，点击展开"

**Triage 时如果遇到空词需求**：直接打回，要求重写。重写不出来 → 关闭。

### 10.3 顺手多做（混货 PR）

**症状**：本来在做 issue #12（前端按钮），改着改着顺手把 #15（后端日志）也改了，PR 标题改成"按钮 + 日志"。

**为什么有害**：
- 代码 review 时无法独立判断每件事
- 复盘时数不清这周到底做完了几件事
- 出 bug 后回滚粒度太粗

**机制**：
- **一个 PR 只能解决一个 issue**（DEVELOPMENT_PROCESS 已规定，这里加重申）
- 写代码途中发现"还要改 X"→ 立刻新建 issue，**不要在当前分支上动**
- PR review 时如果发现 diff 涉及与 issue 无关的改动 → 自我打回，拆分

### 10.4 堆叠发布

**症状**：积攒一周需求一起发，staging 只验证了 30%，生产挂了。

**为什么有害**：变量太多，挂了不知道是谁挂的；回滚成本巨大。

**机制**：
- `dev` → `test` 一次最多带 **5 个 issue** 提升
- 每条 issue 在 staging 单独验证（不是合在一起验）
- `test` → `main` 一次最多带 **3 个 issue**（生产环境严格）
- 超出就分两次发

---

## 11. 配套工具（skill 调用指引）

| 阶段 | Skill / Plugin | 何时用 |
|---|---|---|
| Inbox 收集 | `commit:commit` | 转用户反馈成 issue 后顺手 commit 任何关联文档变更 |
| Triage | `github:bulk-label` | 一次给多条 inbox 加 / 改 label |
| Defined | `interview:interview` | 不确定需求时先 Socratic 访谈，访谈结果直接填 issue 模板 |
| Designed | `superpowers:writing-plans` | 技术设计阶段写方案 |
| Designed (LangGraph 相关) | `langchain-community:new-agent` / `add-tool` / `new-rag` | 涉及 agent / 工具 / RAG 的需求 |
| In Progress | `superpowers:test-driven-development` | 修 bug / 新功能开发 |
| Acceptance | `verify` + `run` | 启动应用真机验证 |
| Acceptance | `code-review` | 自我 review PR |
| 安全相关需求 | `security-review` | 加密 / 审计 / 鉴权类 issue 必走 |
| Done 后 | `commit:and-create-pr` | 关闭 issue 时同时发起后续 PR |

---

## 12. 一句话精髓

> 流程的目的不是"显得专业"，是**对抗你最大的失败模式**——让每个想法都被记住、被筛过、被定义清楚、被做完、被验证。流程不应该让你想跳过它；如果某个环节让你想跳过，回来改流程，不要自己开口子。

---

## 附录 A：一个 issue 走完全程的样子

以 issue 「博主能在群聊里@特定智囊召唤」为例：

```
[Mon Day 1, 周一上午]
  Inbox 阶段：从微信群截图转成 issue，加 inbox + cooling label
  → 因为是用户反馈不闷冷静期 → 立即移除 cooling

[Mon Day 1, 周一上午 Triage]
  判断值得做 → 移除 inbox，加 status:triaged，挂 milestone M2，列拖到 Triaged

[Tue Day 2]
  Defined 阶段：填完整 issue 模板，包含画像、指标、依赖、工时（2 个半天）

[Wed Day 3]
  Designed 阶段：涉及前后端，写 Technical Design 评论
  → 列拖到 Designed

[Thu Day 4-5]
  In Progress：拉 feat/12-mention-agent 分支，开发 + 测试
  → 每天结束写「今日进展」评论
  → PR 合入 dev

[Fri Day 6]
  Acceptance：staging 真机测试，工程 + 产品 双 checklist 全勾
  → commit Closes #12 → issue 关闭，列拖到 Done

[2 周后, M2 复盘]
  在 docs/retro/M2-2026-XX-XX.md 写：
  - issue #12 「@智囊」上线一周，微信群 3 位博主主动用过 → 有效
```

---

## 附录 B：Issue 模板文件位置

模板源文件：`.github/ISSUE_TEMPLATE/feature.md`（GitHub 自动套用）

修改模板的流程：本身也是一个 issue，走完整生命周期。
