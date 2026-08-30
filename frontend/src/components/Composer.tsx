// The one input. When the graph is parked, what goes in here resumes it.
import { useEffect, useRef, useState } from 'react'
import { motion } from 'framer-motion'
import { ArrowUp, Loader2 } from 'lucide-react'

interface Props {
  busy: boolean
  awaiting: boolean
  onSend: (text: string) => void
}

export default function Composer({ busy, awaiting, onSend }: Props) {
  const [value, setValue] = useState('')
  const box = useRef<HTMLTextAreaElement>(null)

  useEffect(() => {
    const el = box.current
    if (!el) return
    el.style.height = '0px'
    el.style.height = `${Math.min(el.scrollHeight, 184)}px`
  }, [value])

  const submit = () => {
    const text = value.trim()
    if (!text || busy) return
    onSend(text)
    setValue('')
  }

  return (
    <div className="relative z-20 px-4 pb-4 pt-2">
      <motion.div
        layout
        className={`glass mx-auto flex max-w-4xl items-end gap-2 rounded-2xl p-2 transition-colors ${
          awaiting ? 'border-amber-400/30' : ''
        }`}
      >
        <textarea
          ref={box}
          rows={1}
          value={value}
          disabled={busy}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault()
              submit()
            }
          }}
          placeholder={
            awaiting
              ? 'Accept it, ask for a change, or ask for a PDF…'
              : 'Where are you going? Give me the origin, dates and how many of you.'
          }
          className="scroll-thin max-h-46 flex-1 resize-none bg-transparent px-3 py-2.5 text-[13.5px] leading-relaxed text-slate-100 placeholder:text-mist/60 focus:outline-none disabled:opacity-50"
        />

        <motion.button
          onClick={submit}
          disabled={busy || !value.trim()}
          whileHover={{ scale: busy || !value.trim() ? 1 : 1.06, y: busy || !value.trim() ? 0 : -1 }}
          whileTap={{ scale: 0.94 }}
          className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-cyan to-violet text-[#05070f] transition disabled:cursor-not-allowed disabled:from-white/12 disabled:to-white/12 disabled:text-mist"
        >
          {busy ? <Loader2 size={16} className="animate-spin" /> : <ArrowUp size={17} strokeWidth={2.5} />}
        </motion.button>
      </motion.div>

      <p className="mx-auto mt-2 max-w-4xl px-1 text-center text-[10.5px] text-mist/60">
        Enter to send · Shift+Enter for a new line · every thread is checkpointed by its id
      </p>
    </div>
  )
}
