/** 业务模型类型（与后端 SQLAlchemy model 对齐，camelCase）。 */

export interface User {
  id: string
  nickname: string
  avatarUrl: string | null
  tier: string
  createdAt: string
}

export interface AgentConfig {
  id: string
  role: 'host' | 'member' | 'leader'
  name: string
  persona: string
  modelAlias: string | null
  sortOrder: number
}

export interface Squad {
  id: string
  userId: string
  name: string
  description: string | null
  isPreset: boolean
  agentCount: number
  createdAt: string
  updatedAt: string
}

export interface SquadDetail extends Squad {
  agentConfigs: AgentConfig[]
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
