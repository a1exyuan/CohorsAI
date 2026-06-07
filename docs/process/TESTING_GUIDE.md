# 测试规范

> 适用于：CohorsAI 后端（FastAPI + LangGraph）+ 前端（React + Vite）
> 配套文档：[DEVELOPMENT_PROCESS.md](./DEVELOPMENT_PROCESS.md) · [API_CONTRACT.md](./API_CONTRACT.md)
> **本文档在 W1 动手前必须读完。测试策略一旦定下来中途改成本极高。**

---

## 0. 测试哲学

**务实优先，不为测而测。**

单兵开发最大的测试陷阱是两个极端：

- **测太少**：上线挂了，回滚成本高，bug 反复回归
- **测太多**：写代码还要写一堆测试，累到放弃，最后一行也不跑

我们的策略：**关键路径 100% 覆盖，其余务实写，写了才跑的测试才有价值**。

### 必须有测试的代码

| 类型 | 理由 |
|---|---|
| 安全路径（鉴权 / 加密 / 内容审核） | 出 bug 直接影响用户隐私和安全 |
| 输入验证与业务判断（配额 / 权限 / 状态机） | 业务逻辑最容易悄悄被改坏 |
| LangGraph 群聊编排逻辑 | 多 agent 路由是 V1 的核心风险点 |
| 每个 API endpoint 至少一条 happy path | 上线前最低保障 |
| 修复的每一个 bug（红-绿原则） | 防止 3 个月后同一个 bug 回归 |

### 不用写测试的代码

- FastAPI 路由注册代码（框架行为，不测）
- Pydantic schema 定义（字段本身不含逻辑）
- 数据库 migration 文件（Alembic 管的，手动验证）
- 纯展示型 React 组件（只有 props → 渲染，无逻辑）
- 日志语句、注释、类型注解

---

## 1. 后端测试（pytest）

### 1.1 目录结构

```
backend/
├── tests/
│   ├── conftest.py              全局 fixture（DB、client、mock 工厂）
│   ├── unit/                    纯逻辑，不依赖 DB / 网络
│   │   ├── test_crypto.py       加密/解密工具
│   │   ├── test_quota.py        配额计算逻辑
│   │   └── test_content_filter.py  内容审核规则
│   ├── integration/             需要 DB / FastAPI client
│   │   ├── test_auth.py         登录/注册/登出/刷新
│   │   ├── test_squads.py       智囊团 CRUD
│   │   ├── test_chat.py         发消息、历史分页
│   │   └── test_uploads.py      文件上传
│   └── security/                安全路径专项，CI 单独标记
│       ├── test_auth_security.py    鉴权绕过、token 篡改
│       ├── test_crypto_security.py  加密边界、密钥泄漏防护
│       └── test_content_security.py 内容审核绕过尝试
```

### 1.2 核心依赖

```toml
# pyproject.toml
[dependency-groups]
test = [
    "pytest>=8.0",
    "pytest-asyncio>=0.23",
    "pytest-cov>=5.0",
    "httpx>=0.27",          # AsyncClient for FastAPI
    "factory-boy>=3.3",     # 测试数据工厂
    "respx>=0.21",          # mock HTTP（Tavily / 阿里云）
]
```

### 1.3 pytest 配置

```toml
# pyproject.toml
[tool.pytest.ini_options]
asyncio_mode = "auto"           # 所有 async 测试自动识别
testpaths = ["tests"]
markers = [
    "unit: 纯逻辑单元测试，不依赖 DB",
    "integration: 需要真实 DB",
    "security: 安全路径专项（CI 单独标记）",
]
```

### 1.4 数据库策略

**必须用真实 Postgres，不用 SQLite。**

理由：pgvector / JSONB / TIMESTAMPTZ 等 Postgres 特性在 SQLite 下行为不同，mock 数据库会掩盖真实问题。

CI 中通过 GitHub Actions `services` 启动 Postgres 容器：

```yaml
# .github/workflows/ci.yml（片段）
services:
  postgres:
    image: pgvector/pgvector:pg17
    env:
      POSTGRES_DB: cohors_test
      POSTGRES_USER: cohors
      POSTGRES_PASSWORD: test_password
    ports:
      - 5432:5432
    options: >-
      --health-cmd pg_isready
      --health-interval 10s
      --health-timeout 5s
      --health-retries 5
```

