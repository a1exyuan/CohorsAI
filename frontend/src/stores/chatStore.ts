/** 聊天状态 store。 */

import { create } from 'zustand'

export type MessageType =
  | 'user'
  | 'assistant'
  | 'agent_switch'
  | 'tool_call'
  | 'tool_result'
  | 'summary'

export interface ChatMessage {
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
  leaderId: string | null  // 当前 squad 的 leader agentId（用于过滤重复气泡）
  sessionId: string | null
  isStreaming: boolean
  error: string | null
  // actions
  addMessage: (msg: Partial<ChatMessage> & { type: MessageType }) => void
  appendToken: (agentId: string, content: string) => void
  setCurrentAgent: (agentId: string | null) => void
  setLeaderId: (id: string | null) => void
  setSessionId: (id: string) => void
  setError: (msg: string | null) => void
  setStreaming: (val: boolean) => void
  finalizeMessage: (agentId: string, messageId: string) => void
  clear: () => void
}

export const useChatStore = create<ChatState>((set) => ({
  messages: [],
  currentAgentId: null,
  leaderId: null,
  sessionId: null,
  isStreaming: false,
  error: null,

  addMessage: (msg) =>
    set((s) => ({
      messages: [...s.messages, { timestamp: Date.now(), content: '', ...msg }],
    })),

  appendToken: (agentId, content) =>
    set((s) => {
      const msgs = [...s.messages]
      for (let i = msgs.length - 1; i >= 0; i--) {
        if (msgs[i].agentId === agentId && msgs[i].type === 'assistant') {
          msgs[i] = { ...msgs[i], content: msgs[i].content + content }
          return { messages: msgs }
        }
      }
      msgs.push({ type: 'assistant', agentId, content, timestamp: Date.now() })
      return { messages: msgs }
    }),

  finalizeMessage: (agentId, messageId) =>
    set((s) => ({
      messages: s.messages.map((m) =>
        m.agentId === agentId && m.type === 'assistant' ? { ...m, messageId } : m,
      ),
    })),

  setCurrentAgent: (agentId) => set({ currentAgentId: agentId }),
  setLeaderId: (id) => set({ leaderId: id }),
  setSessionId: (id) => set({ sessionId: id }),
  setError: (msg) => set({ error: msg }),
  setStreaming: (val) => set({ isStreaming: val }),

  clear: () =>
    set({
      messages: [],
      currentAgentId: null,
      leaderId: null,
      sessionId: null,
      isStreaming: false,
      error: null,
    }),
}))
