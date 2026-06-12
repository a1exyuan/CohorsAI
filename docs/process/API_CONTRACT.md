# API 接口契约

> 适用于：CohorsAI 所有后端接口（FastAPI）
> 配套文档：[DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md) · [BACKEND_GUIDE.md](./BACKEND_GUIDE.md)（待写）
> **本文档在 W1 动手前必须读完。所有接口必须遵守，不得自行发明风格。**

---

## 0. 速查表

| 类别 | 决策 |
|---|---|
| 字段命名 | `camelCase`（全线，含请求体、响应体、query 参数） |
| 时间格式 | ISO 8601 + 时区，如 `2026-06-05T14:30:00+08:00` |
| 资源 ID | UUID v4 字符串，如 `"f47ac10b-58cc-4372-a567-0e02b2c3d479"` |
| 路径风格 | 复数名词 + 临时动词名词，如 `/squads` / `/squads/{id}/duplicate` |
| 版本 | URL 块版本，`/api/v1/...` |
| 响应包装 | 成功 `{data, meta}`；失败 `{error, meta}` |
| 错误体 | `{code, message, details, requestId}` + 可选 `fieldErrors` |
| 错误码体系 | HTTP status + 业务码字符串双轨 |
| 分页 | C 端 cursor / 后台 page 双机制 |
| 鉴权 | Web Cookie（`cohors_session`）/ SDK `Bearer <token>` 双轨 |
| 幂等键 | 写操作必传 `Idempotency-Key` header |
| 请求跟踪 | 服务端生成 `X-Request-Id`，响应 header 返回 |
| SSE 事件 | POST 合并式：发消息 + 接收 SSE 流在同一请求；多事件名（`event: token` / `event: agent_switch` 等） |
| 文件上传 | 后端中转（`POST /api/v1/uploads`） |
| 列表查询 | GitHub 风：`?sort=-createdAt&status=active&fields=id,name` |
| 限流 header | 预留字段，V1.x 实现 |
| Schema 变更 | 加字段自由；改名/删字段必须走 deprecate 期 |
| API 文档 | FastAPI auto + Pydantic `Field(..., description=...)` 详解 |

---

## 1. 基础约定

### 1.1 字段命名

**全线 camelCase**——请求体、响应体、query 参数、SSE 事件 data 字段均使用 camelCase。

```json
// ✅ 正确
{ "squadId": "...", "createdAt": "...", "pageSize": 20 }

// ❌ 错误
{ "squad_id": "...", "created_at": "...", "page_size": 20 }
```

后端 Pydantic 模型统一配置 `alias_generator`：

```python
from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

class BaseSchema(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,   # 允许 snake_case 内部使用
    )
```

所有 schema 继承 `BaseSchema`，不单独写 alias。

### 1.2 时间格式

**统一 ISO 8601 带时区**，格式为 `YYYY-MM-DDTHH:mm:ss+HH:MM`。

```json
// ✅ 正确
{ "createdAt": "2026-06-05T14:30:00+08:00" }

// ❌ 错误
{ "createdAt": 1749102600 }
{ "createdAt": "2026-06-05T06:30:00Z" }  // 不使用纯 UTC Z 后缀
{ "createdAt": "2026-06-05" }
```

后端 Pydantic 配置：

```python
from datetime import datetime

class BaseSchema(BaseModel):
    model_config = ConfigDict(
        json_encoders={datetime: lambda v: v.isoformat()},
    )
```

数据库统一存 `TIMESTAMPTZ`（带时区），不存 naive datetime。

### 1.3 资源 ID

**UUID v4 字符串**，前端永远当字符串处理，不转数字。

```json
{ "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479" }
```

URL 路径中使用完整 UUID：

```
GET /api/v1/squads/f47ac10b-58cc-4372-a567-0e02b2c3d479
```

内部表（枚举表、关联表）可以使用 int 主键，但不对外暴露。

### 1.4 枚举类型

枚举值使用 **lower_snake_case 字符串**，不使用大写、不使用数字。

```json
// ✅ 正确
{ "status": "in_progress" }
{ "role": "squad_leader" }

// ❌ 错误
{ "status": "IN_PROGRESS" }
{ "status": 2 }
```

### 1.5 null vs 空字符串