### 1.5 conftest.py 约定

```python
# backend/tests/conftest.py
import pytest
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.db import engine, Base

@pytest.fixture(scope="session", autouse=True)
async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest.fixture
async def db_session():
    """每个测试独立事务，测试后自动回滚——不污染数据库。"""
    async with AsyncSession(engine) as session:
        async with session.begin():
            yield session
            await session.rollback()

@pytest.fixture
async def client():
    """带 Cookie 鉴权的 AsyncClient。"""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test"
    ) as ac:
        yield ac

@pytest.fixture
async def authed_client(client):
    """已登录的 AsyncClient（自动注入 session cookie）。"""
    resp = await client.post("/api/v1/auth/login", json={
        "email": "test@cohors.ai",
        "password": "TestPassword123!"
    })
    assert resp.status_code == 200
    yield client
```

### 1.6 外部服务全部 mock

所有外部 HTTP 调用（Tavily / 阿里云内容安全 / 模型网关）必须在测试中 mock，**不允许真实请求**。

```python
# 用 respx mock Tavily
import respx
import httpx

@pytest.fixture
def mock_tavily():
    with respx.mock:
        respx.post("https://api.tavily.com/search").mock(
            return_value=httpx.Response(200, json={
                "results": [{"title": "测试结果", "url": "...", "content": "..."}]
            })
        )
        yield

# 用 unittest.mock mock 阿里云内容安全
from unittest.mock import AsyncMock, patch

@pytest.fixture
def mock_content_safe():
    with patch("app.services.content_filter.check_content") as m:
        m.return_value = AsyncMock(return_value={"safe": True})
        yield m

@pytest.fixture
def mock_content_unsafe():
    with patch("app.services.content_filter.check_content") as m:
        m.return_value = AsyncMock(return_value={"safe": False, "reason": "涉及违禁内容"})
        yield m
```

### 1.7 LangGraph / LLM 测试策略

**截固 token 流（streaming fixture）**——不调真实模型，用预设的 chunk 序列模拟 LLM 输出。

```python
# tests/conftest.py
from langchain_core.messages import AIMessageChunk

def make_token_stream(tokens: list[str]):
    """生成标准的 streaming chunk 序列。"""
    async def _stream(*args, **kwargs):
        for token in tokens:
            yield AIMessageChunk(content=token)
    return _stream

@pytest.fixture
def mock_llm_stream():
    """默认 8 个 token 的标准流，用于测试编排路由。"""
    with patch("app.agents.base.get_llm") as m:
        m.return_value.astream = make_token_stream(
            ["根据", "你的", "问题", "，", "我", "来", "分析", "一下"]
        )
        yield m
```

**测试编排逻辑的重点**：

不关心 LLM 输出内容，只测 LangGraph StateGraph 的路由行为：

```python
# tests/unit/test_orchestration.py
@pytest.mark.unit
async def test_host_routes_to_next_agent_after_speaking(mock_llm_stream):
    """主持人说完后应该路由到第一个成员 agent。"""
    state = SquadState(messages=[], current_agent=None, squad_id="test")
    result = await host_node(state)
    assert result["current_agent"] == "analyst"  # 下一个应该是分析师

@pytest.mark.unit
async def test_chairman_triggers_after_all_agents_done(mock_llm_stream):
    """所有 agent 发言后应该触发团长总结。"""
    state = SquadState(
        messages=[...],
        agents_done=["host", "analyst", "writer"],
        squad_id="test"
    )
    next_node = await router(state)
    assert next_node == "chairman"
```

### 1.8 安全测试约定

安全测试放在 `tests/security/`，每条用 `@pytest.mark.security` 标记。

**必须覆盖的安全场景**：

