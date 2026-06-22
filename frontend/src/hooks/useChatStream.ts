/** SSE 流式推送 hook（fetch + ReadableStream，POST 请求）。 */

import { useRef, useCallback } from 'react'
import { toast } from 'sonner'
import { postChatStream } from '@/services/chatApi'
import { useChatStore } from '@/stores/chatStore'

interface SSEEvent {
  event: string
  data: Record<string, unknown>
}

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
      } catch {
        /* 忽略非法 JSON */
      }
      eventType = ''
      dataLines = []
    }
  }
  return events
}

function handleSSEEvent(evt: SSEEvent, store: ReturnType<typeof useChatStore.getState>) {
  switch (evt.event) {
    case 'token':
      store.appendToken(evt.data.agentId as string, evt.data.content as string)
      break
    case 'agent_switch':
      store.setCurrentAgent(evt.data.agentId as string)
      // 追踪 leader，用于 MessageBubble 过滤 leader 的 assistant 消息
      if (evt.data.agentRole === 'leader') {
        store.setLeaderId(evt.data.agentId as string)
      }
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
        toolOutput: (evt.data.toolOutput as string)?.slice(0, 500),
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
      toast.error(evt.data.message as string)
      break
    case 'done':
      store.setSessionId(evt.data.sessionId as string)
      store.setCurrentAgent(null)
      break
  }
}

export function useChatStream() {
  const controllerRef = useRef<AbortController | null>(null)

  const sendMessage = useCallback(
    async (squadId: string, message: string, sessionId: string | null) => {
      const store = useChatStore.getState()
      store.setStreaming(true)
      store.setError(null)

      // 添加用户消息
      store.addMessage({ type: 'user', content: message })

      controllerRef.current = new AbortController()

      try {
        const resp = await postChatStream(
          { squadId, message, sessionId },
          controllerRef.current.signal,
        )

        if (!resp.ok) {
          const err = await resp.json()
          const msg = err.error?.message ?? '请求失败'
          store.setError(msg)
          toast.error(msg)
          return
        }

        const reader = resp.body!.getReader()
        const decoder = new TextDecoder()
        let buffer = ''

        while (true) {
          const { done, value } = await reader.read()
          if (done) break
          buffer += decoder.decode(value, { stream: true })

          // 只解析到最后一对换行符（完整事件边界），尾部保留到下一个 chunk
          const lastBoundary = buffer.lastIndexOf('\n\n')
          if (lastBoundary < 0) continue  // 还没收到完整事件
          const complete = buffer.slice(0, lastBoundary + 2)
          buffer = buffer.slice(lastBoundary + 2)

          const events = parseSSEChunk(complete)
          for (const evt of events) {
            handleSSEEvent(evt, store)
          }
        }
      } catch (e: unknown) {
        if (e instanceof DOMException && e.name === 'AbortError') return
        const msg = String(e)
        store.setError(msg)
        toast.error(msg)
      } finally {
        store.setStreaming(false)
      }
    },
    [],
  )

  const cancel = useCallback(() => {
    controllerRef.current?.abort()
  }, [])

  return { sendMessage, cancel }
}
