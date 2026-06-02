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

// ── DR / Failover Plans ───────────────────────────────────────────────────────

export interface FilterRule {
  include_tags: string[]
  exclude_tags: string[]
  match_mode: 'all' | 'any'
  entity_types: string[]
  adapter_ids: string[]
  name_query: string
}

export interface PreviewRow {
  entity_id: string
  entity_name: string
  entity_type: string
  source_adapter_id: string
  external_id: string
  tags: string[]
  metadata: Record<string, any>
  requested_timestamp: string
  recovery_point: { id: string; timestamp: string; source: string; consistency: string; delta_seconds: number } | null
  selected_timestamp: string | null
  delta_seconds: number | null
  delta_human: string | null
  consistency: string | null
  source: string | null
  status: 'pending' | 'resolved' | 'missing' | 'inconsistent' | 'skipped'
  warnings: string[]
  candidate_count: number
  overridden: boolean
  dependencies: string[]
  stage: number
  recoverability_score: number
}

export interface FailoverPlan {
  id: string
  name: string
  description: string | null
  status: 'draft' | 'ready' | 'executing' | 'completed' | 'failed'
  tag_filters: any
  workload_ids: string[]
  is_dynamic: boolean
  resolved_workloads: any[]
  stages: any[]
  pre_scripts: any[]
  post_scripts: any[]
  desired_timestamp: string | null
  estimated_duration_seconds: number | null
  last_executed_at: string | null
  created_at: string
  updated_at: string
  workload_count: number
  stage_count: number
}

export interface PlanExecution {
  id: string
  plan_id: string
  status: string
  is_dry_run: boolean
  current_stage: number
  total_stages: number
  progress_pct: number
  error_message: string | null
  step_results: any[]
  initiated_by: string | null
  started_at: string | null
  completed_at: string | null
  created_at: string
}

export interface SavedFilter {
  id: string
  name: string
  description: string | null
  rule: FilterRule
  created_at: string
  updated_at: string
}

export const drApi = {
  // Plans CRUD
  listPlans: () => client.get<FailoverPlan[]>('/dr/plans'),
  getPlan: (id: string) => client.get<FailoverPlan>(`/dr/plans/${id}`),
  createPlan: (body: Partial<FailoverPlan>) => client.post<FailoverPlan>('/dr/plans', body),
  updatePlan: (id: string, body: Partial<FailoverPlan>) => client.put<FailoverPlan>(`/dr/plans/${id}`, body),
  deletePlan: (id: string) => client.delete(`/dr/plans/${id}`),

  // Executions
  executePlan: (id: string, body: { is_dry_run?: boolean; desired_timestamp?: string; initiated_by?: string }) =>
    client.post<PlanExecution>(`/dr/plans/${id}/execute`, body),
  listExecutions: (planId: string) => client.get<PlanExecution[]>(`/dr/plans/${planId}/executions`),
  getExecution: (execId: string) => client.get<PlanExecution>(`/dr/executions/${execId}`),
  cancelExecution: (execId: string) => client.post(`/dr/executions/${execId}/cancel`),
  rollbackExecution: (execId: string) => client.post(`/dr/executions/${execId}/rollback`),
  forceAbortPlan: (planId: string) =>
    client.post<{ plan_id: string; plan_status: string; cancelled_executions: string[] }>(`/dr/plans/${planId}/force-abort`),
  streamExecutionUrl: (execId: string) => `/api/v1/dr/executions/${execId}/stream`,

  // Workload discovery + tags
  eligibleTypes: () => client.get<{ types: string[] }>('/dr/eligible-types'),
  tagCatalog: () => client.get<{ tags_by_source: Record<string, string[]>; tag_counts: Record<string, number>; all_tags: string[] }>('/dr/tags'),
  discoverWorkloads: (rule: FilterRule) =>
    client.post<{ workloads: any[]; total: number; counts: Record<string, number>; rule: FilterRule }>('/dr/workloads/discover', { rule }),
  previewFilter: (rule: FilterRule, limit = 200) =>
    client.post<{ total: number; counts: Record<string, number>; sample: any[]; truncated: boolean }>('/dr/workloads/preview-filter', { rule, limit }),

  refreshSources: () =>
    client.post<{ triggered: number; results: { id: string; name: string; status: string; error?: string }[] }>('/dr/refresh-sources'),

  listWorkloadRestorePoints: (entityId: string, source: 'replica' | 'backup' | 'all' = 'replica') =>
    client.get<{
      entity_id: string
      entity_name: string
      source: string
      points: { id: string; name: string; object_name: string; timestamp: string | null; source: string; algorithm: string; consistency: string; backup_size_gb: number | null }[]
    }>(`/dr/workloads/${entityId}/restore-points`, { params: { source } }),

  // Wizard
  wizardPreview: (body: {
    rule?: FilterRule
    workload_ids?: string[]
    desired_timestamp: string
    overrides?: Record<string, any>
  }) => client.post<{
    workloads: any[]
    preview_rows: PreviewRow[]
    dependencies: Record<string, string[]>
    stage_assignment: Record<string, number>
    summary: { total: number; resolved: number; missing: number; skipped: number; warnings: number; score: number; earliest_common: string | null }
    rule: FilterRule
    desired_timestamp: string
  }>('/dr/wizard/preview', body),

  wizardSnap: (body: { rule?: FilterRule; workload_ids?: string[]; desired_timestamp: string }) =>
    client.post('/dr/wizard/snap-to-common', body),

  wizardCompile: (body: { preview_rows: PreviewRow[]; pre_scripts?: any[]; post_scripts?: any[] }) =>
    client.post<{ resolved_workloads: any[]; stages: any[]; estimated_duration_seconds: number; total_steps: number }>('/dr/wizard/compile', body),

  wizardValidate: (body: { resolved_workloads: any[]; desired_timestamp: string }) =>
    client.post<{ valid: boolean; issues: { entity_id: string; severity: string; issue: string }[]; checked: number }>('/dr/wizard/validate', body),

  // Saved filters
  listFilters: () => client.get<SavedFilter[]>('/dr/filters'),
  createFilter: (body: { name: string; description?: string; rule: FilterRule }) => client.post<SavedFilter>('/dr/filters', body),
  updateFilter: (id: string, body: Partial<SavedFilter>) => client.put<SavedFilter>(`/dr/filters/${id}`, body),
  deleteFilter: (id: string) => client.delete(`/dr/filters/${id}`),
}
