// Single source of UI truth. Thread list lives in localStorage; messages always come back from the graph.
import { create } from 'zustand'
import { getHealth, getState, streamChat } from '../api/client'
import type { ApprovalRequest, Artifact, Health, Itinerary, StateResponse } from '../api/types'

const THREADS_KEY = 'mira.threads.v1'
const ACTIVE_KEY = 'mira.active.v1'

export interface Thread {
  id: string
  title: string
  createdAt: number
  updatedAt: number
}

export interface UIMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  streaming?: boolean
}

export type Phase = 'thinking' | 'planning' | 'review'

interface ChatStore {
  threads: Thread[]
  activeId: string | null
  messages: UIMessage[]
  itinerary: Itinerary | null
  artifact: Artifact | null
  approval: ApprovalRequest | null
  revisions: number
  health: Health | null
  phase: Phase | null
  runningTools: string[]
  finishedTools: string[]
  sending: boolean
  hydrating: boolean
  error: string | null

  init: () => Promise<void>
  newThread: () => void
  selectThread: (id: string) => Promise<void>
  deleteThread: (id: string) => void
  send: (text: string) => Promise<void>
  dismissError: () => void
}

const readThreads = (): Thread[] => {
  try {
    const raw = localStorage.getItem(THREADS_KEY)
    return raw ? (JSON.parse(raw) as Thread[]) : []
  } catch {
    return []
  }
}

const writeThreads = (threads: Thread[]) => {
  try {
    localStorage.setItem(THREADS_KEY, JSON.stringify(threads))
  } catch {
    // a full or blocked store must not break the chat
  }
}

const writeActive = (id: string | null) => {
  try {
    id ? localStorage.setItem(ACTIVE_KEY, id) : localStorage.removeItem(ACTIVE_KEY)
  } catch {
    // ignore
  }
}

// the graph raises in engineering language; the traveller gets something they can act on
const readable = (detail: string) => {
  if (detail.includes('empty response')) {
    return 'The model returned nothing for that phrasing. Try asking it a slightly different way.'
  }
  return detail
}

const newId = () =>
  `t-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`

const titleFrom = (text: string) => {
  const clean = text.trim().replace(/\s+/g, ' ')
  return clean.length > 48 ? `${clean.slice(0, 48)}…` : clean || 'New trip'
}

// a tool-call-only AI turn has empty content, and raw tool output is not for the traveller to read
const toMessages = (state: StateResponse): UIMessage[] =>
  state.messages
    .filter((m) => (m.role === 'human' || m.role === 'ai') && m.content.trim().length > 0)
    .map((m, i) => ({ id: `${state.thread_id}-${i}`, role: m.role === 'human' ? 'user' : 'assistant', content: m.content }))

export const useChat = create<ChatStore>((set, get) => ({
  threads: [],
  activeId: null,
  messages: [],
  itinerary: null,
  artifact: null,
  approval: null,
  revisions: 0,
  health: null,
  phase: null,
  runningTools: [],
  finishedTools: [],
  sending: false,
  hydrating: false,
  error: null,

  init: async () => {
    const threads = readThreads().sort((a, b) => b.updatedAt - a.updatedAt)
    const stored = localStorage.getItem(ACTIVE_KEY)
    const active = threads.find((t) => t.id === stored)?.id ?? threads[0]?.id ?? null
    set({ threads, activeId: active })

    getHealth()
      .then((health) => set({ health }))
      .catch(() => set({ error: 'Cannot reach the MIRA backend. Is it running?' }))

    if (active) await get().selectThread(active)
  },

  newThread: () => {
    const thread: Thread = { id: newId(), title: 'New trip', createdAt: Date.now(), updatedAt: Date.now() }
    const threads = [thread, ...get().threads]
    writeThreads(threads)
    writeActive(thread.id)
    set({
      threads,
      activeId: thread.id,
      messages: [],
      itinerary: null,
      artifact: null,
      approval: null,
      revisions: 0,
      phase: null,
      runningTools: [],
      finishedTools: [],
      error: null,
    })
  },

  selectThread: async (id) => {
    writeActive(id)
    set({ activeId: id, hydrating: true, phase: null, runningTools: [], finishedTools: [], error: null })
    try {
      const state = await getState(id)
      set({
        messages: toMessages(state),
        itinerary: state.itinerary,
        artifact: state.artifact,
        revisions: state.revisions,
        // /state reports the gate is open but not the question, so rebuild it from the plan
        approval: state.awaiting_approval
          ? {
              question:
                "Is this plan good? Reply 'yes' to accept it, tell me what to change and I will rework it, or ask for a PDF and I will export it.",
              itinerary: state.itinerary,
              revisions_used: state.revisions,
              revisions_left: Math.max(0, (get().health?.max_revisions ?? 3) - state.revisions),
            }
          : null,
        hydrating: false,
      })
    } catch {
      // an id with no checkpoint yet is simply an empty thread
      set({ messages: [], itinerary: null, artifact: null, approval: null, revisions: 0, hydrating: false })
    }
  },

  deleteThread: (id) => {
    const threads = get().threads.filter((t) => t.id !== id)
    writeThreads(threads)
    if (get().activeId !== id) return set({ threads })
    const next = threads[0]?.id ?? null
    set({ threads, activeId: next, messages: [], itinerary: null, artifact: null, approval: null })
    writeActive(next)
    if (next) void get().selectThread(next)
  },

  send: async (text) => {
    if (get().sending || !text.trim()) return
    if (!get().activeId) get().newThread()
    const threadId = get().activeId!
    const streamId = `stream-${Date.now()}`

    // name the thread after the first thing asked of it
    const threads = get().threads.map((t) =>
      t.id === threadId
        ? { ...t, title: t.title === 'New trip' ? titleFrom(text) : t.title, updatedAt: Date.now() }
        : t,
    )
    writeThreads(threads)

    set({
      threads: [...threads].sort((a, b) => b.updatedAt - a.updatedAt),
      messages: [
        ...get().messages,
        { id: `u-${Date.now()}`, role: 'user', content: text },
        { id: streamId, role: 'assistant', content: '', streaming: true },
      ],
      sending: true,
      approval: null,
      phase: 'thinking',
      runningTools: [],
      finishedTools: [],
      error: null,
    })

    try {
      await streamChat(text, threadId, (event) => {
        switch (event.type) {
          case 'token':
            set({
              messages: get().messages.map((m) =>
                m.id === streamId ? { ...m, content: m.content + event.text } : m,
              ),
            })
            break
          case 'phase':
            set({ phase: event.phase })
            break
          case 'tool_start':
            set({ runningTools: [...get().runningTools, event.name] })
            break
          case 'tool_end':
            set({
              runningTools: get().runningTools.filter((n) => n !== event.name),
              finishedTools: [...get().finishedTools, event.name],
            })
            break
          case 'done': {
            const r = event.response
            set({
              itinerary: r.itinerary,
              artifact: r.artifact,
              approval: r.pending_approval,
              revisions: r.revisions,
              phase: null,
              runningTools: [],
            })
            break
          }
          case 'error':
            set({ error: readable(event.detail) })
            break
        }
      })

      // the graph is the record - replay it so the transcript can never drift from the checkpoint
      const state = await getState(threadId)
      set({ messages: toMessages(state), itinerary: state.itinerary, artifact: state.artifact, revisions: state.revisions })
    } catch (err) {
      set({
        error: err instanceof Error ? err.message : 'The request failed',
        messages: get().messages.filter((m) => m.id !== streamId),
      })
    } finally {
      set({ sending: false, phase: null, runningTools: [] })
    }
  },

  dismissError: () => set({ error: null }),
}))
