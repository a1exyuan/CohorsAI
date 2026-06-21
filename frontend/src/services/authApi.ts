/** 鉴权接口。 */

import api from './api'
import type { ApiResponse } from '@/types/api'
import type { User } from '@/types/models'

export async function register(email: string, password: string, nickname: string) {
  const resp = await api.post<ApiResponse<{ user: User }>>('/api/v1/auth/register', {
    email,
    password,
    nickname,
  })
  return resp.data.data.user
}

export async function login(email: string, password: string) {
  const resp = await api.post<ApiResponse<{ user: User }>>('/api/v1/auth/login', {
    email,
    password,
  })
  return resp.data.data.user
}

export async function logout() {
  await api.post('/api/v1/auth/logout')
}
