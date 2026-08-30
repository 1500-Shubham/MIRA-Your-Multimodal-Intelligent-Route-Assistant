// Mirrors backend/agents/graph/state.py and the response models in backend/api/routes.py.

export type TravelMode = 'flight' | 'train' | 'bus' | 'car' | 'ferry' | 'walk' | 'other'

export interface TravelLeg {
  mode: TravelMode
  origin: string
  destination: string
  depart: string | null
  arrive: string | null
  duration_hours: number | null
  distance_km: number | null
  cost_inr: number | null
  operator: string | null
  reference: string | null
  booking_url: string | null
}

export interface Stay {
  name: string
  kind: string | null
  area: string | null
  price_inr_per_night: number | null
  note: string | null
}

export interface DayPlan {
  day: number
  date: string | null
  summary: string
  legs: TravelLeg[]
  stay: Stay | null
  activities: string[]
  weather: string | null
  travel_hours: number
}

export interface Itinerary {
  title: string
  travellers: number
  days: DayPlan[]
  total_travel_hours: number
  total_transport_cost_inr: number | null
  notes: string[]
}

export interface ApprovalRequest {
  question: string
  itinerary: Itinerary | null
  revisions_used: number
  revisions_left: number
}

export interface Artifact {
  file: string
  path: string
  bytes: number
}

export interface ToolCall {
  name: string
  args: Record<string, unknown>
}

export interface ChatResponse {
  thread_id: string
  reply: string
  turns: number
  tool_calls: ToolCall[]
  itinerary: Itinerary | null
  revisions: number
  decision: string | null
  artifact: Artifact | null
  pending_approval: ApprovalRequest | null
}

export interface StateResponse {
  thread_id: string
  itinerary: Itinerary | null
  revisions: number
  artifact: Artifact | null
  awaiting_approval: boolean
  next_nodes: string[]
  messages: { role: string; content: string }[]
}

export interface Health {
  status: string
  model: string
  provider_mode: string
  tracing: boolean
  langsmith_project: string
  mcp_servers: string[]
  max_revisions: number
}

// what /chat/stream emits, one JSON object per SSE data line
export type StreamEvent =
  | { type: 'token'; text: string }
  | { type: 'tool_start'; name: string }
  | { type: 'tool_end'; name: string }
  | { type: 'phase'; phase: 'thinking' | 'planning' | 'review'; node: string }
  | { type: 'done'; response: ChatResponse }
  | { type: 'error'; detail: string }