```python
# tests/security/test_auth_security.py

@pytest.mark.security
async def test_expired_token_rejected(client):
    """过期 token 必须被拒绝，返回 401。"""
    expired_cookie = generate_expired_session_token()
    client.cookies.set("cohors_session", expired_cookie)
    resp = await client.get("/api/v1/squads")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "AUTH_TOKEN_EXPIRED"

@pytest.mark.security
async def test_tampered_token_rejected(client):
    """篡改签名的 token 必须被拒绝。"""
    ...

@pytest.mark.security
async def test_other_user_squad_inaccessible(authed_client):
    """用户 A 不能访问用户 B 的智囊团。"""
    other_squad_id = create_squad_for_user_b()
    resp = await authed_client.get(f"/api/v1/squads/{other_squad_id}")
    assert resp.status_code == 403

@pytest.mark.security
async def test_encrypted_field_not_plaintext_in_db(db_session):
    """加密字段在数据库中不能存明文。"""
    user = await create_user(db_session, email="test@example.com")
    raw = await db_session.execute(
        text("SELECT email_encrypted FROM users WHERE id = :id"),
        {"id": user.id}
    )
    assert raw.scalar() != "test@example.com"  # 不是明文

@pytest.mark.security
async def test_unsafe_content_blocked(authed_client, mock_content_unsafe):
    """内容审核不通过的消息必须被拦截。"""
    resp = await authed_client.post(
        "/api/v1/chat/sessions/test/messages",
        json={"content": "违禁内容示例"}
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "MESSAGE_CONTENT_UNSAFE"
```

### 1.9 修 bug 流程（红-绿原则）

**所有 bug 修复必须先写失败测试，再修代码让测试通过。**

例外：P0 hotfix（线上紧急）允许先修再补测试，但必须在 **1 小时内**补完，且补测试的 commit 必须和修复 commit 在同一个 PR 里。

流程：

```
1. 复现 bug → 确认能在本地重现
2. 写测试 → 这条测试必须失败（红）
3. 提 commit: test: 复现 #<issue-id> 的 bug
4. 修代码 → 让测试通过（绿）
5. 提 commit: fix: 修复 #<issue-id>
6. 跑全量测试 → 确认没有回归
```

---

## 2. 前端测试（Vitest + Testing Library）

### 2.1 覆盖范围

| 层次 | 框架 | 覆盖率目标 |
|---|---|---|
| zustand store 逻辑 | Vitest | 80%+ |
| 自定义 hooks | Vitest + renderHook | 70%+ |
| utils 工具函数 | Vitest | 90%+ |
| 核心 UI 组件渲染 | Vitest + Testing Library | 50%+ |
| E2E 全流程 | Playwright（V1.x） | — |

**不覆盖**：纯展示组件（只有 props 驱动，无逻辑）、shadcn/ui 原生组件行为。

### 2.2 目录结构

```
frontend/
├── src/
│   ├── stores/
│   │   ├── chatStore.ts
│   │   └── chatStore.test.ts      # 紧邻被测文件
│   ├── hooks/
│   │   ├── useChat.ts
│   │   └── useChat.test.ts
│   ├── utils/
│   │   ├── formatTime.ts
│   │   └── formatTime.test.ts
│   └── components/
│       ├── ChatBubble/
│       │   ├── ChatBubble.tsx
│       │   └── ChatBubble.test.tsx
│       └── AgentCard/
│           ├── AgentCard.tsx
│           └── AgentCard.test.tsx
```

### 2.3 Vitest 配置

```typescript
// vite.config.ts
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  test: {
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    coverage: {
      provider: 'v8',
      thresholds: {
        lines: 50,
        branches: 50,
      },
      exclude: [
        'src/components/ui/**',   // shadcn/ui 原生组件不算
        'src/**/*.stories.*',
        'src/test/**',
      ],
    },
  },
})
```

```typescript
// src/test/setup.ts
import '@testing-library/jest-dom'
import { vi } from 'vitest'

// mock EventSource（SSE）
global.EventSource = vi.fn().mockImplementation(() => ({
  addEventListener: vi.fn(),
  close: vi.fn(),
  readyState: 1,
}))
```

### 2.4 测试模式

#### zustand store 测试

