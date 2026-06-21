/** SSE 流式状态指示器。 */

import { motion } from 'framer-motion'

interface Props {
  isStreaming: boolean
  error: string | null
  agentName?: string
}

export function SSEStatus({ isStreaming, error, agentName }: Props) {
  if (error) {
    return (
      <div className="text-xs text-red-400 bg-red-500/10 px-3 py-1 rounded">
        ⚠️ {error}
      </div>
    )
  }

  if (isStreaming) {
    return (
      <motion.div
        animate={{ opacity: [0.5, 1, 0.5] }}
        transition={{ duration: 1.5, repeat: Infinity }}
        className="flex items-center gap-2 text-xs text-zinc-400"
      >
        <span className="w-2 h-2 bg-blue-500 rounded-full" />
        {agentName ? `${agentName} 正在思考...` : '处理中...'}
      </motion.div>
    )
  }

  return null
}
