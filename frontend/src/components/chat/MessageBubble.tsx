/** 消息气泡组件。 */

import { motion } from 'framer-motion'
import { AgentAvatar } from './AgentAvatar'
import { useChatStore, type ChatMessage } from '@/stores/chatStore'

interface Props {
  message: ChatMessage
}

/** 基本 Markdown 渲染（粗体、换行、列表） */
function renderContent(text: string) {
  // 粗体 **text**
  let html = text.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
  // 换行
  html = html.replace(/\n/g, '<br/>')
  return html
}

export function MessageBubble({ message }: Props) {
  if (message.type === 'user') {
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
        className="flex justify-end"
      >
        <div className="bg-violet-500 text-white rounded-lg px-4 py-2 max-w-[70%]">
          <p className="text-sm whitespace-pre-wrap">{message.content}</p>
        </div>
      </motion.div>
    )
  }

  if (message.type === 'agent_switch') {
    // leader 的 agent_switch 不渲染消息气泡（用总结卡片代替）
    if (message.agentRole === 'leader') return null

    return (
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.2 }}
        className="flex items-center gap-2 py-2"
      >
        <AgentAvatar role={message.agentRole ?? 'member'} name={message.agentName} size="sm" />
        <span className="text-xs text-zinc-400">{message.agentName} 正在发言...</span>
      </motion.div>
    )
  }

  if (message.type === 'tool_call') {
    return (
      <motion.div
        animate={{ opacity: [0.5, 1, 0.5] }}
        transition={{ duration: 1.5, repeat: Infinity }}
        className="flex items-center gap-2 text-xs text-zinc-400 py-1"
      >
        <span>🔍 正在搜索...</span>
      </motion.div>
    )
  }

  if (message.type === 'tool_result') {
    return (
      <div className="text-xs text-zinc-500 bg-zinc-800/50 rounded px-3 py-2 max-w-[80%]">
        <span className="text-zinc-400">搜索结果：</span>
        {message.toolOutput}
      </div>
    )
  }

  if (message.type === 'summary') {
    return (
      <motion.div
        initial={{ opacity: 0, y: 20 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        className="border-l-4 border-amber-500 bg-zinc-900 p-4 rounded-lg max-w-[80%]"
      >
        <div className="text-xs text-amber-400 font-medium mb-2">📋 团长总结</div>
        <div
          className="text-sm text-zinc-200 leading-relaxed"
          dangerouslySetInnerHTML={{ __html: renderContent(message.content) }}
        />
      </motion.div>
    )
  }

  // assistant 消息：leader 的 assistant 内容在 summary 卡片里已显示，跳过
  if (message.type === 'assistant') {
    const leaderId = useChatStore.getState().leaderId
    if (leaderId && message.agentId === leaderId) return null
    return (
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.2 }}
        className="flex items-start gap-3"
      >
        <AgentAvatar role={message.agentRole ?? 'member'} name={message.agentName} />
        <div className="bg-zinc-800 rounded-lg px-4 py-2 max-w-[70%]">
          <div className="text-xs text-zinc-400 mb-1">{message.agentName}</div>
          <div
            className="text-sm text-zinc-100 leading-relaxed"
            dangerouslySetInnerHTML={{ __html: renderContent(message.content) }}
          />
        </div>
      </motion.div>
    )
  }

  return null
}
