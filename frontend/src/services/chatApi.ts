/** 聊天接口（POST /chat/stream 返回 ReadableStream）。 */

export interface ChatRequest {
  squadId: string
  message: string
  sessionId?: string | null
}

export async function postChatStream(
  req: ChatRequest,
  signal?: AbortSignal,
): Promise<Response> {
  return fetch('/api/v1/chat/stream', {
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
