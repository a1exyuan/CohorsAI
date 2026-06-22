# 当前进度

> 每次会话切换前更新此文档。新会话从这里读起，能无缝接着干。
> 最后更新：2026-06-22

---

## 整体阶段

**当前处于：W4 联调中（M3 已达成，M4 进行中）**

W1 全部收口，W2 联网搜索+反思+安全测试完成，W3 前端骨架完成。W4 前后端联调已启动：前后端连接通、SSE 流式跑通多轮对话、决策校验器（程序化硬规则兜底 LLM）已合入 dev。94 个后端测试全绿。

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
- ✅ Python 3.12 + uv 0.11.19
- ✅ Node 22 + pnpm 11
- ✅ gh CLI 2.93.0，已认证（`a1exyuan`）
- ✅ Claude Code plugins：frontend-design / interview / commit / github / superpowers

### W1 开发进度
- ✅ **Issue #5：bootstrap PR #6 已合**
  - 后端：FastAPI + uv + ruff + mypy + pytest，`/api/v1/health` 返回 200
  - 前端：Vite + React 19 + TS + Tailwind v4 + framer-motion + vitest
  - CI 全绿（backend 13s + frontend 29s）
- ✅ **Issue #7：BACKEND_GUIDE.md PR #8 已合**
- ✅ **Issue #9：数据库初始化**（直接在 dev 完成）
  - 7 张业务表：users / squads / agent_configs / sessions / messages / audit_logs / user_sessions
  - SQLAlchemy 2.0 async models + Alembic 迁移
  - EncryptedStr 加密列 + email_hash 查询列
  - 所有 datetime 列统一 TIMESTAMPTZ
  - 10 单元测试全绿
- ✅ **Issue #10：鉴权接口 PR #11 已合**
  - POST /api/v1/auth/register（201 + Set-Cookie）
  - POST /api/v1/auth/login（200 + Set-Cookie）
  - POST /api/v1/auth/logout（200 + Clear-Cookie）
  - DB 存 session token（SHA-256 哈希），滑动续期 7 天
  - 异常体系（CohorsException + 全局 handler）
  - RequestID middleware
  - audit_log() 审计日志函数
  - bcrypt 密码哈希
- ✅ **Issue #12：LangGraph 群聊编排 + SSE PR #13 已合**
  - LangGraph StateGraph：host_router → member_speak → leader_summarize
  - 主持人动态路由（JSON 决策：assign / summarize / ask_user）
  - SSE 事件序列：agent_switch → token → agent_done → chairman_summary → done（API_CONTRACT §9.2）
  - 硬编码测试智囊团（主持人 + 数据分析师 + 创意总监 + 团长，UUID `00000...001`）
  - 防死循环：turn_count 上限 10
  - DeepSeek 三模型（host_model / member_model / leader_model 通过聚合网关接入）
  - 消息持久化到 `messages` 表（content_encrypted）
  - 手测验证：466 token + 3 agent_switch + 2 agent_done + 1 chairman_summary + 1 done
- ✅ **Issue #18：CI 阻塞修复 PR #19 已合**
  - ruff `extend-exclude=["alembic"]`（alembic 自动生成代码不进 lint）
  - ci.yml 加 services.postgres（pgvector/pgvector:pg17）+ env 注入
- ✅ **Issue #24：智囊团 CRUD PR #26 已合**
  - 6 个 endpoint：list / get / create / patch / delete / duplicate（API_CONTRACT §13.2）
  - PATCH 全量替换 agent_configs（老的软删）
  - 软删（deleted_at），保护 sessions/messages 历史外键引用
  - 3 个预置 squad seed（选题 / 爆款拆解 / 内容打磨，UUID 固定 `a0000...001/002/003`）
  - 14 个 agent_configs（每团 4-5 agents）
- ✅ **Issue #25：lifespan + Windows event loop PR #28 已合**
  - 修 PR #13 的 `AsyncPostgresSaver.from_conn_string` 用法错（应当 `async with`）
  - 新增 `backend/run_dev.py`：Windows 本机用 SelectorEventLoop 启动（绕开 ProactorEventLoop 与 psycopg async 不兼容）
- ✅ **Issue #29：测试 DB 隔离 PR #30 已合（同时关闭 #27）**
  - conftest 自动把 `cohors_dev` 替换为 `cohors_test`，避免 `drop_all` 清开发库
  - 防御 assert：连非测试库时拒绝运行
  - RDS 上手动建了 `cohors_test`
