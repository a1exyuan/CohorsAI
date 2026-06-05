# 数据库初始化设计

> 状态：已确认
> 日期：2026-06-06
> 范围：W1 MVP 所需的 6 张业务表 + Alembic 配置 + LangGraph checkpoint 策略

---

## 1. 设计决策

| # | 决策点 | 结论 |
|---|---|---|
| 1 | Session 归属 | 同时关联 `user_id` + `squad_id`（一个用户在一个智囊团里可开多个会话） |
| 2 | Agent 配置存储 | 独立表 `agent_configs`，外键到 squad |
| 3 | 消息分页方式 | session 内递增 `seq` 序列号做游标锚点 |
| 4 | LangGraph checkpoint | 使用官方 `AsyncPostgresSaver`，不纳入 Alembic |
| 5 | 表集范围 | 最小 MVP：6 张业务表，后续按 issue 增量加表 |

---

## 2. 表结构

### 2.1 公共基类

所有业务表继承：
- `UUIDMixin`：UUID v4 字符串主键（`id`）
- `TimestampMixin`：`created_at` / `updated_at`，server_default=now()

---

### 2.2 users

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | UUIDMixin |
| `email_encrypted` | EncryptedStr | 加密存储，应用层保证唯一 |
| `password_hash` | String | bcrypt 哈希 |
| `nickname` | String(20) | 昵称 |
| `avatar_url` | String, nullable | 头像 URL |
| `tier` | String, default="free" | 用户等级：free / paid / vip |
| `is_admin` | Boolean, default=False | 管理员标记 |
| `is_active` | Boolean, default=True | 账号是否启用 |
| `deleted_at` | DateTime, nullable | 逻辑删除时间戳 |
| `created_at` | DateTime | TimestampMixin |
| `updated_at` | DateTime | TimestampMixin |

要点：
- 邮箱加密后无法做 DB 唯一索引，注册时应用层查重
- `deleted_at` 非空表示已逻辑删除，30 天后定时任务物理清理
- `is_admin` 单布尔字段（PRD 确认单管理员）

---

### 2.3 squads

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | UUIDMixin |
| `user_id` | UUID FK → users.id | 创建者 |
| `name` | String(50) | 智囊团名称 |
| `description` | String(200), nullable | 简介 |
| `is_preset` | Boolean, default=False | 官方预置（不可删除） |
| `created_at` | DateTime | TimestampMixin |
| `updated_at` | DateTime | TimestampMixin |

索引：`(user_id, updated_at DESC)`

---

### 2.4 agent_configs

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | UUIDMixin |
| `squad_id` | UUID FK → squads.id | 所属智囊团 |
| `role` | String | host / member / leader |
| `name` | String(20) | 显示名 |
| `persona` | Text | 人设 prompt |
| `model_alias` | String, nullable | 模型角色别名，null 走默认 |
| `sort_order` | Integer, default=0 | 发言顺序权重 |
| `created_at` | DateTime | TimestampMixin |
| `updated_at` | DateTime | TimestampMixin |

索引：`(squad_id, sort_order)`

要点：
- `role` 三值：host（每团必须有且仅一个）、member、leader（反思总结）
- `model_alias` 存角色别名，运行时通过管理员配置映射为实际模型
- 约束（应用层）：每个 squad 至少 1 host + 1 leader

---

### 2.5 sessions

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | UUIDMixin |
| `user_id` | UUID FK → users.id | 会话所有者 |
| `squad_id` | UUID FK → squads.id | 所用智囊团 |
| `title` | String(100), nullable | 会话标题（AI 自动生成或用户编辑） |
| `status` | String, default="active" | active / archived |
| `deleted_at` | DateTime, nullable | 逻辑删除 |
| `created_at` | DateTime | TimestampMixin |
| `updated_at` | DateTime | TimestampMixin |

索引：`(user_id, updated_at DESC)`

要点：
- `session.id` 同时作为 LangGraph 的 `thread_id`（共用同一 UUID）

---

### 2.6 messages

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | UUIDMixin |
| `session_id` | UUID FK → sessions.id | 所属会话 |
| `seq` | Integer | session 内递增序列号 |
| `role` | String | user / assistant / system |
| `agent_config_id` | UUID FK → agent_configs.id, nullable | assistant 时关联具体 agent |
| `content_encrypted` | EncryptedStr | 消息正文，加密存储 |
| `message_type` | String, default="text" | text / tool_call / tool_result / summary |
| `metadata` | JSONB, nullable | 扩展信息（tool_name、token_count 等） |
| `created_at` | DateTime | TimestampMixin |

索引：
- `(session_id, seq)` UNIQUE —— 游标分页 + 唯一性
- `(session_id, created_at)` —— 备用时间查询

要点：
- `seq` 生成：事务内 `SELECT COALESCE(MAX(seq), 0) + 1 WHERE session_id = ?`
- 群聊场景串行生成消息，不存在并发写同一 session
- `message_type` 区分普通文本、工具调用/结果、团长总结，前端按 type 渲染
- messages 不需要 `updated_at`（消息不可编辑）

---

### 2.7 audit_logs

| 列 | 类型 | 说明 |
|---|---|---|
| `id` | UUID PK | UUIDMixin |
| `user_id` | UUID FK → users.id | 操作人 |
| `event_kind` | String | 事件类型（BACKEND_GUIDE §7.2 清单） |
| `payload` | JSONB, nullable | 事件附加数据（不含明文 PII） |
| `occurred_at` | DateTime | 业务时间 |
| `created_at` | DateTime | TimestampMixin |

索引：
- `(user_id, occurred_at DESC)`
- `(event_kind, occurred_at DESC)`

要点：
- 只增不改不删（append-only）
- `occurred_at` 是业务语义时间，`created_at` 是 DB 写入时间

---

## 3. Alembic 配置

- 初始化：`uv run alembic init alembic`
- 修改 `env.py`：接入 asyncpg，配置 `target_metadata = Base.metadata`
- 排除 LangGraph 自管理表：

```python
def include_name(name, type_, parent_names):
    if type_ == "table":
        return name not in ("checkpoints", "checkpoint_writes", "checkpoint_migrations")
    return True
```

- 第一个迁移：`001_initial_schema.py`，一次性建 6 张表 + 索引
- 遵守"仅进不退"原则

---

## 4. LangGraph Checkpoint 策略

- 使用 `langgraph-checkpoint-postgres` 包的 `AsyncPostgresSaver`
- 应用启动时（FastAPI lifespan）调用 `saver.setup()` 自动建表
- 业务表的 `session.id` = LangGraph 的 `thread_id`（同一 UUID）
- checkpoint 表与业务表共用 Postgres 实例，各自管理 schema

---

## 5. ER 关系图

```
users ──< squads ──< agent_configs
  │           │
  └───< sessions ──< messages
  │
  └───< audit_logs

LangGraph: checkpoints / checkpoint_writes（自管理）
```

---

## 6. 不在本次范围

以下表后续按 issue 增量添加：
- `user_profiles`（用户画像 / 3 题快速建档）
- `idempotency_keys`（幂等键缓存）
- `user_memories`（向量记忆，pgvector）
- `uploads`（文件上传记录）
- 充值/额度相关表（V1.x）
