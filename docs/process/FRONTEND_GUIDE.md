# 前端开发规范

> 适用于：CohorsAI 前端（React 19 + Vite + TypeScript + TailwindCSS）
> 配套文档：[API_CONTRACT.md](./API_CONTRACT.md) · [TESTING_GUIDE.md](./TESTING_GUIDE.md) · [BACKEND_GUIDE.md](./BACKEND_GUIDE.md)
> **W3 前端骨架开发前必须读完。**

---

## 0. 速查表

| 类别 | 决策 | 里程碑 |
|---|---|---|
| 框架 | React 19 + TypeScript strict + Vite | W3 |
| 样式 | TailwindCSS v4 + shadcn/ui（暗黑模式优先） | W3 |
| 状态管理 | zustand（轻量、无 boilerplate） | W3 |
| 动画 | framer-motion | W3 |
| 测试 | vitest + @testing-library/react | W3 |
| SSE 接入 | fetch + ReadableStream（POST 请求，不用 EventSource） | W3 |
| 字段命名 | camelCase（后端 API_CONTRACT §1.1） | W3 |
| API 请求 | axios + TypeScript 类型 | W3 |
| 路由 | React Router v7 | W3 |
| 无障碍 | ARIA 标签 + 键盘导航 | W5 |
| 移动端适配 | 响应式断点 + 触控优化 | W5 |
| 组件文档 | Storybook | W5 |

---

## 1. 目录结构【W3】

```
frontend/
├── src/
│   ├── app/                    路由入口（React Router）
│   │   ├── App.tsx             根组件
│   │   └── routes.tsx          路由定义 + 守卫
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
│   │   ├── useChatStream.ts    SSE 流式推送（fetch + ReadableStream）
│   │   └── useChat.ts          聊天状态 hook
│   ├── stores/                 zustand 状态管理
│   │   ├── chatStore.ts        聊天状态
│   │   └── authStore.ts        登录态
│   ├── services/               API 调用封装
│   │   ├── api.ts              axios 基础实例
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

## 2. SSE 客户端接入【W3】

> API_CONTRACT §9.1：V1 采用 **POST** 方式发送消息并接收 SSE 流，前端使用 `fetch` + `ReadableStream`，**不是 EventSource**（EventSource 仅支持 GET）。

### 2.1 连接建立（fetch + ReadableStream）

```typescript
// hooks/useChatStream.ts
import { useRef, useCallback } from 'react'
import { useChatStore } from '@/stores/chatStore'

type SSEEvent = { event: string; data: Record<string, unknown> }

// 解析 SSE 文本流为事件数组
function parseSSEChunk(chunk: string): SSEEvent[] {
  const events: SSEEvent[] = []
  const lines = chunk.split('\n')
  let eventType = ''
  let dataLines: string[] = []

  for (const line of lines) {
    if (line.startsWith('event: ')) {
      eventType = line.slice(7).trim()
    } else if (line.startsWith('data: ')) {
      dataLines.push(line.slice(6))
    } else if (line === '' && eventType && dataLines.length > 0) {
      try {
        events.push({ event: eventType, data: JSON.parse(dataLines.join('\n')) })
      } catch { /* 忽略非法 JSON */ }
      eventType = ''
      dataLines = []
    }
  }
  return events
}