- ✅ **Issue #35：RequestValidationError handler PR #36 已合（review #3）**
  - FastAPI 请求体 / query 校验失败统一走 `{error, meta}` 格式 + fieldErrors
  - 4 个集成测试覆盖空 body / 缺字段 / 非法格式 / 字段名前缀清理
- ✅ **Issue #37：响应 requestId 一致性 PR #38 已合（review #5+#6）**
  - 加 `app/core/responses.py` 的 `success_response` helper，自动注入 meta.requestId
  - health/auth/squad 全部端点统一注入
  - 集成测试断言 `body.meta.requestId == X-Request-Id header`
- ✅ **Issue #39：squad cursor 排序键 PR #40 已合（review #4）**
  - cursor 编码加 `is_preset` 字段，分段比较防止漏数据
  - 集成测试覆盖 6 个 squad limit=2 翻页与 limit=100 一次取一致
- ✅ **Issue #41：chat 改造为动态 squad PR #42 已合（M1 真正核心收口，review #1+#2）**
  - 删 HARDCODED_SQUAD_ID + _ensure_hardcoded_squad
  - engine 完全参数化：SquadContext + AgentSpec dataclass，节点从 ChatState 取 ctx
  - 鉴权改 `Depends(get_current_user)`，squad 校验走 service.get_squad_with_agents
  - session 校验归属 / deleted_at / 与 squad_id 一致性（不一致返回 409 CONFLICT_SESSION_SQUAD_MISMATCH）
  - StreamingResponse 前显式 db.commit() 确保 session 落库
  - messages.agent_config_id 现在能 join 到具体 agent
  - 7 个集成测试覆盖鉴权 / 跨用户 squad+session / mismatch / happy path（fake LLM）
- ✅ **代码质量修复（会话内直接完成）**
  - 更新 API_CONTRACT.md §9.1/§9.5/§13.3：对齐实际 POST /chat/stream 合并式接口
  - 创建 chat/schemas.py（ChatRequest 继承 BaseSchema，camelCase alias）
  - 创建 chat/service.py（抽取 resolve_session / save_user_message / save_agent_messages / build_squad_context）
  - 重构 chat/router.py（339→186 行，路由层只做参数解析 + 调用 service）
  - 补充 tests/integration/test_auth.py（10 测试：注册/登录/登出/鉴权 happy path + 边界）
  - 补充 tests/security/test_auth_security.py（6 测试：token 篡改/跨用户/加密字段验证）
  - 测试总数：41→57，全部通过
- ✅ **Issue #52：LangGraph checkpoint 续聊验证 PR #53 已合**
  - 3 个集成测试：首次对话完成、同 session 续聊成功、不同 session 隔离
  - 验证 thread_id = session_id 绑定正确
  - 测试总数：57→60，全部通过
- ✅ **Issue #54：会话 + 消息 CRUD PR #55 已合**
  - GET /api/v1/chat/sessions（cursor 分页，按 updated_at 倒序）
  - GET /api/v1/chat/sessions/{id}/messages（cursor 分页，按 seq 正序）
  - DELETE /api/v1/chat/sessions/{id}（逻辑删除）
  - 新增 SessionOut, MessageOut schema
  - 10 个集成测试覆盖 happy path + 跨用户 + 翻页
  - 测试总数：60→70，全部通过
- ✅ **Issue #56：联网搜索 + 团长反思 PR #59 已合**
  - `chat/engine/nodes.py`：新增 search_node（Tavily 搜索 → ToolMessage 注入）+ host_router 新增 search 路由
  - `chat/engine/tools.py`：Tavily 客户端（httpx, timeout=8s）
  - 团长反思两步法：先输出矛盾/重复/遗漏 JSON，再基于 critique 输出总结
  - `ChatState` 新增 search_query / search_target / search_failed_count / leader_critique
  - SSE 事件：新增 tool_call / tool_result（API_CONTRACT §9.2 已预设）
  - 7 个新测试：host_router search 路由 + search_node 成功/失败 + leader 反思两步法
  - 测试总数：70→77，全部通过
- ✅ **Issue #62：chat 安全测试 PR #63 已合**
  - 8 个 @pytest.mark.security 测试：SSE 鉴权 / 跨用户 session+ squad 隔离 / 会话 DELETE 越权 / 消息 GET 越权 / 404 / 409
  - 测试总数：77→85，全部通过
