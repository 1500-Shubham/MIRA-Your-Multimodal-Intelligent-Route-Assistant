// The exported plan, readable without leaving the chat.
import { useState } from 'react'
import { motion } from 'framer-motion'
import { Download, ExternalLink, FileText, Maximize2, Minimize2 } from 'lucide-react'
import { artifactUrl } from '../api/client'
import type { Artifact } from '../api/types'

const kb = (bytes: number) => `${(bytes / 1024).toFixed(0)} KB`

export default function PdfViewer({ artifact }: { artifact: Artifact }) {
  const [tall, setTall] = useState(false)
  const url = artifactUrl(artifact.file)

  return (
    <motion.div
      initial={{ opacity: 0, y: 14, rotateX: -6 }}
      animate={{ opacity: 1, y: 0, rotateX: 0 }}
      transition={{ type: 'spring', stiffness: 220, damping: 26 }}
      className="glass lift overflow-hidden rounded-2xl"
      style={{ perspective: 1000 }}
    >
      <div className="flex items-center gap-3 border-b hairline px-4 py-3">
        <span className="grid h-8 w-8 place-items-center rounded-lg bg-rose-500/15 text-rose-300">
          <FileText size={15} />
        </span>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-medium">{artifact.file}</p>
          <p className="text-xs text-mist">PDF · {kb(artifact.bytes)}</p>
        </div>
        <button
          onClick={() => setTall((v) => !v)}
          title={tall ? 'Shrink' : 'Expand'}
          className="grid h-8 w-8 place-items-center rounded-lg border hairline text-mist transition hover:border-cyan/40 hover:text-white"
        >
          {tall ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
        </button>
        <a
          href={url}
          target="_blank"
          rel="noreferrer"
          title="Open in a new tab"
          className="grid h-8 w-8 place-items-center rounded-lg border hairline text-mist transition hover:border-cyan/40 hover:text-white"
        >
          <ExternalLink size={14} />
        </a>
        <a
          href={url}
          download={artifact.file}
          title="Download"
          className="grid h-8 w-8 place-items-center rounded-lg border hairline text-mist transition hover:border-cyan/40 hover:text-white"
        >
          <Download size={14} />
        </a>
      </div>

      <motion.div animate={{ height: tall ? 720 : 420 }} transition={{ type: 'spring', stiffness: 190, damping: 26 }}>
        <iframe src={`${url}#view=FitH`} title={artifact.file} className="h-full w-full bg-[#1b1f2a]" />
      </motion.div>
    </motion.div>
  )
}