export function useChatStream() {
  const controllerRef = useRef<AbortController | null>(null)
  const store = useChatStore()

  const sendMessage = useCallback(async (
    squadId: string,
    message: string,
    sessionId: string | null,
  ) => {
    store.setStreaming(true)
    store.setError(null)
    controllerRef.current = new AbortController()

    try {
      const resp = await fetch('/api/v1/chat/stream', {
        method: 'POST',
        credentials: 'include',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ squadId, message, sessionId }),
        signal: controllerRef.current.signal,
      })

      if (!resp.ok) {
        const err = await resp.json()
        store.setError(err.error?.message ?? '请求失败')
        return
      }

      const reader = resp.body!.getReader()
      const decoder = new TextDecoder()
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break
        buffer += decoder.decode(value, { stream: true })

        const events = parseSSEChunk(buffer)
        buffer = '' // 未完整事件留在 buffer

        for (const evt of events) {
          handleSSEEvent(evt, store)
        }
      }
    } catch (e: unknown) {
      if (e instanceof DOMException && e.name === 'AbortError') return
      store.setError(String(e))
    } finally {
      store.setStreaming(false)
    }
  }, [store])

  const cancel = useCallback(() => {
    controllerRef.current?.abort()
  }, [])

  return { sendMessage, cancel }
}
```

### 2.2 事件处理

```typescript
function handleSSEEvent(evt: SSEEvent, store: ReturnType<typeof useChatStore>) {
  switch (evt.event) {
    case 'token':
      store.appendToken(evt.data.agentId as string, evt.data.content as string)
      break
    case 'agent_switch':
      store.setCurrentAgent(evt.data.agentId as string)
      store.addMessage({
        type: 'agent_switch',
        agentId: evt.data.agentId as string,
        agentName: evt.data.agentName as string,
        agentRole: evt.data.agentRole as string,
      })
      break
    case 'tool_call':
      store.addMessage({
        type: 'tool_call',
        agentId: evt.data.agentId as string,
        toolName: evt.data.toolName as string,
        toolInput: evt.data.toolInput as Record<string, unknown>,
      })
      break
    case 'tool_result':
      store.addMessage({
        type: 'tool_result',
        agentId: evt.data.agentId as string,
        toolName: evt.data.toolName as string,
        toolOutput: (evt.data.toolOutput as string).slice(0, 500),
      })
      break
    case 'agent_done':
      store.finalizeMessage(evt.data.agentId as string, evt.data.messageId as string)
      break
    case 'chairman_summary':
      store.addMessage({
        type: 'summary',
        content: evt.data.summaryMarkdown as string,
        messageId: evt.data.messageId as string,
      })
      break
    case 'error':
      store.setError(evt.data.message as string)
      break
    case 'done':
      store.setSessionId(evt.data.sessionId as string)
      break
    // heartbeat: 无操作，连接保活
  }
}
```

### 2.3 事件类型参考（API_CONTRACT §9.2）

| event | data 字段 | 前端用途 |
|---|---|---|
| `token` | `{agentId, content}` | 追加到对应 agent 的气泡（打字效果） |
| `agent_switch` | `{agentId, agentName, agentRole}` | 显示"XXX 正在发言"指示器 |
| `tool_call` | `{agentId, toolName, toolInput}` | 显示搜索中 loading |
| `tool_result` | `{agentId, toolName, toolOutput}` | 显示搜索结果（截断到 500 字） |
| `agent_done` | `{agentId, messageId}` | 完成当前 agent，停止打字动画 |
| `chairman_summary` | `{summaryMarkdown, messageId}` | 渲染总结卡片 |
| `heartbeat` | `{}` | 保持连接，15s 一次，前端无操作 |
| `error` | `{code, message}` | 显示错误 toast |
| `done` | `{sessionId, totalTokens}` | 关闭流，保存 sessionId |

---

## 3. 状态管理（zustand）【W3】

### 3.1 聊天 Store

```typescript
// stores/chatStore.ts
import { create } from 'zustand'

type MessageType = 'user' | 'assistant' | 'agent_switch' | 'tool_call' | 'tool_result' | 'summary'

interface ChatMessage {
  type: MessageType
  agentId?: string
  agentName?: string
  agentRole?: string
  content: string
  toolName?: string
  toolInput?: Record<string, unknown>
  toolOutput?: string
  messageId?: string
  timestamp: number
}