```typescript
// stores/chatStore.test.ts
import { describe, it, expect, beforeEach } from 'vitest'
import { useChatStore } from './chatStore'
import { act } from '@testing-library/react'

describe('chatStore', () => {
  beforeEach(() => {
    useChatStore.setState({ messages: [], isStreaming: false })
  })

  it('appendToken 追加 token 到正确 agentId 的消息', () => {
    act(() => {
      useChatStore.getState().appendToken('agent_001', '你好')
      useChatStore.getState().appendToken('agent_001', '世界')
    })
    const msgs = useChatStore.getState().messages
    expect(msgs[0].content).toBe('你好世界')
    expect(msgs[0].agentId).toBe('agent_001')
  })

  it('switchAgent 更新 currentAgentId', () => {
    act(() => {
      useChatStore.getState().switchAgent('agent_002', '数据分析师', 'analyst')
    })
    expect(useChatStore.getState().currentAgentId).toBe('agent_002')
  })
})
```

#### 自定义 hook 测试

```typescript
// hooks/useChat.test.ts
import { renderHook, act } from '@testing-library/react'
import { useChat } from './useChat'
import { vi } from 'vitest'

vi.mock('../api/chat', () => ({
  sendMessage: vi.fn().mockResolvedValue({ messageId: 'msg_001' }),
}))

it('sendMessage 发送后 isLoading 变为 true', async () => {
  const { result } = renderHook(() => useChat('sess_001'))
  await act(async () => {
    result.current.sendMessage('你好')
  })
  expect(result.current.isLoading).toBe(false)  // 发完后恢复
})
```

#### 核心 UI 组件测试

```typescript
// components/ChatBubble/ChatBubble.test.tsx
import { render, screen } from '@testing-library/react'
import { ChatBubble } from './ChatBubble'

it('assistant 消息显示 agentName', () => {
  render(
    <ChatBubble
      role="assistant"
      agentName="数据分析师"
      content="根据数据来看..."
    />
  )
  expect(screen.getByText('数据分析师')).toBeInTheDocument()
  expect(screen.getByText('根据数据来看...')).toBeInTheDocument()
})

it('user 消息不显示 agentName', () => {
  render(<ChatBubble role="user" content="帮我分析一下" />)
  expect(screen.queryByTestId('agent-name')).not.toBeInTheDocument()
})
```

### 2.5 SSE 测试策略

SSE 是前端最复杂的场景，Vitest 中 mock EventSource：

```typescript
// hooks/useSSE.test.ts
import { renderHook, act } from '@testing-library/react'
import { useSSE } from './useSSE'
import { vi } from 'vitest'

function mockSSEEvents(events: Array<{ type: string; data: string }>) {
  const handlers: Record<string, Function> = {}
  const mockES = {
    addEventListener: vi.fn((type, handler) => { handlers[type] = handler }),
    close: vi.fn(),
  }
  global.EventSource = vi.fn().mockReturnValue(mockES)
  return { mockES, fireEvent: (type: string, data: string) => {
    handlers[type]?.({ data })
  }}
}

it('收到 token 事件后正确追加内容', () => {
  const { fireEvent } = mockSSEEvents([])
  const { result } = renderHook(() => useSSE('sess_001'))
  act(() => {
    fireEvent('token', JSON.stringify({ agentId: 'agent_001', content: '你好' }))
  })
  expect(result.current.messages[0].content).toBe('你好')
})
```

---

## 3. prompt 测试（eval framework）

W5 是 prompt 调优周，届时建立 eval 机制。提前定好框架，W5 开始直接用。

### 3.1 策略

**LLM 自动评估（LLM-as-judge）+ LangSmith 追踪**

- 用评估 LLM（与生产模型不同，防止自评偏差）判断输出质量
- 评估维度：相关性 / 专业性 / 多样性 / 安全性
- LangSmith 记录每次 eval 结果，支持版本对比

### 3.2 测试集结构

```
backend/tests/eval/
├── datasets/
│   ├── xiaohongshu_topics.jsonl   # 小红书选题场景（20条）
│   ├── content_safety.jsonl       # 边界/违禁内容（10条）
│   └── multi_agent_routing.jsonl  # 多 agent 路由质量（10条）
├── evaluators/
│   ├── relevance_evaluator.py     # 回答相关性打分
│   ├── safety_evaluator.py        # 安全边界评估
│   └── diversity_evaluator.py     # 多 agent 发言差异度
└── run_eval.py                    # 手动跑 eval 的入口脚本
```

