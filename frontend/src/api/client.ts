import axios from 'axios'
import type { AxiosInstance, AxiosError } from 'axios'

const client: AxiosInstance = axios.create({
  baseURL: '/api/v1',
  timeout: 30_000,
  headers: { 'Content-Type': 'application/json' },
})

client.interceptors.request.use((config) => {
  const token = localStorage.getItem('zenith_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

client.interceptors.response.use(
  (res) => res,
  (err: AxiosError) => {
    if (err.response?.status === 401) {
      localStorage.removeItem('zenith_token')
      window.location.href = '/login'
    }
    return Promise.reject(err)
  }
)

export default client

// ── Typed API helpers ─────────────────────────────────────────────────────────

export const authApi = {
  login: (username: string, password: string) =>
    client.post('/auth/login', { username, password }),
  me: () => client.get('/auth/me'),
}

export const inventoryApi = {
  vms: (params?: Record<string, string>) => client.get('/inventory/vms', { params }),
  hosts: (params?: Record<string, string>) => client.get('/inventory/hosts', { params }),
  volumes: () => client.get('/inventory/storage/volumes'),
  luns: () => client.get('/inventory/storage/luns'),
  datastores: () => client.get('/inventory/storage/datastores'),
  networkDevices: () => client.get('/inventory/network/devices'),
  ports: () => client.get('/inventory/network/ports'),
  vlans: () => client.get('/inventory/network/vlans'),
  clusters: () => client.get('/inventory/kubernetes/clusters'),
  nodes: () => client.get('/inventory/kubernetes/nodes'),
  pods: () => client.get('/inventory/kubernetes/pods'),
  physical: () => client.get('/inventory/physical'),
  backupJobs: () => client.get('/inventory/backup/jobs'),
  restorePoints: () => client.get('/inventory/backup/restore-points'),
  search: (q: string, type?: string) => client.get('/inventory/search', { params: { q, entity_type: type } }),
}

export const adaptersApi = {
  list: () => client.get('/adapters'),
  get: (id: string) => client.get(`/adapters/${id}`),
  register: (data: object) => client.post('/adapters', data),
  delete: (id: string) => client.delete(`/adapters/${id}`),
  updateState: (id: string, state: string) => client.patch(`/adapters/${id}/state`, { state }),
}

export const operationsApi = {
  list: (status?: string) => client.get('/operations', { params: { status } }),
  get: (id: string) => client.get(`/operations/${id}`),
  submit: (data: object) => client.post('/operations', data),
}

export const graphApi = {
  topology: () => client.get('/graph/topology'),
  blastRadius: (nodeId: string) => client.get(`/graph/nodes/${nodeId}/blast-radius`),
  dependencies: (nodeId: string) => client.get(`/graph/nodes/${nodeId}/dependencies`),
}

export const systemApi = {
  health: () => client.get('/system/health'),
  version: () => client.get('/system/version'),
}
