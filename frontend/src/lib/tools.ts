// How each backend tool is announced while it runs. Keys match the names /tools reports.
export interface ToolFace {
  label: string
  icon: 'plane' | 'pin' | 'route' | 'sun' | 'calendar' | 'bed' | 'file' | 'wrench'
  accent: string
}

export const TOOL_FACES: Record<string, ToolFace> = {
  'search-flight': { label: 'Searching flights', icon: 'plane', accent: '#38bdf8' },
  geocode_place: { label: 'Pinpointing the map', icon: 'pin', accent: '#34d399' },
  road_route: { label: 'Plotting the road route', icon: 'route', accent: '#a78bfa' },
  weather_forecast: { label: 'Reading the forecast', icon: 'sun', accent: '#fbbf24' },
  seasonal_weather: { label: 'Checking the season', icon: 'calendar', accent: '#fb923c' },
  find_stays: { label: 'Finding places to stay', icon: 'bed', accent: '#f472b6' },
  export_itinerary_pdf: { label: 'Writing your PDF', icon: 'file', accent: '#f87171' },
}

export const faceFor = (name: string): ToolFace =>
  TOOL_FACES[name] ?? { label: `Running ${name.replace(/[-_]/g, ' ')}`, icon: 'wrench', accent: '#94a3b8' }

export const PHASE_LABEL: Record<string, string> = {
  thinking: 'MIRA is thinking',
  planning: 'Drafting your itinerary',
  review: 'Preparing your review',
}