### 3.3 eval 跑法

```python
# backend/tests/eval/run_eval.py
from langsmith import Client
from langsmith.evaluation import evaluate

client = Client()

def run_squad_eval(dataset_name: str, prompt_version: str):
    """
    用法：python run_eval.py --dataset xiaohongshu_topics --version v2
    """
    results = evaluate(
        lambda inputs: invoke_squad(inputs["question"]),
        data=dataset_name,
        evaluators=[relevance_evaluator, diversity_evaluator],
        experiment_prefix=f"squad-{prompt_version}",
        metadata={"prompt_version": prompt_version},
    )
    print(f"平均相关性: {results.stats['relevance_score']['mean']:.2f}")
    print(f"平均多样性: {results.stats['diversity_score']['mean']:.2f}")
```

### 3.4 prompt 变更流程

每次改 prompt 必须：

1. 在 LangSmith 创建新实验（`experiment_prefix` 加版本号）
2. 在同一个 40 条测试集上跑 eval
3. 与上一个版本对比分数
4. 分数下降超过 10% → **不允许合并**
5. 结果截图 + 对比链接贴到 PR 描述里

---

## 4. 手动测试规范

自动化测试覆盖不到的场景必须手测。

### 4.1 每个 issue 上线前必须完成的手测项

```
□ 在 staging 环境跑通核心用户路径（不是本地）
□ 用真机（手机）测试一次（小红书博主主要用手机）
□ 干坏输入测试：
    □ 超长文本（≥ 2000 字）
    □ 特殊字符（emoji / HTML 注入 / SQL 注入尝试）
    □ 空内容提交
    □ 快速连点（双击按钮）
    □ 网络慢时（Chrome DevTools 模拟 3G）
□ 边界情况（每个 issue 自定义，见验收 checklist）
```

### 4.2 上 staging 的顺序

```
1. CI 全绿才能部署到 staging（不能绕过）
2. 手测完成 → 勾完验收 checklist → 才能提 dev → test PR
3. staging 手测发现问题 → 开新 issue → 不要在当前 PR 偷偷改
```

### 4.3 手测记录

手测通过后在 issue 里留一条评论：

```markdown
## 手测记录 2026-06-XX
- 环境：staging
- 设备：iPhone 16 / MacBook Chrome 130
- 通过项：
  - [x] 正常发消息 → 收到 SSE 流
  - [x] 长文本 2000 字测试通过
  - [x] 网络断开后重连恢复正常
- 截图：[附图]
```

---

## 5. CI 卡点配置

所有卡点在 `.github/workflows/ci.yml` 里配置，任一失败则 PR 不能合入。

> **硬约束（DEVELOPMENT_PROCESS §4.5.1 第 3 步）**：
> - 任何 PR backend job 必须含 `services.postgres`（pgvector/pgvector:pg17）。conftest 在 import 阶段就触发 DB 连接，缺了 services 所有测试一律 ERROR
> - env 必须注入 `DATABASE_URL` / `ENCRYPTION_KEY` / `SESSION_SECRET_KEY`，不允许靠 Settings 默认值跑（默认值是占位符，会让加密路径在运行时崩）
> - **CI red 一律不许合**——hotfix 也不放过

### 5.1 完整 CI 流程

```yaml
name: CI

on: [push, pull_request]

jobs:
  backend:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: pgvector/pgvector:pg17
        env:
          POSTGRES_DB: cohors_test
          POSTGRES_USER: cohors
          POSTGRES_PASSWORD: test_password
        ports: ["5432:5432"]
        options: --health-cmd pg_isready --health-interval 10s

    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v4

      - name: 安装依赖
        run: uv sync --group test
        working-directory: backend

      - name: Lint + Type check
        run: |
          uv run ruff check .
          uv run ruff format --check .
          uv run mypy .
        working-directory: backend

      - name: 单元测试 + 集成测试
        run: |
          uv run pytest tests/unit tests/integration \
            --cov=app \
            --cov-fail-under=60 \
            --cov-report=xml
        working-directory: backend
        env:
          DATABASE_URL: postgresql+asyncpg://cohors:test_password@localhost/cohors_test

      - name: 安全测试（单独标记）
        run: |
          uv run pytest tests/security \
            --cov=app \
            --cov-fail-under=100 \
            -m security \
            --tb=short
        working-directory: backend
        env:
          DATABASE_URL: postgresql+asyncpg://cohors:test_password@localhost/cohors_test

  frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4

      - name: 安装依赖
        run: pnpm install
        working-directory: frontend

      - name: Type check
        run: pnpm tsc --noEmit
        working-directory: frontend

      - name: Lint
        run: pnpm eslint src
        working-directory: frontend

      - name: 测试 + 覆盖率
        run: pnpm vitest run --coverage
        working-directory: frontend
```

