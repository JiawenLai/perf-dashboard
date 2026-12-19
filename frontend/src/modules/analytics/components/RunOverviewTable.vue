<script setup lang="ts">
import { computed, shallowRef } from 'vue'
import { NTooltip, NButton } from 'naive-ui'
import { ChevronRight, Maximize2 } from 'lucide-vue-next'
import type { PerfRecord } from '@/modules/analytics/types/analytics'
import { sloMatrix } from '@/modules/analytics/utils/runReport'
import { formatPercent } from '@/shared/utils/format'
import CapacityTrend from '@/modules/analytics/features/runs/CapacityTrend.vue'

const { records, passRate } = defineProps<{ records: PerfRecord[]; passRate: number | null }>()
const emit = defineEmits<{ expand: []; filter: [path: string, spec: string] }>()
const matrix = computed(() => sloMatrix(records))
const selected = shallowRef('')
const active = computed(
  () =>
    matrix.value.paths.find((p) => p.key === selected.value) ??
    matrix.value.paths.find((p) => p.semantic) ??
    matrix.value.paths[0],
)
const metric = shallowRef<'qps' | 'ttft'>('qps')
function filterScenario(path: string, spec: string | null) {
  selected.value = path
  emit('filter', path, spec ?? '')
}
</script>

<template>
  <section class="analysis bench-panel" aria-label="性能分析">
    <div class="matrix">
      <header>
        <h2>各场景 SLO 达标率</h2>
        <small>全轮 {{ formatPercent(passRate) }}</small>
      </header>
      <div class="scroll">
        <table>
          <thead>
            <tr>
              <th scope="col">访问路径</th>
              <th v-for="spec in matrix.specs" :key="spec ?? ''" scope="col">{{ spec ?? '未标明' }}</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="path in matrix.paths"
              :key="path.key"
              :class="{ active: active.key === path.key }"
              @click="selected = path.key"
            >
              <th scope="row">
                <button
                  type="button"
                  :aria-pressed="active.key === path.key"
                  :aria-label="'查看' + path.label + '趋势'"
                  @click.stop="selected = path.key"
                >
                  {{ path.label }}
                  <ChevronRight :size="14" />
                </button>
              </th>
              <td v-for="cell in path.cells" :key="cell.spec ?? ''">
                <NTooltip v-if="cell.total">
                  <template #trigger>
                    <button
                      type="button"
                      class="cell font-mono-num"
                      :class="{ failed: cell.rate === 0 }"
                      @click.stop="filterScenario(path.key, cell.spec)"
                      :aria-label="path.label + ' ' + (cell.spec ?? '未标明') + '，查看数据'"
                    >
                      {{
                        cell.rate == null
                          ? '未评估'
                          : formatPercent(cell.rate, (cell.rate * 100) % 1 === 0 ? 0 : 1)
                      }}
                      <span v-if="cell.rate != null">
                        <i :style="{ width: cell.rate * 100 + '%' }"></i>
                      </span>
                    </button>
                  </template>
                  {{ path.label }} · {{ cell.spec || '未标明' }} · {{ cell.passed }} /
                  {{ cell.evaluated }} 达标
                  <template v-if="cell.total > cell.evaluated">
                    · {{ cell.total - cell.evaluated }} 未评估
                  </template>
                </NTooltip>
                <span v-else class="muted">未测试</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <div class="plot" v-if="active">
      <header>
        <h2>
          {{ active.label }}
          <span class="dot">·</span>
          并发趋势
        </h2>
        <NButton text size="small" @click="$emit('expand')">
          <template #icon><Maximize2 :size="13" /></template>
          更多指标
        </NButton>
      </header>
      <CapacityTrend :records="active.points" v-model:metric="metric" chart-only />
    </div>
  </section>
</template>
<style scoped>
.analysis {
  display: grid;
  grid-template-columns: minmax(0, 1.14fr) minmax(0, 1fr);
}
.matrix,
.plot {
  min-width: 0;
  padding: 19px 22px;
}
.plot {
  overflow: hidden;
  border-left: 1px solid var(--border-hairline);
}
header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 16px;
  flex-wrap: wrap;
  min-height: 24px;
}
h2 {
  font-size: 15px;
  font-weight: 650;
}
small,
.muted,
.dot {
  font-size: 12px;
  color: var(--ink-muted);
}
.dot {
  margin: 0 7px;
}
.scroll {
  overflow: auto;
}
table {
  width: 100%;
  border-collapse: collapse;
  white-space: nowrap;
  text-align: left;
  font-size: 13px;
}
th,
td {
  font-weight: 500;
  padding: 0 12px;
}
thead th {
  background: var(--bg-subtle);
  font-size: 12px;
  color: var(--ink-secondary);
  height: 38px;
}
th:first-child {
  width: 29%;
}
td {
  min-width: 92px;
  height: 54px;
}
tbody tr {
  cursor: pointer;
  border-bottom: 1px solid var(--border-hairline);
}
tbody tr:last-child {
  border-bottom: none;
}
tbody tr:hover {
  background: var(--bg-subtle);
}
tr.active {
  background: var(--accent-cobalt-soft);
}
.active th {
  box-shadow: inset 3px 0 0 var(--accent-cobalt);
  color: var(--accent-cobalt);
}
th button {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  gap: 5px;
  cursor: pointer;
  min-height: 42px;
  text-align: left;
}
th button svg {
  opacity: 0.35;
}
.active button svg {
  opacity: 1;
}
.cell {
  width: 100%;
  text-align: left;
  cursor: pointer;
  display: grid;
  gap: 5px;
  font-size: 14px;
  font-weight: 600;
  padding: 7px 0;
}
.cell span {
  display: block;
  height: 5px;
  border-radius: 2px;
  background: var(--bg-muted);
  overflow: hidden;
}
.cell i {
  display: block;
  height: 100%;
  border-radius: inherit;
  background: var(--accent-teal);
}
.failed {
  color: var(--accent-amber);
}
.cell:hover {
  color: var(--accent-cobalt);
  text-decoration: underline;
}
@container report (max-width:850px) {
  .analysis {
    grid-template-columns: minmax(0, 1fr);
  }
  .plot {
    border-left: none;
    border-top: 1px solid var(--border-hairline);
  }
}
@container report (max-width:530px) {
  .matrix,
  .plot {
    padding: 15px 12px;
  }
  th,
  td {
    padding: 0 5px;
    font-size: 12px;
  }
  th:first-child {
    width: 29%;
    white-space: normal;
  }
  td {
    min-width: 56px;
  }

  .cell {
    font-size: 13px;
  }

  th button {
    padding-left: 3px;
    gap: 0;
  }
  th button svg {
    display: none;
  }
}
</style>
