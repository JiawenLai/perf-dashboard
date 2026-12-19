import type { RunSummary } from '@/modules/analytics/types/analytics'
import { formatTestModeCn } from '@/modules/analytics/utils/scenario'

export function modeName(mode: string) {
  if (mode === 'step_steady') return '爬坡稳态'
  if (mode === 'open_loop_rps') return '开放到达率'
  return formatTestModeCn(mode)
}

export function passRate(run: RunSummary) {
  const evaluated = run.slo_pass_count + run.slo_fail_count
  return evaluated ? run.slo_pass_count / evaluated : null
}

export function formatRate(run: RunSummary) {
  const rate = passRate(run)
  return rate == null ? '—' : Number((rate * 100).toFixed(1)) + '%'
}

export function reportRoute(run: RunSummary) {
  return {
    name: 'run-detail',
    params: { runId: run.run_id },
    query: { version: run.build_info.version },
  }
}

export function percent(value: number) {
  return Number((value * 100).toFixed(2)) + '%'
}

export function loadProfile(run: RunSummary) {
  const cfg = run.mode_config
  const parts: string[] = []
  function duration(label: string, value: unknown) {
    if (typeof value !== 'number') return
    const unit =
      value % 3600 === 0 && value
        ? value / 3600 + ' 小时'
        : value % 60 === 0 && value
          ? value / 60 + ' 分钟'
          : value + ' 秒'
    parts.push(label + ' ' + unit)
  }

  switch (run.test_mode) {
    case 'step_steady':
      duration('爬坡', cfg.ramp_up_s)
      duration('稳态', cfg.steady_s)
      duration('冷却', cfg.cooldown_s)
      break
    case 'spike':
      if (cfg.base_conc != null && cfg.peak_conc != null)
        parts.push('并发 ' + cfg.base_conc + ' → ' + cfg.peak_conc)
      duration('每轮', cfg.burst_s)
      if (typeof cfg.cycles === 'number') parts.push(cfg.cycles + ' 轮')
      break
    case 'soak':
      duration('稳态', cfg.steady_s)
      duration('采样间隔', cfg.sample_interval_s)
      break
    case 'open_loop_rps':
      if (Array.isArray(cfg.target_rps) && cfg.target_rps.length)
        parts.push('目标 ' + cfg.target_rps.join(' / ') + ' RPS')
      duration('稳态', cfg.steady_s)
      break
    case 'mixed_workload':
      for (const size of ['1k', '70k', '300k']) {
        const ratio = cfg['ratio_' + size]
        if (typeof ratio === 'number') parts.push(size.toUpperCase() + ' ' + percent(ratio))
      }
      duration('稳态', cfg.steady_s)
  }
  return parts.join(' · ')
}
