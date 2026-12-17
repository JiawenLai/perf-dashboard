/**
 * Pure client-side calculator for ACG dual-layer Envoy 16 microsecond timestamps
 * (Outer 8 + Inner 8), mirroring acg-gateway-lifecycle.html without DB redundancy.
 */

export type AcgNodeId =
  | 'O0'
  | 'OBF'
  | 'OBL'
  | 'OLF'
  | 'OLL'
  | 'O1'
  | 'I0'
  | 'IBF'
  | 'IBL'
  | 'ILF'
  | 'ILL'
  | 'I1'
  | 'I2'
  | 'I3'
  | 'O2'
  | 'O3'

export type BodyMode = 'buffering' | 'streaming' | 'single_chunk' | 'unknown'

export interface AcgNodeMeta {
  id: AcgNodeId
  layer: 'outer' | 'inner'
  dir: 'req' | 'resp'
  approx: boolean
  header: string
  shortLabel: string
  stage: string
  desc: string
  formulas: string[]
}

export const ACG_NODE_META: AcgNodeMeta[] = [
  {
    id: 'O0',
    layer: 'outer',
    dir: 'req',
    approx: false,
    header: 'x-acg-outer-request-header-time-us',
    shortLabel: '外层收请求头',
    stage: '外层 · 请求入口',
    desc: '外层 Envoy 收到压测客户端请求头的时刻，是整个 ACG 网关侧生命周期的起点。',
    formulas: ['O3 - O0（外层网关总耗时）', 'O1 - O0（外层请求侧 Header）', 'I1 - O0（请求过 ACG→Mock）'],
  },
  {
    id: 'OBF',
    layer: 'outer',
    dir: 'req',
    approx: false,
    header: 'x-acg-outer-request-body-first-chunk-time-us',
    shortLabel: '外层首插件·首Chunk',
    stage: '外层 · 首个插件',
    desc: '外层首个插件收到第一个非空请求体 chunk 的时刻。',
    formulas: ['OBL - OBF（首插件收完整 Body）', 'OLF - OBF（首 Chunk 穿透插件链）'],
  },
  {
    id: 'OBL',
    layer: 'outer',
    dir: 'req',
    approx: false,
    header: 'x-acg-outer-request-body-last-chunk-time-us',
    shortLabel: '外层首插件·尾Chunk',
    stage: '外层 · 首个插件',
    desc: '外层首个插件收到最后一个请求体 chunk 的时刻；与 OBF 接近说明是单 chunk 小包。',
    formulas: ['OBL - OBF（首插件 Body 跨度）', 'OLL - OBL（尾 Chunk 穿透插件链）', 'OLF - OBL（缓冲判定）'],
  },
  {
    id: 'OLF',
    layer: 'outer',
    dir: 'req',
    approx: false,
    header: 'x-acg-outer-request-body-first-chunk-at-last-plugin-time-us',
    shortLabel: '外层末插件·首Chunk',
    stage: '外层 · 最后插件',
    desc: '外层最后一个插件收到第一个请求体 chunk 的时刻；流式模式早于 OBL，整包缓冲模式晚于 OBL。',
    formulas: ['OLF - OBF（首 Chunk 穿透插件链）', 'OLF - OBL（流式 vs 缓冲金标准）'],
  },
  {
    id: 'OLL',
    layer: 'outer',
    dir: 'req',
    approx: false,
    header: 'x-acg-outer-request-body-last-chunk-at-last-plugin-time-us',
    shortLabel: '外层末插件·尾Chunk',
    stage: '外层 · 最后插件',
    desc: '外层最后一个插件收到最后一个请求体 chunk 的时刻，标志外层请求体插件链处理收尾。',
    formulas: ['OLL - OBL（尾 Chunk 穿透插件链）', 'OLL - OLF（末插件 Body 跨度）'],
  },
  {
    id: 'O1',
    layer: 'outer',
    dir: 'req',
    approx: false,
    header: 'x-acg-outer-upstream-send-time-us',
    shortLabel: '外层发往内层',
    stage: '外层 · 上游出口 (Router)',
    desc: '外层向上游（内层 Envoy）发送请求头的时刻；流式透传可早于 OBL/OLL，整包缓冲在放行后触发。',
    formulas: ['O1 - O0（外层请求侧 Header）', 'I0 - O1（外→内单向传输）', '(O2 - O1) - (I3 - I0)（无偏移往返）'],
  },
  {
    id: 'I0',
    layer: 'inner',
    dir: 'req',
    approx: false,
    header: 'x-acg-inner-request-header-time-us',
    shortLabel: '内层收请求头',
    stage: '内层 · 请求入口',
    desc: '内层 Envoy 收到外层转来的请求头的时刻，是内层网关侧生命周期起点。',
    formulas: ['I0 - O1（外→内单向传输）', 'I3 - I0（内层网关总耗时）', 'I1 - I0（内层请求侧 Header）'],
  },
  {
    id: 'IBF',
    layer: 'inner',
    dir: 'req',
    approx: false,
    header: 'x-acg-inner-request-body-first-chunk-time-us',
    shortLabel: '内层首插件·首Chunk',
    stage: '内层 · 首个插件',
    desc: '内层首个插件收到第一个非空请求体 chunk 的时刻。',
    formulas: ['IBL - IBF（内层首插件收 Body）', 'ILF - IBF（首 Chunk 穿透内层插件链）'],
  },
  {
    id: 'IBL',
    layer: 'inner',
    dir: 'req',
    approx: false,
    header: 'x-acg-inner-request-body-last-chunk-time-us',
    shortLabel: '内层首插件·尾Chunk',
    stage: '内层 · 首个插件',
    desc: '内层首个插件收到最后一个请求体 chunk 的时刻。',
    formulas: ['IBL - IBF（内层 Body 跨度）', 'ILL - IBL（尾 Chunk 穿透内层）', 'ILF - IBL（内层缓冲判定）'],
  },
  {
    id: 'ILF',
    layer: 'inner',
    dir: 'req',
    approx: false,
    header: 'x-acg-inner-request-body-first-chunk-at-last-plugin-time-us',
    shortLabel: '内层末插件·首Chunk',
    stage: '内层 · 最后插件',
    desc: '内层最后一个插件收到第一个请求体 chunk 的时刻。',
    formulas: ['ILF - IBF（首 Chunk 穿透内层）', 'ILF - IBL（内层流式 vs 缓冲判定）'],
  },
  {
    id: 'ILL',
    layer: 'inner',
    dir: 'req',
    approx: false,
    header: 'x-acg-inner-request-body-last-chunk-at-last-plugin-time-us',
    shortLabel: '内层末插件·尾Chunk',
    stage: '内层 · 最后插件',
    desc: '内层最后一个插件收到最后一个请求体 chunk 的时刻，标志内层请求体插件链处理收尾。',
    formulas: ['ILL - IBL（尾 Chunk 穿透内层）', 'ILL - ILF（内层末插件 Body 跨度）'],
  },
  {
    id: 'I1',
    layer: 'inner',
    dir: 'req',
    approx: false,
    header: 'x-acg-inner-upstream-send-time-us',
    shortLabel: '内层发往 Mock/LLM',
    stage: '内层 · 上游出口 (Router)',
    desc: '内层向上游（压测为 Mock，生产为 LLM）发送请求头的时刻。',
    formulas: ['I1 - O0（请求过 ACG→Mock）', 'I1 - I0（内层请求侧 Header）', 'I2 - I1（Mock 上游首响）'],
  },
  {
    id: 'I2',
    layer: 'inner',
    dir: 'resp',
    approx: true,
    header: 'x-acg-inner-upstream-first-chunk-time-us',
    shortLabel: '内层收 Mock 首响',
    stage: '内层 · 上游响应入口（Header 近似）',
    desc: '内层收到上游首响；因普通响应头须先于首 Chunk 发出，Header 使用响应头处理阶段时间近似。',
    formulas: ['I2 - I1（Mock 首响头耗时）', 'I3 - I2（内层响应侧处理）', 'O3 - I2（响应过 ACG→Perf）'],
  },
  {
    id: 'I3',
    layer: 'inner',
    dir: 'resp',
    approx: true,
    header: 'x-acg-inner-downstream-first-chunk-time-us',
    shortLabel: '内层发回外层',
    stage: '内层 · 下游响应出口（Header 近似）',
    desc: '内层准备把首响发回外层的时刻（Header 使用响应头阶段时间近似）。',
    formulas: ['I3 - I2（内层响应处理）', 'I3 - I0（内层网关总耗时）', 'O2 - I3（内→外跨层传输）'],
  },
  {
    id: 'O2',
    layer: 'outer',
    dir: 'resp',
    approx: true,
    header: 'x-acg-outer-upstream-first-chunk-time-us',
    shortLabel: '外层收内层首响',
    stage: '外层 · 上游响应入口（Header 近似）',
    desc: '外层收到内层返回首响的时刻（Header 使用响应头阶段时间近似）。',
    formulas: ['O2 - I3（内→外跨层传输）', 'O3 - O2（外层响应侧处理）', '(O2 - O1) - (I3 - I0)（无偏移往返）'],
  },
  {
    id: 'O3',
    layer: 'outer',
    dir: 'resp',
    approx: true,
    header: 'x-acg-outer-downstream-first-chunk-time-us',
    shortLabel: '外层发给 Perf',
    stage: '外层 · 下游响应出口（Header 近似）',
    desc: '外层准备把首响发给压测客户端（Perf）的时刻（Header 使用响应头阶段时间近似）。',
    formulas: ['O3 - I2（响应过 ACG→Perf）', 'O3 - O2（外层响应处理）', 'O3 - O0（外层网关总耗时）'],
  },
]

