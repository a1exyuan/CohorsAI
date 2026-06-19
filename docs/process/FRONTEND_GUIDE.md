# 前端开发规范

> 适用于：CohorsAI 前端（React 19 + Vite + TypeScript + TailwindCSS）
> 配套文档：[API_CONTRACT.md](./API_CONTRACT.md) · [TESTING_GUIDE.md](./TESTING_GUIDE.md) · [BACKEND_GUIDE.md](./BACKEND_GUIDE.md)
> **W3 前端骨架开发前必须读完。**

---

## 0. 速查表

| 类别 | 决策 |
|---|---|
| 框架 | React 19 + TypeScript strict + Vite |
| 样式 | TailwindCSS v4 + shadcn/ui（暗黑模式优先） |
| 状态管理 | zustand（轻量、无 boilerplate） |
| 动画 | framer-motion |
| 测试 | vitest + @testing-library/react |
| SSE 接入 | 原生 EventSource（`/api/v1/chat/{sessionId}/stream`） |
| 字段命名 | camelCase（后端 API_CONTRACT §1.1） |
| API 请求 | axios 或 fetch + TypeScript 类型 |

---

## 1. 目录结构

```
frontend/
├── src/
│   ├── app/                    路由入口（React Router）
│   │   ├── App.tsx             根组件
│   │   └── routes.tsx          路由定义
│   ├── pages/                  页面组件（按路由拆分）
│   │   ├── ChatPage.tsx        群聊主界面
│   │   ├── LoginPage.tsx       登录页
│   │   └── SquadListPage.tsx   智囊团列表页
│   ├── components/             可复用 UI 组件
│   │   ├── ui/                 shadcn/ui 基础组件
│   │   ├── chat/               聊天相关组件
│   │   │   ├── MessageBubble.tsx
│   │   │   ├── AgentAvatar.tsx
│   │   │   ├── SSEStatus.tsx
│   │   │   └── InputBar.tsx
│   │   └── layout/             布局组件
│   │       ├── Header.tsx
│   │       └── Sidebar.tsx
│   ├── hooks/                  自定义 hooks
│   │   ├── useSSE.ts           SSE 连接管理
│   │   └── useChat.ts          聊天状态 hook
│   ├── stores/                 zustand 状态管理
│   │   └── chatStore.ts        聊天状态 store
│   ├── services/               API 调用封装
│   │   ├── api.ts              axios/fetch 基础实例
│   │   ├── authApi.ts          鉴权接口
│   │   ├── squadApi.ts         智囊团 CRUD
│   │   └── chatApi.ts          聊天 + 会话 CRUD
│   ├── types/                  TypeScript 类型定义
│   │   ├── api.ts              API 响应类型（camelCase）
│   │   └── models.ts           业务模型类型
│   └── lib/                    工具函数
│       └── utils.ts            日期格式化 / 字符串工具
├── public/
├── index.html
└── tsconfig.json
```

**不做的事**：
- ❌ 不在 components 里写业务逻辑
- ❌ 不在 pages 里写 HTTP 请求
- ❌ 不做 CSS-in-JS（TailwindCSS utility class 优先）

---

## 2. SSE 客户端接入（API_CONTRACT §9）

### 2.1 连接建立

```typescript
// hooks/useSSE.ts
import { useEffect, useRef, useState, useCallback } from 'react'

type SSEEvent = {
  event: string
  data: Record<string, any>
}

export function useSSE(sessionId: string | null) {
  const [events, setEvents] = useState<SSEEvent[]>([])
  const [connected, setConnected] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const sourceRef = useRef<EventSource | null>(null)

  const connect = useCallback(() => {
    if (!sessionId) return

    const url = `/api/v1/chat/sessions/${sessionId}/stream`
    const source = new EventSource(url, { withCredentials: true })

    // 9 种事件类型（API_CONTRACT §9.2）
    const eventTypes = [
      'token', 'agent_switch', 'tool_call', 'tool_result',
      'agent_done', 'chairman_summary', 'heartbeat',
      'error', 'done'
    ]

    eventTypes.forEach(type => {
      source.addEventListener(type, (e) => {
        const data = JSON.parse(e.data)
        setEvents(prev => [...prev, { event: type, data }])

        if (type === 'error') setError(data.message)
        if (type === 'done') source.close()
      })
    })

    source.onopen = () => setConnected(true)
    source.onerror = () => {
      setConnected(false)
      source.close()
    }
    sourceRef.current = source
  }, [sessionId])

  useEffect(() => {
    connect()
    return () => sourceRef.current?.close()
  }, [connect])

  const reset = () => { setEvents([]); setError(null); setConnected(false) }

  return { events, connected, error, reset }
}
```

### 2.2 事件类型参考（API_CONTRACT §9.2）