- `null`：字段未设置 / 不适用
- `""`：明确设置为空（禁止使用，改用 null）
- 缺省字段：有默认值的字段不在响应中省略，始终返回

---

## 2. URL 路径规范

### 2.1 版本前缀

所有接口以 `/api/v1/` 开头：

```
/api/v1/squads
/api/v1/squads/{id}
/api/v1/squads/{id}/messages
```

管理后台接口以 `/api/v1/admin/` 开头：

```
/api/v1/admin/users
/api/v1/admin/audit-logs
```

### 2.2 路径命名规则

| 场景 | 规则 | 示例 |
|---|---|---|
| 资源集合 | 复数名词 | `/squads`、`/messages` |
| 单个资源 | 集合路径 + `/{id}` | `/squads/{id}` |
| 子资源集合 | 嵌套在父资源下 | `/squads/{id}/messages` |
| 非 CRUD 动作 | 复数名词 + 动词名词 | `/squads/{id}/duplicate`、`/messages/{id}/regenerate` |
| 鉴权类 | `/auth/` 前缀 | `/auth/login`、`/auth/logout`、`/auth/refresh` |

路径使用 **kebab-case**（不用 camelCase、不用 snake_case）：

```
✅ /api/v1/audit-logs
✅ /api/v1/squads/{id}/agent-configs
❌ /api/v1/auditLogs
❌ /api/v1/audit_logs
```

### 2.3 HTTP 方法语义

| 方法 | 语义 | 幂等 | Body |
|---|---|---|---|
| GET | 读取（不修改状态） | ✅ | 无 |
| POST | 创建 / 触发动作 | ❌（需 Idempotency-Key） | ✅ |
| PUT | 全量替换 | ✅ | ✅ |
| PATCH | 部分更新 | ✅ | ✅ |
| DELETE | 删除 | ✅ | 无 |

**约定**：优先使用 POST（创建）+ PATCH（部分更新），少用 PUT（避免漏传字段导致数据被清空）。

---

## 3. 响应包装结构

### 3.1 成功响应

**所有成功响应统一包装为 `{data, meta}`**：

```json
// 单个资源
{
  "data": {
    "id": "f47ac10b-...",
    "name": "我的智囊团",
    "createdAt": "2026-06-05T14:30:00+08:00"
  },
  "meta": {
    "requestId": "req_7f3a9b2c"
  }
}

// 列表资源
{
  "data": {
    "items": [...],
    "pagination": {
      "cursor": "eyJpZCI6IjEyMyJ9",
      "hasMore": true,
      "limit": 20
    }
  },
  "meta": {
    "requestId": "req_7f3a9b2c",
    "total": 42
  }
}

// 删除成功（无 data 内容）
{
  "data": null,
  "meta": {
    "requestId": "req_7f3a9b2c"
  }
}
```

### 3.2 失败响应

**失败响应统一包装为 `{error, meta}`**：

```json
{
  "error": {
    "code": "USER_QUOTA_EXCEEDED",
    "message": "今日对话额度已用尽，明日零点重置",
    "details": {
      "dailyLimit": 50,
      "used": 50,
      "resetAt": "2026-06-06T00:00:00+08:00"
    },
    "requestId": "req_7f3a9b2c"
  },
  "meta": {
    "requestId": "req_7f3a9b2c"
  }
}
```