export const ACG_NODE_MAP: Record<AcgNodeId, AcgNodeMeta> = Object.fromEntries(
  ACG_NODE_META.map((n) => [n.id, n]),
) as Record<AcgNodeId, AcgNodeMeta>

export interface AcgFormulaResult {
  key: string
  label: string
  expr: string
  valueUs: number | null
  layer: 'outer' | 'inner' | 'cross' | 'mock' | 'client'
  nodes: AcgNodeId[]
  note: string
}

export interface AcgLifecycleAnalysis {
  hasAcg: boolean
  relUs: Partial<Record<AcgNodeId, number>>
  outerBodyMode: BodyMode
  innerBodyMode: BodyMode
  headerEarlyForward: boolean
  hasClockSkew: boolean
  gatewayTotalUs: number | null
  outerSelfUs: number | null
  outerBodyRecvUs: number | null
  innerSelfUs: number | null
  crossLayerRttUs: number | null
  mockHeaderUs: number | null
  sseGapUs: number | null
  clientNetUs: number | null
  formulas: AcgFormulaResult[]
}

const ALL_KEYS: AcgNodeId[] = [
  'O0',
  'OBF',
  'OBL',
  'OLF',
  'OLL',
  'O1',
  'I0',
  'IBF',
  'IBL',
  'ILF',
  'ILL',
  'I1',
  'I2',
  'I3',
  'O2',
  'O3',
]