interface ChatState {
  messages: ChatMessage[]
  currentAgentId: string | null
  sessionId: string | null
  isStreaming: boolean
  error: string | null
  // actions
  addMessage: (msg: Partial<ChatMessage> & { type: MessageType }) => void
  appendToken: (agentId: string, content: string) => void
  setCurrentAgent: (agentId: string | null) => void
  setSessionId: (id: string) => void
  setError: (msg: string | null) => void
  setStreaming: (val: boolean) => void
  finalizeMessage: (agentId: string, messageId: string) => void
  clear: () => void
}

export const useChatStore = create<ChatState>((set, get) => ({
  messages: [],
  currentAgentId: null,
  sessionId: null,
  isStreaming: false,
  error: null,

  addMessage: (msg) => set((s) => ({
    messages: [...s.messages, { timestamp: Date.now(), content: '', ...msg }],
  })),

  appendToken: (agentId, content) => set((s) => {
    const msgs = [...s.messages]
    // 找到最后一个该 agent 的 assistant 消息，追加 token
    for (let i = msgs.length - 1; i >= 0; i--) {
      if (msgs[i].agentId === agentId && msgs[i].type === 'assistant') {
        msgs[i] = { ...msgs[i], content: msgs[i].content + content }
        return { messages: msgs }
      }
    }
    // 没找到则新建
    msgs.push({ type: 'assistant', agentId, content, timestamp: Date.now() })
    return { messages: msgs }
  }),

  finalizeMessage: (agentId, messageId) => set((s) => {
    const msgs = s.messages.map((m) =>
      m.agentId === agentId && m.type === 'assistant'
        ? { ...m, messageId }
        : m
    )
    return { messages: msgs }
  }),

  setCurrentAgent: (agentId) => set({ currentAgentId: agentId }),
  setSessionId: (id) => set({ sessionId: id }),
  setError: (msg) => set({ error: msg }),
  setStreaming: (val) => set({ isStreaming: val }),
  clear: () => set({
    messages: [], currentAgentId: null, sessionId: null,
    isStreaming: false, error: null,
  }),
}))
```

### 3.2 登录态 Store

```typescript
// stores/authStore.ts
import { create } from 'zustand'

interface User {
  id: string
  nickname: string
  avatarUrl: string | null
  tier: string
}

interface AuthState {
  user: User | null
  isAuthenticated: boolean
  setUser: (user: User | null) => void
  logout: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  isAuthenticated: false,
  setUser: (user) => set({ user, isAuthenticated: !!user }),
  logout: () => set({ user: null, isAuthenticated: false }),
}))
```

---

## 4. UI 组件规范【W3】

### 4.1 主题 / 设计 Token【W3】

暗黑模式优先，用 TailwindCSS CSS 变量：

```css
/* index.css */
@import "tailwindcss";

:root {
  /* 背景层级 */
  --color-bg: #09090b;           /* zinc-950 - 页面底色 */
  --color-surface: #18181b;      /* zinc-900 - 卡片/输入框 */
  --color-surface-hover: #27272a; /* zinc-800 - hover 态 */
  --color-border: #3f3f46;       /* zinc-700 - 边框 */

  /* 文字层级 */
  --color-text: #fafafa;         /* zinc-50 - 主文字 */
  --color-text-secondary: #a1a1aa; /* zinc-400 - 次文字 */
  --color-text-muted: #71717a;   /* zinc-500 - 辅助文字 */

  /* 强调色 */
  --color-accent: #3b82f6;       /* blue-500 - 主操作 */
  --color-accent-hover: #2563eb; /* blue-600 - hover */
  --color-success: #22c55e;      /* green-500 */
  --color-error: #ef4444;        /* red-500 */
  --color-warning: #f59e0b;      /* amber-500 */

  /* 圆角 */
  --radius-sm: 0.375rem;         /* 6px */
  --radius-md: 0.5rem;           /* 8px */
  --radius-lg: 0.75rem;          /* 12px */
  --radius-full: 9999px;

  /* 阴影 */
  --shadow-sm: 0 1px 2px rgba(0,0,0,0.3);
  --shadow-md: 0 4px 6px rgba(0,0,0,0.4);
  --shadow-lg: 0 10px 15px rgba(0,0,0,0.5);
}
```

### 4.2 字体 / 排版【W3】

```css
:root {
  --font-sans: 'Inter', -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif;
  --font-mono: 'JetBrains Mono', 'Fira Code', monospace;
}

