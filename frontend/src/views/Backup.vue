<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">Backup Intelligence</h1>
          <div class="page-sub">Jobs, restore points, and protection coverage</div>
        </div>
        <div class="header-actions">
          <button class="btn btn-secondary" @click="loadAll">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M4 10a6 6 0 1 0 6-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M4 6v4h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>
      </div>

      <!-- Summary Cards -->
      <div class="stats-row">
        <div class="stat-card">
          <div class="stat-label">Total Jobs</div>
          <div class="stat-value">{{ jobs.length }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Active Jobs</div>
          <div class="stat-value text-success">{{ activeJobs }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Failed Jobs</div>
          <div class="stat-value" :class="failedJobs > 0 ? 'text-danger' : ''">{{ failedJobs }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Restore Points</div>
          <div class="stat-value">{{ restorePoints.length }}</div>
        </div>
      </div>

      <!-- Tabs -->
      <div class="tab-bar">
        <button :class="['tab-btn', activeTab === 'jobs' && 'active']" @click="activeTab = 'jobs'">
          Backup Jobs <span class="tab-count">{{ jobs.length }}</span>
        </button>
        <button :class="['tab-btn', activeTab === 'restore-points' && 'active']" @click="activeTab = 'restore-points'">
          Restore Points <span class="tab-count">{{ restorePoints.length }}</span>
        </button>
      </div>

      <!-- Backup Jobs Tab -->
      <div v-if="activeTab === 'jobs'" class="content-card">
        <div class="table-toolbar">
          <input v-model="jobSearch" type="text" class="search-input" placeholder="Search jobs…" />
          <select v-model="jobStatusFilter" class="form-select filter-select">
            <option value="">All statuses</option>
            <option value="active">Active</option>
            <option value="inactive">Inactive</option>
            <option value="error">Error</option>
            <option value="unknown">Unknown</option>
          </select>
          <select v-model="jobAdapterFilter" class="form-select filter-select">
            <option value="">All adapters</option>
            <option v-for="a in jobAdapters" :key="a">{{ a }}</option>
          </select>
        </div>

        <div v-if="loadingJobs" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="filteredJobs.length === 0" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><path d="M10 36V20l14-10 14 10v16H10z" stroke="#9ba8b8" stroke-width="1.5" stroke-linejoin="round"/><path d="M18 36v-8h12v8" stroke="#9ba8b8" stroke-width="1.5" stroke-linejoin="round"/><circle cx="38" cy="38" r="8" fill="#f8f9fb" stroke="#9ba8b8" stroke-width="1.5"/><path d="M34 38h8M38 34v8" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
          <p class="empty-text">No backup jobs found</p>
          <p class="empty-sub">Connect a backup adapter (Veeam, K10, Commvault) to populate this view.</p>
        </div>
        <table v-else class="data-table">
          <thead>
            <tr>
              <th @click="sortBy('name')" class="sortable">Name <sort-icon :field="'name'" :sort="sort" /></th>
              <th>Type</th>
              <th>Status</th>
              <th>Source</th>
              <th @click="sortBy('protected_objects')" class="sortable">Protected Objects</th>
              <th>Last Run</th>
              <th>Tags</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="j in paginatedJobs" :key="j.id" @click="selectJob(j)" :class="{ selected: selectedJob?.id === j.id }">
              <td class="fw-500">{{ j.name }}</td>
              <td><span class="badge badge-info">{{ j.type_data?.job_type || j.metadata?.job_type || '—' }}</span></td>
              <td><span :class="statusBadge(j.status)">{{ j.status }}</span></td>
              <td class="text-muted">{{ adapterName(j) }}</td>
              <td class="text-muted">{{ j.metadata?.job_object_count ?? j.metadata?.protected_vms ?? '—' }}</td>
              <td class="text-muted">{{ j.metadata?.last_run ? formatDate(j.metadata.last_run) : '—' }}</td>
              <td>
                <div class="tag-list">
                  <span v-for="t in (j.all_tags || []).slice(0,3)" :key="t" class="tag-chip">{{ t }}</span>
                  <span v-if="(j.all_tags || []).length > 3" class="tag-more">+{{ (j.all_tags || []).length - 3 }}</span>
                </div>
              </td>
              <td><button class="btn btn-sm btn-secondary" @click.stop="selectJob(j)">Details</button></td>
            </tr>
          </tbody>
        </table>
        <div v-if="filteredJobs.length > pageSize" class="pagination">
          <button class="btn btn-sm btn-secondary" :disabled="page === 1" @click="page--">&#8592; Prev</button>
          <span class="page-info">{{ page }} / {{ Math.ceil(filteredJobs.length / pageSize) }}</span>
          <button class="btn btn-sm btn-secondary" :disabled="page >= Math.ceil(filteredJobs.length / pageSize)" @click="page++">Next &#8594;</button>
        </div>
      </div>

      <!-- Restore Points Tab -->
      <div v-if="activeTab === 'restore-points'" class="content-card">
        <div class="table-toolbar">
          <input v-model="rpSearch" type="text" class="search-input" placeholder="Search restore points…" />
        </div>
        <div v-if="loadingRPs" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="filteredRPs.length === 0" class="empty-state">
          <p class="empty-text">No restore points found</p>
          <p class="empty-sub">Restore points appear after backup jobs complete successfully.</p>
        </div>
        <table v-else class="data-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Status</th>
              <th>Source</th>
              <th>Size</th>
              <th>Created</th>
              <th>Tags</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="rp in paginatedRPs" :key="rp.id" @click="selectRP(rp)" :class="{ selected: selectedRP?.id === rp.id }">
              <td class="fw-500">{{ rp.name }}</td>
              <td><span :class="statusBadge(rp.status)">{{ rp.status }}</span></td>
              <td class="text-muted">{{ adapterName(rp) }}</td>
              <td class="text-muted">{{ rp.metadata?.size_gb ? `${Number(rp.metadata.size_gb).toFixed(1)} GB` : '—' }}</td>
              <td class="text-muted">{{ rp.created_at ? formatDate(rp.created_at) : '—' }}</td>
              <td>
                <div class="tag-list">
                  <span v-for="t in (rp.all_tags || []).slice(0,3)" :key="t" class="tag-chip">{{ t }}</span>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-if="filteredRPs.length > pageSize" class="pagination">
          <button class="btn btn-sm btn-secondary" :disabled="rpPage === 1" @click="rpPage--">&#8592; Prev</button>
          <span class="page-info">{{ rpPage }} / {{ Math.ceil(filteredRPs.length / pageSize) }}</span>
          <button class="btn btn-sm btn-secondary" :disabled="rpPage >= Math.ceil(filteredRPs.length / pageSize)" @click="rpPage++">Next &#8594;</button>
        </div>
      </div>
    </div>

    <!-- Detail Side Panel -->
    <Teleport to="body">
      <div v-if="selectedJob || selectedRP" class="detail-overlay" @click.self="selectedJob = null; selectedRP = null">
        <div class="detail-panel">
          <div class="dp-header">
            <span class="dp-title">{{ (selectedJob || selectedRP)!.name }}</span>
            <button class="modal-close" @click="selectedJob = null; selectedRP = null">&#x2715;</button>
          </div>
          <div class="dp-body" v-if="selectedJob || selectedRP">
            <div v-for="(v, k) in identityFields(selectedJob || selectedRP)" :key="k" class="kv-row">
              <span class="kv-key">{{ k }}</span>
              <span class="kv-val">{{ v }}</span>
            </div>
            <div class="section-label">Metadata</div>
            <div v-for="(v, k) in (selectedJob || selectedRP)!.metadata" :key="k" class="kv-row">
              <span class="kv-key">{{ k }}</span>
              <span class="kv-val">{{ formatMetaVal(v) }}</span>
            </div>
            <div v-if="(selectedJob || selectedRP)!.all_tags?.length" class="section-label">Tags</div>
            <div v-if="(selectedJob || selectedRP)!.all_tags?.length" class="tag-wrap">
              <span v-for="t in (selectedJob || selectedRP)!.all_tags" :key="t" class="tag-chip">{{ t }}</span>
            </div>

            <!-- Job actions -->
            <template v-if="selectedJob">
              <div class="section-label">Actions</div>
              <div class="action-row">
                <button class="btn btn-sm btn-secondary" :disabled="opLoading" @click="submitBackupOp('backup.trigger', selectedJob!)">
                  <span v-if="opLoading && opLoadingType === 'backup.trigger'" class="spinner-xs"></span>
                  Run Now
                </button>
                <button class="btn btn-sm btn-secondary btn-danger-soft" :disabled="opLoading" @click="submitBackupOp('backup.stop', selectedJob!)">
                  <span v-if="opLoading && opLoadingType === 'backup.stop'" class="spinner-xs"></span>
                  Stop
                </button>
              </div>
              <div v-if="opResult" :class="['op-feedback', opResult.status === 'completed' ? 'op-ok' : 'op-err']">
                {{ opResult.status === 'completed' ? 'Operation accepted' : (opResult.error_message || 'Operation failed') }}
              </div>
              <div v-if="opError" class="op-feedback op-err">{{ opError }}</div>
            </template>

            <!-- Restore point actions -->
            <template v-if="selectedRP">
              <div class="section-label">Actions</div>
              <div class="ir-form">
                <label class="ir-label">New VM Name</label>
                <input v-model="irVmName" type="text" class="ir-input" placeholder="e.g. recovered-vm-01" />
              </div>
              <div class="action-row" style="margin-top:8px">
                <button class="btn btn-sm btn-secondary" :disabled="opLoading || !irVmName.trim()" @click="submitInstantRecovery">
                  <span v-if="opLoading" class="spinner-xs"></span>
                  Instant Recovery
                </button>
              </div>
              <div v-if="opResult" :class="['op-feedback', opResult.status === 'completed' ? 'op-ok' : 'op-err']">
                {{ opResult.status === 'completed' ? 'Instant recovery started' : (opResult.error_message || 'Failed') }}
              </div>
              <div v-if="opError" class="op-feedback op-err">{{ opError }}</div>
            </template>
          </div>
        </div>
      </div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import client from '@/api/client'
import { useAuthStore } from '@/stores/auth'

interface Entity { id: string; name: string; type: string; status: string; external_id: string; metadata: Record<string, any>; type_data: Record<string, any>; all_tags: string[]; source_adapter_id: string; created_at: string }

const authStore = useAuthStore()

const jobs = ref<Entity[]>([])
const restorePoints = ref<Entity[]>([])
const loadingJobs = ref(false)
const loadingRPs = ref(false)
const activeTab = ref<'jobs' | 'restore-points'>('jobs')

const jobSearch = ref('')
const jobStatusFilter = ref('')
const jobAdapterFilter = ref('')
const rpSearch = ref('')

const sort = ref({ field: 'name', asc: true })
const page = ref(1)
const rpPage = ref(1)
const pageSize = 25

const selectedJob = ref<Entity | null>(null)
const selectedRP = ref<Entity | null>(null)

// Operation state
const opLoading = ref(false)
const opLoadingType = ref('')
const opResult = ref<any>(null)
const opError = ref('')
const irVmName = ref('')

watch([selectedJob, selectedRP], () => {
  opResult.value = null
  opError.value = ''
  irVmName.value = ''
})

const activeJobs = computed(() => jobs.value.filter(j => j.status === 'active').length)
const failedJobs = computed(() => jobs.value.filter(j => j.status === 'error').length)
const jobAdapters = computed(() => [...new Set(jobs.value.map(j => j.source_adapter_id))].filter(Boolean))

function sortBy(f: string) {
  if (sort.value.field === f) sort.value.asc = !sort.value.asc
  else { sort.value.field = f; sort.value.asc = true }
}

const filteredJobs = computed(() => {
  let data = jobs.value
  if (jobSearch.value) { const q = jobSearch.value.toLowerCase(); data = data.filter(j => j.name.toLowerCase().includes(q)) }
  if (jobStatusFilter.value) data = data.filter(j => j.status === jobStatusFilter.value)
  if (jobAdapterFilter.value) data = data.filter(j => j.source_adapter_id === jobAdapterFilter.value)
  const f = sort.value.field
  data = [...data].sort((a, b) => {
    const av = f === 'protected_objects' ? (a.metadata?.job_object_count ?? 0) : (a as any)[f] ?? ''
    const bv = f === 'protected_objects' ? (b.metadata?.job_object_count ?? 0) : (b as any)[f] ?? ''
    return sort.value.asc ? (av > bv ? 1 : -1) : (av < bv ? 1 : -1)
  })
  return data
})

const paginatedJobs = computed(() => {
  const s = (page.value - 1) * pageSize
  return filteredJobs.value.slice(s, s + pageSize)
})

const filteredRPs = computed(() => {
  if (!rpSearch.value) return restorePoints.value
  const q = rpSearch.value.toLowerCase()
  return restorePoints.value.filter(r => r.name.toLowerCase().includes(q))
})

const paginatedRPs = computed(() => {
  const s = (rpPage.value - 1) * pageSize
  return filteredRPs.value.slice(s, s + pageSize)
})

async function loadAll() {
  loadingJobs.value = true; loadingRPs.value = true
  try { jobs.value = (await client.get('/inventory/backup/jobs')).data } catch { }
  finally { loadingJobs.value = false }
  try { restorePoints.value = (await client.get('/inventory/backup/restore-points')).data } catch { }
  finally { loadingRPs.value = false }
}

async function submitBackupOp(type: string, entity: Entity) {
  opLoading.value = true
  opLoadingType.value = type
  opResult.value = null
  opError.value = ''
  try {
    const r = await client.post('/operations', {
      type,
      target_entity_id: entity.id,
      target_adapter_id: entity.source_adapter_id,
      parameters: { source_id: entity.external_id ?? '' },
      requested_by: authStore.userId ?? '00000000-0000-0000-0000-000000000000',
      reason: 'Requested from Backup UI',
    })
    opResult.value = r.data
  } catch (e: any) {
    opError.value = e.response?.data?.detail || e.message || 'Request failed'
  } finally {
    opLoading.value = false
    opLoadingType.value = ''
  }
}

async function submitInstantRecovery() {
  if (!selectedRP.value || !irVmName.value.trim()) return
  opLoading.value = true
  opLoadingType.value = 'backup.instant_recovery'
  opResult.value = null
  opError.value = ''
  try {
    const r = await client.post('/operations', {
      type: 'backup.instant_recovery',
      target_entity_id: selectedRP.value.id,
      target_adapter_id: selectedRP.value.source_adapter_id,
      parameters: {
        source_id: selectedRP.value.external_id ?? '',
        vm_name: irVmName.value.trim(),
      },
      requested_by: authStore.userId ?? '00000000-0000-0000-0000-000000000000',
      reason: 'Instant recovery from Backup UI',
    })
    opResult.value = r.data
  } catch (e: any) {
    opError.value = e.response?.data?.detail || e.message || 'Request failed'
  } finally {
    opLoading.value = false
    opLoadingType.value = ''
  }
}

onMounted(loadAll)

function selectJob(j: Entity) { selectedJob.value = j; selectedRP.value = null }
function selectRP(r: Entity) { selectedRP.value = r; selectedJob.value = null }

function adapterName(e: Entity) { return e.source_adapter_id ? e.source_adapter_id.slice(0, 8) + '…' : '—' }

function statusBadge(s: string) {
  const m: Record<string, string> = { active: 'badge badge-success', inactive: 'badge badge-inactive', error: 'badge badge-danger', unknown: 'badge badge-warning', maintenance: 'badge badge-warning' }
  return m[s] || 'badge badge-inactive'
}

function formatDate(iso: string) {
  try { return new Date(iso).toLocaleString(undefined, { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }
  catch { return iso }
}

function formatMetaVal(v: any): string {
  if (v === null || v === undefined) return '—'
  if (typeof v === 'object') return JSON.stringify(v)
  return String(v)
}

function identityFields(e: Entity | null) {
  if (!e) return {}
  return { ID: e.id, Type: e.type, Status: e.status, 'Adapter ID': e.source_adapter_id, Created: formatDate(e.created_at) }
}
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.header-actions { display: flex; gap: 8px; }

.stats-row { display: flex; gap: 12px; padding: 0 28px 16px; }
.stat-card { flex: 1; background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; padding: 14px 16px; }
.stat-label { font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); margin-bottom: 6px; }
.stat-value { font-size: 28px; font-weight: 700; color: var(--color-text); }
.text-success { color: #2bb573; }
.text-danger { color: #e2231a; }

.tab-bar { display: flex; border-bottom: 1px solid var(--color-border); padding: 0 28px; background: var(--color-surface); }
.tab-btn { padding: 10px 18px; font-size: 13px; font-weight: 500; color: var(--color-text-muted); border: none; background: none; cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; }
.tab-btn.active { color: var(--color-blue); border-bottom-color: var(--color-blue); }
.tab-btn:hover:not(.active) { color: var(--color-text); }
.tab-count { background: #eef2f7; border-radius: 10px; padding: 1px 7px; font-size: 11px; margin-left: 6px; }

.content-card { flex: 1; background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 16px 28px; overflow: auto; display: flex; flex-direction: column; }

.table-toolbar { display: flex; gap: 10px; align-items: center; padding: 12px 14px; border-bottom: 1px solid var(--color-border); }
.search-input { flex: 1; padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; max-width: 280px; }
.search-input:focus { outline: none; border-color: var(--color-blue); }
.filter-select { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; min-width: 120px; }
.form-select { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; }

.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 64px 24px; gap: 12px; flex: 1; }
.empty-icon { width: 48px; height: 48px; }
.empty-text { font-size: 14px; font-weight: 500; color: var(--color-text); margin: 0; }
.empty-sub { font-size: 12px; color: var(--color-text-muted); text-align: center; max-width: 400px; margin: 0; }

.data-table { width: 100%; border-collapse: collapse; }
.data-table th { padding: 10px 14px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); background: #f8f9fb; text-align: left; white-space: nowrap; }
.data-table th.sortable { cursor: pointer; user-select: none; }
.data-table th.sortable:hover { color: var(--color-blue); }
.data-table td { padding: 11px 14px; font-size: 13px; color: var(--color-text); border-bottom: 1px solid #f0f2f5; vertical-align: middle; }
.data-table tbody tr:hover { background: #f8fafc; cursor: pointer; }
.data-table tbody tr.selected { background: #eef8fd; }
.data-table tbody tr:last-child td { border-bottom: none; }
.fw-500 { font-weight: 500; }
.text-muted { color: var(--color-text-muted); }

.tag-list { display: flex; gap: 4px; flex-wrap: wrap; }
.tag-chip { background: #eef2f7; color: #4a5568; font-size: 11px; padding: 2px 7px; border-radius: 10px; }
.tag-more { font-size: 11px; color: var(--color-text-muted); }
.tag-wrap { display: flex; flex-wrap: wrap; gap: 6px; padding: 4px 0 8px; }

.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-success { background: #e8f8f1; color: #1a7a4a; }
.badge-danger { background: #fce9e8; color: #b91c1c; }
.badge-warning { background: #fef3cd; color: #92400e; }
.badge-info { background: #e6f6fc; color: #0369a1; }
.badge-inactive { background: #f0f2f5; color: #6b7a8f; }

.pagination { display: flex; align-items: center; justify-content: center; gap: 12px; padding: 12px; border-top: 1px solid var(--color-border); }
.page-info { font-size: 13px; color: var(--color-text-muted); }

.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; transition: background 0.15s; }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover:not(:disabled) { background: #f5f7fa; }
.btn-sm { padding: 4px 10px; font-size: 12px; }
.btn-icon { width: 16px; height: 16px; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }

.detail-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.3); z-index: 1000; display: flex; justify-content: flex-end; }
.detail-panel { width: 420px; background: #fff; height: 100%; overflow-y: auto; box-shadow: -4px 0 16px rgba(0,0,0,0.12); display: flex; flex-direction: column; }
.dp-header { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; flex-shrink: 0; }
.dp-title { font-size: 14px; font-weight: 600; color: var(--color-text); word-break: break-all; }
.dp-body { padding: 20px; flex: 1; }
.kv-row { display: flex; justify-content: space-between; align-items: flex-start; padding: 7px 0; border-bottom: 1px solid #f0f2f5; font-size: 13px; gap: 12px; }
.kv-key { font-weight: 600; color: var(--color-text-muted); font-size: 12px; white-space: nowrap; }
.kv-val { color: var(--color-text); word-break: break-all; text-align: right; }
.section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--color-text-muted); margin: 16px 0 8px; }
.modal-close { background: none; border: none; font-size: 16px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-close:hover { background: #f0f2f5; }
.spinner { width: 20px; height: 20px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
.spinner-xs { width: 11px; height: 11px; border: 2px solid rgba(0,0,0,0.15); border-top-color: currentColor; border-radius: 50%; animation: spin 0.6s linear infinite; display: inline-block; vertical-align: middle; margin-right: 4px; }
@keyframes spin { to { transform: rotate(360deg); } }

.action-row { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 4px; }
.btn-danger-soft { color: #b91c1c !important; border-color: #fca5a5 !important; }
.btn-danger-soft:hover:not(:disabled) { background: #fef2f2 !important; }

.ir-form { margin-top: 4px; }
.ir-label { display: block; font-size: 12px; font-weight: 600; color: var(--color-text-muted); margin-bottom: 4px; }
.ir-input { width: 100%; padding: 6px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; }
.ir-input:focus { outline: none; border-color: var(--color-blue); }

.op-feedback { margin-top: 10px; padding: 8px 12px; border-radius: 4px; font-size: 12px; }
.op-ok  { background: #e8f8f1; color: #1a7a4a; }
.op-err { background: #fce9e8; color: #b91c1c; }
</style>
