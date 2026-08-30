// The graph is parked on an interrupt. Whatever is sent next is the answer to this question.
import { motion } from 'framer-motion'
import { Check, FileDown, PauseCircle, PencilLine } from 'lucide-react'
import type { ApprovalRequest } from '../api/types'

interface Props {
  approval: ApprovalRequest
  busy: boolean
  onAnswer: (text: string) => void
}

export default function ApprovalGate({ approval, busy, onAnswer }: Props) {
  const total = approval.revisions_used + approval.revisions_left
  const spent = approval.revisions_used

  const actions = [
    { label: 'Looks good', icon: Check, text: 'Yes, this looks good. Accept it.', tone: 'emerald' },
    { label: 'Export PDF', icon: FileDown, text: 'Please export this as a PDF.', tone: 'sky' },
  ] as const

  return (
    <motion.div
      initial={{ opacity: 0, y: 22, rotateX: -10, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, rotateX: 0, scale: 1 }}
      transition={{ type: 'spring', stiffness: 200, damping: 24 }}
      className="relative overflow-hidden rounded-2xl border border-amber-400/25 bg-gradient-to-br from-amber-400/[0.08] to-amber-400/[0.02] p-5"
      style={{ perspective: 1000 }}
    >
      {/* a slow sweep so the gate reads as live, not as a static warning */}
      <motion.span
        className="pointer-events-none absolute inset-0"
        style={{ background: 'linear-gradient(105deg, transparent 40%, rgba(251,191,36,0.09) 50%, transparent 60%)' }}
        animate={{ x: ['-110%', '110%'] }}
        transition={{ duration: 3.6, repeat: Infinity, ease: 'easeInOut' }}
      />

      <div className="relative flex items-start gap-3">
        <motion.span
          className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-amber-400/15 text-amber-300"
          animate={{ scale: [1, 1.09, 1] }}
          transition={{ duration: 2.1, repeat: Infinity }}
        >
          <PauseCircle size={17} />
        </motion.span>

        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-[10.5px] font-semibold uppercase tracking-[0.16em] text-amber-300/90">
              Waiting on you
            </p>
            <span className="rounded-full border border-amber-400/25 px-2 py-0.5 text-[10px] text-amber-200/80">
              graph paused at approval
            </span>
          </div>

          <p className="mt-2 text-[13.5px] leading-relaxed text-amber-50/90">{approval.question}</p>

          <div className="mt-3.5 flex items-center gap-2.5">
            <div className="flex gap-1">
              {Array.from({ length: total }).map((_, i) => (
                <motion.span
                  key={i}
                  initial={{ scaleX: 0 }}
                  animate={{ scaleX: 1 }}
                  transition={{ delay: 0.1 + i * 0.07 }}
                  className={`h-1 w-7 origin-left rounded-full ${i < spent ? 'bg-amber-400/70' : 'bg-white/12'}`}
                />
              ))}
            </div>
            <span className="text-[11px] text-mist">
              {approval.revisions_left} rework{approval.revisions_left === 1 ? '' : 's'} left
            </span>
          </div>

          <div className="mt-4 flex flex-wrap gap-2">
            {actions.map(({ label, icon: Icon, text, tone }) => (
              <button
                key={label}
                disabled={busy}
                onClick={() => onAnswer(text)}
                className={`lift sheen inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-[12.5px] font-medium transition disabled:cursor-not-allowed disabled:opacity-40 ${
                  tone === 'emerald'
                    ? 'border-emerald-400/30 bg-emerald-400/10 text-emerald-200 hover:bg-emerald-400/16'
                    : 'border-sky-400/30 bg-sky-400/10 text-sky-200 hover:bg-sky-400/16'
                }`}
              >
                <Icon size={13} />
                {label}
              </button>
            ))}

            <span className="inline-flex items-center gap-2 rounded-xl border hairline px-3.5 py-2 text-[12.5px] text-mist">
              <PencilLine size={13} />
              or type the change you want
            </span>
          </div>
        </div>
      </div>
    </motion.div>
  )
}
