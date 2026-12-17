<script setup lang="ts">
import { computed, shallowRef, useId, watch } from 'vue'
import { NButton, NRadioButton, NRadioGroup, NTag, useMessage } from 'naive-ui'
import { Check, Copy, X } from 'lucide-vue-next'
import type { RequestTraceItem } from '@/modules/analytics/types/analytics'
import {
  ACG_NODE_MAP,
  ACG_NODE_META,
  type AcgFormulaResult,
  type AcgLifecycleAnalysis,
  type AcgNodeId,
  type BodyMode,
  formatRelUs,
  formatUs,
} from '@/modules/analytics/utils/acgLifecycle'

const { trace, analysis } = defineProps<{
  trace: RequestTraceItem
  analysis: AcgLifecycleAnalysis
}>()

const message = useMessage()
const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '')

type ViewMode = 'both' | 'arch' | 'timeline' | 'table'
type TableFilter = 'all' | 'outer' | 'inner' | 'approx'

const viewMode = shallowRef<ViewMode>('both')
const tableFilter = shallowRef<TableFilter>('all')
const selectedNodeId = shallowRef<AcgNodeId>('O0')
const highlightedFormulaKey = shallowRef<string | null>(null)
const copiedHeader = shallowRef<string | null>(null)

// Reset formula highlight when switching to another request
watch(
  () => trace.req_id,
  () => {
    highlightedFormulaKey.value = null
    selectedNodeId.value = 'O0'
  },
)

const activeFormula = computed<AcgFormulaResult | null>(() => {
  if (!highlightedFormulaKey.value) return null
  return analysis.formulas.find((f) => f.key === highlightedFormulaKey.value) ?? null
})

const highlightNodeSet = computed<Set<AcgNodeId> | null>(() => {
  if (!activeFormula.value || activeFormula.value.nodes.length === 0) return null
  return new Set(activeFormula.value.nodes)
})

const selectedNodeMeta = computed(() => ACG_NODE_MAP[selectedNodeId.value])

function selectNode(id: AcgNodeId) {
  selectedNodeId.value = id
  highlightedFormulaKey.value = null
}

function toggleFormula(f: AcgFormulaResult) {
  if (highlightedFormulaKey.value === f.key) {
    highlightedFormulaKey.value = null
    return
  }
  highlightedFormulaKey.value = f.key
  if (f.nodes.length > 0) {
    selectedNodeId.value = f.nodes[0]
  }
}

function clearHighlight() {
  highlightedFormulaKey.value = null
}

function isDimmed(id: AcgNodeId): boolean {
  return highlightNodeSet.value !== null && !highlightNodeSet.value.has(id)
}

function nodeColor(id: AcgNodeId): string {
  const n = ACG_NODE_MAP[id]
  if (n.approx) return 'var(--accent-amber)'
  return n.layer === 'outer' ? 'var(--accent-cobalt)' : 'var(--accent-teal)'
}

function diffRel(a: AcgNodeId, b: AcgNodeId): number | null {
  const va = analysis.relUs[a]
  const vb = analysis.relUs[b]
  if (va === undefined || vb === undefined) return null
  return va - vb
}

function formulaColor(f: AcgFormulaResult): string {
  if (f.valueUs !== null && f.valueUs < 0 && f.key !== 'outer_buffer' && f.key !== 'inner_buffer') {
    return 'var(--status-fail)'
  }
  if (f.layer === 'inner') return 'var(--accent-teal)'
  if (f.layer === 'mock') return 'var(--status-pass)'
  if (f.layer === 'cross') return 'var(--accent-amber)'
  return 'var(--accent-cobalt)'
}

async function copyHeader(header: string) {
  try {
    await navigator.clipboard.writeText(header)
    copiedHeader.value = header
    message.success(`已复制：${header}`, { duration: 1800 })
    window.setTimeout(() => {
      if (copiedHeader.value === header) copiedHeader.value = null
    }, 1600)
  } catch {
    message.warning('剪贴板不可用，请手动复制', { duration: 1800 })
  }
}

// ---------- U-Shape Architecture Geometry ----------
const NODE_POSITIONS: Record<AcgNodeId, { x: number; y: number; w: number; h: number }> = {
  O0: { x: 174, y: 112, w: 76, h: 36 },
  OBF: { x: 259, y: 198, w: 78, h: 34 },
  OBL: { x: 259, y: 266, w: 78, h: 34 },
  OLF: { x: 409, y: 198, w: 78, h: 34 },
  OLL: { x: 409, y: 266, w: 78, h: 34 },
  O1: { x: 492, y: 112, w: 76, h: 36 },
  I0: { x: 628, y: 112, w: 76, h: 36 },
  IBF: { x: 707, y: 198, w: 78, h: 34 },
  IBL: { x: 707, y: 266, w: 78, h: 34 },
  ILF: { x: 857, y: 198, w: 78, h: 34 },
  ILL: { x: 857, y: 266, w: 78, h: 34 },
  I1: { x: 946, y: 112, w: 76, h: 36 },
  I2: { x: 946, y: 398, w: 76, h: 36 },
  I3: { x: 628, y: 398, w: 76, h: 36 },
  O2: { x: 492, y: 398, w: 76, h: 36 },
  O3: { x: 174, y: 398, w: 76, h: 36 },
}

const layerModes = computed<Array<{
  key: 'outer' | 'inner'
  offsetX: number
  color: string
  markerId: string
  mode: BodyMode
}>>(() => [
  {
    key: 'outer',
    offsetX: 0,
    color: 'var(--accent-cobalt)',
    markerId: `arr-outer-${uid}`,
    mode: analysis.outerBodyMode,
  },
  {
    key: 'inner',
    offsetX: 448,
    color: 'var(--accent-teal)',
    markerId: `arr-inner-${uid}`,
    mode: analysis.innerBodyMode,
  },
])

const hopReqUs = computed(() => diffRel('I0', 'O1'))
const hopRespUs = computed(() => diffRel('O2', 'I3'))
const mockUs = computed(() => diffRel('I2', 'I1'))
const innerRespUs = computed(() => diffRel('I3', 'I2'))
const outerRespUs = computed(() => diffRel('O3', 'O2'))

// ---------- 5-Lane Timeline Waterfall Geometry ----------
const TL_W = 1120
const TL_PAD_L = 152
const TL_PAD_R = 36
const TL_PLOT_W = TL_W - TL_PAD_L - TL_PAD_R

