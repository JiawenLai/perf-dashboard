import { onUnmounted, shallowRef } from 'vue'

export type EventStreamStatus = 'idle' | 'connecting' | 'open' | 'closed' | 'error'

export interface UseEventStreamOptions<T> {
  onMessage?: (data: T, rawEvent: MessageEvent) => void
  parse?: (raw: string) => T
}

/**
 * Reusable SSE (Server-Sent Events) client composable for future real-time
 * benchmark execution logs, task progress updates, and live telemetry charts.
 */
export function useEventStream<T = unknown>(options: UseEventStreamOptions<T> = {}) {
  const status = shallowRef<EventStreamStatus>('idle')
  const lastEvent = shallowRef<T | null>(null)
  const error = shallowRef<string | null>(null)
  let source: EventSource | null = null

  function close(): void {
    if (source) {
      source.close()
      source = null
    }
    status.value = 'closed'
  }

  function connect(url: string): void {
    close()
    status.value = 'connecting'
    error.value = null

    const es = new EventSource(url)
    source = es

    es.onopen = () => {
      status.value = 'open'
    }

    es.onmessage = (event: MessageEvent) => {
      try {
        const parsed = options.parse ? options.parse(event.data) : (JSON.parse(event.data) as T)
        lastEvent.value = parsed
        options.onMessage?.(parsed, event)
      } catch (err) {
        error.value = err instanceof Error ? err.message : 'Failed to parse stream event'
      }
    }

    es.onerror = () => {
      status.value = 'error'
      error.value = 'Stream connection interrupted'
    }
  }

  onUnmounted(() => {
    close()
  })

  return {
    status,
    lastEvent,
    error,
    connect,
    close,
  }
}
