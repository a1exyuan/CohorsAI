/** 群聊主界面。 */

import { useEffect, useRef, useState } from 'react'
import { useParams, useNavigate } from 'react-router-dom'
import { toast } from 'sonner'
import { getSquad } from '@/services/squadApi'
import { useChatStore } from '@/stores/chatStore'
import { useChatStream } from '@/hooks/useChatStream'
import { MessageBubble } from '@/components/chat/MessageBubble'
import { InputBar } from '@/components/chat/InputBar'
import { SSEStatus } from '@/components/chat/SSEStatus'
import type { SquadDetail } from '@/types/models'

export function ChatPage() {
  const { squadId } = useParams<{ squadId: string }>()
  const navigate = useNavigate()
  const [squad, setSquad] = useState<SquadDetail | null>(null)
  const [loading, setLoading] = useState(true)
  const messagesEndRef = useRef<HTMLDivElement>(null)

  const messages = useChatStore((s) => s.messages)
  const isStreaming = useChatStore((s) => s.isStreaming)
  const error = useChatStore((s) => s.error)
  const sessionId = useChatStore((s) => s.sessionId)
  const currentAgentId = useChatStore((s) => s.currentAgentId)
  const clear = useChatStore((s) => s.clear)

  const { sendMessage } = useChatStream()

  useEffect(() => {
    if (!squadId) {
      navigate('/chats')
      return
    }
    getSquad(squadId)
      .then(setSquad)
      .catch(() => {
        toast.error('智囊团不存在')
        navigate('/chats')
      })
      .finally(() => setLoading(false))

    return () => {
      clear()
    }
  }, [squadId, navigate, clear])

  // 自动滚动到底部
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const handleSend = async (message: string) => {
    if (!squadId) return
    await sendMessage(squadId, message, sessionId)
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-zinc-950 flex items-center justify-center">
        <div className="text-zinc-400 text-sm">加载中...</div>
      </div>
    )
  }

  // 找到当前正在发言的 agent 名字
  const currentAgent = squad?.agentConfigs.find((a) => a.id === currentAgentId)

  return (
    <div className="min-h-screen bg-zinc-950 text-zinc-100 flex flex-col">
      {/* Header */}
      <header className="h-14 border-b border-zinc-800 flex items-center px-6 shrink-0">
        <button
          onClick={() => navigate('/chats')}
          className="text-zinc-400 hover:text-zinc-200 mr-4 text-sm"
        >
          ← 返回
        </button>
        <h1 className="text-lg font-semibold">{squad?.name ?? '群聊'}</h1>
        <div className="ml-auto">
          <SSEStatus
            isStreaming={isStreaming}
            error={error}
            agentName={currentAgent?.name}
          />
        </div>
      </header>

      {/* 消息列表 */}
      <div className="flex-1 overflow-y-auto px-4 py-6">
        <div className="max-w-3xl mx-auto space-y-4">
          {messages.length === 0 && (
            <div className="text-center text-zinc-500 text-sm py-20">
              发送一条消息开始讨论
            </div>
          )}

          {messages.map((msg, i) => (
            <MessageBubble key={`${msg.timestamp}-${i}`} message={msg} />
          ))}

          {/* 打字指示器 */}
          {isStreaming && !messages.some((m) => m.type === 'assistant') && (
            <div className="flex items-center gap-2 text-zinc-400 text-sm">
              <span className="flex gap-1">
                <span className="w-2 h-2 bg-zinc-500 rounded-full animate-bounce [animation-delay:0ms]" />
                <span className="w-2 h-2 bg-zinc-500 rounded-full animate-bounce [animation-delay:150ms]" />
                <span className="w-2 h-2 bg-zinc-500 rounded-full animate-bounce [animation-delay:300ms]" />
              </span>
              <span>智囊团正在思考...</span>
            </div>
          )}

          <div ref={messagesEndRef} />
        </div>
      </div>

      {/* 输入框 */}
      <InputBar onSend={handleSend} disabled={isStreaming} />
    </div>
  )
}