function diffBig(map: Partial<Record<AcgNodeId, bigint>>, a: AcgNodeId, b: AcgNodeId): number | null {
  const va = map[a]
  const vb = map[b]
  if (va === undefined || vb === undefined) return null
  return Number(va - vb)
}

function detectLayerBodyMode(
  bf: number | null,
  bl: number | null,
  lf: number | null,
  ll: number | null,
): BodyMode {
  if (bf === null || bl === null || lf === null) return 'unknown'
  if (Math.abs(bl - bf) <= 50 && (ll === null || Math.abs(ll - lf) <= 50)) {
    return 'single_chunk'
  }
  return lf >= bl ? 'buffering' : 'streaming'
}

export function formatUs(us: number | null | undefined): string {
  if (us === null || us === undefined || Number.isNaN(us)) return '—'
  const sign = us < 0 ? '-' : ''
  const abs = Math.abs(us)
  if (abs < 1000) return `${sign}${Math.round(abs)} µs`
  return `${sign}${(abs / 1000).toFixed(2)} ms`
}

export function formatRelUs(us: number | null | undefined): string {
  if (us === null || us === undefined || Number.isNaN(us)) return '缺失'
  const prefix = us >= 0 ? '+' : '-'
  const abs = Math.abs(us)
  if (abs < 1000) return `${prefix}${Math.round(abs)} µs`
  return `${prefix}${(abs / 1000).toFixed(2)} ms`
}

