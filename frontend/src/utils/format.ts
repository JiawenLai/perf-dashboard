export const SERIES_PALETTE = [
  '#0e5cad', // Blueprint Cobalt (Baseline A)
  '#d97706', // Amber Ochre (Target B)
  '#0d9488', // Telemetry Teal (Target C)
  '#7c3aed', // Instrument Violet (Target D)
  '#be123c', // Crimson
  '#0369a1', // Deep Cyan
] as const

export function formatMs(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  if (val >= 10000) return `${(val / 1000).toFixed(2)} s`
  return `${Math.round(val).toLocaleString()} ms`
}

export function formatMsExact(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  return `${val.toLocaleString(undefined, { maximumFractionDigits: 1 })} ms`
}

export function formatThroughput(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return '—'
  return `${val.toLocaleString(undefined, { maximumFractionDigits: 1 })} tok/s`
}

export function formatPercent(ratio: number | null | undefined, digits = 1): string {
  if (ratio === null || ratio === undefined || Number.isNaN(ratio)) return '—'
  return `${(ratio * 100).toFixed(digits)}%`
}

export function formatDeltaPct(pct: number | null | undefined): string {
  if (pct === null || pct === undefined || Number.isNaN(pct)) return '—'
  const sign = pct > 0 ? '+' : ''
  return `${sign}${pct.toFixed(1)}%`
}

export function formatMemGb(mb: number | null | undefined): string {
  if (mb === null || mb === undefined || Number.isNaN(mb)) return '—'
  return `${(mb / 1024).toFixed(1)} GB`
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}
