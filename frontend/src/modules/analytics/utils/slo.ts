import type { RunSloPolicy } from '@/modules/analytics/types/analytics'

export function formatRunSlo(slo?: RunSloPolicy | null): string {
  const limits: string[] = []
  const policy = slo?.default
  if (policy?.p90_acg_overhead_ms != null) {
    limits.push(`网关 P90 ≤ ${policy.p90_acg_overhead_ms} ms`)
  }
  if (policy?.success_rate_min != null) {
    const percent = Number((policy.success_rate_min * 100).toFixed(2))
    limits.push(`成功率 ≥ ${percent}%`)
  }
  return limits.join(' · ') || '未配置阈值'
}