const timelineBounds = computed(() => {
  const vals = Object.values(analysis.relUs).filter(
    (v): v is number => typeof v === 'number' && !Number.isNaN(v),
  )
  const minUs = Math.min(0, ...vals)
  const maxUs = Math.max(1000, ...vals)
  return { minUs, maxUs, span: Math.max(1, maxUs - minUs) }
})

function toTimelineX(us: number): number {
  const { minUs, span } = timelineBounds.value
  return TL_PAD_L + ((us - minUs) / span) * TL_PLOT_W
}

const timelineTicks = computed(() => {
  const { minUs, span } = timelineBounds.value
  return Array.from({ length: 6 }, (_, i) => {
    const val = minUs + (span * i) / 5
    return { val, x: toTimelineX(val) }
  })
})

const TIMELINE_LANES = [
  { y: 50, h: 44, label: '外层 Header & 响应', sub: 'O0 → O1 / O2 → O3', color: 'var(--accent-cobalt)' },
  { y: 106, h: 46, label: '外层 Body 插件链', sub: 'OBF..OBL / OLF..OLL', color: 'var(--accent-cobalt)' },
  { y: 164, h: 44, label: '内层 Header & 响应', sub: 'I0 → I1 / I2 → I3', color: 'var(--accent-teal)' },
  { y: 220, h: 46, label: '内层 Body 插件链', sub: 'IBF..IBL / ILF..ILL', color: 'var(--accent-teal)' },
  { y: 278, h: 40, label: 'Mock (LLM) 上游', sub: 'I1 → I2 上游首响', color: 'var(--status-pass)' },
] as const

interface SpanBar {
  key: string
  x: number
  y: number
  w: number
  h: number
  color: string
  opacity: number
  dashed: boolean
  label: string
}

function makeBar(
  key: string,
  a: AcgNodeId,
  b: AcgNodeId,
  y: number,
  h: number,
  color: string,
  label: string,
  opacity = 0.24,
  dashed = false,
): SpanBar | null {
  const va = analysis.relUs[a]
  const vb = analysis.relUs[b]
  if (va === undefined || vb === undefined) return null
  const x1 = toTimelineX(Math.min(va, vb))
  const x2 = toTimelineX(Math.max(va, vb))
  return {
    key,
    x: x1,
    y,
    w: Math.max(4, x2 - x1),
    h,
    color,
    opacity,
    dashed,
    label,
  }
}

const timelineBars = computed<SpanBar[]>(() =>
  [
    makeBar('o-req', 'O0', 'O1', 62, 20, 'var(--accent-cobalt)', `O1-O0 ${formatUs(diffRel('O1', 'O0'))}`, 0.22),
    makeBar('o-wait', 'O1', 'O2', 67, 10, 'var(--accent-cobalt)', '', 0.08, true),
    makeBar('o-resp', 'O2', 'O3', 62, 20, 'var(--accent-amber)', `O3-O2 ${formatUs(diffRel('O3', 'O2'))}`, 0.25),
    makeBar('o-bf', 'OBF', 'OBL', 113, 14, 'var(--accent-cobalt)', '首插件 OBF→OBL', 0.24),
    makeBar('o-lf', 'OLF', 'OLL', 133, 14, 'var(--accent-cobalt)', '末插件 OLF→OLL', 0.15, true),
    makeBar('i-req', 'I0', 'I1', 176, 20, 'var(--accent-teal)', `I1-I0 ${formatUs(diffRel('I1', 'I0'))}`, 0.22),
    makeBar('i-wait', 'I1', 'I2', 181, 10, 'var(--accent-teal)', '', 0.08, true),
    makeBar('i-resp', 'I2', 'I3', 176, 20, 'var(--accent-amber)', `I3-I2 ${formatUs(diffRel('I3', 'I2'))}`, 0.25),
    makeBar('i-bf', 'IBF', 'IBL', 227, 14, 'var(--accent-teal)', '首插件 IBF→IBL', 0.24),
    makeBar('i-lf', 'ILF', 'ILL', 247, 14, 'var(--accent-teal)', '末插件 ILF→ILL', 0.15, true),
    makeBar('mock', 'I1', 'I2', 289, 18, 'var(--status-pass)', `Mock 首响 ${formatUs(diffRel('I2', 'I1'))}`, 0.22),
  ].filter((x): x is SpanBar => x !== null),
)

interface PinItem {
  id: AcgNodeId
  x: number
  lx: number
  y: number
  ly: number
  labelDir: -1 | 1
  color: string
  needLeader: boolean
}

function buildPinRow(ids: AcgNodeId[], y: number, labelDir: -1 | 1): PinItem[] {
  const minGap = 34
  const minX = TL_PAD_L
  const maxX = TL_W - TL_PAD_R + 4
  const sorted = ids
    .filter((id) => analysis.relUs[id] !== undefined)
    .map((id) => {
      const x = toTimelineX(analysis.relUs[id]!)
      return { id, x, lx: x }
    })
    .sort((a, b) => a.x - b.x)

  for (let i = 1; i < sorted.length; i++) {
    if (sorted[i].lx - sorted[i - 1].lx < minGap) {
      sorted[i].lx = sorted[i - 1].lx + minGap
    }
  }
  if (sorted.length > 0 && sorted[sorted.length - 1].lx > maxX) {
    sorted[sorted.length - 1].lx = maxX
    for (let i = sorted.length - 2; i >= 0; i--) {
      if (sorted[i + 1].lx - sorted[i].lx < minGap) {
        sorted[i].lx = sorted[i + 1].lx - minGap
      }
    }
  }
  for (const item of sorted) {
    if (item.lx < minX) item.lx = minX
  }

  const ly = labelDir < 0 ? y - 11 : y + 19
  return sorted.map((it) => ({
    ...it,
    y,
    ly,
    labelDir,
    color: nodeColor(it.id),
    needLeader: Math.abs(it.lx - it.x) > 4,
  }))
}

const timelinePins = computed<PinItem[]>(() => [
  ...buildPinRow(['O0', 'O2'], 72, -1),
  ...buildPinRow(['O1', 'O3'], 72, 1),
  ...buildPinRow(['OBF', 'OBL'], 120, -1),
  ...buildPinRow(['OLF', 'OLL'], 140, 1),
  ...buildPinRow(['I0', 'I2'], 186, -1),
  ...buildPinRow(['I1', 'I3'], 186, 1),
  ...buildPinRow(['IBF', 'IBL'], 234, -1),
  ...buildPinRow(['ILF', 'ILL'], 254, 1),
])