**表单字段验证错误**（HTTP 422）额外包含 `fieldErrors`：

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "请求参数有误",
    "fieldErrors": {
      "email": "邮箱格式不正确",
      "password": "密码不能少于 8 位"
    },
    "requestId": "req_7f3a9b2c"
  },
  "meta": {
    "requestId": "req_7f3a9b2c"
  }
}
```

### 3.3 meta 字段定义

| 字段 | 类型 | 说明 |
|---|---|---|
| `requestId` | string | 服务端生成的请求 ID，同步写入日志、Sentry、LangSmith |
| `total` | number | 仅列表接口，总条数（page 分页时使用） |
| `deprecated` | string | 当接口处于 deprecate 期时，填写下线日期 `"2026-Q4"` |

---

## 4. 错误码体系

### 4.1 HTTP status 与业务码对应

| HTTP | 适用场景 | 业务码前缀示例 |
|---|---|---|
| 400 | 请求格式错误、参数非法 | `INVALID_PARAM_*` |
| 401 | 未登录 / token 失效 | `AUTH_*` |
| 403 | 已登录但无权限 | `PERMISSION_*` |
| 404 | 资源不存在 | `NOT_FOUND_*` |
| 409 | 冲突（重复创建等） | `CONFLICT_*` |
| 422 | 表单验证失败 | `VALIDATION_ERROR` |
| 429 | 请求限流（V1.x 实现） | `RATE_LIMIT_EXCEEDED` |
| 500 | 服务内部错误 | `INTERNAL_ERROR` |
| 503 | 外部依赖（模型/搜索）不可用 | `UPSTREAM_*` |

### 4.2 业务码命名规则

格式：`{资源/模块}_{动作}_{原因}`，全大写 snake_case。

```
USER_QUOTA_EXCEEDED         # 用户配额超限
AUTH_TOKEN_EXPIRED          # token 过期
AUTH_TOKEN_INVALID          # token 无效
SQUAD_NOT_FOUND             # 智囊团不存在
MESSAGE_CONTENT_UNSAFE      # 消息内容审核不通过
UPSTREAM_MODEL_UNAVAILABLE  # 模型网关不可用
UPSTREAM_SEARCH_UNAVAILABLE # Tavily 搜索不可用
VALIDATION_ERROR            # 表单验证（通用，固定这一个）
INTERNAL_ERROR              # 兜底（不暴露具体原因给前端）
```

### 4.3 错误 message 规则

- **中文**，面向用户，不包含技术细节
- 不暴露堆栈、SQL、服务内部路径
- INTERNAL_ERROR 固定返回 `"服务器开小差了，请稍后重试"`

```python
# ✅ 正确
raise HTTPException(422, detail={"code": "VALIDATION_ERROR", "message": "邮箱格式不正确"})

# ❌ 错误
raise HTTPException(500, detail="psycopg2.OperationalError: ...")
```

---

## 5. 鉴权

### 5.1 双轨机制

| 客户端类型 | 方式 | 细节 |
|---|---|---|
| Web 前端 | `HttpOnly` Cookie `cohors_session` | SameSite=Lax, Secure=true（生产） |
| SDK / 小程序（V1.x） | `Authorization: Bearer <token>` | token 由管理员颁发，存 DB |

FastAPI 中间件按优先级检查：先看 Cookie，再看 Bearer header。

### 5.2 登录流程

```
POST /api/v1/auth/login
Request:  { "email": "user@example.com", "password": "..." }
Response: { "data": { "user": {...} }, "meta": {...} }
          Set-Cookie: cohors_session=<token>; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=604800
```

### 5.3 登出流程

```
POST /api/v1/auth/logout
Response: 200 { "data": null, "meta": {...} }
          Set-Cookie: cohors_session=; Max-Age=0  # 清除 cookie