body {
  font-family: var(--font-sans);
  font-size: 14px;
  line-height: 1.6;
  color: var(--color-text);
}

/* 字号梯度 */
.text-display { font-size: 2rem; line-height: 1.2; font-weight: 700; }
.text-title   { font-size: 1.5rem; line-height: 1.3; font-weight: 600; }
.text-heading { font-size: 1.125rem; line-height: 1.4; font-weight: 600; }
.text-body    { font-size: 0.875rem; line-height: 1.6; }
.text-caption { font-size: 0.75rem; line-height: 1.5; color: var(--color-text-secondary); }
```

### 4.3 间距系统【W3】

用 TailwindCSS 默认 spacing scale（4px 基准）：

| token | 值 | 用途 |
|---|---|---|
| `p-1` / `gap-1` | 4px | 紧凑元素间距 |
| `p-2` / `gap-2` | 8px | 按钮内边距 |
| `p-3` / `gap-3` | 12px | 卡片内边距 |
| `p-4` / `gap-4` | 16px | 区块间距 |
| `p-6` / `gap-6` | 24px | 页面大间距 |

### 4.4 按钮变体【W3】

```typescript
// shadcn/ui Button 变体
const buttonVariants = {
  primary: 'bg-accent text-white hover:bg-accent-hover shadow-sm',
  secondary: 'bg-surface text-text border border-border hover:bg-surface-hover',
  ghost: 'text-text-secondary hover:text-text hover:bg-surface-hover',
  destructive: 'bg-error text-white hover:bg-red-600',
}
```

### 4.5 表单输入【W3】

```typescript
// shadcn/ui Input 变体
const inputVariants = {
  base: 'bg-surface border border-border text-text placeholder:text-text-muted rounded-md px-3 py-2',
  focus: 'focus:outline-none focus:ring-2 focus:ring-accent focus:border-accent',
  error: 'border-error focus:ring-error',
}
```

### 4.6 布局规范【W3】

```
┌─────────────────────────────────────────┐
│ Header (fixed top, h-14)                │
├──────────┬──────────────────────────────┤
│          │                              │
│ Sidebar  │   Main Content Area          │
│ (w-64,   │   (flex-1, overflow-y-auto)  │
│  fixed)  │                              │
│          │                              │
└──────────┴──────────────────────────────┘
```

- 移动端【W5】：Sidebar 可折叠，用 hamburger menu 触发
- 聊天页面：Sidebar 显示会话列表 + 智囊团选择；Main 显示消息流 + 输入框

### 4.7 卡片 / 容器【W3】

```typescript
// 通用卡片样式
const cardStyles = {
  base: 'bg-surface border border-border rounded-lg shadow-sm',
  hover: 'hover:bg-surface-hover hover:shadow-md transition-all duration-200',
  padding: 'p-4',
}
```

### 4.8 Loading 状态【W3】

| 场景 | 样式 |
|---|---|
| 页面加载 | 全屏 skeleton（shadcn/ui Skeleton） |
| 按钮提交 | 按钮内 spinner + disabled 态 |
| SSE 流式 | 气泡内三个点动画（framer-motion） |
| 搜索中 | tool_call 到 tool_result 之间显示脉冲动画 |

### 4.9 Toast / 通知【W3】

用 shadcn/ui `Sonner` 组件：

```typescript
import { toast } from 'sonner'

// 成功
toast.success('登录成功')

// 错误（SSE error 事件 / API 错误）
toast.error('模型服务暂时不可用，请稍后重试')

