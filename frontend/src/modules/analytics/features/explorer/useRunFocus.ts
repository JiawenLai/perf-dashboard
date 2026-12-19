import { onBeforeUnmount, onMounted, shallowRef } from 'vue'
import { useMessage } from 'naive-ui'
import { fetchRunFocus, setBenchmarkFocus } from '@/modules/analytics/api/analyticsApi'

// The table is keyed by run, and AppShell remounts the report on version changes.
export function useRunFocus(runId: string) {
  const message = useMessage()
  const ids = shallowRef(new Set<string>())
  const ready = shallowRef(false)
  const pending = shallowRef<string | null>(null)
  const syncError = shallowRef(false)
  const scope = new AbortController()
  let read: AbortController | undefined

  async function refresh() {
    if (pending.value || read || document.hidden) return
    const controller = new AbortController()
    read = controller
    try {
      const data = await fetchRunFocus(runId, controller.signal)
      if (controller.signal.aborted) return
      ids.value = new Set(data.benchmark_ids)
      ready.value = true
      syncError.value = false
    } catch {
      if (!controller.signal.aborted) syncError.value = true
    } finally {
      if (read === controller) read = undefined
    }
  }

  async function toggle(id: string) {
    if (!ready.value || pending.value || syncError.value) return
    read?.abort()
    read = undefined
    const focused = !ids.value.has(id)
    pending.value = id
    try {
      const data = await setBenchmarkFocus(runId, id, focused, scope.signal)
      if (scope.signal.aborted) return
      ids.value = new Set(data.benchmark_ids)
      message.success(focused ? '已为团队标记重点关注' : '已取消团队关注')
    } catch {
      if (!scope.signal.aborted) {
        message.error('关注状态保存失败，正在重新同步')
        syncError.value = true
      }
    } finally {
      pending.value = null
      if (syncError.value && !scope.signal.aborted) void refresh()
    }
  }

  let timer: number
  onMounted(() => {
    void refresh()
    window.addEventListener('focus', refresh)
    document.addEventListener('visibilitychange', refresh)
    timer = window.setInterval(refresh, 30000)
  })
  onBeforeUnmount(() => {
    window.clearInterval(timer)
    window.removeEventListener('focus', refresh)
    document.removeEventListener('visibilitychange', refresh)
    read?.abort()
    scope.abort()
  })
  return { ids, ready, pending, syncError, refresh, toggle }
}
