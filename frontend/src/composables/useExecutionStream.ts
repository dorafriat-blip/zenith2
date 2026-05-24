import { ref, onBeforeUnmount, watch, type Ref } from 'vue'
import type { PlanExecution } from '@/api/client'

/**
 * SSE wrapper for /api/v1/dr/executions/:id/stream.
 *
 * - Auto-connects on mount + when execId changes.
 * - Auto-disconnects when the stream emits `event: done` or component unmounts.
 * - Reconnects on transport error if the execution is still non-terminal.
 *
 * Exposes:
 *   live    — latest execution snapshot (null until first event)
 *   status  — 'idle' | 'connecting' | 'streaming' | 'done' | 'error'
 *   error   — last transport error message
 */
const TERMINAL = new Set(['completed', 'failed', 'rolled_back', 'cancelled', 'dry_run_complete'])

export function useExecutionStream(execId: Ref<string | null>) {
  const live   = ref<PlanExecution | null>(null)
  const status = ref<'idle' | 'connecting' | 'streaming' | 'done' | 'error'>('idle')
  const error  = ref<string | null>(null)

  let source: EventSource | null = null
  let reconnectTimer: number | null = null

  function close() {
    if (source) {
      try { source.close() } catch { /* ignore */ }
      source = null
    }
    if (reconnectTimer != null) {
      clearTimeout(reconnectTimer)
      reconnectTimer = null
    }
  }

  function connect() {
    close()
    if (!execId.value) return
    status.value = 'connecting'
    error.value  = null
    const url = `/api/v1/dr/executions/${execId.value}/stream`
    source = new EventSource(url)

    source.onopen = () => {
      status.value = 'streaming'
    }

    source.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data) as PlanExecution
        live.value = data
        if (TERMINAL.has(data.status)) {
          status.value = 'done'
          close()
        }
      } catch (e) {
        /* swallow malformed event */
      }
    }

    source.addEventListener('done', (ev: MessageEvent) => {
      try {
        const data = JSON.parse(ev.data) as PlanExecution
        live.value = data
      } catch { /* ignore */ }
      status.value = 'done'
      close()
    })

    source.addEventListener('error', () => {
      // Auto-reconnect once unless terminal already
      if (live.value && TERMINAL.has(live.value.status)) {
        status.value = 'done'
        close()
        return
      }
      status.value = 'error'
      error.value  = 'stream disconnected — retrying'
      close()
      reconnectTimer = window.setTimeout(connect, 3000) as unknown as number
    })
  }

  watch(execId, (v) => {
    if (v) connect()
    else { close(); live.value = null; status.value = 'idle' }
  }, { immediate: true })

  onBeforeUnmount(close)

  return { live, status, error, close, reconnect: connect }
}
