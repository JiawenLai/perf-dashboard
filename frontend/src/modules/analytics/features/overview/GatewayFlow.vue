<script setup lang="ts">
import { computed, useId } from 'vue'
import { Activity, Boxes, Layers } from 'lucide-vue-next'
import { formatMsExact, formatPercent } from '@/shared/utils/format'
import type { OverviewPerformance } from '@/modules/analytics/types/analytics'

const { performance, playing, motionOptIn } = defineProps<{
  performance?: OverviewPerformance
  playing: boolean
  motionOptIn: boolean
}>()
const id = useId()
const nodes = [
  { x: 158, name: '压测客户端', icon: Activity, color: 'var(--accent-cobalt)' },
  { x: 580, name: 'ACG 网关', icon: Layers, color: 'var(--accent-teal)' },
  { x: 1002, name: '大模型服务', icon: Boxes, color: 'var(--accent-amber)' },
]
const lanes = nodes.slice(1).flatMap((end, i) => {
  const start = nodes[i].x
  const length = end.x - start - 150
  return [-1, 1].map(direction => ({
    x: start, length, direction,
    color: direction < 0 ? 'var(--accent-teal)' : 'var(--accent-cobalt)',
    delay: (direction < 0 ? i : 3 - i) * 1.1 - 4.4,
  }))
})

const timings = computed(() => [
  { name: '请求成功率', value: formatPercent(performance?.success_rate, 2), hint: '成功请求数 / 总请求数，统计计数完整的工况' },
  { name: '网关平均时延', value: formatMsExact(performance?.mean_gateway_ms), hint: '网关转发均值与返回均值之和，按成功请求数加权' },
  { name: '平均请求速率', value: performance?.mean_rps == null ? '—' : performance.mean_rps.toFixed(2) + ' 次/s', hint: '有 QPS 数据的工况算术平均' },
])
</script>

<template>
  <div class="flow" :class="{ paused: !playing }">
    <div class="scene">
      <svg :data-motion-opt-in="motionOptIn || undefined" viewBox="0 0 1160 242" class="block w-full" aria-hidden="true" fill="none" stroke-linejoin="round" stroke-linecap="round">
        <defs>
          <pattern :id="id + '-mesh'" width="86" height="40" patternUnits="userSpaceOnUse">
            <path d="M0 0 86 40 M0 40 86 0" stroke="var(--accent-teal)" opacity=".1" />
          </pattern>
          <radialGradient :id="id + '-light'">
            <stop stop-color="var(--bg-surface)" />
            <stop offset="1" stop-color="var(--bg-surface)" stop-opacity="0" />
          </radialGradient>
          <mask :id="id + '-fade'" style="mask-type: alpha"><rect width="1160" height="242" :fill="'url(#' + id + '-light)'" /></mask>
          <linearGradient v-for="node in nodes" :id="id + node.x" :key="node.x" x2="30%" y2="100%">
            <stop :stop-color="node.color" stop-opacity=".53" />
            <stop offset="1" :stop-color="node.color" stop-opacity=".08" />
          </linearGradient>
        </defs>
        <rect width="1160" height="242" :mask="'url(#' + id + '-fade)'" :fill="'url(#' + id + '-mesh)'" />

        <g v-for="lane in lanes" :key="lane.x * lane.direction" :style="{ color: lane.color }"
          :transform="`translate(${lane.x} 117) scale(1 ${lane.direction})`" stroke="currentColor">
          <path :d="`M0 0l75 42h${lane.length}l75 -42`" stroke-width="9" opacity=".08" />
          <path :d="`M0 0l75 42h${lane.length}l75 -42`" stroke-width="1.5" opacity=".5" />
          <path :d="`M75 42h${lane.length}`" stroke-dasharray="2 10" class="dashes"
            :style="{ animationDirection: lane.direction < 0 ? 'normal' : 'reverse' }" />
          <g :transform="`translate(${75 + lane.length / 2} 42) scale(${-lane.direction} 1)`">
            <path d="M-4 -5 4 0 -4 5" stroke-width="2.3" />
          </g>
          <g :transform="`translate(${lane.direction < 0 ? 75 : 75 + lane.length} 42) scale(${-lane.direction} 1)`">
            <g class="packet" :style="{
              '--travel': lane.length + 'px',
              animationDelay: lane.delay + 's',
            }">
              <circle r="15" fill="currentColor" stroke="none" opacity=".54" style="filter: blur(8px)" />
              <path d="M-39 0H0" stroke-width="3" opacity=".32" />
              <path d="M-18 0H0" stroke-width="2" />
              <circle r="4" fill="var(--ink-primary)" stroke-width="1.3" />
            </g>
          </g>
        </g>

        <g v-for="(node, i) in nodes" :key="node.x" :style="{ color: node.color }"
          :transform="`translate(${node.x} 117) scale(${node.x === 580 ? 1.18 : 1.04})`">
          <ellipse rx="95" ry="48" cy="30" fill="currentColor" opacity=".15" style="filter: blur(15px)" />
          <ellipse rx="99" ry="45" cy="27" stroke="currentColor" stroke-dasharray="3 6" opacity=".7" class="orbit" />
          <ellipse rx="90" ry="40" cy="27" stroke="currentColor" opacity=".26" />
          <g class="machine" :style="{ animationDelay: -i + 's' }" stroke="currentColor">
            <g v-for="level in [2, 1, 0]" :key="level" :transform="`translate(0 ${level * 19 - 34})`">
              <path d="M-70 0 0 -32 70 0 70 13 0 46 -70 13Z" fill="var(--bg-surface)" />
              <path d="M-70 0 0 32 0 46 -70 13Z" fill="currentColor" opacity=".16" />
              <path d="M-70 0 0 -32 70 0 0 32Z" :fill="'url(#' + id + node.x + ')'" stroke-width="1.2" />
              <path d="M26 27l4 -2m4 -2 4 -2m4 -2 4 -2m4 -2 4 -2" stroke-width="2.5" />
              <path d="M-54 14l24 11" stroke-width="2.2" opacity=".68" />
            </g>
            <g transform="translate(0 -34) scale(1 .47) rotate(45)">
              <rect x="-25" y="-25" width="50" height="50" rx="6" stroke-width="1.5" fill="var(--bg-surface)" />
              <component :is="node.icon" x="-18" y="-18" :size="36" />
            </g>
          </g>
        </g>
      </svg>
      <strong v-for="node in nodes" :key="node.x" class="caption"
        :style="{ left: node.x / 11.6 + '%' }">{{ node.name }}</strong>
      <div class="direction">
        <span>请求</span><span>响应</span>
      </div>
    </div>
    <div class="grid grid-cols-3 divide-x divide-[var(--border-hairline)] border-t border-[var(--border-hairline)] bg-[var(--bg-subtle)] py-3">
      <div v-for="(item, i) in timings" :key="item.name" :title="item.hint"
        class="flex flex-col items-center justify-center gap-1 text-[11px] text-[var(--ink-secondary)] sm:text-xs md:flex-row md:gap-3">
        <span><i class="mr-2 hidden size-1.5 rounded-full sm:inline-block"
          :style="{ background: i === 2 ? 'var(--accent-cobalt)' : 'var(--accent-teal)' }" />{{ item.name }}</span>
        <strong class="font-mono-num text-xs text-[var(--ink-primary)] sm:text-base">{{ item.value }}</strong>
      </div>
    </div>
  </div>
