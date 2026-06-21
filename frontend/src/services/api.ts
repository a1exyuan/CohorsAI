/** axios 基础实例 + 错误拦截器。 */

import axios, { type AxiosError } from 'axios'
import { toast } from 'sonner'
import type { ApiError } from '@/types/api'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? '',
  withCredentials: true,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.response.use(
  (resp) => resp,
  (error: AxiosError<ApiError>) => {
    const status = error.response?.status
    const data = error.response?.data

    if (status === 401) {
      // 登录/注册接口的 401 不跳转，让调用方处理
      const url = error.config?.url ?? ''
      if (!url.includes('/auth/')) {
        window.location.href = '/login'
      }
      toast.error(data?.error?.message ?? '登录已过期，请重新登录')
    }

    if (status === 403) {
      toast.error(data?.error?.message ?? '无访问权限')
    } else if (status === 404) {
      toast.error(data?.error?.message ?? '资源不存在')
    } else if (status === 409) {
      toast.error(data?.error?.message ?? '冲突')
    } else if (status === 422) {
      const fields = data?.error?.fieldErrors
      if (fields) {
        Object.values(fields).forEach((msg) => toast.error(String(msg)))
      } else {
        toast.error(data?.error?.message ?? '请求参数有误')
      }
    } else if (status === 500) {
      toast.error('服务器开小差了，请稍后重试')
    } else if (status === 503) {
      toast.error(data?.error?.message ?? '服务暂时不可用')
    }

    return Promise.reject(error)
  },
)

export default api
