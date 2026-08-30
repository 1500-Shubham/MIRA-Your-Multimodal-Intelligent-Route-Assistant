// One turn of the transcript. Assistant prose is markdown; the plan itself is rendered separately.
import { memo } from 'react'
import { motion } from 'framer-motion'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { Compass, User } from 'lucide-react'
import type { UIMessage } from '../store/useChat'

// the itinerary render is fixed-width text, so it needs a monospace block rather than markdown
const looksPreformatted = (text: string) => /^ {2}\S/m.test(text) && /Day \d/.test(text)

function Bubble({ message }: { message: UIMessage }) {
  const mine = message.role === 'user'

  return (
    <motion.div
      initial={{ opacity: 0, y: 14, rotateX: mine ? 6 : -6 }}
      animate={{ opacity: 1, y: 0, rotateX: 0 }}
      transition={{ type: 'spring', stiffness: 240, damping: 26 }}
      className={`flex gap-3 ${mine ? 'flex-row-reverse' : ''}`}
      style={{ perspective: 900 }}
    >
      <span
        className={`mt-0.5 grid h-8 w-8 shrink-0 place-items-center rounded-xl border text-[11px] ${
          mine
            ? 'border-violet/25 bg-violet/12 text-violet'
            : 'border-cyan/25 bg-cyan/12 text-cyan'
        }`}
      >
        {mine ? <User size={14} /> : <Compass size={14} />}
      </span>

      <div
        className={`lift max-w-[min(46rem,82%)] rounded-2xl border px-4 py-3 text-[13.5px] ${
          mine
            ? 'border-violet/20 bg-violet/[0.07] text-slate-100'
            : 'glass text-slate-200'
        }`}
      >
        {looksPreformatted(message.content) ? (
          <pre className="overflow-x-auto whitespace-pre-wrap break-words font-mono text-[11.5px] leading-relaxed text-slate-300">
            {message.content}
          </pre>
        ) : (
          <div className="prose-mira">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{message.content}</ReactMarkdown>
          </div>
        )}
        {message.streaming && message.content.length === 0 && (
          <span className="inline-block h-4 w-1.5 rounded-sm bg-cyan/70 caret align-middle" />
        )}
      </div>
    </motion.div>
  )
}

export default memo(Bubble)