// 操作提示
toast('已复制到剪贴板')
```

### 4.10 弹窗 / 对话框【W3】

用 shadcn/ui `Dialog` 组件，统一暗色主题：

```typescript
// 创建智囊团 / 确认删除等场景
<Dialog>
  <DialogContent className="bg-surface border-border">
    <DialogHeader>
      <DialogTitle>创建智囊团</DialogTitle>
    </DialogHeader>
    {/* 表单内容 */}
  </DialogContent>
</Dialog>
```

### 4.11 角色颜色 / 头像【W3】

```typescript
// components/chat/AgentAvatar.tsx
const ROLE_COLORS: Record<string, string> = {
  host: 'bg-blue-500',      // 主持人
  member: 'bg-emerald-500',  // 成员
  leader: 'bg-amber-500',    // 团长
  user: 'bg-violet-500',     // 用户
}

const ROLE_LABELS: Record<string, string> = {
  host: '主持人',
  member: '成员',
  leader: '团长',
  user: '我',
}
```

### 4.12 消息气泡【W3】

- 用户消息靠右（violet 背景 + 白字）
- AI 消息靠左（zinc 背景 + agent 头像 + 角色名）
- streaming 时显示打字动画（§5.1）
- 总结卡片用 amber 边框 + markdown 渲染
- 工具调用显示灰色小字 + 搜索 icon

---

## 5. 动效规范【W3】

> 所有动效用 framer-motion。避免过度动画——动效服务于体验，不是装饰。

### 5.1 流式打字效果【W3】

```typescript
// components/chat/MessageBubble.tsx
import { motion } from 'framer-motion'

// 每个 token 追加时，内容自然更新（无需逐字动画，React re-render 够用）
// 打字指示器：三个点脉冲
<motion.span
  animate={{ opacity: [0.3, 1, 0.3] }}
  transition={{ duration: 1.2, repeat: Infinity }}
  className="inline-flex gap-1"
>
  <span className="w-1.5 h-1.5 bg-text-muted rounded-full" />
  <span className="w-1.5 h-1.5 bg-text-muted rounded-full" />
  <span className="w-1.5 h-1.5 bg-text-muted rounded-full" />
</motion.span>
```

**性能约束**：
- token 追加不做 framer-motion 包裹（React 直接 re-render DOM，避免每 token 一个动画实例）
- 只在气泡**首次出现**时做 fade-in

### 5.2 消息气泡出现【W3】

```typescript
<motion.div
  initial={{ opacity: 0, y: 8 }}
  animate={{ opacity: 1, y: 0 }}
  transition={{ duration: 0.2, ease: 'easeOut' }}
>
  <MessageBubble ... />
</motion.div>
```

### 5.3 Agent 切换指示器【W3】

```typescript
// agent_switch 事件到达时
<motion.div
  initial={{ opacity: 0, scale: 0.95 }}
  animate={{ opacity: 1, scale: 1 }}
  exit={{ opacity: 0, scale: 0.95 }}
  transition={{ duration: 0.2 }}
  className="text-caption text-text-muted py-2"
>
  {agentName} 正在发言...
</motion.div>
```

### 5.4 总结卡片进入【W3】

```typescript
// chairman_summary 事件到达时
<motion.div
  initial={{ opacity: 0, y: 20 }}
  animate={{ opacity: 1, y: 0 }}
  transition={{ duration: 0.3, ease: 'easeOut' }}
  className="border-l-4 border-amber-500 bg-surface p-4 rounded-lg"
>
  {/* markdown 渲染总结内容 */}
</motion.div>
```

### 5.5 工具调用 loading【W3】

```typescript
// tool_call 到 tool_result 之间
<motion.div
  animate={{ opacity: [0.5, 1, 0.5] }}
  transition={{ duration: 1.5, repeat: Infinity }}
  className="flex items-center gap-2 text-caption text-text-muted"
>
  <Search className="w-4 h-4" />
  正在搜索...
</motion.div>
```

### 5.6 页面切换【W3】

```typescript
// React Router 页面切换时
<motion.div
  initial={{ opacity: 0 }}
  animate={{ opacity: 1 }}
  exit={{ opacity: 0 }}
  transition={{ duration: 0.15 }}
