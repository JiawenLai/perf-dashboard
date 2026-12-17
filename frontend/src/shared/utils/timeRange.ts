export interface TimeRangePresetDef {
  id: string
  label: string
  shortExpr: string
  keywords: string
  resolve: (now: Date) => { from: Date | null; to: Date | null }
}

export interface TimeRangeValue {
  /** Preset ID such as 'now-7d' | 'today', or null for all/custom absolute range */
  preset: string | null
  /** ISO-8601 start timestamp (UTC) */
  from: string | null
  /** ISO-8601 end timestamp (UTC) */
  to: string | null
}

function startOfDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate(), 0, 0, 0, 0)
}

function endOfDay(d: Date): Date {
  return new Date(d.getFullYear(), d.getMonth(), d.getDate(), 23, 59, 59, 999)
}

export const GRAFANA_TIME_PRESETS: TimeRangePresetDef[] = [
  {
    id: 'all',
    label: '全部时间',
    shortExpr: 'all',
    keywords: 'all 全部 不限',
    resolve: () => ({ from: null, to: null }),
  },
  {
    id: 'now-6h',
    label: '最近 6 小时',
    shortExpr: 'now-6h',
    keywords: '6h 6小时 last 6 hours',
    resolve: (now) => ({ from: new Date(now.getTime() - 6 * 3600 * 1000), to: now }),
  },
  {
    id: 'now-24h',
    label: '最近 24 小时',
    shortExpr: 'now-24h',
    keywords: '24h 1d 1天 24小时 last 24 hours',
    resolve: (now) => ({ from: new Date(now.getTime() - 24 * 3600 * 1000), to: now }),
  },
  {
    id: 'now-3d',
    label: '最近 3 天',
    shortExpr: 'now-3d',
    keywords: '3d 3天 last 3 days',
    resolve: (now) => ({ from: new Date(now.getTime() - 3 * 86400 * 1000), to: now }),
  },
  {
    id: 'now-7d',
    label: '最近 7 天',
    shortExpr: 'now-7d',
    keywords: '7d 7天 1周 last 7 days',
    resolve: (now) => ({ from: new Date(now.getTime() - 7 * 86400 * 1000), to: now }),
  },
  {
    id: 'now-14d',
    label: '最近 14 天',
    shortExpr: 'now-14d',
    keywords: '14d 14天 2周 last 14 days',
    resolve: (now) => ({ from: new Date(now.getTime() - 14 * 86400 * 1000), to: now }),
  },
  {
    id: 'now-30d',
    label: '最近 30 天',
    shortExpr: 'now-30d',
    keywords: '30d 30天 1个月 last 30 days',
    resolve: (now) => ({ from: new Date(now.getTime() - 30 * 86400 * 1000), to: now }),
  },
  {
    id: 'now-90d',
    label: '最近 90 天',
    shortExpr: 'now-90d',
    keywords: '90d 90天 3个月 last 90 days',
    resolve: (now) => ({ from: new Date(now.getTime() - 90 * 86400 * 1000), to: now }),
  },
  {
    id: 'today',
    label: '今天',
    shortExpr: 'now/d',
    keywords: 'today 今天 今日',
    resolve: (now) => ({ from: startOfDay(now), to: now }),
  },
  {
    id: 'yesterday',
    label: '昨天',
    shortExpr: 'now-1d/d',
    keywords: 'yesterday 昨天 昨日',
    resolve: (now) => {
      const y = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1)
      return { from: startOfDay(y), to: endOfDay(y) }
    },
  },
  {
    id: 'this_week',
    label: '本周',
    shortExpr: 'now/w',
    keywords: 'week 本周 这周 this week',
    resolve: (now) => {
      const day = now.getDay() // 0=Sun..6=Sat; Monday start
      const diffToMon = day === 0 ? 6 : day - 1
      const mon = new Date(now.getFullYear(), now.getMonth(), now.getDate() - diffToMon)
      return { from: startOfDay(mon), to: now }
    },
  },
  {
    id: 'this_month',
    label: '本月',
    shortExpr: 'now/M',
    keywords: 'month 本月 这个月 this month',
    resolve: (now) => ({
      from: new Date(now.getFullYear(), now.getMonth(), 1, 0, 0, 0, 0),
      to: now,
    }),
  },
]

export function createEmptyTimeRange(): TimeRangeValue {
  return { preset: null, from: null, to: null }
}

export function findTimePreset(id: string | null | undefined): TimeRangePresetDef | undefined {
  if (!id) return undefined
  return GRAFANA_TIME_PRESETS.find((p) => p.id === id)
}

export function resolvePresetRange(presetId: string, now = new Date()): TimeRangeValue {
  const def = findTimePreset(presetId)
  if (!def || def.id === 'all') {
    return createEmptyTimeRange()
  }
  const { from, to } = def.resolve(now)
  return {
    preset: def.id,
    from: from ? from.toISOString() : null,
    to: to ? to.toISOString() : null,
  }
}

export function isTimeRangeActive(val: TimeRangeValue): boolean {
  return Boolean(val.preset || val.from || val.to)
}

function pad2(n: number): string {
  return String(n).padStart(2, '0')
}

export function formatCompactRangeDate(iso: string | null): string {
  if (!iso) return '不限'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  const now = new Date()
  const mdHm = `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`
  if (d.getFullYear() !== now.getFullYear()) {
    return `${d.getFullYear()}-${mdHm}`
  }
  return mdHm
}

export function formatTimeRangeLabel(val: TimeRangeValue): string {
  if (val.preset) {
    const def = findTimePreset(val.preset)
    if (def) return def.label
  }
  if (!val.from && !val.to) return '全部时间'
  return `${formatCompactRangeDate(val.from)} ~ ${formatCompactRangeDate(val.to)}`
}

export function getLocalTimezoneLabel(): string {
  try {
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone
    const offsetMin = -new Date().getTimezoneOffset()
    const sign = offsetMin >= 0 ? '+' : '-'
    const absMin = Math.abs(offsetMin)
    const h = Math.floor(absMin / 60)
    const m = absMin % 60
    const utcStr = m > 0 ? `UTC${sign}${h}:${pad2(m)}` : `UTC${sign}${h}`
    return tz ? `${tz} (${utcStr})` : utcStr
  } catch {
    return '本地时区'
  }
}
