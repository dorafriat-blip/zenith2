<template>
  <AppLayout>
    <div class="inventory-page">
      <div class="page-header">
        <div>
          <h1 class="page-title">Inventory</h1>
          <p class="page-sub">{{ totalEntities }} total &nbsp;·&nbsp; <span style="color:var(--color-blue)">{{ filteredEntities.length }} shown</span></p>
        </div>
        <div class="header-actions">
          <div class="search-wrap">
            <svg viewBox="0 0 16 16" fill="none"><circle cx="6.5" cy="6.5" r="4.5" stroke="currentColor" stroke-width="1.2"/><path d="M10 10l3.5 3.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
            <input v-model="searchQuery" type="text" placeholder="Search by name or ID…" @input="onSearch" />
            <span v-if="searchQuery" class="search-clear" @click="clearSearch">×</span>
          </div>
          <button class="btn btn-secondary" @click="exportCsv">
            <svg viewBox="0 0 20 20" fill="none"><path d="M10 3v9M7 9l3 3 3-3M4 13v3a1 1 0 001 1h10a1 1 0 001-1v-3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Export
          </button>
          <button class="btn btn-secondary" @click="refresh">
            <svg viewBox="0 0 20 20" fill="none"><path d="M4 10a6 6 0 016-6 6 6 0 014.24 1.76L16 7.5M16 3v4.5h-4.5M16 10a6 6 0 01-6 6 6 6 0 01-4.24-1.76L4 12.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>
      </div>

      <div class="tab-bar">
        <button v-for="tab in tabs" :key="tab.key" class="tab-btn" :class="{ 'tab-active': activeTab === tab.key }" @click="switchTab(tab.key)">
          {{ tab.label }}<span class="tab-count">{{ store.entities[tab.key].length }}</span>
        </button>
      </div>

      <div class="filters-row">
        <div class="filter-left">
          <select v-model="adapterFilter" class="form-select filter-select">
            <option value="">All Adapters</option>
            <option v-for="a in adapterStore.adapters" :key="a.id" :value="a.id">{{ a.name }}</option>
          </select>
          <select v-model="statusFilter" class="form-select filter-select">
            <option value="">All Statuses</option>
            <option value="active">Active</option><option value="inactive">Inactive</option>
            <option value="error">Error</option><option value="unknown">Unknown</option>
            <option value="maintenance">Maintenance</option>
          </select>
        </div>
        <div class="filter-right">
          <span class="result-count">{{ filteredEntities.length }} results</span>
          <select v-model="pageSize" class="form-select filter-select" style="width:110px">
            <option :value="25">25 / page</option><option :value="50">50 / page</option><option :value="100">100 / page</option>
          </select>
        </div>
      </div>

      <div class="card table-card">
        <div v-if="isLoading" class="table-loading">
          <div class="spinner-circle"></div>Loading entities…
        </div>
        <div v-else-if="!store.entities[activeTab].length" class="empty-state">
          <svg viewBox="0 0 64 64" fill="none"><rect x="8" y="8" width="48" height="48" rx="4" stroke="#dde3ea" stroke-width="2"/><path d="M8 20h48M20 8v12M44 8v12" stroke="#dde3ea" stroke-width="2" stroke-linecap="round"/><path d="M20 36h24M20 44h16" stroke="#dde3ea" stroke-width="2" stroke-linecap="round"/></svg>
          <p>No {{ tabs.find(t=>t.key===activeTab)?.label.toLowerCase() }} found</p>
          <span class="empty-hint">Connect an adapter to populate inventory</span>
        </div>
        <div v-else-if="!filteredEntities.length" class="empty-state">
          <svg viewBox="0 0 64 64" fill="none"><circle cx="28" cy="28" r="18" stroke="#dde3ea" stroke-width="2"/><path d="M41 41l12 12M21 28h14M28 21v14" stroke="#dde3ea" stroke-width="2" stroke-linecap="round"/></svg>
          <p>No results match your filters</p>
          <button class="btn btn-secondary" @click="clearFilters">Clear filters</button>
        </div>
        <template v-else>
          <table class="data-table">
            <thead>
              <tr>
                <th @click="sort('name')" class="sortable">Name <span class="sort-icon">{{ sortCol==='name'?(sortDir==='asc'?'↑':'↓'):'↕' }}</span></th>
                <th @click="sort('status')" class="sortable">Status <span class="sort-icon">{{ sortCol==='status'?(sortDir==='asc'?'↑':'↓'):'↕' }}</span></th>
                <th @click="sort('type')" class="sortable">Type <span class="sort-icon">{{ sortCol==='type'?(sortDir==='asc'?'↑':'↓'):'↕' }}</span></th>
                <th>Adapter</th>
                <th @click="sort('last_seen_at')" class="sortable">Last Seen <span class="sort-icon">{{ sortCol==='last_seen_at'?(sortDir==='asc'?'↑':'↓'):'↕' }}</span></th>
                <th style="width:48px"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="entity in displayEntities" :key="entity.id" @click="selectEntity(entity)" :class="{ 'row-selected': selectedEntity?.id === entity.id }">
                <td class="name-cell">
                  <div class="entity-name">{{ entity.name }}</div>
                  <div class="entity-id">{{ entity.external_id }}</div>
                </td>
                <td>
                  <span class="badge" :class="statusBadgeClass(entity.status)">
                    <span class="badge-dot"></span>{{ entity.status }}
                  </span>
                </td>
                <td><span class="type-pill">{{ entity.type.replace(/_/g,' ') }}</span></td>
                <td class="adapter-cell">{{ adapterName(entity.source_adapter_id) }}</td>
                <td class="time-cell">{{ relativeTime(entity.last_seen_at) }}</td>
                <td @click.stop>
                  <div class="row-actions-wrap">
                    <button class="row-btn" @click.stop="selectEntity(entity)" title="Details">
                      <svg viewBox="0 0 16 16" fill="none"><path d="M6 3h7v7M13 3L6 10" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                    </button>
                    <div v-if="entityOps(entity).length" class="actions-menu-wrap">
                      <button
                        class="actions-btn"
                        :class="{ active: activeMenuId === entity.id }"
                        @click.stop="toggleMenu(entity, $event)"
                        title="Actions"
                      >
                        Actions
                        <svg viewBox="0 0 10 6" fill="none" class="chevron"><path d="M1 1l4 4 4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                      </button>
                      <div v-if="activeMenuId === entity.id" class="actions-dropdown" :class="{ 'dropdown-up': menuOpenUpward }">
                        <button
                          v-for="op in entityOps(entity)"
                          :key="op.type"
                          :class="['dropdown-item', op.danger && 'dropdown-item-danger']"
                          @click.stop="openOpModalFor(entity, op)"
                        >{{ op.label }}</button>
                      </div>
                    </div>
                  </div>
                </td>
              </tr>
            </tbody>
          </table>
          <div v-if="totalPages > 1" class="pagination">
            <button class="page-btn" :disabled="currentPage === 1" @click="currentPage--">
              <svg viewBox="0 0 16 16" fill="none"><path d="M10 4L6 8l4 4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
            <template v-for="p in pageNumbers" :key="p">
              <button v-if="p !== '...'" class="page-btn" :class="{ 'page-active': p === currentPage }" @click="currentPage = +p">{{ p }}</button>
              <span v-else class="page-ellipsis">…</span>
            </template>
            <button class="page-btn" :disabled="currentPage === totalPages" @click="currentPage++">
              <svg viewBox="0 0 16 16" fill="none"><path d="M6 4l4 4-4 4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            </button>
            <span class="page-info">{{ (currentPage-1)*pageSize+1 }}–{{ Math.min(currentPage*pageSize, filteredEntities.length) }} of {{ filteredEntities.length }}</span>
          </div>
        </template>
      </div>
    </div>

    <Transition name="slideover">
      <div v-if="selectedEntity" class="slideover-backdrop" @click.self="selectedEntity = null">
        <div class="slideover">
          <div class="so-header">
            <div>
              <h2 class="so-title">{{ selectedEntity.name }}</h2>
              <div class="so-sub">{{ selectedEntity.type.replace(/_/g,' ') }} &nbsp;·&nbsp; {{ adapterName(selectedEntity.source_adapter_id) }}</div>
            </div>
            <div class="so-header-right">
              <span class="badge" :class="statusBadgeClass(selectedEntity.status)"><span class="badge-dot"></span>{{ selectedEntity.status }}</span>
              <button class="so-close" @click="selectedEntity = null">
                <svg viewBox="0 0 20 20" fill="none"><path d="M5 5l10 10M15 5L5 15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
              </button>
            </div>
          </div>
          <div class="so-body">
            <div class="so-section">
              <div class="so-section-label">Identity</div>
              <table class="kv-table">
                <tr><td class="kv-key">ID</td><td class="kv-val mono">{{ selectedEntity.id }}</td></tr>
                <tr><td class="kv-key">External ID</td><td class="kv-val mono">{{ selectedEntity.external_id }}</td></tr>
                <tr><td class="kv-key">Source Adapter</td><td class="kv-val">{{ adapterName(selectedEntity.source_adapter_id) }}</td></tr>
                <tr><td class="kv-key">Created</td><td class="kv-val">{{ formatDate(selectedEntity.created_at) }}</td></tr>
                <tr><td class="kv-key">Updated</td><td class="kv-val">{{ formatDate(selectedEntity.updated_at) }}</td></tr>
                <tr><td class="kv-key">Last Seen</td><td class="kv-val">{{ formatDate(selectedEntity.last_seen_at) }}</td></tr>
              </table>
            </div>
            <div v-if="Object.keys(selectedEntity.metadata).length" class="so-section">
              <div class="so-section-label">Metadata</div>
              <table class="kv-table">
                <tr v-for="(val, key) in selectedEntity.metadata" :key="key">
                  <td class="kv-key">{{ key }}</td><td class="kv-val mono">{{ formatVal(val) }}</td>
                </tr>
              </table>
            </div>
            <!-- Adapter tags (read-only) -->
            <div v-if="selectedEntity.tags?.length" class="so-section">
              <div class="so-section-label">Adapter Tags</div>
              <div class="tag-list">
                <span v-for="tag in selectedEntity.tags" :key="tag" class="tag">{{ tag }}</span>
              </div>
            </div>

            <!-- User tags (editable) -->
            <div class="so-section">
              <div class="so-section-label" style="display:flex;justify-content:space-between;align-items:center">
                User Tags
                <span style="font-size:10px;font-weight:400;text-transform:none;letter-spacing:0;color:var(--color-text-muted)">custom labels</span>
              </div>
              <div class="tag-list" style="margin-bottom:8px">
                <span v-for="tag in editUserTags" :key="tag" class="tag tag-user">
                  {{ tag }}
                  <button class="tag-remove" @click="removeUserTag(tag)">×</button>
                </span>
                <span v-if="!editUserTags.length" style="font-size:12px;color:var(--color-text-muted)">No user tags</span>
              </div>
              <div class="tag-input-row">
                <input
                  v-model="newTagInput"
                  class="form-input tag-input"
                  placeholder="Type tag and press Enter…"
                  :disabled="tagSaving"
                  @keydown.enter.prevent="addUserTag"
                  @keydown.comma.prevent="addUserTag"
                />
                <div v-if="tagSaving" class="spinner-circle sm" style="flex-shrink:0"></div>
                <span v-else style="font-size:11px;color:var(--color-text-muted);flex-shrink:0;white-space:nowrap">↵ to add</span>
              </div>
              <div v-if="tagError" style="font-size:12px;color:#e2231a;margin-top:6px">{{ tagError }}</div>
            </div>

            <!-- Last op result badge (shown in slide-over for context) -->
            <div v-if="lastOp && lastOp._entityId === selectedEntity?.id" :class="['op-result', lastOp.status === 'completed' ? 'op-success' : lastOp.status === 'failed' ? 'op-failed' : 'op-pending']">
              <span class="op-result-type">{{ lastOp.type }}</span>
              <span class="op-result-status">{{ lastOp.status }}</span>
              <span v-if="lastOp.error_message" class="op-result-err">{{ lastOp.error_message }}</span>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- Operation confirm modal -->
    <Teleport to="body">
      <div v-if="opModal" class="modal-backdrop" @click.self="opModal = null">
        <div class="modal-sm">
          <div class="modal-header">
            <span class="modal-title">{{ opModal.label }}</span>
            <button class="so-close" @click="opModal = null">
              <svg viewBox="0 0 20 20" fill="none"><path d="M5 5l10 10M15 5L5 15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            </button>
          </div>
          <div class="modal-body">
            <p class="op-confirm-text">Target: <strong>{{ opTarget?.name }}</strong></p>
            <div v-if="opModal.params" v-for="(pDef, pKey) in opModal.params" :key="pKey" class="form-group-sm">
              <label class="form-label-sm">{{ pDef.label }}</label>
              <input v-model="opParams[pKey]" :type="pDef.type || 'text'" class="form-input-sm" :placeholder="pDef.placeholder || ''" />
            </div>
            <div v-if="opModal.danger" class="op-warn-box">
              <svg viewBox="0 0 16 16" fill="none"><path d="M8 3L14 13H2L8 3z" stroke="#e2231a" stroke-width="1.2" stroke-linejoin="round"/><path d="M8 7v3M8 11.5v.5" stroke="#e2231a" stroke-width="1.2" stroke-linecap="round"/></svg>
              This action cannot be undone.
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn-sm-sec" @click="opModal = null">Cancel</button>
            <button :class="['btn-sm-pri', opModal.danger && 'btn-sm-danger']" :disabled="submittingOp" @click="submitOp">
              {{ submittingOp ? 'Submitting…' : 'Confirm' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch, reactive } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import { useInventoryStore, type Entity, type Tab } from '@/stores/inventory'
import { useAdaptersStore } from '@/stores/adapters'
import { useAuthStore } from '@/stores/auth'
import client from '@/api/client'

const store = useInventoryStore()
const adapterStore = useAdaptersStore()
const authStore = useAuthStore()

const activeTab = ref<Tab>('vms')
const searchQuery = ref('')
const adapterFilter = ref('')
const statusFilter = ref('')
const sortCol = ref('name')
const sortDir = ref<'asc' | 'desc'>('asc')
const currentPage = ref(1)
const pageSize = ref(25)
const selectedEntity = ref<Entity | null>(null)

// Tag management
const editUserTags = ref<string[]>([])
const newTagInput = ref('')
const tagSaving = ref(false)
const tagError = ref('')

watch(selectedEntity, (e) => {
  editUserTags.value = [...(e?.user_tags ?? [])]
  newTagInput.value = ''
  tagError.value = ''
})

async function _persistTags(tags: string[]) {
  if (!selectedEntity.value) return
  tagSaving.value = true
  tagError.value = ''
  try {
    const res = await client.patch(`/inventory/entities/${selectedEntity.value.id}/tags`, { user_tags: tags })
    const idx = store.entities[activeTab.value].findIndex(e => e.id === selectedEntity.value!.id)
    if (idx >= 0) {
      store.entities[activeTab.value][idx] = { ...store.entities[activeTab.value][idx], ...res.data }
      selectedEntity.value = store.entities[activeTab.value][idx]
    }
    editUserTags.value = [...(selectedEntity.value?.user_tags ?? [])]
  } catch (e: any) {
    tagError.value = e.response?.data?.detail || 'Failed to save tags'
  } finally {
    tagSaving.value = false
  }
}

async function addUserTag() {
  const t = newTagInput.value.trim().toLowerCase().replace(/[^a-z0-9_\-:.]/g, '')
  if (!t) return
  newTagInput.value = ''
  if (editUserTags.value.includes(t)) return
  const updated = [...editUserTags.value, t]
  editUserTags.value = updated
  await _persistTags(updated)
}

async function removeUserTag(tag: string) {
  const updated = editUserTags.value.filter(t => t !== tag)
  editUserTags.value = updated
  await _persistTags(updated)
}

const tabs = [
  { key: 'vms' as Tab,        label: 'Virtual Machines' },
  { key: 'templates' as Tab,  label: 'VM Templates' },
  { key: 'hosts' as Tab,      label: 'Hosts' },
  { key: 'storage' as Tab,    label: 'Storage' },
  { key: 'network' as Tab,    label: 'Network' },
  { key: 'kubernetes' as Tab, label: 'Kubernetes' },
  { key: 'backup' as Tab,     label: 'Backup' },
]

const isLoading = computed(() => store.loading[activeTab.value])
const totalEntities = computed(() => store.totalEntities)

const filteredEntities = computed<Entity[]>(() => {
  let list = [...store.entities[activeTab.value]] as Entity[]
  if (adapterFilter.value) list = list.filter(e => e.source_adapter_id === adapterFilter.value)
  if (statusFilter.value) list = list.filter(e => e.status === statusFilter.value)
  if (searchQuery.value.trim()) {
    const q = searchQuery.value.toLowerCase()
    list = list.filter(e => e.name.toLowerCase().includes(q) || e.external_id.toLowerCase().includes(q))
  }
  if (sortCol.value) {
    const col = sortCol.value
    list.sort((a: any, b: any) => {
      const av = a[col] ?? ''; const bv = b[col] ?? ''
      const cmp = av < bv ? -1 : av > bv ? 1 : 0
      return sortDir.value === 'asc' ? cmp : -cmp
    })
  }
  return list
})

const totalPages = computed(() => Math.max(1, Math.ceil(filteredEntities.value.length / pageSize.value)))
const displayEntities = computed<Entity[]>(() => {
  const start = (currentPage.value - 1) * pageSize.value
  return filteredEntities.value.slice(start, start + pageSize.value)
})
const pageNumbers = computed<(number | string)[]>(() => {
  const total = totalPages.value; const cur = currentPage.value
  if (total <= 7) return Array.from({length: total}, (_, i) => i + 1)
  const pages: (number | string)[] = [1]
  if (cur > 3) pages.push('...')
  for (let p = Math.max(2, cur - 1); p <= Math.min(total - 1, cur + 1); p++) pages.push(p)
  if (cur < total - 2) pages.push('...')
  pages.push(total)
  return pages
})

watch([adapterFilter, statusFilter, pageSize], () => { currentPage.value = 1 })

function sort(col: string) {
  if (sortCol.value === col) sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  else { sortCol.value = col; sortDir.value = 'asc' }
  currentPage.value = 1
}
function switchTab(tab: Tab) {
  activeTab.value = tab; currentPage.value = 1; selectedEntity.value = null
  if (!store.entities[tab].length) store.fetchTab(tab)
}
let searchTimer: ReturnType<typeof setTimeout>
function onSearch() { clearTimeout(searchTimer); searchTimer = setTimeout(() => { currentPage.value = 1 }, 200) }
function clearSearch() { searchQuery.value = ''; currentPage.value = 1 }
function clearFilters() { searchQuery.value = ''; adapterFilter.value = ''; statusFilter.value = ''; currentPage.value = 1 }
function refresh() { store.fetchTab(activeTab.value) }
function selectEntity(e: Entity) { selectedEntity.value = e }
function adapterName(id: string) {
  const a = adapterStore.adapters.find(x => x.id === id)
  return a ? a.name : id.slice(0, 8) + '…'
}
function statusBadgeClass(status: string) {
  return {
    'badge-success': status === 'active',
    'badge-danger':  status === 'error',
    'badge-warning': status === 'maintenance',
    'badge-default': status === 'inactive' || status === 'unknown',
  }
}
function relativeTime(ts: string) {
  if (!ts) return '—'
  const diff = Date.now() - new Date(ts).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'just now'
  if (mins < 60) return mins + 'm ago'
  if (mins < 1440) return Math.floor(mins / 60) + 'h ago'
  return Math.floor(mins / 1440) + 'd ago'
}
function formatDate(ts: string) { return ts ? new Date(ts).toLocaleString() : '—' }
function formatVal(val: any) {
  if (val === null || val === undefined) return '—'
  return typeof val === 'object' ? JSON.stringify(val) : String(val)
}
function exportCsv() {
  const header = ['id','name','type','status','source_adapter_id','external_id','last_seen_at']
  const lines = [header.join(','), ...filteredEntities.value.map(e =>
    header.map(k => JSON.stringify((e as any)[k] ?? '')).join(',')
  )]
  const blob = new Blob([lines.join('\n')], { type: 'text/csv' })
  const a = document.createElement('a')
  a.href = URL.createObjectURL(blob)
  a.download = 'zenith-inventory-' + activeTab.value + '.csv'
  a.click()
}
// ── Day-2 Operations ──────────────────────────────────────────────────────────

interface OpDef { type: string; label: string; danger?: boolean; params?: Record<string, { label: string; type?: string; placeholder?: string }> }

const VM_OPS: OpDef[] = [
  { type: 'vm.power_on',  label: 'Power On' },
  { type: 'vm.power_off', label: 'Power Off', danger: true },
  { type: 'vm.reboot',    label: 'Reboot',    danger: true },
  { type: 'vm.snapshot',  label: 'Snapshot',  params: { name: { label: 'Snapshot Name', placeholder: 'e.g. pre-upgrade' } } },
  { type: 'vm.resize',    label: 'Resize',    params: {
    num_cpus:  { label: 'vCPUs (leave blank to keep)', placeholder: 'e.g. 4' },
    memory_mb: { label: 'Memory MB (leave blank to keep)', placeholder: 'e.g. 8192' },
  }},
]
const HOST_OPS: OpDef[] = [
  { type: 'host.maintenance_on',  label: 'Enter Maintenance', danger: true },
  { type: 'host.maintenance_off', label: 'Exit Maintenance' },
  { type: 'host.evacuate',        label: 'Evacuate Workloads', danger: true },
]
const K8S_OPS: OpDef[] = [
  { type: 'k8s.drain_node',   label: 'Drain Node',      danger: true },
  { type: 'k8s.scale',        label: 'Scale Deployment', params: {
    name:      { label: 'Deployment Name', placeholder: 'e.g. my-app' },
    namespace: { label: 'Namespace',       placeholder: 'default' },
    replicas:  { label: 'Replicas',        placeholder: '3' },
  }},
  { type: 'k8s.restart_pod', label: 'Restart Pod', danger: true, params: {
    name:      { label: 'Pod Name',  placeholder: 'e.g. my-pod-abc12' },
    namespace: { label: 'Namespace', placeholder: 'default' },
  }},
]
const NETWORK_DEVICE_OPS: OpDef[] = [
  { type: 'network.config_push', label: 'Push Config', params: {
    host:         { label: 'Device IP / Host', placeholder: 'e.g. 10.0.0.1' },
    config_lines: { label: 'Config (comma-separated lines)', placeholder: 'interface Gi0/1, no shutdown' },
  }},
]
const PORT_OPS: OpDef[] = [
  { type: 'network.port_enable',  label: 'Enable Port' },
  { type: 'network.port_disable', label: 'Disable Port', danger: true },
  { type: 'network.vlan_assign',  label: 'Assign VLAN', params: {
    vlan_id: { label: 'VLAN ID', placeholder: 'e.g. 100' },
  }},
]
const STORAGE_OPS: OpDef[] = [
  { type: 'storage.expand',   label: 'Expand Volume', params: {
    size_gb: { label: 'New Size GB', placeholder: 'e.g. 500' },
  }},
  { type: 'storage.snapshot', label: 'Snapshot', params: {
    name: { label: 'Snapshot Name', placeholder: 'e.g. pre-upgrade' },
  }},
]
const LUN_OPS: OpDef[] = [
  { type: 'storage.attach', label: 'Attach (Map to iGroup)', params: {
    igroup_name: { label: 'iGroup Name', placeholder: 'e.g. host-igroup-01' },
    svm_name:    { label: 'SVM Name',    placeholder: 'e.g. svm_prod' },
  }},
  { type: 'storage.detach', label: 'Detach (Unmap)', danger: true, params: {
    igroup_name: { label: 'iGroup Name', placeholder: 'e.g. host-igroup-01' },
    svm_name:    { label: 'SVM Name',    placeholder: 'e.g. svm_prod' },
  }},
]
const PHYSICAL_OPS: OpDef[] = [
  { type: 'physical.power_on',     label: 'Power On' },
  { type: 'physical.power_off',    label: 'Power Off',    danger: true },
  { type: 'physical.power_cycle',  label: 'Power Cycle',  danger: true },
  { type: 'physical.health_check', label: 'Health Check' },
]

function entityOps(e: Entity | null): OpDef[] {
  if (!e) return []
  if (e.type === 'virtual_machine') return VM_OPS
  if (e.type === 'host')            return HOST_OPS
  if (e.type === 'kubernetes_node') return K8S_OPS
  if (e.type === 'network_device')  return NETWORK_DEVICE_OPS
  if (e.type === 'port')            return PORT_OPS
  if (e.type === 'volume')          return STORAGE_OPS
  if (e.type === 'lun')             return LUN_OPS
  if (e.type === 'physical_server') return PHYSICAL_OPS
  return []
}

// Row action dropdown state
const activeMenuId = ref<string | null>(null)
const menuOpenUpward = ref(false)
const opTarget = ref<Entity | null>(null)
const opModal = ref<OpDef | null>(null)
const opParams = reactive<Record<string, string>>({})
const submittingOp = ref(false)
const lastOp = ref<any>(null)

function toggleMenu(entity: Entity, event?: MouseEvent) {
  if (activeMenuId.value === entity.id) {
    activeMenuId.value = null
    return
  }
  activeMenuId.value = entity.id
  if (event?.currentTarget) {
    const btn = event.currentTarget as HTMLElement
    const rect = btn.getBoundingClientRect()
    menuOpenUpward.value = rect.bottom + 160 > window.innerHeight
  }
}

function openOpModalFor(entity: Entity, op: OpDef) {
  activeMenuId.value = null
  opTarget.value = entity
  opModal.value = op
  Object.keys(opParams).forEach(k => delete opParams[k])
  if (op.params) Object.keys(op.params).forEach(k => { opParams[k] = '' })
  // Pre-fill known params from entity metadata
  const m = (entity as any).metadata || {}
  if ('host' in opParams)      opParams.host      = m.mgmt_ip   || m.bmc_host || ''
  if ('interface' in opParams) opParams.interface  = m.interface_name || ''
  if ('bmc_host' in opParams)  opParams.bmc_host  = m.bmc_host  || ''
}

// Close dropdown when clicking outside
function onDocClick() { activeMenuId.value = null }
onMounted(() => { store.fetchTab('vms'); adapterStore.fetch(); document.addEventListener('click', onDocClick) })

onUnmounted(() => document.removeEventListener('click', onDocClick))

async function submitOp() {
  if (!opModal.value || !opTarget.value) return
  submittingOp.value = true
  try {
    const body = {
      type: opModal.value.type,
      target_entity_id: opTarget.value.id,
      target_adapter_id: opTarget.value.source_adapter_id,
      parameters: {
        moref:     opTarget.value.external_id,
        source_id: opTarget.value.external_id,
        // auto-inject network params from entity metadata for port/device ops
        ...((opTarget.value as any).metadata?.mgmt_ip    ? { host: (opTarget.value as any).metadata.mgmt_ip }      : {}),
        ...((opTarget.value as any).metadata?.interface_name ? { interface: (opTarget.value as any).metadata.interface_name } : {}),
        ...((opTarget.value as any).metadata?.bmc_host   ? { bmc_host: (opTarget.value as any).metadata.bmc_host } : {}),
        ...opParams,
      },
      requested_by: authStore.userId ?? '00000000-0000-0000-0000-000000000000',
      reason: 'Requested from Inventory UI',
    }
    const r = await client.post('/operations', body)
    lastOp.value = { ...r.data, _entityId: opTarget.value.id }
    opModal.value = null
    pollOp(r.data.id)
  } catch (e: any) {
    lastOp.value = { type: opModal.value?.type, status: 'failed', error_message: e.response?.data?.detail || e.message, _entityId: opTarget.value?.id }
    opModal.value = null
  } finally {
    submittingOp.value = false
  }
}

async function pollOp(opId: string) {
  for (let i = 0; i < 30; i++) {
    await new Promise(r => setTimeout(r, 2000))
    try {
      const r = await client.get(`/operations/${opId}`)
      lastOp.value = { ...r.data, _entityId: opTarget.value?.id }
      if (r.data.status !== 'pending' && r.data.status !== 'running') return
    } catch { return }
  }
}
</script>

<style scoped>
.inventory-page { display: flex; flex-direction: column; }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding-bottom: 20px; }
.page-title { font-size: 20px; font-weight: 700; color: var(--color-text); margin: 0 0 4px; }
.page-sub { font-size: 13px; color: var(--color-text-muted); margin: 0; }
.header-actions { display: flex; align-items: center; gap: 8px; }
.search-wrap { display: flex; align-items: center; gap: 8px; background: #fff; border: 1px solid var(--color-border); border-radius: 4px; padding: 0 12px; height: 34px; width: 280px; transition: border-color 0.15s; }
.search-wrap:focus-within { border-color: var(--color-blue); }
.search-wrap svg { width: 14px; height: 14px; color: var(--color-text-muted); flex-shrink: 0; }
.search-wrap input { flex: 1; border: none; outline: none; font-size: 13px; color: var(--color-text); background: transparent; }
.search-wrap input::placeholder { color: #b0b8c4; }
.search-clear { color: var(--color-text-muted); cursor: pointer; font-size: 18px; line-height: 1; }
.search-clear:hover { color: var(--color-text); }
.tab-bar { display: flex; border-bottom: 1px solid var(--color-border); background: #fff; margin: 0 -24px 16px; padding-left: 24px; }
.tab-btn { display: flex; align-items: center; gap: 8px; padding: 10px 16px; background: transparent; border: none; font-size: 13px; font-weight: 500; color: var(--color-text-muted); cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; transition: color 0.12s; white-space: nowrap; }
.tab-btn:hover { color: var(--color-text); }
.tab-active { color: var(--color-blue) !important; border-bottom-color: var(--color-blue); }
.tab-count { background: var(--color-bg); border: 1px solid var(--color-border); color: var(--color-text-muted); font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 10px; }
.tab-active .tab-count { background: #e6f5fb; border-color: #b3dff0; color: var(--color-blue); }
.filters-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.filter-left { display: flex; gap: 8px; }
.filter-right { display: flex; align-items: center; gap: 10px; }
.filter-select { height: 32px; font-size: 12px; padding: 0 8px; min-width: 140px; }
.result-count { font-size: 12px; color: var(--color-text-muted); }
.table-card { padding: 0; overflow: visible; }
.data-table { width: 100%; border-collapse: collapse; }
.data-table thead th { font-size: 11px; font-weight: 600; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.06em; padding: 10px 16px; background: #f8f9fb; border-bottom: 1px solid var(--color-border); text-align: left; white-space: nowrap; }
.data-table thead th.sortable { cursor: pointer; user-select: none; }
.data-table thead th.sortable:hover { color: var(--color-text); }
.sort-icon { font-size: 10px; margin-left: 4px; opacity: 0.6; }
.data-table tbody tr { border-bottom: 1px solid #f0f2f5; cursor: pointer; transition: background 0.1s; }
.data-table tbody tr:hover { background: #f5f8fb; }
.data-table tbody tr.row-selected { background: #eaf4fd; }
.data-table tbody tr:last-child { border-bottom: none; }
.data-table td { padding: 11px 16px; font-size: 13px; color: var(--color-text); }
.name-cell { max-width: 280px; }
.entity-name { font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.entity-id { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; font-family: 'Courier New', monospace; }
.adapter-cell { font-size: 12px; color: var(--color-text-muted); }
.time-cell { font-size: 12px; color: var(--color-text-muted); white-space: nowrap; }
.type-pill { display: inline-block; background: #f0f2f5; color: var(--color-text-muted); font-size: 11px; font-weight: 500; padding: 2px 8px; border-radius: 3px; text-transform: capitalize; }
.row-btn { background: none; border: none; padding: 4px; cursor: pointer; color: var(--color-text-muted); border-radius: 3px; display: flex; align-items: center; }
.row-btn svg { width: 13px; height: 13px; }
.row-btn:hover { background: var(--color-bg); color: var(--color-blue); }
.row-actions-wrap { display: flex; align-items: center; gap: 4px; justify-content: flex-end; }
.actions-menu-wrap { position: relative; }
.actions-btn { display: inline-flex; align-items: center; gap: 4px; padding: 4px 8px; font-size: 12px; font-weight: 500; color: var(--color-blue); background: #f0f8fd; border: 1px solid #b8ddf0; border-radius: 4px; cursor: pointer; white-space: nowrap; }
.actions-btn:hover, .actions-btn.active { background: #ddf0fa; border-color: var(--color-blue); }
.chevron { width: 8px; height: 5px; }
.actions-dropdown { position: absolute; right: 0; top: calc(100% + 4px); background: #fff; border: 1px solid var(--color-border); border-radius: 5px; box-shadow: 0 4px 16px rgba(0,0,0,0.12); min-width: 160px; z-index: 200; overflow: hidden; }
.actions-dropdown.dropdown-up { top: auto; bottom: calc(100% + 4px); box-shadow: 0 -4px 16px rgba(0,0,0,0.12); }
.dropdown-item { display: block; width: 100%; padding: 8px 14px; font-size: 13px; color: var(--color-text); background: none; border: none; cursor: pointer; text-align: left; }
.dropdown-item:hover { background: #f5f7fa; }
.dropdown-item-danger { color: #e2231a; }
.dropdown-item-danger:hover { background: #fff5f5; }
.pagination { display: flex; align-items: center; gap: 4px; padding: 12px 16px; border-top: 1px solid var(--color-border); }
.page-btn { min-width: 30px; height: 30px; padding: 0 6px; background: #fff; border: 1px solid var(--color-border); border-radius: 4px; font-size: 12px; color: var(--color-text-muted); cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.1s; }
.page-btn:hover:not(:disabled) { border-color: var(--color-blue); color: var(--color-blue); }
.page-btn:disabled { opacity: 0.4; cursor: default; }
.page-btn svg { width: 12px; height: 12px; }
.page-active { background: var(--color-blue) !important; border-color: var(--color-blue) !important; color: #fff !important; }
.page-ellipsis { font-size: 12px; color: var(--color-text-muted); padding: 0 4px; }
.page-info { margin-left: auto; font-size: 12px; color: var(--color-text-muted); }
.table-loading { display: flex; align-items: center; justify-content: center; gap: 12px; padding: 60px; font-size: 13px; color: var(--color-text-muted); }
.spinner-circle { width: 18px; height: 18px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; flex-shrink: 0; }
@keyframes spin { to { transform: rotate(360deg); } }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; padding: 64px; text-align: center; }
.empty-state svg { width: 48px; height: 48px; }
.empty-state p { font-size: 14px; font-weight: 500; color: var(--color-text); margin: 0; }
.empty-hint { font-size: 12px; color: var(--color-text-muted); }
.slideover-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.3); z-index: 100; display: flex; justify-content: flex-end; }
.slideover { width: 480px; height: 100vh; background: #fff; border-left: 1px solid var(--color-border); display: flex; flex-direction: column; overflow: hidden; box-shadow: -4px 0 24px rgba(0,0,0,0.1); }
.so-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 20px 24px; border-bottom: 1px solid var(--color-border); flex-shrink: 0; }
.so-title { font-size: 16px; font-weight: 600; color: var(--color-text); margin: 0 0 4px; }
.so-sub { font-size: 12px; color: var(--color-text-muted); }
.so-header-right { display: flex; align-items: center; gap: 12px; flex-shrink: 0; }
.so-close { background: none; border: none; cursor: pointer; color: var(--color-text-muted); width: 28px; height: 28px; display: flex; align-items: center; justify-content: center; border-radius: 4px; }
.so-close svg { width: 16px; height: 16px; }
.so-close:hover { background: var(--color-bg); color: var(--color-text); }
.so-body { flex: 1; overflow-y: auto; padding: 20px 24px; display: flex; flex-direction: column; gap: 20px; }
.so-section-label { font-size: 11px; font-weight: 700; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 8px; padding-bottom: 6px; border-bottom: 1px solid var(--color-border); }
.kv-table { width: 100%; border-collapse: collapse; }
.kv-table td { padding: 7px 0; border-bottom: 1px solid #f5f7fa; font-size: 13px; }
.kv-key { color: var(--color-text-muted); font-size: 12px; width: 130px; padding-right: 12px; vertical-align: top; }
.kv-val { color: var(--color-text); word-break: break-all; }
.kv-val.mono { font-family: 'Courier New', monospace; font-size: 11px; }
.tag-list { display: flex; flex-wrap: wrap; gap: 6px; }
.tag { background: var(--color-bg); border: 1px solid var(--color-border); color: var(--color-text-muted); font-size: 11px; padding: 3px 8px; border-radius: 3px; }
.tag-user { background: #e6f5fb; border-color: #b3dff0; color: var(--color-blue); display: inline-flex; align-items: center; gap: 5px; }
.tag-remove { background: none; border: none; cursor: pointer; color: var(--color-blue); font-size: 14px; line-height: 1; padding: 0; opacity: 0.7; }
.tag-remove:hover { opacity: 1; }
.tag-input-row { display: flex; gap: 6px; align-items: center; }
.tag-input { height: 32px; font-size: 12px; flex: 1; }
.slideover-enter-active, .slideover-leave-active { transition: opacity 0.2s; }
.slideover-enter-active .slideover, .slideover-leave-active .slideover { transition: transform 0.2s ease; }
.slideover-enter-from, .slideover-leave-to { opacity: 0; }
.slideover-enter-from .slideover, .slideover-leave-to .slideover { transform: translateX(100%); }

/* Day-2 Operations */
.op-buttons { display: flex; flex-wrap: wrap; gap: 6px; }
.op-btn { padding: 5px 12px; font-size: 12px; font-weight: 500; border-radius: 4px; cursor: pointer; border: 1px solid; transition: background 0.12s; }
.op-btn-default { background: #fff; color: var(--color-blue); border-color: var(--color-blue); }
.op-btn-default:hover { background: #e6f5fb; }
.op-btn-danger { background: #fff; color: #e2231a; border-color: #fcd3d1; }
.op-btn-danger:hover { background: #fff5f5; }
.op-result { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: 4px; font-size: 12px; margin-top: 10px; }
.op-success { background: #f0fdf7; border: 1px solid #a7f3d0; }
.op-failed  { background: #fff5f5; border: 1px solid #fcd3d1; }
.op-pending { background: #f0f6ff; border: 1px solid #bfdbfe; }
.op-result-type { font-weight: 600; color: var(--color-text); }
.op-result-status { color: var(--color-text-muted); }
.op-result-err { color: #e2231a; flex: 1; }

/* Operation modal */
.modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.4); display: flex; align-items: center; justify-content: center; z-index: 200; }
.modal-sm { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.18); width: 400px; max-width: 96vw; }
.modal-header { display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; border-bottom: 1px solid var(--color-border); }
.modal-title { font-size: 14px; font-weight: 600; color: var(--color-text); }
.modal-body { padding: 16px; }
.modal-footer { padding: 12px 16px; border-top: 1px solid var(--color-border); display: flex; justify-content: flex-end; gap: 8px; }
.op-confirm-text { font-size: 13px; color: var(--color-text); margin: 0 0 12px; }
.op-warn-box { display: flex; align-items: flex-start; gap: 8px; background: #fff5f5; border: 1px solid #fcd3d1; border-radius: 4px; padding: 8px 10px; font-size: 12px; color: #e2231a; margin-top: 10px; }
.op-warn-box svg { width: 14px; height: 14px; flex-shrink: 0; margin-top: 1px; }
.form-group-sm { margin-bottom: 10px; }
.form-label-sm { display: block; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); margin-bottom: 4px; }
.form-input-sm { width: 100%; padding: 7px 9px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); box-sizing: border-box; }
.form-input-sm:focus { outline: none; border-color: var(--color-blue); }
.btn-sm-sec { padding: 6px 14px; font-size: 13px; background: #fff; color: var(--color-text); border: 1px solid var(--color-border); border-radius: 4px; cursor: pointer; }
.btn-sm-sec:hover { background: #f5f7fa; }
.btn-sm-pri { padding: 6px 14px; font-size: 13px; background: var(--color-blue); color: #fff; border: none; border-radius: 4px; cursor: pointer; font-weight: 500; }
.btn-sm-pri:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-sm-danger { background: #e2231a; }
.btn-sm-danger:hover:not(:disabled) { background: #c41c14; }
.btn-sm-pri:disabled { opacity: 0.5; cursor: not-allowed; }
</style>