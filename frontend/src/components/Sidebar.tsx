// Every thread the browser knows about. The id is the key the graph checkpoints against.
import { AnimatePresence, motion } from 'framer-motion'
import { Compass, MessageSquare, Plus, Trash2 } from 'lucide-react'
import type { Health } from '../api/types'
import type { Thread } from '../store/useChat'

const ago = (ts: number) => {
  const s = Math.floor((Date.now() - ts) / 1000)
  if (s < 60) return 'just now'
  if (s < 3600) return `${Math.floor(s / 60)}m ago`
  if (s < 86400) return `${Math.floor(s / 3600)}h ago`
  return `${Math.floor(s / 86400)}d ago`
}

interface Props {
  threads: Thread[]
  activeId: string | null
  health: Health | null
  onNew: () => void
  onSelect: (id: string) => void
  onDelete: (id: string) => void
}

export default function Sidebar({ threads, activeId, health, onNew, onSelect, onDelete }: Props) {
  return (
    <aside className="relative z-20 flex h-full w-[17.5rem] shrink-0 flex-col border-r hairline bg-[#060a15]/70 backdrop-blur-xl">
      <div className="flex items-center gap-2.5 px-4 pb-3 pt-4">
        <motion.span
          className="grid h-9 w-9 place-items-center rounded-xl bg-gradient-to-br from-cyan/25 to-violet/25 text-cyan"
          whileHover={{ rotate: 90, scale: 1.08 }}
          transition={{ type: 'spring', stiffness: 260, damping: 16 }}
        >
          <Compass size={17} />
        </motion.span>
        <div className="leading-tight">
          <p className="font-display text-lg tracking-tight text-white">MIRA</p>
          <p className="text-[10px] uppercase tracking-[0.14em] text-mist">Route Assistant</p>
        </div>
      </div>

      <div className="px-3 pb-3">
        <motion.button
          onClick={onNew}
          whileHover={{ y: -1.5 }}
          whileTap={{ scale: 0.985 }}
          className="sheen flex w-full items-center justify-center gap-2 rounded-xl border border-cyan/25 bg-cyan/10 py-2.5 text-[13px] font-medium text-cyan transition hover:bg-cyan/16"
        >
          <Plus size={15} />
          New trip
        </motion.button>
      </div>

      <div className="scroll-thin flex-1 overflow-y-auto px-2 pb-2">
        <p className="px-2 pb-1.5 pt-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-mist/70">
          Threads
        </p>

        {threads.length === 0 && (
          <p className="px-2 py-6 text-center text-[12px] leading-relaxed text-mist/70">
            No trips yet.<br />Start one and it will appear here.
          </p>
        )}

        <AnimatePresence initial={false}>
          {threads.map((thread) => {
            const active = thread.id === activeId
            return (
              <motion.div
                key={thread.id}
                layout
                initial={{ opacity: 0, x: -12 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -12, height: 0 }}
                transition={{ type: 'spring', stiffness: 320, damping: 30 }}
                className="group relative mb-1"
              >
                <button
                  onClick={() => onSelect(thread.id)}
                  className={`lift w-full rounded-xl border px-3 py-2.5 text-left transition ${
                    active
                      ? 'border-cyan/30 bg-cyan/[0.09]'
                      : 'border-transparent hover:border-white/10 hover:bg-white/[0.035]'
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <MessageSquare size={12} className={active ? 'text-cyan' : 'text-mist/70'} />
                    <span className={`truncate text-[12.5px] ${active ? 'text-white' : 'text-slate-300'}`}>
                      {thread.title}
                    </span>
                  </span>
                  <span className="mt-0.5 block pl-[1.15rem] text-[10.5px] text-mist/70">{ago(thread.updatedAt)}</span>
                </button>

                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    onDelete(thread.id)
                  }}
                  title="Remove from this browser"
                  className="absolute right-2 top-2.5 grid h-6 w-6 place-items-center rounded-md text-mist/50 opacity-0 transition group-hover:opacity-100 hover:bg-rose-500/15 hover:text-rose-300"
                >
                  <Trash2 size={12} />
                </button>
              </motion.div>
            )
          })}
        </AnimatePresence>
      </div>

      <div className="border-t hairline px-4 py-3 text-[10.5px] leading-relaxed text-mist/80">
        {health ? (
          <>
            <p className="flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
              {health.model}
            </p>
            <p className="mt-0.5">
              {health.provider_mode} mode · {health.mcp_servers.length} MCP servers · {health.max_revisions} reworks
            </p>
          </>
        ) : (
          <p className="flex items-center gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-rose-400" />
            backend unreachable
          </p>
        )}
      </div>
    </aside>
  )
}