| event | data 字段 | 前端用途 |
|---|---|---|
| `token` | `{agentId, content}` | 追加到对应 agent 的气泡 |
| `agent_switch` | `{agentId, agentName, agentRole}` | 显示"XXX 正在发言" |
| `tool_call` | `{agentId, toolName, toolInput}` | 显示搜索中 loading |
| `tool_result` | `{agentId, toolName, toolOutput}` | 显示搜索结果（截断到 500 字） |
| `agent_done` | `{agentId, messageId}` | 完成当前 agent，可停止 loading |
| `chairman_summary` | `{summaryMarkdown, messageId}` | 渲染总结卡片 |
| `heartbeat` | `{}` | 保持连接，15s 一次 |
| `error` | `{code, message}` | 显示错误 toast |
| `done` | `{sessionId, totalTokens}` | 关闭 EventSource |

---

## 3. 状态管理（zustand）

### 3.1 聊天 Store

```typescript
// stores/chatStore.ts
import { create } from 'zustand'

interface ChatMessage {
  agentId: string
  agentName: string
  role: 'user' | 'host' | 'member' | 'leader' | 'system'
  content: string
  timestamp: number
}

interface ChatState {
  messages: ChatMessage[]
  currentAgentId: string | null
  isStreaming: boolean
  error: string | null
  // actions
  addMessage: (msg: ChatMessage) => void
  setCurrentAgent: (agentId: string) => void
  setError: (msg: string | null) => void
  setStreaming: (val: boolean) => void
  clear: () => void
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  currentAgentId: null,
  isStreaming: false,
  error: null,
  addMessage: (msg) => set(s => ({ messages: [...s.messages, msg] })),
  setCurrentAgent: (agentId) => set({ currentAgentId: agentId }),
  setError: (msg) => set({ error: msg }),
  setStreaming: (val) => set({ isStreaming: val }),
  clear: () => set({ messages: [], currentAgentId: null, isStreaming: false, error: null }),
}))
```

**为什么不选 Redux？** zustand 更轻量，适合单人项目，无 boilerplate。

---

## 4. UI 组件规范

### 4.1 主题

暗黑模式优先，用 TailwindCSS 暗色主题：

```css
/* index.css */
@import "tailwindcss";
:root {
  --color-bg: #09090b;       /* zinc-950 */
  --color-surface: #18181b;  /* zinc-900 */
  --color-text: #fafafa;     /* zinc-50 */
  --color-muted: #a1a1aa;    /* zinc-400 */
  --color-accent: #3b82f6;   /* blue-500 */
}
```

### 4.2 智囊团头像

每个 agent 角色用固定颜色区分：

```typescript
// components/chat/AgentAvatar.tsx
const ROLE_COLORS: Record<string, string> = {
  host: 'bg-blue-500',
  member: 'bg-emerald-500',
  leader: 'bg-amber-500',
  user: 'bg-violet-500',
}
```

### 4.3 消息气泡

- 用户消息靠右（蓝色），AI 消息靠左（zinc 背景）
- agent 头像 + 角色名 + 内容
- streaming 时显示打字动画
- 总结卡片用不同样式（amber 边框 + markdown 渲染）

---

## 5. 类型定义

所有 API 响应类型与后端 API_CONTRACT 对齐（camelCase）：

```typescript
// types/api.ts
export interface ApiResponse<T> {
  data: T
  meta: { requestId: string }
}

export interface ApiError {
  error: { code: string; message: string; details?: any; requestId: string }
  meta: { requestId: string }
}

export interface Squad {
  id: string
  userId: string
  name: string
  description: string | null
  isPreset: boolean
  agentConfigs: AgentConfig[]
  createdAt: string
  updatedAt: string
}

export interface AgentConfig {
  id: string
  role: 'host' | 'member' | 'leader'
  name: string
  persona: string
  modelAlias: string | null
  sortOrder: number
}
```

---

## 6. 测试规范

```typescript
// 示例：测试 useSSE hook
import { renderHook, act } from '@testing-library/react'
import { useSSE } from '../hooks/useSSE'

// mock EventSource
class MockEventSource {
  static instances: MockEventSource[] = []
  constructor(public url: string, public options?: any) {
    MockEventSource.instances.push(this)
    setTimeout(() => this.onopen?.(), 0)
  }
  onopen: (() => void) | null = null
  onerror: (() => void) | null = null
  close() {}
}
// @ts-ignore
globalThis.EventSource = MockEventSource
```

---

## 7. 代码风格

- TypeScript strict mode（`tsconfig.json` 中 `"strict": true`）
- ESLint + Prettier（已配置在 `.eslintrc` / `.prettierrc`）
- 文件命名：kebab-case（`MessageBubble.tsx`、`useSSE.ts`）
- 组件导出：named export + 默认导出并存
- CSS：TailwindCSS utility class 优先，不写 CSS 文件（除全局 reset）