```

服务端同步将 session 标记为已失效（DB 删除/标记）。

### 5.4 刷新会话

```
POST /api/v1/auth/refresh
描述：滑动续期，每次有效请求自动续期 7 天。前端无需主动调用。
```

### 5.5 未授权响应

```json
HTTP 401
{
  "error": {
    "code": "AUTH_TOKEN_EXPIRED",
    "message": "登录已过期，请重新登录",
    "requestId": "req_7f3a9b2c"
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

---

## 6. 分页

### 6.1 C 端 cursor 分页

适用场景：会话历史、消息列表（高频追加、逆序读）。

**请求参数**：

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `cursor` | string | 无 | 上次响应的 `nextCursor`，首次不传 |
| `limit` | number | 20 | 每页数量，最大 100 |
| `direction` | string | `"before"` | `"before"` 向前翻 / `"after"` 向后翻 |

**响应**（meta 里）：

```json
{
  "data": {
    "items": [...],
    "pagination": {
      "nextCursor": "eyJpZCI6ImFiYzEyMyJ9",
      "prevCursor": "eyJpZCI6InhjejQ1NiJ9",
      "hasMore": true,
      "limit": 20
    }
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

cursor 值为 Base64 编码的 JSON，不要让前端解析——对前端透明，原样传回即可。

### 6.2 后台 page 分页

适用场景：管理后台用户表、审计日志（低频、需跳页）。

**请求参数**：

| 参数 | 类型 | 默认 | 说明 |
|---|---|---|---|
| `page` | number | 1 | 页码，从 1 开始 |
| `pageSize` | number | 20 | 每页数量，最大 100 |

**响应**：

```json
{
  "data": {
    "items": [...],
    "pagination": {
      "page": 2,
      "pageSize": 20,
      "total": 234,
      "totalPages": 12
    }
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

---

## 7. 列表查询（筛选 / 排序 / 字段选择）

GitHub 风格 query 参数。

### 7.1 筛选

字段名即 query key，多值用逗号分隔：

```
GET /api/v1/admin/users?status=active
GET /api/v1/admin/users?status=active,pending
GET /api/v1/messages?role=assistant
```

范围筛选用后缀：

```
GET /api/v1/admin/users?createdAtAfter=2026-01-01T00:00:00+08:00
GET /api/v1/admin/users?createdAtBefore=2026-12-31T23:59:59+08:00
```

### 7.2 排序

`sort` 参数，字段名前加 `-` 表示降序，多字段逗号分隔：

```
GET /api/v1/squads?sort=-createdAt         # 按创建时间倒序
GET /api/v1/squads?sort=-updatedAt,name    # 先按更新时间倒序，再按名称正序
```

### 7.3 字段选择

`fields` 参数，逗号分隔需要返回的字段（`data.items` 里的字段）：

```
GET /api/v1/squads?fields=id,name,createdAt
```

---

## 8. 幂等与并发防抹

### 8.1 适用范围

**所有写操作（POST / PUT / PATCH / DELETE）必须传 `Idempotency-Key` header**。

```
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
```

客户端（前端）在每次发起写请求时生成一个新 UUID v4。

### 8.2 服务端行为

- 首次请求：正常处理，将 `(idempotency_key, user_id)` 与响应结果缓存 24h（Postgres）
- 相同 key 重复请求：直接返回缓存的上次响应，不重复执行业务逻辑
- key 不同但业务上重复（如相同邮箱注册）：走业务层 unique 约束，返回 409

### 8.3 缺失 key 的处理

V1 后端**不强制拒绝**缺少 Idempotency-Key 的请求（避免影响调试），但会在日志中记录 warning。V1.x 起严格校验。

---

## 9. SSE 流式响应

V1 核心功能：群聊推送由后端 LangGraph 驱动，通过 SSE 推送给前端。

### 9.1 连接建立

V1 采用合并式接口：发送消息与接收 SSE 流在同一个请求中完成。

```
POST /api/v1/chat/stream
Headers: Cookie: cohors_session=...  （或 Authorization: Bearer ...）
Content-Type: application/json

Request Body:
{
  "squadId": "智囊团 ID（必填）",
  "message": "用户消息（必填）",
  "sessionId": "会话 ID（可选，不传则创建新会话）"
}

Response: Content-Type: text/event-stream
          Cache-Control: no-cache
          X-Accel-Buffering: no
```

鉴权 / squad / session 校验失败返回标准 JSON 错误（非 SSE）；校验通过后建立 SSE 流，流内部异常通过 `error` 事件下发。

### 9.2 事件类型（完整列表）

| event 名 | 触发时机 | data schema |
|---|---|---|
| `token` | AI 输出新 token | `{agentId, content}` |
| `agent_switch` | 主持人调度下一个 agent 发言 | `{agentId, agentName, agentRole}` |
| `tool_call` | agent 调用工具（搜索等） | `{agentId, toolName, toolInput}` |
| `tool_result` | 工具返回结果 | `{agentId, toolName, toolOutput}` |
| `agent_done` | 当前 agent 发言结束 | `{agentId, messageId}` |
| `chairman_summary` | 团长总结卡片生成 | `{summaryMarkdown, messageId}` |
| `heartbeat` | 保活（每 15s 一次） | `{}` |
| `error` | 流式过程中出错 | `{code, message}` |
| `done` | 整轮对话结束 | `{sessionId, totalTokens}` |

### 9.3 事件格式示例

```
event: agent_switch
data: {"agentId": "agent_001", "agentName": "数据分析师", "agentRole": "analyst"}

event: token
data: {"agentId": "agent_001", "content": "根据"}

event: token
data: {"agentId": "agent_001", "content": "你的"}

event: agent_done
data: {"agentId": "agent_001", "messageId": "msg_abc123"}

event: done
data: {"sessionId": "sess_xyz456", "totalTokens": 1024}
```

### 9.4 错误处理

流式过程中出错，服务端先推 `error` 事件再关流：

```
event: error
data: {"code": "UPSTREAM_MODEL_UNAVAILABLE", "message": "模型服务暂时不可用，请刷新重试"}
```

前端收到 `error` 或连接断开，可安全重连（cursor 机制恢复历史）。

### 9.5 前端接入方式

由于 V1 采用 POST 方式发送消息并接收 SSE 流，前端使用 `fetch` + `ReadableStream` 而非 `EventSource`（EventSource 仅支持 GET）。

```typescript
async function sendMessage(squadId: string, message: string, sessionId?: string) {
  const resp = await fetch('/api/v1/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    credentials: 'include',  // 带 Cookie
    body: JSON.stringify({ squadId, message, sessionId }),
  })

  if (!resp.ok) {
    const err = await resp.json()
    throw new Error(err.error?.message || '请求失败')
  }

  const reader = resp.body!.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break

    buffer += decoder.decode(value, { stream: true })
    const lines = buffer.split('\n')
    buffer = lines.pop() || ''

    for (const line of lines) {
      if (line.startsWith('event: ')) {
        currentEvent = line.slice(7).trim()
      } else if (line.startsWith('data: ') && currentEvent) {
        const data = JSON.parse(line.slice(6))
        handleSSEEvent(currentEvent, data)
        currentEvent = null
      }
    }
  }
}

function handleSSEEvent(event: string, data: any) {
  switch (event) {
    case 'token':
      appendToken(data.agentId, data.content)
      break
    case 'agent_switch':
      switchBubble(data.agentId, data.agentName, data.agentRole)
      break
    case 'agent_done':
      markAgentDone(data.agentId)
      break
    case 'chairman_summary':
      showSummary(data.summaryMarkdown)
      break
    case 'done':
      onConversationEnd(data.sessionId)
      break
    case 'error':
      showError(data.message)
      break
  }
}
```

---

## 10. 请求跟踪与限流 header

### 10.1 请求跟踪

所有响应必须返回 `X-Request-Id` header：

```
X-Request-Id: req_7f3a9b2c4d5e6f7a
```

生成规则：后端中间件生成，格式 `req_` + 16 位十六进制。同时写入：

- 应用日志（JSON 格式，`request_id` 字段）
- Sentry extra
- LangSmith trace metadata

错误响应体里的 `requestId` 与此 header 值保持一致。

### 10.2 限流 header（预留，V1.x 实现）

V1 后端**预留以下 header 字段**，先返回空值或不返回；V1.x 接入限流中间件后填充：

```
X-RateLimit-Limit: 60
X-RateLimit-Remaining: 58
X-RateLimit-Reset: 1749106200
```

触发限流返回 `429 Too Many Requests`：

```json
{
  "error": {
    "code": "RATE_LIMIT_EXCEEDED",
    "message": "请求太频繁，请稍后重试",
    "details": { "retryAfter": 30 },
    "requestId": "req_7f3a9b2c"
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

---

## 11. 文件上传

V1 实现，走后端中转（不走前端直传 OSS）。

### 11.1 上传接口

```
POST /api/v1/uploads
Content-Type: multipart/form-data
Body: file=<binary>, purpose=avatar|attachment
Idempotency-Key: <uuid>

Response:
{
  "data": {
    "uploadId": "upload_abc123",
    "url": "https://cdn.cohors.ai/uploads/abc123.jpg",
    "purpose": "avatar",
    "mimeType": "image/jpeg",
    "sizeBytes": 102400
  },
  "meta": { "requestId": "..." }
}
```

### 11.2 限制

| 类型 | 最大大小 | 允许格式 |
|---|---|---|
| 头像（`avatar`） | 5MB | jpg, png, webp |
| 附件（`attachment`） | V1.x 再定 | — |

超出限制返回 `400 INVALID_PARAM_FILE_TOO_LARGE`。

---

## 12. Schema 变更策略

### 12.1 安全变更（无需版本升级）

- 新增可选响应字段
- 扩充枚举值（原有值不变）
- 放宽校验规则

### 12.2 破坏性变更（必须走 deprecate 期）

| 变更类型 | 处理方式 |
|---|---|
| 字段改名 | 同时保留旧名（deprecated）+ 新名，3 个月后删旧名 |
| 删除字段 | 字段先加 deprecated 标记（Pydantic Field + description），3 个月后删 |
| 接口下线 | 响应 header 加 `X-Deprecated: 2026-Q4`，文档标注，3 个月后删 |

Deprecate 期间后端**两个字段同时返回**，让前端有时间迁移：

```json
{
  "data": {
    "squadName": "新字段名",
    "name": "旧字段名（deprecated，2026-Q4 删除）"
  }
}
```

---

## 13. 完整接口示例

### 13.1 鉴权接口

#### 注册

```
POST /api/v1/auth/register
Content-Type: application/json
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000

Request:
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "nickname": "小明"
}

Response 201:
{
  "data": {
    "user": {
      "id": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
      "email": "user@example.com",
      "nickname": "小明",
      "avatarUrl": null,
      "tier": "free",
      "createdAt": "2026-06-05T14:30:00+08:00"
    }
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
Set-Cookie: cohors_session=eyJ...; HttpOnly; Secure; SameSite=Lax; Path=/; Max-Age=604800

Response 422（邮箱已注册）:
HTTP 409
{
  "error": {
    "code": "CONFLICT_EMAIL_EXISTS",
    "message": "该邮箱已注册，请直接登录",
    "requestId": "req_7f3a9b2c"
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

#### 登录

```
POST /api/v1/auth/login
Content-Type: application/json
Idempotency-Key: <uuid>

Request:
{
  "email": "user@example.com",
  "password": "SecurePass123!"
}

Response 200:
{
  "data": {
    "user": {
      "id": "f47ac10b-...",
      "email": "user@example.com",
      "nickname": "小明",
      "avatarUrl": null,
      "tier": "free"
    }
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
Set-Cookie: cohors_session=eyJ...

Response 401（密码错误）:
{
  "error": {
    "code": "AUTH_INVALID_CREDENTIALS",
    "message": "邮箱或密码不正确",
    "requestId": "req_7f3a9b2c"
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

---

### 13.2 智囊团 CRUD

#### 创建智囊团

```
POST /api/v1/squads
Content-Type: application/json
Cookie: cohors_session=...
Idempotency-Key: <uuid>

Request:
{
  "name": "我的创作智囊团",
  "description": "专注小红书选题与文案",
  "agentConfigs": [
    {
      "role": "host",
      "name": "主持人",
      "persona": "理性、条理清晰"
    },
    {
      "role": "analyst",
      "name": "数据分析师",
      "persona": "擅长数据解读和趋势分析"
    }
  ]
}

Response 201:
{
  "data": {
    "id": "f47ac10b-...",
    "name": "我的创作智囊团",
    "description": "专注小红书选题与文案",
    "agentConfigs": [...],
    "createdAt": "2026-06-05T14:30:00+08:00",
    "updatedAt": "2026-06-05T14:30:00+08:00"
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

#### 获取智囊团列表

```
GET /api/v1/squads?sort=-updatedAt&limit=20&cursor=eyJpZCI6IjEyMyJ9
Cookie: cohors_session=...

Response 200:
{
  "data": {
    "items": [
      {
        "id": "f47ac10b-...",
        "name": "我的创作智囊团",
        "description": "专注小红书选题与文案",
        "agentCount": 3,
        "updatedAt": "2026-06-05T14:30:00+08:00"
      }
    ],
    "pagination": {
      "nextCursor": "eyJpZCI6InhjejQ1NiJ9",
      "prevCursor": null,
      "hasMore": false,
      "limit": 20
    }
  },
  "meta": {
    "requestId": "req_7f3a9b2c"
  }
}
```

#### 更新智囊团

```
PATCH /api/v1/squads/{id}
Content-Type: application/json
Cookie: cohors_session=...
Idempotency-Key: <uuid>

Request:
{
  "name": "新名字"
}

Response 200:
{
  "data": { ...更新后完整对象 },
  "meta": { "requestId": "..." }
}
```

#### 复制智囊团（非 CRUD 动作示例）

```
POST /api/v1/squads/{id}/duplicate
Cookie: cohors_session=...
Idempotency-Key: <uuid>

Response 201:
{
  "data": { ...新智囊团完整对象，name 自动加"（副本）" },
  "meta": { "requestId": "..." }
}
```

#### 删除智囊团

```
DELETE /api/v1/squads/{id}
Cookie: cohors_session=...
Idempotency-Key: <uuid>

Response 200:
{
  "data": null,
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

---

### 13.3 聊天 + SSE

#### 发送消息并接收群聊流式响应（合并式接口）

```
POST /api/v1/chat/stream
Content-Type: application/json
Cookie: cohors_session=...

Request:
{
  "squadId": "f47ac10b-58cc-4372-a567-0e02b2c3d479",
  "message": "帮我想 5 个小红书爆款选题",
  "sessionId": "可选，不传则创建新会话"
}

Response: 200 OK
Content-Type: text/event-stream

--- 流式事件序列 ---

event: agent_switch
data: {"agentId": "agent_001", "agentName": "主持人", "agentRole": "host"}

event: token
data: {"agentId": "agent_001", "content": "好的"}

event: token
data: {"agentId": "agent_001", "content": "，我来"}

event: agent_done
data: {"agentId": "agent_001", "messageId": ""}

event: agent_switch
data: {"agentId": "agent_002", "agentName": "数据分析师", "agentRole": "member"}

event: token
data: {"agentId": "agent_002", "content": "根据最新数据"}

event: agent_done
data: {"agentId": "agent_002", "messageId": ""}

event: chairman_summary
data: {"summaryMarkdown": "## 本轮智囊团建议\n\n1. ...", "messageId": ""}

event: agent_done
data: {"agentId": "agent_leader", "messageId": ""}

event: done
data: {"sessionId": "sess_xyz456", "totalTokens": 856}
```

#### 校验失败（返回标准 JSON，非 SSE）

```
HTTP 401: AUTH_TOKEN_INVALID（未登录）
HTTP 403: PERMISSION_DENIED（无权访问智囊团）
HTTP 404: NOT_FOUND_SQUAD / NOT_FOUND_SESSION（资源不存在）
HTTP 409: CONFLICT_SESSION_SQUAD_MISMATCH（会话与智囊团不匹配）
```

#### 获取历史消息（cursor 分页）

```
GET /api/v1/chat/sessions/{sessionId}/messages?limit=20&cursor=eyJpZCI6IjEyMyJ9&direction=before
Cookie: cohors_session=...

Response 200:
{
  "data": {
    "items": [
      {
        "id": "msg_abc123",
        "role": "user",
        "content": "帮我想 5 个小红书爆款选题",
        "createdAt": "2026-06-05T14:30:00+08:00"
      },
      {
        "id": "msg_host_001",
        "role": "assistant",
        "agentId": "agent_001",
        "agentName": "主持人",
        "content": "好的，我来协调各位智囊...",
        "createdAt": "2026-06-05T14:30:05+08:00"
      }
    ],
    "pagination": {
      "nextCursor": null,
      "prevCursor": "eyJpZCI6InhjejQ1NiJ9",
      "hasMore": true,
      "limit": 20
    }
  },
  "meta": { "requestId": "req_7f3a9b2c" }
}
```

---

## 14. API 文档规范（Pydantic + FastAPI）

### 14.1 字段文档化要求

所有 Pydantic schema 的每个字段必须有 `description`，枚举必须列出可选值：

```python
from pydantic import BaseModel, Field

class CreateSquadRequest(BaseSchema):
    name: str = Field(
        ...,
        description="智囊团名称，1-50 字",
        min_length=1,
        max_length=50,
        examples=["我的创作智囊团"],
    )
    description: str | None = Field(
        None,
        description="智囊团简介，可选，最多 200 字",
        max_length=200,
    )
```

### 14.2 接口文档化要求

每个路由函数必须有 `summary` 和 `description`：

```python
@router.post(
    "/squads",
    summary="创建智囊团",
    description="创建一个新的 AI 智囊团，包含主持人和成员 agent 配置。",
    status_code=201,
    responses={
        409: {"description": "同名智囊团已存在"},
    },
)
async def create_squad(...):
    ...
```

---

## 15. 反模式与检查清单

### 15.1 反模式

| 反模式 | 例子 | 正确做法 |
|---|---|---|
| 字段命名不统一 | 同一接口 `squad_id` 和 `squadId` 混用 | 全线 camelCase |
| 时间不带时区 | `"2026-06-05T14:30:00"` | 必须带时区 `+08:00` |
| 错误信息暴露内部 | `"psycopg2 error: ..."` | 固定返回 `"服务器开小差了，请稍后重试"` |
| 裸返回资源 | `{"id": "...", "name": "..."}` | 必须包装 `{"data": {...}, "meta": {...}}` |
| 写接口不传幂等键 | POST 不带 Idempotency-Key | 前端写接口每次生成新 UUID |
| 分页参数乱用 | 会话历史用 page 分页 | 会话历史必须用 cursor |
| SSE 事件 data 不是 JSON | `data: hello world` | `data: {"content": "hello world"}` |
| 枚举用大写 | `"status": "ACTIVE"` | `"status": "active"` |

### 15.2 接口上线前检查清单

```
□ 路径遵循复数 kebab-case + /api/v1/ 前缀
□ 所有字段 camelCase（query 参数也是）
□ 时间字段带时区
□ 响应包装为 {data, meta}
□ 错误响应包装为 {error, meta}，含 requestId
□ 写接口幂等机制已实现（或标记待实现）
□ Pydantic schema 每个字段有 description
□ FastAPI 路由有 summary 和 description
□ 新增业务码已在本文档第 4.2 节追加
□ 若有新 SSE 事件，已在第 9.2 节追加
```

---

## 附录 A：业务码完整列表

> 每次新增业务码，**必须先更新此表**再写代码。

| 业务码 | HTTP | 含义 |
|---|---|---|
| `VALIDATION_ERROR` | 422 | 表单验证失败（通用） |
| `AUTH_INVALID_CREDENTIALS` | 401 | 邮箱或密码不正确 |
| `AUTH_TOKEN_EXPIRED` | 401 | 登录已过期 |
| `AUTH_TOKEN_INVALID` | 401 | token 非法 |
| `PERMISSION_DENIED` | 403 | 无访问权限 |
| `NOT_FOUND_SQUAD` | 404 | 智囊团不存在 |
| `NOT_FOUND_SESSION` | 404 | 会话不存在 |
| `NOT_FOUND_MESSAGE` | 404 | 消息不存在 |
| `NOT_FOUND_USER` | 404 | 用户不存在 |
| `CONFLICT_EMAIL_EXISTS` | 409 | 邮箱已注册 |
| `USER_QUOTA_EXCEEDED` | 429 | 用户对话额度超限 |
| `MESSAGE_CONTENT_UNSAFE` | 400 | 消息内容审核不通过 |
| `UPSTREAM_MODEL_UNAVAILABLE` | 503 | 模型网关不可用 |
| `UPSTREAM_SEARCH_UNAVAILABLE` | 503 | 搜索服务不可用 |
| `RATE_LIMIT_EXCEEDED` | 429 | 接口限流（V1.x） |
| `INVALID_PARAM_FILE_TOO_LARGE` | 400 | 上传文件过大 |
| `INTERNAL_ERROR` | 500 | 服务器内部错误（兜底） |

---

## 附录 B：SSE 事件完整列表

> 每次新增 SSE 事件类型，**必须先更新此表**再写代码。

| event 名 | data 字段 | 说明 |
|---|---|---|
| `token` | `{agentId, content}` | AI 输出新 token |
| `agent_switch` | `{agentId, agentName, agentRole}` | 主持人调度下一个 agent |
| `tool_call` | `{agentId, toolName, toolInput}` | agent 调用工具 |
| `tool_result` | `{agentId, toolName, toolOutput}` | 工具返回结果 |
| `agent_done` | `{agentId, messageId}` | 当前 agent 发言结束 |
| `chairman_summary` | `{summaryMarkdown, messageId}` | 团长总结卡片 |
| `heartbeat` | `{}` | 保活，每 15s 一次 |
| `error` | `{code, message}` | 流式过程中出错 |
| `done` | `{sessionId, totalTokens}` | 整轮对话结束 |