export function analyzeAcgLifecycle(
  acgUs: Record<string, number | null> | null | undefined,
  clientUs?: { ttfb?: number | null; ttft?: number | null; e2el?: number | null },
): AcgLifecycleAnalysis {
  const bigMap: Partial<Record<AcgNodeId, bigint>> = {}
  if (acgUs) {
    for (const k of ALL_KEYS) {
      const raw = acgUs[k]
      if (raw !== null && raw !== undefined && Number.isFinite(raw)) {
        bigMap[k] = BigInt(Math.trunc(raw))
      }
    }
  }

  const presentVals = Object.values(bigMap)
  const hasAcg = presentVals.length > 0
  const base =
    bigMap.O0 !== undefined
      ? bigMap.O0
      : presentVals.reduce((min, v) => (v < min ? v : min), presentVals[0] ?? 0n)

  const relUs: Partial<Record<AcgNodeId, number>> = {}
  if (hasAcg) {
    for (const k of ALL_KEYS) {
      const v = bigMap[k]
      if (v !== undefined) relUs[k] = Number(v - base)
    }
  }

  const gatewayTotalUs = diffBig(bigMap, 'O3', 'O0')
  const o1o0 = diffBig(bigMap, 'O1', 'O0')
  const o3o2 = diffBig(bigMap, 'O3', 'O2')
  const outerSelfUs = o1o0 !== null && o3o2 !== null ? o1o0 + o3o2 : null
  const outerBodyRecvUs = diffBig(bigMap, 'OBL', 'OBF')
  const outerPluginFirstUs = diffBig(bigMap, 'OLF', 'OBF')
  const outerPluginLastUs = diffBig(bigMap, 'OLL', 'OBL')
  const outerBufferDeltaUs = diffBig(bigMap, 'OLF', 'OBL')

  const innerTotalUs = diffBig(bigMap, 'I3', 'I0')
  const i1i0 = diffBig(bigMap, 'I1', 'I0')
  const i3i2 = diffBig(bigMap, 'I3', 'I2')
  const innerSelfUs = i1i0 !== null && i3i2 !== null ? i1i0 + i3i2 : null
  const innerBodyRecvUs = diffBig(bigMap, 'IBL', 'IBF')
  const innerPluginLastUs = diffBig(bigMap, 'ILL', 'IBL')
  const innerBufferDeltaUs = diffBig(bigMap, 'ILF', 'IBL')

  const o2o1 = diffBig(bigMap, 'O2', 'O1')
  const crossLayerRttUs = o2o1 !== null && innerTotalUs !== null ? o2o1 - innerTotalUs : null
  const hopReqRaw = diffBig(bigMap, 'I0', 'O1')
  const hopRespRaw = diffBig(bigMap, 'O2', 'I3')
  const mockHeaderUs = diffBig(bigMap, 'I2', 'I1')

  const ttfbUs = clientUs?.ttfb ?? null
  const ttftUs = clientUs?.ttft ?? null
  const sseGapUs = ttfbUs !== null && ttftUs !== null ? Math.max(0, ttftUs - ttfbUs) : null
  const clientNetUs =
    ttfbUs !== null && gatewayTotalUs !== null ? Math.max(0, ttfbUs - gatewayTotalUs) : null

  const outerBodyMode = detectLayerBodyMode(
    relUs.OBF ?? null,
    relUs.OBL ?? null,
    relUs.OLF ?? null,
    relUs.OLL ?? null,
  )
  const innerBodyMode = detectLayerBodyMode(
    relUs.IBF ?? null,
    relUs.IBL ?? null,
    relUs.ILF ?? null,
    relUs.ILL ?? null,
  )
  const headerEarlyForward =
    relUs.O1 !== undefined && relUs.OBL !== undefined ? relUs.O1 < relUs.OBL : false
  const hasClockSkew =
    (hopReqRaw !== null && hopReqRaw < 0) || (hopRespRaw !== null && hopRespRaw < 0)

  const reqToMockUs = diffBig(bigMap, 'I1', 'O0')
  const respToPerfUs = diffBig(bigMap, 'O3', 'I2')
  const formulas: AcgFormulaResult[] = [
    {
      key: 'req_to_mock',
      label: '请求经过 ACG → Mock',
      expr: 'I1 - O0',
      valueUs: reqToMockUs,
      layer: 'outer',
      nodes: ['O0', 'I1'],
      note: '外层收请求头到内层发往 Mock 的请求侧网关耗时',
    },
    {
      key: 'resp_to_perf',
      label: '响应经过 ACG → Perf',
      expr: 'O3 - I2',
      valueUs: respToPerfUs,
      layer: 'cross',
      nodes: ['I2', 'O3'],
      note: '内层收 Mock 首响到外层发给 Perf 的响应侧网关耗时',
    },
    {
      key: 'gateway_total',
      label: '外层网关总耗时',
      expr: 'O3 - O0',
      valueUs: gatewayTotalUs,
      layer: 'outer',
      nodes: ['O0', 'O3'],
      note: '网关视角总首响耗时（含内层 + Mock）',
    },
    {
      key: 'outer_self',
      label: '外层自身纯开销',
      expr: '(O1 - O0) + (O3 - O2)',
      valueUs: outerSelfUs,
      layer: 'outer',
      nodes: ['O0', 'O1', 'O2', 'O3'],
      note: '外层请求 + 响应自身耗时（同层免疫时钟偏移）',
    },
    {
      key: 'inner_self',
      label: '内层自身纯开销',
      expr: '(I1 - I0) + (I3 - I2)',
      valueUs: innerSelfUs,
      layer: 'inner',
      nodes: ['I0', 'I1', 'I2', 'I3'],
      note: `内层收 Body: ${formatUs(innerBodyRecvUs)} · 尾包穿透: ${formatUs(innerPluginLastUs)}`,
    },
    {
      key: 'mock_header',
      label: 'Mock 上游首响头',
      expr: 'I2 - I1',
      valueUs: mockHeaderUs,
      layer: 'mock',
      nodes: ['I1', 'I2'],
      note: '内层→Mock RTT + Mock 返回 200 响应头',
    },
    {
      key: 'cross_layer_rtt',
      label: '外↔内跨层往返（无偏移）',
      expr: '(O2 - O1) - (I3 - I0)',
      valueUs: crossLayerRttUs,
      layer: 'cross',
      nodes: ['O1', 'I0', 'I3', 'O2'],
      note: hasClockSkew
        ? '已自动抵消跨节点时钟偏移 Δ'
        : `请求单向 ${formatUs(hopReqRaw)} / 响应单向 ${formatUs(hopRespRaw)}`,
    },
    {
      key: 'outer_body_recv',
      label: '外层首插件收完 Body',
      expr: 'OBL - OBF',
      valueUs: outerBodyRecvUs,
      layer: 'outer',
      nodes: ['OBF', 'OBL'],
      note: '反映 70K/300K 大请求体上传与流控跨度',
    },
    {
      key: 'outer_plugin',
      label: '外层插件链尾包穿透',
      expr: 'OLL - OBL',
      valueUs: outerPluginLastUs,
      layer: 'outer',
      nodes: ['OBL', 'OLL'],
      note: `首包穿透 OLF-OBF: ${formatUs(outerPluginFirstUs)}`,
    },
    {
      key: 'outer_buffer',
      label: '外层缓冲判定',
      expr: 'OLF - OBL',
      valueUs: outerBufferDeltaUs,
      layer: 'outer',
      nodes: ['OBL', 'OLF'],
      note: '≥0 表示整包缓冲；<0 表示流式透传',
    },
    {
      key: 'inner_buffer',
      label: '内层缓冲判定',
      expr: 'ILF - IBL',
      valueUs: innerBufferDeltaUs,
      layer: 'inner',
      nodes: ['IBL', 'ILF'],
      note: '≥0 表示内层整包缓冲；<0 表示流式透传',
    },
    {
      key: 'sse_gap',
      label: 'SSE 首字等待差',
      expr: 'TTFT - TTFB',
      valueUs: sseGapUs,
      layer: 'client',
      nodes: ['O0', 'O3'],
      note: `客户端网络开销约 ${formatUs(clientNetUs)}`,
    },
  ]

  return {
    hasAcg,
    relUs,
    outerBodyMode,
    innerBodyMode,
    headerEarlyForward,
    hasClockSkew,
    gatewayTotalUs,
    outerSelfUs,
    outerBodyRecvUs,
    innerSelfUs,
    crossLayerRttUs,
    mockHeaderUs,
    sseGapUs,
    clientNetUs,
    formulas,
  }
}

export function formatBodyModeLabel(mode: BodyMode): string {
  if (mode === 'buffering') return '整包缓冲'
  if (mode === 'streaming') return '流式透传'
  if (mode === 'single_chunk') return '单 Chunk'
  return '未知'
}