- ✅ **Issue #64：FRONTEND_GUIDE.md PR #65 + #66 已合**
  - 18 个章节全部标注里程碑触发（W3/W5/W6）
  - 新增：UI 组件规范 / 动效规范 / 路由守卫 / 错误处理 / 环境变量 / 响应式 / SSE 重连 / 字体 / 无障碍 / 性能 / 设计 Token / Storybook
  - 关键修正：SSE 客户端从 EventSource 改为 fetch + ReadableStream（POST 请求）
- ✅ **Issue #67：W3 前端骨架 PR #68 已合**
  - 路由：React Router v7 + ProtectedRoute / PublicRoute 守卫
  - 鉴权：LoginPage（邮箱注册/登录）+ authStore（zustand）
  - 智囊团列表：SquadListPage（GET /squads）+ 选择团跳转
  - 群聊主界面：ChatPage（POST /chat/stream fetch+ReadableStream）+ 多 agent 气泡 + 流式打字 + 总结卡片
  - 错误处理：axios 拦截器 + SSE error 事件 + toast
  - 24 个文件，1440 行新增
  - 前端 CI 全部通过：typecheck + lint + test(2) + build
- ✅ **Issue #69：W4 联调 + 决策校验器 PR #70 已合**
  - 决策校验器（validate_decision）：程序化硬规则兜底 host_router 的 LLM 决策
    - 第一轮寒暄强制 ask_user
    - 成员发言 ≥ 2 次强制换人
    - 连续同一成员强制换人
    - 搜索已失败拒绝再次搜索
    - turn_count < MIN 拒绝 summarize
    - turn_count ≥ MAX-2 强制 summarize
  - ChatState 新增 speak_count 字段，member_speak 每次发言递增
  - 10 个单元测试覆盖每条规则
  - 前端 5 个 bug 修复：SSE 解析跨 chunk 丢失 / 团长重复气泡 / 流式指示器不消失 / 401 拦截器劫持登录 / chatApi 缺 API_BASE
  - CORS allow_origins 加 127.0.0.1:5173
  - 测试总数：94 个后端全绿

## 进行中

### 待写流程文档（按 Milestone 触发）
- ✅ FRONTEND_GUIDE.md —— 已完成（PR #65 + #66）
- ⏳ RELEASE_GUIDE.md —— W6 灰度前写

### 待补充
- ✅ 鉴权接口的集成测试和安全测试（TESTING_GUIDE §1.8 标准）——已完成
- ⏳ LangGraph 编排的 streaming fixture 测试（TESTING_GUIDE §1.7 标准）
- ✅ LangGraph PostgresSaver checkpoint 续聊验证——已完成

## 下一步（W4 联调 + ReAct）

**接下来要做的 issues（按优先级）：**

1. **前端联调验证**（M4）：Alex 在浏览器跑通完整路径（注册 → 登录 → 选团 → 多轮群聊 → 总结卡片），决策校验器效果验证
2. **ReAct：member 节点工具调用 + 反思循环**（PRD §3.1）：给 member 加 Tavily 搜索能力 + 调用工具后自我反思（当前 member 是单次 LLM，无工具调用）
3. **智囊团 prompt 调优**（W5）：3 个预置智囊团的 prompt 体验优化
4. **移动端适配**（W5）：手机浏览器群聊界面

## W1 整体目标（来自 ROADMAP.md）—— 已达成

```bash
curl -N http://localhost:8000/api/v1/chat/stream -H 'Content-Type: application/json' \
  -b cookies.txt -d '{"message":"你好"}'
# 持续收到 token 流，会话结束消息已写入 DB（加密）
# checkpoint 表暂未接（移到下一步）
```

## 重要的待解决项 / 隐性风险

- **生成式 AI 备案**：V1 走灰度内测，先开发到可上线再做
- **智囊团 prompt 调优**：W5 整周，届时启动 LangSmith eval framework
- **三主干无强制保护**：依赖自觉走 PR 流程
- **阿里云 RDS**：开发用 RDS（pgm-2vc10dultgzen9hkto，成都区），白名单已开
- **pgvector 扩展尚未启用**：W2 长期记忆开始前需要在 RDS 控制台启用
- **当前编排范式不是 ReAct**：每个 agent 是 single-shot 调用（host_router / member_speak / leader_summarize 都是 `await model.ainvoke()` 一次），主持人只做 JSON 决策路由。PRD §3.1 写的"成员可调用搜索工具"和 §4.3 的"团长反思"在 W2 通过工具节点 + reflexion 接入，**不是当前 graph 的能力**

