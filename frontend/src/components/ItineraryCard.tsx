// The structured plan, rendered from data rather than from the prose the model wrote.
import { motion } from 'framer-motion'
import {
  Bus, Car, Clock, ExternalLink, Footprints, IndianRupee, MapPin, Plane, Ship, Sparkles, Train, Users,
} from 'lucide-react'
import type { DayPlan, Itinerary, TravelLeg } from '../api/types'

const MODE_ICON = { flight: Plane, train: Train, bus: Bus, car: Car, ferry: Ship, walk: Footprints, other: MapPin }

const rupees = (value: number | null) =>
  value === null ? null : new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 }).format(value)

function Leg({ leg }: { leg: TravelLeg }) {
  const Icon = MODE_ICON[leg.mode] ?? MapPin
  const cost = rupees(leg.cost_inr)

  return (
    <div className="lift flex items-start gap-3 rounded-xl border hairline bg-white/[0.015] px-3 py-2.5">
      <span className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg bg-cyan/10 text-cyan">
        <Icon size={13} />
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-[13px] font-medium">
          {leg.origin} <span className="text-mist">→</span> {leg.destination}
        </p>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-mist">
          <span className="uppercase tracking-wider">{leg.mode}</span>
          {leg.depart && leg.arrive && <span>{leg.depart} – {leg.arrive}</span>}
          {leg.duration_hours !== null && (
            <span className="inline-flex items-center gap-1"><Clock size={10} />{leg.duration_hours}h</span>
          )}
          {leg.distance_km !== null && <span>{leg.distance_km} km</span>}
          {leg.operator && <span>{leg.operator}{leg.reference ? ` ${leg.reference}` : ''}</span>}
          <span className={cost ? 'text-emerald-300/90' : ''}>{cost ?? 'not costed'}</span>
        </div>
      </div>
      {leg.booking_url && (
        <a
          href={leg.booking_url}
          target="_blank"
          rel="noreferrer"
          className="mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-lg border hairline text-mist transition hover:border-cyan/40 hover:text-cyan"
          title="Book"
        >
          <ExternalLink size={12} />
        </a>
      )}
    </div>
  )
}

function Day({ day, index }: { day: DayPlan; index: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 18, rotateX: -8 }}
      animate={{ opacity: 1, y: 0, rotateX: 0 }}
      transition={{ delay: index * 0.07, type: 'spring', stiffness: 210, damping: 24 }}
      className="lift sheen rounded-2xl border hairline bg-white/[0.02] p-4"
      style={{ perspective: 900 }}
    >
      <div className="mb-3 flex items-baseline gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-cyan/25 to-violet/20 text-sm font-semibold text-white">
          {day.day}
        </span>
        <div className="min-w-0">
          <p className="text-sm font-medium leading-tight">{day.summary}</p>
          <p className="text-[11px] text-mist">
            {day.date ?? `Day ${day.day}`}
            {day.travel_hours > 0 && ` · ${day.travel_hours}h travelling`}
          </p>
        </div>
      </div>

      {day.legs.length > 0 && (
        <div className="mb-3 space-y-2">
          {day.legs.map((leg, i) => <Leg key={i} leg={leg} />)}
        </div>
      )}

      {day.stay && (
        <div className="mb-3 rounded-xl border hairline bg-pink-400/[0.04] px-3 py-2 text-[12px]">
          <span className="text-pink-300/90">Stay</span>{' '}
          <span className="font-medium">{day.stay.name}</span>
          {day.stay.kind && <span className="text-mist"> · {day.stay.kind}</span>}
          {day.stay.area && <span className="text-mist"> · {day.stay.area}</span>}
          <span className="text-mist">
            {' '}· {day.stay.price_inr_per_night ? `${rupees(day.stay.price_inr_per_night)}/night` : 'price not available'}
          </span>
        </div>
      )}

      {day.activities.length > 0 && (
        <ul className="space-y-1.5">
          {day.activities.map((activity, i) => (
            <li key={i} className="flex gap-2 text-[12.5px] leading-relaxed text-slate-300">
              <Sparkles size={11} className="mt-1 shrink-0 text-violet/70" />
              {activity}
            </li>
          ))}
        </ul>
      )}

      {day.weather && (
        <p className="mt-3 rounded-lg bg-amber-400/[0.06] px-2.5 py-1.5 text-[11.5px] text-amber-200/85">{day.weather}</p>
      )}
    </motion.div>
  )
}

export default function ItineraryCard({ itinerary }: { itinerary: Itinerary }) {
  const total = rupees(itinerary.total_transport_cost_inr)

  return (
    <div className="glass overflow-hidden rounded-2xl">
      <div className="border-b hairline bg-gradient-to-r from-cyan/[0.07] via-violet/[0.05] to-transparent px-5 py-4">
        <h3 className="font-display text-xl leading-tight tracking-tight text-white">{itinerary.title}</h3>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[11.5px] text-mist">
          <span className="inline-flex items-center gap-1.5"><Users size={11} />{itinerary.travellers} traveller{itinerary.travellers === 1 ? '' : 's'}</span>
          <span className="inline-flex items-center gap-1.5"><Clock size={11} />{itinerary.days.length} days · {itinerary.total_travel_hours}h travelling</span>
          <span className="inline-flex items-center gap-1.5"><IndianRupee size={11} />{total ? `${total} transport` : 'transport not fully costed'}</span>
        </div>
      </div>

      <div className="space-y-3 p-4">
        {itinerary.days.map((day, i) => <Day key={day.day} day={day} index={i} />)}
      </div>

      {itinerary.notes.length > 0 && (
        <div className="border-t hairline bg-black/20 px-5 py-3.5">
          <p className="mb-1.5 text-[10.5px] font-semibold uppercase tracking-[0.14em] text-mist">Not checked</p>
          <ul className="space-y-1">
            {itinerary.notes.map((note, i) => (
              <li key={i} className="text-[11.5px] leading-relaxed text-slate-400">· {note}</li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}
