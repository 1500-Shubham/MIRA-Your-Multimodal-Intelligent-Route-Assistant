// Live read-out of what the graph is touching this turn - the tools, then the phase it is in.
import { AnimatePresence, motion } from 'framer-motion'
import { BedDouble, CalendarDays, Check, FileText, MapPin, Plane, Route, Sun, Wrench } from 'lucide-react'
import { faceFor, PHASE_LABEL } from '../lib/tools'
import type { Phase } from '../store/useChat'

const ICONS = {
  plane: Plane,
  pin: MapPin,
  route: Route,
  sun: Sun,
  calendar: CalendarDays,
  bed: BedDouble,
  file: FileText,
  wrench: Wrench,
}

function Pill({ name, done }: { name: string; done: boolean }) {
  const face = faceFor(name)
  const Icon = ICONS[face.icon]

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 8, scale: 0.94, rotateX: -18 }}
      animate={{ opacity: 1, y: 0, scale: 1, rotateX: 0 }}
      exit={{ opacity: 0, y: -6, scale: 0.96 }}
      transition={{ type: 'spring', stiffness: 380, damping: 28 }}
      className="relative flex items-center gap-2 overflow-hidden rounded-full border px-3 py-1.5 text-xs"
      style={{
        borderColor: done ? 'rgba(90,115,175,0.2)' : `${face.accent}55`,
        background: done ? 'rgba(12,18,34,0.6)' : `${face.accent}14`,
        color: done ? '#8fa0c4' : '#e6ecff',
      }}
    >
      {!done && (
        <motion.span
          className="absolute inset-0"
          style={{ background: `linear-gradient(90deg, transparent, ${face.accent}22, transparent)` }}
          animate={{ x: ['-100%', '100%'] }}
          transition={{ duration: 1.4, repeat: Infinity, ease: 'linear' }}
        />
      )}
      {done ? (
        <Check size={13} className="relative" style={{ color: face.accent }} />
      ) : (
        <motion.span
          className="relative"
          animate={{ rotate: [0, 8, -8, 0], scale: [1, 1.12, 1] }}
          transition={{ duration: 1.5, repeat: Infinity }}
        >
          <Icon size={13} style={{ color: face.accent }} />
        </motion.span>
      )}
      <span className="relative font-medium tracking-tight">{face.label}</span>
    </motion.div>
  )
}

export default function ToolTrail({
  running,
  finished,
  phase,
}: {
  running: string[]
  finished: string[]
  phase: Phase | null
}) {
  const nothing = running.length === 0 && finished.length === 0 && !phase
  if (nothing) return null

  return (
    <motion.div layout className="flex flex-wrap items-center gap-2 py-1">
      <AnimatePresence mode="popLayout">
        {finished.map((name, i) => (
          <Pill key={`done-${name}-${i}`} name={name} done />
        ))}
        {running.map((name, i) => (
          <Pill key={`run-${name}-${i}`} name={name} done={false} />
        ))}
      </AnimatePresence>

      {phase && running.length === 0 && (
        <motion.span
          layout
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="flex items-center gap-2 text-xs text-mist"
        >
          <span className="flex gap-1">
            {[0, 1, 2].map((i) => (
              <motion.span
                key={i}
                className="h-1.5 w-1.5 rounded-full bg-cyan"
                animate={{ opacity: [0.25, 1, 0.25], y: [0, -3, 0] }}
                transition={{ duration: 1.1, repeat: Infinity, delay: i * 0.16 }}
              />
            ))}
          </span>
          {PHASE_LABEL[phase] ?? 'Working'}
        </motion.span>
      )}
    </motion.div>
  )
}
