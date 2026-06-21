/** 智囊团 CRUD 接口。 */

import api from './api'
import type { ApiResponse, PaginatedData } from '@/types/api'
import type { Squad, SquadDetail } from '@/types/models'

export async function listSquads(cursor?: string, limit = 20) {
  const params: Record<string, string | number> = { limit }
  if (cursor) params.cursor = cursor
  const resp = await api.get<ApiResponse<PaginatedData<Squad>>>('/api/v1/squads', { params })
  return resp.data.data
}

export async function getSquad(squadId: string) {
  const resp = await api.get<ApiResponse<SquadDetail>>(`/api/v1/squads/${squadId}`)
  return resp.data.data
}

export async function createSquad(name: string, description: string, agentConfigs: Array<{ role: string; name: string; persona: string }>) {
  const resp = await api.post<ApiResponse<SquadDetail>>('/api/v1/squads', {
    name,
    description,
    agentConfigs,
  })
  return resp.data.data
}

export async function deleteSquad(squadId: string) {
  await api.delete(`/api/v1/squads/${squadId}`)
}
