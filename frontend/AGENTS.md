# Frontend Agent Rules (`frontend/`)

- Stack: Vue 3 (`<script setup lang="ts">`) + strict TypeScript + Vite + Tailwind CSS v4 + ECharts.
- Follow Vue 3.5+ reactivity patterns:
  - Prefer `shallowRef()` for primitives and replaced immutable payloads/chart handles.
  - Derive filtered/formatted views via `computed()`, never mutate props directly.
  - Keep SFC block order: `<script setup lang="ts">` → `<template>` → `<style scoped>`.
- Feature organization:
  - `src/features/explorer/` owns filtering, telemetry charts, and record detail drawer.
  - `src/features/compare/` owns baseline picker, delta KPI cards, overlaid charts, and diff matrix.
  - `src/components/` holds shared chart wrappers and UI primitives.
- Keep tabular numbers aligned with `font-mono tabular-nums`.
- Run `pnpm typecheck` and `pnpm build` before finishing frontend changes.