>
  <Outlet />
</motion.div>
```

### 5.7 输入框反馈【W3】

发送消息时，输入框内容清空 + 一个简短的 scale pulse：

```typescript
<motion.div animate={{ scale: [1, 0.98, 1] }} transition={{ duration: 0.15 }}>
  <Input ... />
</motion.div>
```

### 5.8 动效性能约束

| 约束 | 原因 |
|---|---|
| 每个 token 追加不套 framer-motion | 避免每 token 一次动画调度，React re-render 足够 |
| 所有动画 duration ≤ 0.3s | 群聊场景高频更新，长动画会堆积 |
| 不用 layout animation | 避免消息滚动时的 layout thrashing |
| `will-change: transform` 只用在确实需要 GPU 加速的元素 | 避免过度合成层 |

---

## 6. 路由守卫【W3】

```typescript
// app/routes.tsx
import { Navigate, Outlet } from 'react-router-dom'
import { useAuthStore } from '@/stores/authStore'

function ProtectedRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  if (!isAuthenticated) return <Navigate to="/login" replace />
  return <Outlet />
}

function PublicRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)
  if (isAuthenticated) return <Navigate to="/chats" replace />
  return <Outlet />
}

export const routes = [
  {
    element: <PublicRoute />,
    children: [
      { path: '/login', element: <LoginPage /> },
    ],
  },
  {
    element: <ProtectedRoute />,
    children: [
      { path: '/chats', element: <SquadListPage /> },
      { path: '/chat/:squadId', element: <ChatPage /> },
      { path: '/', element: <Navigate to="/chats" replace /> },
    ],
  },
]
```

---

## 7. 错误处理【W3】

### 7.1 API 错误（非 SSE）

```typescript
// services/api.ts
import axios from 'axios'
import { toast } from 'sonner'

const api = axios.create({ baseURL: '/api/v1', withCredentials: true })

api.interceptors.response.use(
  (resp) => resp,
  (error) => {
    const status = error.response?.status
    const data = error.response?.data

    if (status === 401) {
      // 登录态失效，跳登录页
      window.location.href = '/login'
      return Promise.reject(error)
    }

    if (status === 403) {
      toast.error(data?.error?.message ?? '无访问权限')
    } else if (status === 404) {
      toast.error(data?.error?.message ?? '资源不存在')
    } else if (status === 409) {
      toast.error(data?.error?.message ?? '冲突')
    } else if (status === 422) {
      // 表单验证错误，展示 fieldErrors
      const fields = data?.error?.fieldErrors
      if (fields) {
        Object.values(fields).forEach((msg) => toast.error(String(msg)))
      }
    } else if (status === 500) {
      toast.error('服务器开小差了，请稍后重试')
    } else if (status === 503) {
      toast.error(data?.error?.message ?? '服务暂时不可用')
    }

    return Promise.reject(error)
  }
)

export default api
```

### 7.2 SSE 错误

```typescript
// hooks/useChatStream.ts 里的错误处理（已在 §2.1 实现）
// - API 错误（resp.ok === false）→ store.setError + toast
// - 流内 error 事件 → store.setError + toast
// - 网络断连 → AbortController + 重试逻辑（§11）
```

### 7.3 React 错误边界【W5】

```typescript
// components/ErrorBoundary.tsx
// 用 React.Suspense + ErrorBoundary 包裹路由
// W5 前端打磨时实现，W3 先用简单 try-catch
```

---

## 8. 环境变量配置【W3】

```bash
# .env.development
VITE_API_BASE_URL=http://localhost:8000
VITE_APP_ENV=development

