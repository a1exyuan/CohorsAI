/** 聊天接口（POST /chat/stream 返回 ReadableStream）。 */

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? ''

export interface ChatRequest {
  squadId: string
  message: string
  sessionId?: string | null
}

export async function postChatStream(
  req: ChatRequest,
  signal?: AbortSignal,
): Promise<Response> {
  return fetch(`${API_BASE}/api/v1/chat/stream`, {
    method: 'POST',
    credentials: 'include',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      squad_id: req.squadId,
      message: req.message,
      session_id: req.sessionId ?? null,
    }),
    signal,
  })
}
