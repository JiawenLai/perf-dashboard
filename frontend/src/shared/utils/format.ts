export const SERIES_PALETTE = [
  '#1a4be0', // Primary Cobalt (Baseline A)
  '#d97706', // Amber Ochre (Target B)
  '#0d9488', // Telemetry Teal (Target C)
  '#be123c', // Signal Rose (Target D)
  '#0284c7', // Steel Sky
  '#475569', // Neutral Slate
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

export function formatLatency(ms: number | null | undefined): string {
  if (ms == null || !Number.isFinite(ms)) return '—'
  const magnitude = Math.abs(ms)
  if (magnitude >= 1000) return `${(ms / 1000).toFixed(2)} s`
  if (magnitude > 0 && magnitude < 1) {
    return `${(ms * 1000).toLocaleString(undefined, { maximumFractionDigits: 1 })} µs`
  }
  return formatMsExact(ms)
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

export function formatBandwidthGbps(mbps: number | null | undefined): string {
  if (mbps === null || mbps === undefined || Number.isNaN(mbps)) return '—'
  return `${(mbps / 1000).toFixed(2)} Gbps`
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return '—'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`
}

export function formatBuildTime(raw: string | null | undefined): string {
  if (!raw) return '—'
  const cleaned = raw.trim()
  if (/^\d{14}$/.test(cleaned)) {
    return `${cleaned.slice(0, 4)}-${cleaned.slice(4, 6)}-${cleaned.slice(6, 8)} ${cleaned.slice(8, 10)}:${cleaned.slice(10, 12)}`
  }
  if (/^\d{8}$/.test(cleaned)) {
    return `${cleaned.slice(0, 4)}-${cleaned.slice(4, 6)}-${cleaned.slice(6, 8)}`
  }
  return cleaned
}

export function formatDuration(seconds: number | null | undefined): string {
  if (seconds === null || seconds === undefined || Number.isNaN(seconds) || seconds < 0) return '—'
  const totalSec = Math.round(seconds)
  const h = Math.floor(totalSec / 3600)
  const m = Math.floor((totalSec % 3600) / 60)
  const s = totalSec % 60
  if (h > 0) {
    return m > 0 ? `${h}h ${String(m).padStart(2, '0')}m` : `${h}h`
  }
  if (m > 0) {
    return s > 0 ? `${m}m ${String(s).padStart(2, '0')}s` : `${m}m`
  }
  return `${s}s`
}