# .env.production
VITE_API_BASE_URL=https://api.cohors.ai
VITE_APP_ENV=production
```

```typescript
// 使用
const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''
```

**约束**：
- 环境变量只放非敏感配置（API 地址、环境标识）
- 密钥（API key / 加密 key）永远不进前端代码
- `.env.*` 文件加入 `.gitignore`（`.env.example` 提交）

---

## 9. 响应式 / 移动端【W5】

> W3 只做桌面端。W5 再适配移动端。

| 断点 | 宽度 | 布局 |
|---|---|---|
| `sm` | ≥640px | Sidebar 可见 |
| `md` | ≥768px | 正常布局 |
| `lg` | ≥1024px | 宽屏优化 |
| `<640px` | 移动端【W5】 | Sidebar 折叠 + 底部输入框固定 |

**W3 的桌面端约束**：
- 最小宽度 1024px
- 不需要触控优化
- Sidebar 固定宽度 256px

---

## 10. SSE 重连 / 离线恢复【W5】

> W3 不实现自动重连——连接断开时提示用户刷新。W5 补完整重连逻辑。

### W3 的临时方案

```typescript
// 流式中断时
if (resp.status === 0 || !resp.ok) {
  store.setError('连接中断，请刷新重试')
  toast.error('连接中断，请刷新重试')
}
```

### W5 的完整方案

- 检测 `navigator.onLine` → 离线时暂停发送，恢复后自动重连
- SSE 断连后用 `sessionId` 续聊（`POST /chat/stream` 传已有 `sessionId`）
- 重连间隔：指数退避（1s → 2s → 4s → 8s → 最大 30s）
- 重连次数上限：5 次，超过提示用户手动刷新

---

## 11. 字体规范【W3】

### 中文字体优先级

```css
font-family: 'Inter', -apple-system, 'PingFang SC', 'Microsoft YaHei', sans-serif;
```

| 场景 | 字体 | 字号 |
|---|---|---|
| 页面标题 | Inter Bold | 24px / 32px |
| 区块标题 | Inter SemiBold | 18px |
| 正文 | Inter Regular | 14px |
| 气泡内容 | Inter Regular | 14px |
| 辅助文字 | Inter Regular | 12px |
| 代码 | JetBrains Mono | 13px |

### 数字显示

用 `tabular-nums` 确保数字等宽（token 计数等场景）：

```css
.token-count { font-variant-numeric: tabular-nums; }
```

---

## 12. 无障碍 / ARIA【W5】

> W3 不做无障碍。W5 补齐。

| 场景 | ARIA 要求 |
|---|---|
| 消息气泡 | `role="log"` + `aria-live="polite"`（新消息自动读出） |
| 发送按钮 | `aria-label="发送消息"` |
| 输入框 | `aria-label="输入消息"` |
| 角色头像 | `aria-label="{agentName}（{roleLabel}）"` |
| 键盘导航 | Enter 发送、Shift+Enter 换行 |
| 色彩对比 | 文字/背景对比度 ≥ 4.5:1（WCAG AA） |

---

## 13. 性能优化【W5】

> W3 不做性能优化。W5 前端打磨时按需实施。

| 优化 | 时机 |
|---|---|
| 路由级代码分割（React.lazy） | 页面 > 3 个时 |
| 虚拟滚动（消息列表） | 消息 > 100 条时 |
| 图片懒加载 | 有图片消息时 |
| React.memo 包裹 MessageBubble | 气泡频繁 re-render 时 |
| Bundle 分析（vite-bundle-analyzer） | 首屏加载 > 3s 时 |

---

## 14. 设计 Token 系统【W5】

> W3 直接用 CSS 变量（§4.1）。W5 视觉稿确定后，固化为 design token 文件。

```
frontend/
├── src/
│   └── tokens/
│       ├── colors.ts    # 颜色 token（映射到 CSS 变量）
│       ├── spacing.ts   # 间距 token
│       ├── radius.ts    # 圆角 token
│       └── shadows.ts   # 阴影 token
```

---

## 15. 组件文档（Storybook）【W5】

> W3 不引入 Storybook。W5 组件 > 10 个时启动。

```bash
pnpm add -D @storybook/react-vite
```

每个组件一个 `.stories.tsx`，放在组件同目录下：

```
components/chat/MessageBubble.tsx
components/chat/MessageBubble.stories.tsx
```

---

## 16. 类型定义【W3】

所有 API 响应类型与后端 API_CONTRACT 对齐（camelCase）：

```typescript
// types/api.ts
export interface ApiResponse<T> {
  data: T
  meta: { requestId: string }
}