## 上下文 / 环境状态

- 工作目录：`E:\CohorsAI`（Windows 主开发机）；mac 上的 `/Users/juehu/Code/CohorsAI` 不再使用
- 平台：Windows 11 Pro + PowerShell / Git Bash
- 网络代理：`127.0.0.1:7897`
- GitHub 仓库：`a1exyuan/CohorsAI`（private），SSH 已认证（走 ssh.github.com:443 + 7897 代理，配置在 `~/.ssh/config`）
- 数据库：阿里云 RDS Postgres 18.3（`pgm-2vc10dultgzen9hkto.pgsql.cn-chengdu.rds.aliyuncs.com`，用户 `alex`，库 `cohors_dev`）
- `dev` 含 bootstrap + 鉴权 + LangGraph 编排，`main` / `test` 在 `82cfda2`
- 后端工作目录：`backend/`，前端工作目录：`frontend/`
- `.env` 已配置：DATABASE_URL + ENCRYPTION_KEY + SESSION_SECRET_KEY + 模型网关 keys + DeepSeek 角色模型名
- gh CLI 走代理：`HTTPS_PROXY=http://127.0.0.1:7897` 注入

## 换电脑 / 新环境搭建步骤

```bash
# 1. 切到 dev
git checkout dev && git pull

# 2. 安装后端依赖
cd backend && uv sync --all-groups

# 3. 配置 .env（复制 .env.example 后填入真实值）
cp .env.example .env
# 必填：DATABASE_URL / ENCRYPTION_KEY / SESSION_SECRET_KEY
# 跑 LangGraph 还需要：MODEL_GATEWAY_BASE_URL / MODEL_GATEWAY_API_KEY / HOST_MODEL / MEMBER_MODEL / LEADER_MODEL

# 4. 数据库迁移
uv run alembic upgrade head

# 5. 启动服务器
uv run uvicorn app.main:app --port 8000

# Windows 必须用 run_dev.py（psycopg async 不兼容 ProactorEventLoop）：
# uv run python run_dev.py

# 6. 验证（无需鉴权）
curl http://localhost:8000/api/v1/health
```

## 测试 DB 隔离

测试期间必须用 `cohors_test` 库，不能碰 `cohors_dev`（曾发生 conftest `drop_all` 把开发库清空的事故，issue #29）。

- conftest 自动把 `.env` 里的 `DATABASE_URL` 中的 `cohors_dev` 替换为 `cohors_test`
- 也可显式设置 `TEST_DATABASE_URL` 环境变量覆盖
- 防御 assert：连接的库名不含 `cohors_test` / `localhost` 时直接拒绝跑测试
- RDS 上的 `cohors_test` 库已建（首次跑 pytest 会自动 create_all 建业务表）

## 给下一个 Claude 会话的建议

1. **SessionStart hook 已配置**，会话开始时已自动读取本文档，直接给出任务建议
2. 所有流程文档已齐，动手前必读：BACKEND_GUIDE / API_CONTRACT / TESTING_GUIDE
3. 下一步任务：前端联调验证 → ReAct（member 工具调用+反思）→ 智囊团 prompt 调优 → 移动端适配
4. 建 issue 前先写迷你 PRD（REQUIREMENT_LIFECYCLE.md §3），不要跳过
5. 用户偏好：直接、简短、有判断力；先方案后动手；严格按流程
6. 分支策略：从 `dev` 拉 `feat/<id>-xxx`，合回 `dev` 用 squash
7. LangGraph 文档用 curl 直接拉 `.md` 后缀（langchain-community plugin 已卸载）
8. 鉴权接口已可用，新接口直接用 `Depends(get_current_user)` 保护
9. 注意：EncryptedStr 不能用于 WHERE 查询，需要配合 hash 列（参考 email_hash 模式）
10. 发完 PR 自己挂 Monitor 盯 CI，跑完主动报结果
11. **当前编排是主持人调度型多 agent，每个 agent 内部是 single-shot；ReAct / 工具调用 / 团长反思 是 W2 范围**——不要在 W1 范围内"修复" PRD §3.1 的搜索功能