// Visible formula cards (hide null SSE gap if absent)
const visibleFormulas = computed(() =>
  analysis.formulas.filter((f) => f.key !== 'sse_gap' || f.valueUs !== null),
)

// Filtered 16-node reference table
const filteredNodeRows = computed(() =>
  ACG_NODE_META.filter((n) => {
    if (tableFilter.value === 'outer') return n.layer === 'outer'
    if (tableFilter.value === 'inner') return n.layer === 'inner'
    if (tableFilter.value === 'approx') return n.approx
    return true
  }),
)
</script>

<template>
  <div class="space-y-3">
    <!-- Toolbar: View Switcher + Legend -->
    <div class="flex flex-wrap items-center justify-between gap-2">
      <NRadioGroup v-model:value="viewMode" size="small" name="acg-lifecycle-view">
        <NRadioButton value="both">全景联动</NRadioButton>
        <NRadioButton value="arch">U 型架构图</NRadioButton>
        <NRadioButton value="timeline">5 泳道时间轴</NRadioButton>
        <NRadioButton value="table">16 点对照表</NRadioButton>
      </NRadioGroup>

      <div class="flex flex-wrap items-center gap-3 text-[11px] text-[var(--ink-muted)]">
        <span class="inline-flex items-center gap-1.5">
          <span class="inline-block h-2.5 w-2.5 rounded-[2px]" style="background: var(--accent-cobalt)" />
          外层 Outer (8)
        </span>
        <span class="inline-flex items-center gap-1.5">
          <span class="inline-block h-2.5 w-2.5 rounded-[2px]" style="background: var(--accent-teal)" />
          内层 Inner (8)
        </span>
        <span class="inline-flex items-center gap-1.5">
          <span class="inline-block h-2.5 w-2.5 rounded-[2px]" style="background: var(--status-pass)" />
          Mock 上游
        </span>
        <span class="inline-flex items-center gap-1.5">
          <span
            class="inline-block h-2.5 w-2.5 rounded-[2px] border border-dashed"
            style="border-color: var(--accent-amber); background: var(--accent-amber-soft)"
          />
          响应头近似 (O2/O3/I2/I3)
        </span>
      </div>
    </div>

    <!-- Active Formula Highlight Banner -->
    <div
      v-if="activeFormula"
      class="flex flex-wrap items-center justify-between gap-2 rounded-[var(--r-sm)] border border-[var(--accent-cobalt)]/35 bg-[var(--accent-cobalt-soft)] px-3 py-1.5 text-[11.5px]"
    >
      <div class="flex flex-wrap items-center gap-2">
        <span class="font-semibold text-[var(--accent-cobalt)]">
          已高亮公式：{{ activeFormula.label }}
        </span>
        <span class="font-mono-num font-bold text-[var(--ink-primary)]">
          {{ activeFormula.expr }} = {{ formatUs(activeFormula.valueUs) }}
        </span>
        <span class="font-mono-num text-[11px] text-[var(--ink-secondary)]">
          涉及节点：{{ activeFormula.nodes.join(' · ') }}
        </span>
      </div>
      <NButton size="tiny" quaternary @click="clearHighlight">
        <template #icon>
          <X class="h-3 w-3" />
        </template>
        取消高亮
      </NButton>
    </div>

    <!-- 1. U-Shape Dual-Layer Gateway Architecture SVG -->
    <div
      v-if="viewMode === 'both' || viewMode === 'arch'"
      class="overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-canvas)]"
    >
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2">
        <span class="text-[11.5px] font-semibold text-[var(--ink-primary)]">
          双层网关请求生命周期流向（U 型往返 · 点击任意 16 节点查看响应头与偏移）
        </span>
        <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
          当前节点：{{ selectedNodeMeta.id }}（{{ selectedNodeMeta.shortLabel }} · {{ formatRelUs(analysis.relUs[selectedNodeMeta.id]) }}）
        </span>
      </div>

      <div class="overflow-x-auto p-2">
        <svg
          viewBox="0 0 1120 458"
          class="block h-auto w-full min-w-[760px] select-none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <marker
              :id="`arr-outer-${uid}`"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--accent-cobalt)" />
            </marker>
            <marker
              :id="`arr-inner-${uid}`"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--accent-teal)" />
            </marker>
            <marker
              :id="`arr-approx-${uid}`"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--accent-amber)" />
            </marker>
            <marker
              :id="`arr-mock-${uid}`"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--status-pass)" />
            </marker>
            <marker
              :id="`arr-perf-${uid}`"
              viewBox="0 0 10 10"
              refX="8"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1.5 L 9 5 L 0 8.5 z" fill="var(--ink-secondary)" />
            </marker>
          </defs>

          <!-- Perf Column -->
          <rect
            x="10"
            y="12"
            width="86"
            height="434"
            rx="8"
            fill="var(--bg-subtle)"
            stroke="var(--border-strong)"
            stroke-width="1.2"
          />
          <text x="53" y="34" text-anchor="middle" font-size="12.5" font-weight="800" fill="var(--ink-primary)">
            Perf
          </text>
          <text x="53" y="49" text-anchor="middle" font-size="10" fill="var(--ink-muted)">
            {{ trace.nodes.loadgen ?? '发压端' }}
          </text>
          <rect
            x="20"
            y="94"
            width="66"
            height="36"
            rx="6"
            fill="var(--bg-surface)"
            stroke="var(--border-strong)"
          />
          <text x="53" y="110" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-primary)">
            发压请求
          </text>
          <text x="53" y="123" text-anchor="middle" font-size="9.5" fill="var(--ink-muted)">
            Header+Body
          </text>
          <rect
            x="20"
            y="376"
            width="66"
            height="44"
            rx="6"
            fill="var(--bg-surface)"
            stroke="var(--accent-amber)"
            stroke-opacity="0.6"
          />
          <text x="53" y="395" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-primary)">
            收响应
          </text>
          <text x="53" y="410" text-anchor="middle" font-size="9.5" font-family="var(--font-mono)" fill="var(--accent-amber)">
            {{ formatUs(trace.client_us.ttft) }}
          </text>

          <!-- Outer Envoy Container -->
          <rect
            x="132"
            y="12"
            width="408"
            height="434"
            rx="8"
            fill="var(--bg-surface)"
            stroke="var(--accent-cobalt)"
            stroke-opacity="0.45"
            stroke-width="1.4"
          />
          <rect
            x="132"
            y="12"
            width="408"
            height="34"
            rx="8"
            fill="var(--accent-cobalt-soft)"
          />
          <text x="336" y="34" text-anchor="middle" font-size="12.5" font-weight="800" fill="var(--accent-cobalt)">
            ACG 外层 Envoy · {{ trace.nodes.outer ?? 'outer' }}
          </text>

          <!-- Outer Plugin Boxes -->
          <rect
            x="212"
            y="146"
            width="94"
            height="152"
            rx="6"
            fill="var(--bg-subtle)"
            stroke="var(--accent-cobalt)"
            stroke-opacity="0.35"
            stroke-dasharray="4 3"
          />
          <text x="259" y="165" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-secondary)">
            首个插件
          </text>
          <rect
            x="362"
            y="146"
            width="94"
            height="152"
            rx="6"
            fill="var(--bg-subtle)"
            stroke="var(--accent-cobalt)"
            stroke-opacity="0.35"
            stroke-dasharray="4 3"
          />
          <text x="409" y="165" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-secondary)">
            最后插件
          </text>

          <!-- Inner Envoy Container -->
          <rect
            x="580"
            y="12"
            width="408"
            height="434"
            rx="8"
            fill="var(--bg-surface)"
            stroke="var(--accent-teal)"
            stroke-opacity="0.45"
            stroke-width="1.4"
          />
          <rect
            x="580"
            y="12"
            width="408"
            height="34"
            rx="8"
            fill="var(--accent-teal-soft)"
          />
          <text x="784" y="34" text-anchor="middle" font-size="12.5" font-weight="800" fill="var(--accent-teal)">
            ACG 内层 Envoy · {{ trace.nodes.inner ?? 'inner' }}
          </text>

          <!-- Inner Plugin Boxes -->
          <rect
            x="660"
            y="146"
            width="94"
            height="152"
            rx="6"
            fill="var(--bg-subtle)"
            stroke="var(--accent-teal)"
            stroke-opacity="0.35"
            stroke-dasharray="4 3"
          />
          <text x="707" y="165" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-secondary)">
            首个插件
          </text>
          <rect
            x="810"
            y="146"
            width="94"
            height="152"
            rx="6"
            fill="var(--bg-subtle)"
            stroke="var(--accent-teal)"
            stroke-opacity="0.35"
            stroke-dasharray="4 3"
          />
          <text x="857" y="165" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-secondary)">
            最后插件
          </text>

          <!-- Mock Column -->
          <rect
            x="1024"
            y="12"
            width="86"
            height="434"
            rx="8"
            fill="var(--status-pass-soft)"
            stroke="var(--status-pass)"
            stroke-opacity="0.45"
            stroke-width="1.3"
          />
          <text x="1067" y="34" text-anchor="middle" font-size="12.5" font-weight="800" fill="var(--status-pass)">
            Mock
          </text>
          <text x="1067" y="49" text-anchor="middle" font-size="9.5" fill="var(--ink-muted)">
            {{ trace.nodes.mock ?? '上游 LLM' }}
          </text>

          <!-- Mock Turnaround -->
          <path
            d="M 1067 132 L 1067 374"
            fill="none"
            stroke="var(--status-pass)"
            stroke-width="2.2"
            :marker-end="`url(#arr-mock-${uid})`"
          />
          <rect
            x="1029"
            y="214"
            width="76"
            height="54"
            rx="6"
            fill="var(--bg-surface)"
            stroke="var(--status-pass)"
            stroke-opacity="0.5"
          />
          <text x="1067" y="233" text-anchor="middle" font-size="10" font-weight="700" fill="var(--status-pass)">
            上游首响
          </text>
          <text x="1067" y="248" text-anchor="middle" font-size="9.8" font-family="var(--font-mono)" font-weight="700" fill="var(--ink-primary)">
            {{ formatUs(mockUs) }}
          </text>
          <text x="1067" y="261" text-anchor="middle" font-size="8.8" fill="var(--ink-muted)">
            I2 - I1
          </text>

          <!-- Phase Titles -->
          <text x="148" y="68" font-size="10.5" font-weight="700" fill="var(--accent-cobalt)">
            ① 外层请求阶段 Request Path ──▶
          </text>
          <text x="596" y="68" font-size="10.5" font-weight="700" fill="var(--accent-teal)">
            ① 内层请求阶段（插件链与路由）──▶
          </text>

          <!-- Request / Response Divider -->
          <line
            x1="142"
            y1="324"
            x2="978"
            y2="324"
            stroke="var(--border-strong)"
            stroke-width="1.2"
            stroke-dasharray="6 5"
          />
          <rect
            x="492"
            y="314"
            width="136"
            height="20"
            rx="6"
            fill="var(--bg-surface)"
            stroke="var(--border-strong)"
          />
          <text x="560" y="328" text-anchor="middle" font-size="10" font-weight="700" fill="var(--ink-muted)">
            ▲ 请求 / 响应 ▼
          </text>

          <text x="148" y="356" font-size="10.5" font-weight="700" fill="var(--accent-amber)">
            ◀── ② 响应阶段 Response Path（普通响应头先于首 Chunk 发出 → Header 近似）
          </text>

          <!-- Cross-Component Request Arrows -->
          <line
            x1="86"
            y1="112"
            x2="132"
            y2="112"
            stroke="var(--ink-secondary)"
            stroke-width="2"
            :marker-end="`url(#arr-perf-${uid})`"
          />
          <line
            x1="530"
            y1="112"
            x2="586"
            y2="112"
            stroke="var(--accent-cobalt)"
            stroke-width="2"
            :marker-end="`url(#arr-outer-${uid})`"
          />
          <rect
            x="534"
            y="84"
            width="52"
            height="16"
            rx="4"
            fill="var(--bg-canvas)"
          />
          <text
            x="560"
            y="95.5"
            text-anchor="middle"
            font-size="9"
            font-family="var(--font-mono)"
            font-weight="700"
            :fill="(hopReqUs ?? 0) < 0 ? 'var(--status-fail)' : 'var(--ink-primary)'"
          >
            {{ formatUs(hopReqUs) }}
          </text>
          <text x="560" y="126" text-anchor="middle" font-size="8.8" fill="var(--ink-muted)">
            I0-O1
          </text>

          <line
            x1="984"
            y1="112"
            x2="1055"
            y2="112"
            stroke="var(--accent-teal)"
            stroke-width="2"
            :marker-end="`url(#arr-inner-${uid})`"
          />
          <circle cx="1067" cy="112" r="6" fill="var(--status-pass)" />

          <!-- Outer & Inner Internal Request Flow Arrows (Each layer adapts to its real detected BodyMode) -->
          <g v-for="lm in layerModes" :key="lm.key">
            <!-- Entry to first plugin -->
            <path
              :d="`M ${174 + lm.offsetX} 130 C ${174 + lm.offsetX} 180, ${259 + lm.offsetX - 66} 198, ${259 + lm.offsetX - 43} 198`"
              fill="none"
              :stroke="lm.color"
              stroke-width="1.7"
              :marker-end="`url(#${lm.markerId})`"
            />

            <!-- Vertical within first & last plugin -->
            <line
              :x1="259 + lm.offsetX"
              y1="215"
              :x2="259 + lm.offsetX"
              y2="245"
              :stroke="lm.color"
              stroke-width="1.6"
              :marker-end="`url(#${lm.markerId})`"
            />
            <rect
              :x="259 + lm.offsetX - 28"
              y="223"
              width="56"
              height="14"
              rx="3"
              fill="var(--bg-subtle)"
            />
            <text
              :x="259 + lm.offsetX"
              y="233"
              text-anchor="middle"
              font-size="8.8"
              fill="var(--ink-muted)"
            >
              {{ lm.mode === 'single_chunk' ? '= 1 chunk' : 'chunk 1→N' }}
            </text>

            <line
              :x1="409 + lm.offsetX"
              y1="215"
              :x2="409 + lm.offsetX"
              y2="245"
              :stroke="lm.color"
              stroke-width="1.6"
              :marker-end="`url(#${lm.markerId})`"
            />
            <rect
              :x="409 + lm.offsetX - 28"
              y="223"
              width="56"
              height="14"
              rx="3"
              fill="var(--bg-subtle)"
            />
            <text
              :x="409 + lm.offsetX"
              y="233"
              text-anchor="middle"
              font-size="8.8"
              fill="var(--ink-muted)"
            >
              {{ lm.mode === 'buffering' ? '同批吐出' : lm.mode === 'single_chunk' ? '= 1 chunk' : 'chunk 1→N' }}
            </text>

            <!-- Streaming Mode Paths -->
            <template v-if="lm.mode === 'streaming'">
              <line
                :x1="174 + lm.offsetX + 38"
                y1="112"
                :x2="492 + lm.offsetX - 42"
                y2="112"
                :stroke="lm.color"
                stroke-width="2"
                :marker-end="`url(#${lm.markerId})`"
              />
              <rect
                :x="259 + lm.offsetX + 20"
                y="97"
                width="110"
                height="19"
                rx="4"
                fill="var(--bg-surface)"
                :stroke="lm.color"
                stroke-opacity="0.4"
              />
              <text
                :x="259 + lm.offsetX + 75"
                y="110"
                text-anchor="middle"
                font-size="10"
                font-weight="600"
                :fill="lm.color"
              >
                Header 流式透传
              </text>

              <line
                :x1="259 + lm.offsetX + 39"
                y1="198"
                :x2="409 + lm.offsetX - 43"
                y2="198"
                :stroke="lm.color"
                stroke-width="1.8"
                :marker-end="`url(#${lm.markerId})`"
              />
              <line
                :x1="259 + lm.offsetX + 39"
                y1="266"
                :x2="409 + lm.offsetX - 43"
                y2="266"
                :stroke="lm.color"
                stroke-width="1.8"
                stroke-dasharray="4 3"
                :marker-end="`url(#${lm.markerId})`"
              />
              <text :x="334 + lm.offsetX" y="191" text-anchor="middle" font-size="9.5" fill="var(--ink-muted)">
                首 chunk 透传
              </text>
              <text :x="334 + lm.offsetX" y="259" text-anchor="middle" font-size="9.5" fill="var(--ink-muted)">
                尾 chunk 透传
              </text>
              <path
                :d="`M ${409 + lm.offsetX + 39} 198 C ${492 + lm.offsetX - 18} 198, ${492 + lm.offsetX - 20} 144, ${492 + lm.offsetX - 10} 133`"
                fill="none"
                :stroke="lm.color"
                stroke-width="1.4"
                stroke-dasharray="3 3"
                opacity="0.7"
              />
            </template>

            <!-- Buffering / Single-Chunk Mode Paths -->
            <template v-else>
              <line
                :x1="174 + lm.offsetX + 38"
                y1="112"
                :x2="492 + lm.offsetX - 42"
                y2="112"
                :stroke="lm.color"
                stroke-width="1.5"
                stroke-dasharray="5 4"
                opacity="0.55"
                :marker-end="`url(#${lm.markerId})`"
              />
              <rect
                :x="259 + lm.offsetX + 10"
                y="97"
                width="130"
                height="19"
                rx="4"
                fill="var(--bg-surface)"
                :stroke="lm.color"
                stroke-opacity="0.4"
              />
              <text
                :x="259 + lm.offsetX + 75"
                y="110"
                text-anchor="middle"
                font-size="10"
                font-weight="600"
                :fill="lm.color"
              >
                {{ lm.mode === 'single_chunk' ? '单包直过 → 发请求头' : 'Header 暂存待整包' }}
              </text>

              <path
                :d="`M ${259 + lm.offsetX + 39} 266 C ${259 + lm.offsetX + 68} 266, ${409 + lm.offsetX - 68} 198, ${409 + lm.offsetX - 43} 198`"
                fill="none"
                :stroke="lm.color"
                stroke-width="2"
                :marker-end="`url(#${lm.markerId})`"
              />
              <line
                :x1="259 + lm.offsetX + 39"
                y1="266"
                :x2="409 + lm.offsetX - 43"
                y2="266"
                :stroke="lm.color"
                stroke-width="1.5"
                stroke-dasharray="3 3"
                opacity="0.6"
                :marker-end="`url(#${lm.markerId})`"
              />
              <rect
                :x="334 + lm.offsetX - 28"
                y="223"
                width="56"
                height="18"
                rx="4"
                fill="var(--bg-surface)"
                :stroke="lm.color"
                stroke-opacity="0.45"
              />
              <text
                :x="334 + lm.offsetX"
                y="235.5"
                text-anchor="middle"
                font-size="9.5"
                font-weight="700"
                :fill="lm.color"
              >
                {{ lm.mode === 'single_chunk' ? '插件链' : '整包放行' }}
              </text>
              <path
                :d="`M ${409 + lm.offsetX + 39} 262 C ${492 + lm.offsetX} 262, ${492 + lm.offsetX} 168, ${492 + lm.offsetX} 134`"
                fill="none"
                :stroke="lm.color"
                stroke-width="1.8"
                :marker-end="`url(#${lm.markerId})`"
              />
            </template>
          </g>

          <!-- Response Track (Right to Left) -->
          <circle cx="1067" cy="398" r="6" fill="var(--status-pass)" />
          <line
            x1="1061"
            y1="398"
            x2="988"
            y2="398"
            stroke="var(--accent-amber)"
            stroke-width="2"
            :marker-end="`url(#arr-approx-${uid})`"
          />

          <!-- Inner Response Filter Box -->
          <line
            x1="908"
            y1="398"
            x2="670"
            y2="398"
            stroke="var(--accent-amber)"
            stroke-width="2"
            :marker-end="`url(#arr-approx-${uid})`"
          />
          <rect
            x="707"
            y="380"
            width="160"
            height="36"
            rx="6"
            fill="var(--bg-surface)"
            stroke="var(--accent-amber)"
            stroke-opacity="0.55"
          />
          <text x="787" y="396" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-primary)">
            内层响应插件链
          </text>
          <text x="787" y="410" text-anchor="middle" font-size="9.5" font-family="var(--font-mono)" fill="var(--accent-amber)">
            I3 - I2 · {{ formatUs(innerRespUs) }}
          </text>

          <!-- Inner -> Outer Resp Hop -->
          <line
            x1="590"
            y1="398"
            x2="534"
            y2="398"
            stroke="var(--accent-amber)"
            stroke-width="2"
            :marker-end="`url(#arr-approx-${uid})`"
          />
          <rect
            x="534"
            y="370"
            width="52"
            height="16"
            rx="4"
            fill="var(--bg-canvas)"
          />
          <text
            x="560"
            y="381.5"
            text-anchor="middle"
            font-size="9"
            font-family="var(--font-mono)"
            font-weight="700"
            :fill="(hopRespUs ?? 0) < 0 ? 'var(--status-fail)' : 'var(--ink-primary)'"
          >
            {{ formatUs(hopRespUs) }}
          </text>
          <text x="560" y="414" text-anchor="middle" font-size="8.8" fill="var(--ink-muted)">
            O2-I3
          </text>

          <!-- Outer Response Filter Box -->
          <line
            x1="454"
            y1="398"
            x2="216"
            y2="398"
            stroke="var(--accent-amber)"
            stroke-width="2"
            :marker-end="`url(#arr-approx-${uid})`"
          />
          <rect
            x="254"
            y="380"
            width="160"
            height="36"
            rx="6"
            fill="var(--bg-surface)"
            stroke="var(--accent-amber)"
            stroke-opacity="0.55"
          />
          <text x="334" y="396" text-anchor="middle" font-size="10.5" font-weight="700" fill="var(--ink-primary)">
            外层响应插件链
          </text>
          <text x="334" y="410" text-anchor="middle" font-size="9.5" font-family="var(--font-mono)" fill="var(--accent-amber)">
            O3 - O2 · {{ formatUs(outerRespUs) }}
          </text>

          <!-- Outer -> Perf Resp -->
          <line
            x1="136"
            y1="398"
            x2="90"
            y2="398"
            stroke="var(--accent-amber)"
            stroke-width="2"
            :marker-end="`url(#arr-approx-${uid})`"
          />

          <!-- All 16 Interactive Nodes -->
          <g
            v-for="node in ACG_NODE_META"
            :key="node.id"
            class="cursor-pointer transition-opacity"
            :opacity="isDimmed(node.id) ? 0.3 : 1"
            @click="selectNode(node.id)"
          >
            <rect
              v-if="selectedNodeId === node.id"
              :x="NODE_POSITIONS[node.id].x - NODE_POSITIONS[node.id].w / 2 - 4"
              :y="NODE_POSITIONS[node.id].y - NODE_POSITIONS[node.id].h / 2 - 4"
              :width="NODE_POSITIONS[node.id].w + 8"
              :height="NODE_POSITIONS[node.id].h + 8"
              rx="8"
              fill="none"
              :stroke="nodeColor(node.id)"
              stroke-width="2"
              opacity="0.55"
            />
            <rect
              :x="NODE_POSITIONS[node.id].x - NODE_POSITIONS[node.id].w / 2"
              :y="NODE_POSITIONS[node.id].y - NODE_POSITIONS[node.id].h / 2"
              :width="NODE_POSITIONS[node.id].w"
              :height="NODE_POSITIONS[node.id].h"
              rx="6"
              fill="var(--bg-surface)"
              :stroke="nodeColor(node.id)"
              :stroke-width="selectedNodeId === node.id ? 2.4 : 1.5"
              :stroke-dasharray="node.approx && selectedNodeId !== node.id ? '4 2.5' : undefined"
            />
            <rect
              :x="NODE_POSITIONS[node.id].x - NODE_POSITIONS[node.id].w / 2"
              :y="NODE_POSITIONS[node.id].y - NODE_POSITIONS[node.id].h / 2"
              :width="NODE_POSITIONS[node.id].w"
              :height="NODE_POSITIONS[node.id].h"
              rx="6"
              :fill="nodeColor(node.id)"
              :fill-opacity="selectedNodeId === node.id ? 0.16 : 0.08"
            />
            <text
              :x="NODE_POSITIONS[node.id].x"
              :y="NODE_POSITIONS[node.id].y - 2"
              text-anchor="middle"
              font-size="11.5"
              font-weight="800"
              font-family="var(--font-mono)"
              :fill="nodeColor(node.id)"
            >
              {{ node.id }}
            </text>
            <text
              :x="NODE_POSITIONS[node.id].x"
              :y="NODE_POSITIONS[node.id].y + 11.5"
              text-anchor="middle"
              font-size="9.2"
              font-weight="600"
              font-family="var(--font-mono)"
              fill="var(--ink-primary)"
            >
              {{ formatRelUs(analysis.relUs[node.id]) }}
            </text>
          </g>
        </svg>
      </div>
    </div>

    <!-- Compact Selected Node Inspector Bar -->
    <div
      v-if="viewMode !== 'table'"
      class="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2.5 text-[11.5px]"
    >
      <div class="flex min-w-0 flex-wrap items-center gap-2">
        <span
          class="rounded-[var(--r-sm)] border px-2 py-0.5 font-mono-num text-xs font-extrabold"
          :style="{
            color: nodeColor(selectedNodeMeta.id),
            borderColor: nodeColor(selectedNodeMeta.id),
            backgroundColor: 'var(--bg-surface)',
          }"
        >
          {{ selectedNodeMeta.id }}
        </span>
        <span class="font-bold text-[var(--ink-primary)]">{{ selectedNodeMeta.shortLabel }}</span>
        <span class="text-[var(--ink-muted)]">{{ selectedNodeMeta.stage }}</span>
        <span class="font-mono-num font-bold" :style="{ color: nodeColor(selectedNodeMeta.id) }">
          {{ formatRelUs(analysis.relUs[selectedNodeMeta.id]) }}
        </span>
        <NTag
          size="tiny"
          :bordered="false"
          :type="selectedNodeMeta.approx ? 'warning' : 'success'"
        >
          {{ selectedNodeMeta.approx ? '≈ 响应头近似' : '真实埋点' }}
        </NTag>
      </div>

      <div class="flex flex-wrap items-center gap-1.5">
        <code class="rounded-[var(--r-sm)] border border-[var(--border-hairline)] bg-[var(--bg-surface)] px-2 py-0.5 font-mono-num text-[10.5px] text-[var(--ink-secondary)]">
          {{ selectedNodeMeta.header }}
        </code>
        <NButton size="tiny" secondary @click="copyHeader(selectedNodeMeta.header)">
          <template #icon>
            <Check v-if="copiedHeader === selectedNodeMeta.header" class="h-3 w-3 text-[var(--status-pass)]" />
            <Copy v-else class="h-3 w-3" />
          </template>
          复制 Header
        </NButton>
      </div>

      <div class="w-full text-[11px] text-[var(--ink-secondary)]">
        {{ selectedNodeMeta.desc }}
      </div>
    </div>

    <!-- 2. 5-Lane Microsecond Timeline Waterfall SVG -->
    <div
      v-if="viewMode === 'both' || viewMode === 'timeline'"
      class="overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)] bg-[var(--bg-canvas)]"
    >
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2">
        <span class="text-[11.5px] font-semibold text-[var(--ink-primary)]">
          5 泳道微秒级时间轴瀑布图（外/内层流水线展开与插件链耗时）
        </span>
        <span class="font-mono-num text-[11px] text-[var(--ink-muted)]">
          网关总耗时 O3-O0：{{ formatUs(analysis.gatewayTotalUs) }} · 客户端 TTFT：{{ formatUs(trace.client_us.ttft) }}
        </span>
      </div>

      <div class="overflow-x-auto p-2">
        <svg
          :viewBox="`0 0 ${TL_W} 332`"
          class="block h-auto w-full min-w-[740px] select-none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <!-- Time Axis Ticks -->
          <g v-for="(tick, idx) in timelineTicks" :key="idx">
            <line
              :x1="tick.x"
              y1="30"
              :x2="tick.x"
              y2="324"
              stroke="var(--border-hairline)"
              stroke-width="1"
              stroke-dasharray="3 3"
            />
            <text
              :x="tick.x"
              y="21"
              text-anchor="middle"
              font-size="10"
              font-family="var(--font-mono)"
              fill="var(--ink-muted)"
            >
              {{ formatUs(tick.val) }}
            </text>
          </g>

          <!-- 5 Swimlanes -->
          <g v-for="lane in TIMELINE_LANES" :key="lane.label">
            <rect
              x="8"
              :y="lane.y"
              :width="TL_W - 16"
              :height="lane.h"
              rx="6"
              fill="var(--bg-surface)"
              stroke="var(--border-hairline)"
              stroke-width="1"
            />
            <rect x="8" :y="lane.y" width="4" :height="lane.h" rx="2" :fill="lane.color" />
            <text x="20" :y="lane.y + 18" font-size="11" font-weight="700" fill="var(--ink-primary)">
              {{ lane.label }}
            </text>
            <text
              x="20"
              :y="lane.y + 32"
              font-size="9.2"
              font-family="var(--font-mono)"
              fill="var(--ink-muted)"
            >
              {{ lane.sub }}
            </text>
          </g>

          <!-- Duration Bars -->
          <g v-for="b in timelineBars" :key="b.key">
            <rect
              :x="b.x"
              :y="b.y"
              :width="b.w"
              :height="b.h"
              rx="3"
              :fill="b.color"
              :fill-opacity="b.opacity"
              :stroke="b.color"
              stroke-width="1.2"
              :stroke-dasharray="b.dashed ? '4 2.5' : undefined"
            />
            <text
              v-if="b.label && b.w > b.label.length * 7.2 + 12"
              :x="b.x + b.w / 2"
              :y="b.y + b.h / 2 + 3.5"
              text-anchor="middle"
              font-size="9.5"
              font-weight="700"
              font-family="var(--font-mono)"
              fill="var(--ink-primary)"
            >
              {{ b.label }}
            </text>
          </g>

          <!-- Interactive Anti-Collision Pins -->
          <g
            v-for="pin in timelinePins"
            :key="pin.id"
            class="cursor-pointer transition-opacity"
            :opacity="isDimmed(pin.id) ? 0.25 : 1"
            @click="selectNode(pin.id)"
          >
            <line
              v-if="pin.needLeader"
              :x1="pin.x"
              :y1="pin.labelDir < 0 ? pin.y - 5 : pin.y + 5"
              :x2="pin.lx"
              :y2="pin.labelDir < 0 ? pin.ly + 2 : pin.ly - 9"
              :stroke="pin.color"
              stroke-width="1"
              opacity="0.65"
            />
            <circle
              :cx="pin.x"
              :cy="pin.y"
              :r="selectedNodeId === pin.id ? 6 : 4.5"
              :fill="selectedNodeId === pin.id ? pin.color : 'var(--bg-surface)'"
              :stroke="pin.color"
              :stroke-width="selectedNodeId === pin.id ? 2.4 : 1.8"
            />
            <text
              :x="pin.lx"
              :y="pin.ly"
              text-anchor="middle"
              font-size="10"
              font-weight="800"
              font-family="var(--font-mono)"
              :fill="pin.color"
            >
              {{ pin.id }}
            </text>
          </g>
        </svg>
      </div>
    </div>

    <!-- 3. Interactive Formula Breakdown Grid (Click to Highlight Nodes) -->
    <div v-if="viewMode !== 'table'" class="space-y-1.5">
      <div class="flex items-center justify-between text-[11px] text-[var(--ink-muted)]">
        <span class="font-semibold text-[var(--ink-secondary)]">
          耗时拆解公式（点击任意卡片，在上方架构图与时间轴中高亮涉及节点）
        </span>
        <span>同层差值免疫时钟偏移 · (O2-O1)-(I3-I0) 自动抵消跨节点偏移</span>
      </div>
      <div class="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
        <button
          v-for="f in visibleFormulas"
          :key="f.key"
          type="button"
          class="cursor-pointer rounded-[var(--r-sm)] border p-2.5 text-left transition-colors"
          :class="
            highlightedFormulaKey === f.key
              ? 'border-[var(--accent-cobalt)] bg-[var(--accent-cobalt-soft)]'
              : 'border-[var(--border-hairline)] bg-[var(--bg-subtle)] hover:border-[var(--border-strong)]'
          "
          :title="`${f.expr} — ${f.note}`"
          @click="toggleFormula(f)"
        >
          <div class="flex items-baseline justify-between gap-2">
            <span class="truncate text-[11px] font-semibold text-[var(--ink-primary)]">
              {{ f.label }}
            </span>
            <span
              class="shrink-0 font-mono-num text-xs font-extrabold"
              :style="{ color: formulaColor(f) }"
            >
              {{ formatUs(f.valueUs) }}
            </span>
          </div>
          <div class="mt-0.5 truncate font-mono-num text-[10px] text-[var(--ink-muted)]">
            {{ f.expr }}
          </div>
          <div class="mt-0.5 truncate text-[10px] text-[var(--ink-secondary)]">
            {{ f.note }}
          </div>
        </button>
      </div>
    </div>

    <!-- 4. 16-Header Reference Table View -->
    <div
      v-if="viewMode === 'table'"
      class="overflow-hidden rounded-[var(--r-md)] border border-[var(--border-hairline)]"
    >
      <div class="flex flex-wrap items-center justify-between gap-2 border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] px-3.5 py-2">
        <span class="text-[11.5px] font-semibold text-[var(--ink-primary)]">
          16 个 ACG 响应头完整对照表（{{ trace.req_id }}）
        </span>
        <NRadioGroup v-model:value="tableFilter" size="small" name="acg-table-filter">
          <NRadioButton value="all">全部 (16)</NRadioButton>
          <NRadioButton value="outer">外层 (8)</NRadioButton>
          <NRadioButton value="inner">内层 (8)</NRadioButton>
          <NRadioButton value="approx">响应头近似 (4)</NRadioButton>
        </NRadioGroup>
      </div>

      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-[11.5px]">
          <thead>
            <tr class="border-b border-[var(--border-hairline)] bg-[var(--bg-subtle)] text-[10.5px] text-[var(--ink-muted)]">
              <th class="px-3 py-2">代号</th>
              <th class="px-2.5 py-2">层级</th>
              <th class="px-2.5 py-2">阶段</th>
              <th class="px-2.5 py-2">HTTP 响应头名称</th>
              <th class="px-2.5 py-2">语义</th>
              <th class="px-2.5 py-2 text-right">相对 O0</th>
              <th class="px-2.5 py-2 text-right">原始微秒</th>
              <th class="px-3 py-2 text-right">操作</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-[var(--border-hairline)]">
            <tr
              v-for="row in filteredNodeRows"
              :key="row.id"
              class="cursor-pointer transition-colors hover:bg-[var(--bg-subtle)]"
              :style="
                selectedNodeId === row.id
                  ? { backgroundColor: 'var(--accent-cobalt-soft)' }
                  : undefined
              "
              @click="selectNode(row.id)"
            >
              <td class="px-3 py-1.5 font-mono-num font-bold" :style="{ color: nodeColor(row.id) }">
                {{ row.id }}
              </td>
              <td class="whitespace-nowrap px-2.5 py-1.5">
                <NTag size="tiny" :bordered="false" :type="row.layer === 'outer' ? 'info' : 'success'">
                  {{ row.layer === 'outer' ? '外层' : '内层' }}
                </NTag>
              </td>
              <td class="whitespace-nowrap px-2.5 py-1.5 text-[var(--ink-secondary)]">
                {{ row.dir === 'req' ? '请求' : '响应' }}
                <span v-if="row.approx" class="ml-1 text-[10px] text-[var(--accent-amber)]">≈近似</span>
              </td>
              <td class="px-2.5 py-1.5 font-mono-num text-[11px] text-[var(--ink-primary)]">
                {{ row.header }}
              </td>
              <td class="whitespace-nowrap px-2.5 py-1.5 text-[var(--ink-secondary)]">
                {{ row.shortLabel }}
              </td>
              <td class="whitespace-nowrap px-2.5 py-1.5 text-right font-mono-num font-bold text-[var(--ink-primary)]">
                {{ formatRelUs(analysis.relUs[row.id]) }}
              </td>
              <td class="whitespace-nowrap px-2.5 py-1.5 text-right font-mono-num text-[10.5px] text-[var(--ink-muted)]">
                {{ trace.acg_us?.[row.id] ?? '—' }}
              </td>
              <td class="whitespace-nowrap px-3 py-1.5 text-right" @click.stop>
                <NButton size="tiny" secondary @click="copyHeader(row.header)">
                  <template #icon>
                    <Check v-if="copiedHeader === row.header" class="h-3 w-3 text-[var(--status-pass)]" />
                    <Copy v-else class="h-3 w-3" />
                  </template>
                  复制
                </NButton>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>
