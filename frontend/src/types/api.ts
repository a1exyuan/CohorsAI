/** API 响应类型（与后端 API_CONTRACT 对齐，camelCase）。 */

export interface ApiResponse<T> {
  data: T
  meta: { requestId?: string }
}

export interface ApiError {
  error: {
    code: string
    message: string
    details?: unknown
    requestId?: string
    fieldErrors?: Record<string, string>
  }
  meta: { requestId?: string }
}

export interface PaginatedData<T> {
  items: T[]
  pagination: {
    nextCursor: string | null
    prevCursor: string | null
    hasMore: boolean
    limit: number
  }
}