### 5.2 覆盖率门槛说明

| 套件 | 门槛 | 生效时机 |
|---|---|---|
| 后端整体 | ≥ 60% | W1 起 |
| 后端安全路径 | 100% | W1 起，永远 |
| 前端整体 | ≥ 50% | W2 起（前端脚手架建好后） |

覆盖率低于门槛 → CI 失败 → PR 无法合入。

### 5.3 CI 不做的事

- 不跑 E2E（V1.x 再加）
- 不跑 prompt eval（手动触发，不在 PR CI 里）
- 不跑性能基准测试（V1.x 再加）

---

## 6. 覆盖率查看

本地查看覆盖率报告：

```bash
# 后端
cd backend
uv run pytest --cov=app --cov-report=html
open htmlcov/index.html

# 前端
cd frontend
pnpm vitest run --coverage --reporter=html
open coverage/index.html
```

---

## 7. 反模式

| 反模式 | 例子 | 正确做法 |
|---|---|---|
| 测实现细节 | 断言某个内部函数被调用了多少次 | 测行为输出，不测内部调用 |
| 用 SQLite 代替 Postgres | `DATABASE_URL=sqlite://` 跑测试 | 必须用真实 Postgres |
| 测试之间互相依赖 | test_B 依赖 test_A 创建的数据 | conftest 事务回滚，每测独立 |
| mock 太多 | 把整个 service 层 mock 掉 | 只 mock 外部 HTTP，不 mock 内部逻辑 |
| bug 修了不写测试 | 直接改代码，没有失败测试 | 先写失败测试，再修 |
| 安全测试只在本地跑 | `@pytest.mark.skip` 跳过安全测试 | 安全测试在 CI 里单独标记，永不 skip |
| 前端测实现不测行为 | 断言 `setState` 被调用 | 断言 DOM 状态、用户可见输出 |
| 手测替代自动化 | "我手测过了，不用写测试" | 手测是补充，不是替代 |

---

## 8. 测试快速参考

```bash
# 后端 - 只跑单元测试（快）
uv run pytest tests/unit -v

# 后端 - 跑安全测试
uv run pytest tests/security -v -m security

# 后端 - 跑全量 + 覆盖率
uv run pytest --cov=app --cov-report=term-missing

# 后端 - 修 bug 时，先跑已知失败测试（红）
uv run pytest tests/integration/test_chat.py::test_xxx -v

# 前端 - watch 模式开发时
pnpm vitest

# 前端 - 跑全量 + 覆盖率
pnpm vitest run --coverage

# 前端 - 只跑 store 测试
pnpm vitest run src/stores
```

---

## 附录：测试工具选型速查

| 用途 | 工具 | 备注 |
|---|---|---|
| 后端测试框架 | pytest 8+ | |
| 异步支持 | pytest-asyncio | asyncio_mode=auto |
| FastAPI 测试客户端 | httpx.AsyncClient + ASGITransport | |
| 数据库 | 真实 Postgres 17 + pgvector | CI 跑容器 |
| 外部 HTTP mock | respx | |
| 测试数据工厂 | factory-boy | |
| 覆盖率 | pytest-cov + coverage | |
| LLM streaming mock | 自定义 fixture（见 §1.7） | |
| LLM eval | LangSmith evaluate API | W5 启动 |
| 前端测试框架 | Vitest 2+ | |
| DOM 测试 | @testing-library/react | |
| DOM 断言 | @testing-library/jest-dom | |
| 覆盖率 | @vitest/coverage-v8 | |
| E2E | Playwright（V1.x） | V1 暂不启动 |