</template>

<style scoped>
.flow { container-type: inline-size; }
.scene {
  position: relative;
  margin-top: 4px;
  padding: 12px 0 2px;
  background: radial-gradient(ellipse, var(--accent-teal-soft), transparent 74%);
}
.scene::before {
  content: '';
  position: absolute;
  inset: 0;
  background: radial-gradient(circle, color-mix(in srgb, var(--accent-teal) 24%, transparent) 1px, transparent 1.3px) center / 20px 20px;
  mask-image: linear-gradient(transparent, black 40%, black 65%, transparent);
}
.caption, .direction { position: absolute; text-align: center; transform: translateX(-50%); }
.caption { top: 3%; width: 27%; font-size: clamp(12px, 1.45cqw, 18px); }
.direction { left: 31.8%; top: calc(50% - 6.8cqw); height: 13.1cqw; display: flex; flex-direction: column; justify-content: space-between; color: var(--accent-teal); font-size: clamp(10px, 1.12cqw, 14px); font-weight: 600; }
.direction span + span { color: var(--accent-cobalt); }
@container (width < 580px) {
  .scene { padding: 23px 0 10px; }
  .direction { top: calc(50% - 9cqw); height: 18cqw; }
}
.machine { animation: float 3s ease-in-out infinite; }
.orbit { animation: orbit 3s linear infinite; }
.dashes { animation: dash 1s linear infinite; }
.packet { animation: travel 4.4s linear infinite; }
.paused :is(.machine, .orbit, .dashes, .packet) { animation-play-state: paused; }
@media (prefers-reduced-motion: reduce) {
  svg:not([data-motion-opt-in]) :is(.machine, .orbit, .dashes, .packet) { animation: none; }
  svg:not([data-motion-opt-in]) .packet { display: none; }
}
@keyframes float { 0%, 100% { transform: translateY(-3px); } 50% { transform: translateY(3px); } }
@keyframes orbit { to { stroke-dashoffset: 72; } }
@keyframes dash { to { stroke-dashoffset: -36; } }
@keyframes travel {
  0% { opacity: 0; transform: translateX(0); }
  3%, 22% { opacity: 1; }
  25%, 100% { opacity: 0; transform: translateX(var(--travel)); }
}
</style>