export interface ApiError {
  error: { code: string; message: string; details?: unknown; requestId: string }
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

export interface Session {
  id: string
  squadId: string
  title: string | null
  status: string
  createdAt: string
  updatedAt: string
}

export interface ChatMessage {
  id: string
  sessionId: string
  seq: number
  role: 'user' | 'assistant'
  agentConfigId: string | null
  content: string
  messageType: string
  createdAt: string
}
```

---

## 17. 测试规范【W3】

### 17.1 测试框架

- vitest + @testing-library/react
- 用 `jsdom` 环境（默认）

### 17.2 测试文件组织

```
src/
├── hooks/__tests__/useChatStream.test.ts
├── components/chat/__tests__/MessageBubble.test.tsx
├── stores/__tests__/chatStore.test.ts
└── pages/__tests__/LoginPage.test.tsx
```

### 17.3 SSE 测试（mock fetch）

```typescript
// hooks/__tests__/useChatStream.test.ts
import { renderHook, act } from '@testing-library/react'
import { useChatStream } from '../useChatStream'

// mock fetch + ReadableStream
globalThis.fetch = vi.fn().mockResolvedValue({
  ok: true,
  body: new ReadableStream({
    start(controller) {
      const encoder = new TextEncoder()
      controller.enqueue(encoder.encode('event: token\ndata: {"agentId":"a1","content":"你好"}\n\n'))
      controller.enqueue(encoder.encode('event: done\ndata: {"sessionId":"s1","totalTokens":0}\n\n'))
      controller.close()
    },
  }),
})
```

---

## 18. 代码风格【W3】

- TypeScript strict mode（`tsconfig.json` 中 `"strict": true`）
- ESLint + Prettier（已配置在 `.eslintrc` / `.prettierrc`）
- 文件命名：kebab-case（`MessageBubble.tsx`、`useChatStream.ts`）
- 组件导出：named export（便于 tree-shaking）
- CSS：TailwindCSS utility class 优先，不写 CSS 文件（除全局 reset / index.css）
- 路径别名：`@/` 映射到 `src/`（已在 `tsconfig.json` 配置）

---

## 附录：里程碑触发清单

| 章节 | 里程碑 | 触发条件 |
|---|---|---|
| §1 目录结构 | W3 | 前端骨架启动时 |
| §2 SSE 客户端 | W3 | 首次对接后端 SSE 时 |
| §3 状态管理 | W3 | 首次实现聊天页面时 |
| §4 UI 组件规范 | W3 | 首次搭建 UI 组件时 |
| §5 动效规范 | W3 | 首次实现流式气泡时 |
| §6 路由守卫 | W3 | 首次实现登录页时 |
| §7 错误处理 | W3 | 首次对接后端 API 时 |
| §8 环境变量 | W3 | 首次配置 dev/prod 环境时 |
| §9 响应式 / 移动端 | W5 | 移动端适配启动时 |
| §10 SSE 重连 / 离线 | W5 | 用户反馈连接中断时 |
| §11 字体规范 | W3 | 首次配置 index.css 时 |
| §12 无障碍 | W5 | 灰度前补齐 ARIA 时 |
| §13 性能优化 | W5 | 首屏加载 > 3s 时 |
| §14 设计 Token | W5 | 视觉稿确定时 |
| §15 Storybook | W5 | 组件 > 10 个时 |
| §16 类型定义 | W3 | 首次对接后端 API 时 |
| §17 测试规范 | W3 | 首次写前端测试时 |
| §18 代码风格 | W3 | 项目初始化时 |
