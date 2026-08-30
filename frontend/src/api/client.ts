// Thin typed client over the FastAPI backend. Base is proxied by Vite in development.
import type { ChatResponse, Health, StateResponse, StreamEvent } from './types'

export const API = import.meta.env.VITE_API_BASE ?? '/api'

async function json<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API}${path}`, init)
  if (!res.ok) throw new Error(`${res.status} ${res.statusText} on ${path}`)
  return res.json() as Promise<T>
}

export const getHealth = () => json<Health>('/health')

export const getState = (threadId: string) => json<StateResponse>(`/state/${encodeURIComponent(threadId)}`)

export const artifactUrl = (file: string) => `${API}/artifacts/${encodeURIComponent(file)}`

export const sendChat = (message: string, threadId: string) =>
  json<ChatResponse>('/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, thread_id: threadId }),
  })

// reads the SSE body by hand because EventSource cannot POST
export async function streamChat(
  message: string,
  threadId: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const res = await fetch(`${API}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, thread_id: threadId }),
    signal,
  })
  if (!res.ok || !res.body) throw new Error(`stream failed: ${res.status} ${res.statusText}`)

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })

    // frames are separated by a blank line; a partial frame stays in the buffer
    const frames = buffer.split('\n\n')
    buffer = frames.pop() ?? ''

    for (const frame of frames) {
      const line = frame.split('\n').find((l) => l.startsWith('data: '))
      if (!line) continue
      try {
        onEvent(JSON.parse(line.slice(6)) as StreamEvent)
      } catch {
        // a malformed frame is not worth killing the stream over
      }
    }
  }
}
