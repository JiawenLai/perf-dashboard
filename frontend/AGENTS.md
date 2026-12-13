# 前端开发规范（`frontend/`）

- 技术栈：Vue 3（`<script setup lang="ts">`）+ 严格 TypeScript + Vue Router 4 + Vite + Tailwind CSS v4 + ECharts。
- 遵循 Vue 3.5+ 响应式最佳实践：
  - 基础类型、整体替换的不可变数据对象、以及 ECharts 实例优先使用 `shallowRef()`。
  - 过滤/格式化后的派生视图一律通过 `computed()` 计算，禁止直接修改 props。
  - 保持单文件组件区块顺序：`<script setup lang="ts">` → `<template>` → `<style scoped>`。
- 模块与目录职责：
  - `src/router/index.ts`：路由配置，包含 `/`（`RunsListView`）、`/runs/:runId`（`RunDetailView`）、`/baselines`（`BaselineView`）、`/compare`（`CompareView`）。
  - `src/features/runs/`：压测轮次列表与单轮次下钻详情页。
  - `src/features/baselines/`：版本基线归档与跨版本演进面板。
  - `src/features/compare/`：多基线对比选择器、KPI 差值卡片、叠加图表与并发差异矩阵。
  - `src/features/explorer/`：可复用的多维筛选面板、明细表、趋势图与记录详情抽屉。
  - `src/components/`：通用组件（`EChartCanvas`、基线标注弹窗、场景透视矩阵、SLO/Verdict 徽章等）。
  - `src/api/perfApi.ts` 与 `src/types/perf.ts`：API 请求客户端（`/api/v1`）与 TypeScript 类型，需与 `backend/app/schemas/perf.py` 保持一致。
  - `src/utils/scenario.ts` 与 `src/utils/format.ts`：场景分类（`direct`/`aggregate`/`semantic`）、网关开销计算与数值格式化工具。
- 表格与指标数字统一使用 `font-mono tabular-nums` 保持等宽对齐。
- 完成前端改动前，运行 `pnpm typecheck` 和 `pnpm build` 校验。
