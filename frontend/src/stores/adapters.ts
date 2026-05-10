import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'
import client from '@/api/client'

export interface Adapter {
  id: string
  name: string
  type: string
  state: 'disconnected' | 'connecting' | 'active' | 'degraded' | 'reconciling' | 'failed' | 'recovering'
  container_name: string
  endpoint: string
  metrics_endpoint: string
  health_score: number
  error_count: number
  last_error: string | null
  circuit_breaker_state: 'closed' | 'open' | 'half_open'
  reconcile_interval_seconds: number
  last_reconcile_at: string | null
  config_secret_ref: string | null
  created_at: string
}

export interface AdapterFormData {
  name: string
  type: string
  container_name: string
  endpoint: string
  metrics_endpoint: string
  reconcile_interval_seconds: number
  credentials: Record<string, any>
}

export const TYPE_PORTS: Record<string, number> = {
  vmware: 8081, kubernetes: 8082, netapp: 8083,
  network: 8084, veeam: 8085, k10: 8086, commvault: 8087,
}
export const TYPE_CONTAINER: Record<string, string> = {
  vmware: 'vmware-adapter', kubernetes: 'kubernetes-adapter',
  netapp: 'netapp-adapter', network: 'network-adapter',
  veeam: 'veeam-adapter', k10: 'k10-adapter', commvault: 'commvault-adapter',
}

export function getDefaultEndpoint(type: string, containerName?: string): string {
  const cn = containerName || TYPE_CONTAINER[type] || `${type}-adapter`
  return `http://${cn}:${TYPE_PORTS[type] || 8080}`
}
// Metrics exposed on same port as main adapter app, at /metrics path
export function getDefaultMetricsEndpoint(type: string, containerName?: string): string {
  const cn = containerName || TYPE_CONTAINER[type] || `${type}-adapter`
  return `http://${cn}:${TYPE_PORTS[type] || 8080}/metrics`
}
export function getDefaultContainerName(type: string): string {
  return TYPE_CONTAINER[type] || `${type}-adapter`
}

export const useAdaptersStore = defineStore('adapters', () => {
  const adapters = ref<Adapter[]>([])
  const loading = ref(false)
  const error = ref<string | null>(null)
  let _pollTimer: ReturnType<typeof setInterval> | null = null

  const activeCount = computed(() => adapters.value.filter(a => a.state === 'active').length)
  const degradedCount = computed(() => adapters.value.filter(a => a.state === 'degraded').length)
  const failedCount = computed(() => adapters.value.filter(a => a.state === 'failed').length)

  function byType(type: string) {
    return adapters.value.filter(a => a.type === type)
  }

  async function fetch() {
    loading.value = true
    error.value = null
    try {
      const res = await client.get('/adapters')
      adapters.value = res.data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
    } finally {
      loading.value = false
    }
  }

  async function register(form: AdapterFormData): Promise<Adapter> {
    let config_secret_ref: string | null = null

    if (Object.keys(form.credentials).length > 0) {
      try {
        const secretName = `adapters/${form.type}/${form.name.replace(/\s+/g, '-')}`
        await client.post('/secrets', {
          name: secretName,
          value: JSON.stringify(form.credentials),
          created_by: 'zenith-ui',
        })
        config_secret_ref = secretName
      } catch (e: any) {
        console.warn('Vault store failed (non-fatal):', e.message)
      }
    }

    const res = await client.post('/adapters', {
      name: form.name,
      type: form.type,
      container_name: form.container_name,
      endpoint: form.endpoint,
      metrics_endpoint: form.metrics_endpoint,
      reconcile_interval_seconds: form.reconcile_interval_seconds,
      config_secret_ref,
      credentials: form.credentials,
    })
    const newAdapter: Adapter = res.data
    adapters.value = [...adapters.value, newAdapter]
    return newAdapter
  }

  async function remove(id: string): Promise<void> {
    await client.delete(`/adapters/${id}`)
    adapters.value = adapters.value.filter(a => a.id !== id)
  }

  async function reconnect(id: string): Promise<void> {
    await client.patch(`/adapters/${id}/state`, { state: 'connecting' })
    await fetch()
  }

  async function start(id: string): Promise<void> {
    await client.post(`/adapters/${id}/start`)
    await fetch()
  }

  async function stop(id: string): Promise<void> {
    await client.post(`/adapters/${id}/stop`)
    await fetch()
  }

  async function restart(id: string): Promise<void> {
    await client.post(`/adapters/${id}/restart`)
    await fetch()
  }

  async function containerStatus(id: string): Promise<string> {
    const res = await client.get(`/adapters/${id}/container-status`)
    return res.data.docker_status
  }

  async function fetchLogs(id: string, tail = 150): Promise<{ logs: string; last_error: string | null; error_count: number; docker_status: string; container: string }> {
    const res = await client.get(`/adapters/${id}/logs`, { params: { tail } })
    return res.data
  }

  function startPolling(intervalMs = 30_000): void {
    fetch()
    _pollTimer = setInterval(fetch, intervalMs)
  }

  function stopPolling(): void {
    if (_pollTimer) { clearInterval(_pollTimer); _pollTimer = null }
  }

  return {
    adapters, loading, error,
    activeCount, degradedCount, failedCount, byType,
    fetch, register, remove, reconnect, start, stop, restart, containerStatus, fetchLogs,
    startPolling, stopPolling,
  }
})
