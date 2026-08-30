import { useEffect, useRef } from 'react'
import { AnimatePresence, motion } from 'framer-motion'
import { AlertTriangle, Sparkles, X } from 'lucide-react'
import Scene from './components/Scene'
import Sidebar from './components/Sidebar'
import Composer from './components/Composer'
import Message from './components/Message'
import ToolTrail from './components/ToolTrail'
import ApprovalGate from './components/ApprovalGate'
import ItineraryCard from './components/ItineraryCard'
import PdfViewer from './components/PdfViewer'
import { useChat } from './store/useChat'

const OPENERS = [
  'Plan a 3 day trip from Delhi to Jaipur for 2 people, 15 to 17 December 2026',
  'Plan a 2 day trip from Chennai to Pondicherry for 3 people on 10 to 11 January 2027',
  'What is the weather like in Goa in December?',
  'Find me places to stay in Manali',
]

export default function App() {
  const s = useChat()
  const bottom = useRef<HTMLDivElement>(null)
  const started = useRef(false)

  useEffect(() => {
    if (started.current) return
    started.current = true
    void s.init()
  }, [s])

  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [s.messages, s.approval, s.artifact, s.runningTools])

  const empty = s.messages.length === 0 && !s.hydrating

  return (
    <div className="aurora relative flex h-full w-full overflow-hidden">
      <Scene phase={s.phase} busy={s.sending} />

      <Sidebar
        threads={s.threads}
        activeId={s.activeId}
        health={s.health}
        onNew={s.newThread}
        onSelect={(id) => void s.selectThread(id)}
        onDelete={s.deleteThread}
      />

      <main className="relative z-10 flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between border-b hairline bg-[#060a15]/45 px-6 py-3 backdrop-blur-xl">
          <div className="flex items-baseline gap-3">
            <motion.h1
              className="font-display text-2xl leading-none tracking-tight text-white"
              whileHover={{ letterSpacing: '0.06em' }}
              transition={{ type: 'spring', stiffness: 260, damping: 22 }}
            >
              MIRA
            </motion.h1>
            <span className="hidden text-[11px] text-mist sm:inline">
              Multimodal Intelligent Route Assistant
            </span>
          </div>

          <div className="flex items-center gap-2 text-[10.5px]">
            {s.revisions > 0 && (
              <span className="rounded-full border hairline px-2.5 py-1 text-mist">
                {s.revisions} rework{s.revisions === 1 ? '' : 's'}
              </span>
            )}
            {s.approval && (
              <motion.span
                animate={{ opacity: [0.65, 1, 0.65] }}
                transition={{ duration: 2, repeat: Infinity }}
                className="rounded-full border border-amber-400/30 bg-amber-400/10 px-2.5 py-1 text-amber-200"
              >
                awaiting your call
              </motion.span>
            )}
            <span className="rounded-full border hairline px-2.5 py-1 font-mono text-mist">
              {s.activeId ? `${s.activeId.slice(0, 14)}…` : 'no thread'}
            </span>
          </div>
        </header>

        <div className="scroll-thin relative flex-1 overflow-y-auto px-6 py-6">
          <div className="mx-auto max-w-4xl space-y-5">
            {empty && (
              <motion.div
                initial={{ opacity: 0, y: 22 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ type: 'spring', stiffness: 180, damping: 24 }}
                className="flex min-h-[54vh] flex-col items-center justify-center text-center"
              >
                <motion.h2
                  className="font-display text-5xl tracking-tight text-white sm:text-6xl"
                  animate={{ y: [0, -7, 0] }}
                  transition={{ duration: 6.5, repeat: Infinity, ease: 'easeInOut' }}
                >
                  Where to?
                </motion.h2>
                <p className="mt-3 max-w-md text-[13.5px] leading-relaxed text-mist">
                  Tell MIRA where you are starting from, where you want to go, when, and how many of you.
                  It will check the roads, the weather and the stays before it writes anything down.
                </p>

                <div className="mt-8 grid w-full max-w-2xl gap-2.5 sm:grid-cols-2">
                  {OPENERS.map((text, i) => (
                    <motion.button
                      key={text}
                      initial={{ opacity: 0, y: 16, rotateX: -12 }}
                      animate={{ opacity: 1, y: 0, rotateX: 0 }}
                      transition={{ delay: 0.12 + i * 0.07, type: 'spring', stiffness: 220, damping: 22 }}
                      whileHover={{ y: -3, scale: 1.015 }}
                      whileTap={{ scale: 0.985 }}
                      onClick={() => void s.send(text)}
                      className="glass lift sheen rounded-xl px-4 py-3 text-left text-[12.5px] leading-relaxed text-slate-300"
                      style={{ perspective: 800 }}
                    >
                      <Sparkles size={12} className="mb-1.5 text-cyan/70" />
                      <span className="block">{text}</span>
                    </motion.button>
                  ))}
                </div>
              </motion.div>
            )}

            {s.hydrating && (
              <div className="flex justify-center py-10 text-[12px] text-mist">Loading this thread…</div>
            )}

            <AnimatePresence initial={false} mode="popLayout">
              {s.messages.map((m) => <Message key={m.id} message={m} />)}
            </AnimatePresence>

            {(s.sending || s.runningTools.length > 0 || s.finishedTools.length > 0) && (
              <div className="pl-11">
                <ToolTrail running={s.runningTools} finished={s.finishedTools} phase={s.phase} />
              </div>
            )}

            {s.itinerary && !s.hydrating && (
              <div className="pl-11">
                <ItineraryCard itinerary={s.itinerary} />
              </div>
            )}

            {s.approval && !s.sending && (
              <div className="pl-11">
                <ApprovalGate approval={s.approval} busy={s.sending} onAnswer={(t) => void s.send(t)} />
              </div>
            )}

            {s.artifact && !s.hydrating && (
              <div className="pl-11">
                <PdfViewer artifact={s.artifact} />
              </div>
            )}

            <div ref={bottom} className="h-1" />
          </div>
        </div>

        <Composer busy={s.sending} awaiting={!!s.approval} onSend={(t) => void s.send(t)} />
      </main>

      <AnimatePresence>
        {s.error && (
          <motion.div
            initial={{ opacity: 0, y: 24, x: '-50%' }}
            animate={{ opacity: 1, y: 0, x: '-50%' }}
            exit={{ opacity: 0, y: 24, x: '-50%' }}
            className="fixed bottom-28 left-1/2 z-50 flex max-w-lg items-start gap-3 rounded-xl border border-rose-400/30 bg-rose-950/85 px-4 py-3 backdrop-blur-xl"
          >
            <AlertTriangle size={15} className="mt-0.5 shrink-0 text-rose-300" />
            <p className="text-[12.5px] leading-relaxed text-rose-100">{s.error}</p>
            <button onClick={s.dismissError} className="shrink-0 text-rose-300/70 transition hover:text-rose-200">
              <X size={14} />
            </button>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  )
}
