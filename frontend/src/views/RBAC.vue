<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">Access Control</h1>
          <div class="page-sub">RBAC policies and user management</div>
        </div>
        <div class="header-actions">
          <button v-if="activeTab === 'policies'" class="btn btn-primary" @click="openCreate">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M10 4v12M4 10h12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Add Policy
          </button>
        </div>
      </div>

      <div class="tab-bar">
        <button :class="['tab-btn', activeTab === 'policies' && 'active']" @click="activeTab = 'policies'">
          Policies <span class="tab-count">{{ policies.length }}</span>
        </button>
        <button :class="['tab-btn', activeTab === 'users' && 'active']" @click="activeTab = 'users'">
          Users <span class="tab-count">{{ users.length }}</span>
        </button>
        <button :class="['tab-btn', activeTab === 'audit' && 'active']" @click="activeTab = 'audit'; loadAudit()">
          Audit Log
        </button>
      </div>

      <!-- Policies Tab -->
      <div v-if="activeTab === 'policies'" class="content-card">
        <div v-if="loading" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="policies.length === 0" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><rect x="8" y="8" width="32" height="32" rx="3" stroke="#9ba8b8" stroke-width="1.5"/><path d="M16 20h16M16 24h12M16 28h8" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/><circle cx="36" cy="36" r="8" fill="#f8f9fb" stroke="#9ba8b8" stroke-width="1.5"/><path d="M33 36l2 2 4-3" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <p class="empty-text">No RBAC policies defined</p>
          <p class="empty-sub">Admins have implicit full access. Add policies to grant specific permissions to users or groups.</p>
        </div>
        <table v-else class="data-table">
          <thead><tr><th>Principal</th><th>Type</th><th>Resource</th><th>Actions</th><th>Scope</th><th>Expires</th><th></th></tr></thead>
          <tbody>
            <tr v-for="p in policies" :key="p.id">
              <td class="fw-500 mono-sm">{{ p.principal_id.slice(0,12) }}…</td>
              <td><span :class="principalBadge(p.principal_type)">{{ p.principal_type }}</span></td>
              <td class="fw-500">{{ p.resource_type }}</td>
              <td>
                <div class="action-chips">
                  <span v-for="a in p.actions" :key="a" class="action-chip">{{ a }}</span>
                </div>
              </td>
              <td><span class="badge badge-info">{{ p.scope_type }}</span></td>
              <td class="text-muted">{{ p.expires_at ? formatDate(p.expires_at) : '—' }}</td>
              <td><button class="btn btn-sm btn-danger-ghost" @click="deletePolicy(p)">Delete</button></td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Users Tab -->
      <div v-if="activeTab === 'users'" class="content-card">
        <div v-if="loadingUsers" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="users.length === 0" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><circle cx="24" cy="16" r="8" stroke="#9ba8b8" stroke-width="1.5"/><path d="M8 40c0-8.837 7.163-16 16-16s16 7.163 16 16" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
          <p class="empty-text">No users recorded</p>
          <p class="empty-sub">Users appear here after their first login.</p>
        </div>
        <table v-else class="data-table">
          <thead><tr><th>Username</th><th>Display Name</th><th>Email</th><th>Active</th><th>Last Login</th></tr></thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td class="fw-500">{{ u.username }}</td>
              <td class="text-muted">{{ u.display_name || '—' }}</td>
              <td class="text-muted">{{ u.email || '—' }}</td>
              <td><span :class="u.is_active ? 'badge badge-success' : 'badge badge-inactive'">{{ u.is_active ? 'Active' : 'Inactive' }}</span></td>
              <td class="text-muted">{{ u.last_login_at ? formatDate(u.last_login_at) : 'Never' }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Audit Log Tab -->
      <div v-if="activeTab === 'audit'" class="content-card">
        <div class="audit-toolbar">
          <div class="audit-filters">
            <select v-model="auditFilters.outcome" class="form-select form-select-sm" @change="loadAudit">
              <option value="">All Outcomes</option>
              <option value="success">Success</option>
              <option value="failure">Failure</option>
              <option value="denied">Denied</option>
            </select>
            <select v-model="auditFilters.resource_type" class="form-select form-select-sm" @change="loadAudit">
              <option value="">All Resources</option>
              <option value="adapter">Adapter</option>
              <option value="entity">Entity</option>
              <option value="operation">Operation</option>
              <option value="secret">Secret</option>
              <option value="session">Session</option>
            </select>
          </div>
          <button class="btn btn-sm btn-secondary" @click="loadAudit">
            <svg viewBox="0 0 20 20" fill="none" style="width:14px;height:14px"><path d="M4 10a6 6 0 1 0 6-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M4 6v4h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>
        <div v-if="loadingAudit" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="!auditLogs.length" class="empty-state">
          <p class="empty-text">No audit log entries</p>
          <p class="empty-sub">Actions on resources will be recorded here.</p>
        </div>
        <table v-else class="data-table audit-table">
          <thead><tr><th>Time</th><th>Actor</th><th>Action</th><th>Resource</th><th>Resource ID</th><th>Outcome</th></tr></thead>
          <tbody>
            <tr v-for="e in auditLogs" :key="e.id">
              <td class="text-muted mono-sm" style="white-space:nowrap">{{ formatDate(e.timestamp) }}</td>
              <td><span class="badge badge-info">{{ e.actor_type }}</span> <span class="mono-sm">{{ e.actor_id ? e.actor_id.slice(0,8) + '…' : '—' }}</span></td>
              <td class="fw-500">{{ e.action }}</td>
              <td class="text-muted">{{ e.resource_type }}</td>
              <td class="mono-sm text-muted">{{ e.resource_id ? e.resource_id.slice(0,16) + (e.resource_id.length > 16 ? '…' : '') : '—' }}</td>
              <td><span :class="outcomeBadge(e.outcome)">{{ e.outcome }}</span></td>
            </tr>
          </tbody>
        </table>
        <div v-if="auditTotal > auditLogs.length" class="audit-more">
          Showing {{ auditLogs.length }} of {{ auditTotal }} entries.
          <button class="link-btn" @click="auditOffset += 100; loadAudit(true)">Load more</button>
        </div>
      </div>

      <!-- Info Banner -->
      <div class="info-banner">
        <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#049fd4" stroke-width="1.2"/><path d="M8 7v4" stroke="#049fd4" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="5.5" r="0.7" fill="#049fd4"/></svg>
        Members of <strong>Zenith-Admins</strong> AD group have implicit full access and bypass policy checks. All other users require explicit policies.
      </div>
    </div>

    <Teleport to="body">
      <!-- Create Policy Modal -->
      <div v-if="showModal" class="modal-backdrop" @click.self="showModal = false">
        <div class="modal-dialog">
          <div class="modal-header">
            <span class="modal-title">Add RBAC Policy</span>
            <button class="modal-close" @click="showModal = false">&#x2715;</button>
          </div>
          <div class="modal-body">
            <div class="form-group">
              <label class="form-label">Principal Type</label>
              <select v-model="form.principal_type" class="form-select">
                <option value="user">User</option>
                <option value="group">Group</option>
                <option value="service_account">Service Account</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Principal ID (UUID or group name)</label>
              <input v-model="form.principal_id" type="text" class="form-input" placeholder="e.g. group:Zenith-Ops or UUID" />
            </div>
            <div class="form-group">
              <label class="form-label">Resource Type</label>
              <select v-model="form.resource_type" class="form-select">
                <option v-for="r in meta.resource_types" :key="r">{{ r }}</option>
              </select>
            </div>
            <div class="form-group">
              <label class="form-label">Actions</label>
              <div class="action-checkboxes">
                <label v-for="a in meta.actions" :key="a" class="check-label">
                  <input type="checkbox" :value="a" v-model="form.actions" class="form-check" />
                  {{ a }}
                </label>
              </div>
            </div>
            <div class="form-group">
              <label class="form-label">Scope</label>
              <select v-model="form.scope_type" class="form-select">
                <option v-for="s in meta.scope_types" :key="s">{{ s }}</option>
              </select>
            </div>
            <div v-if="form.scope_type !== 'global'" class="form-group">
              <label class="form-label">Scope ID (UUID)</label>
              <input v-model="form.scope_id" type="text" class="form-input" placeholder="Resource UUID to restrict scope" />
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="showModal = false">Cancel</button>
            <button class="btn btn-primary" :disabled="!form.principal_id || form.actions.length === 0 || saving" @click="savePolicy">
              {{ saving ? 'Saving…' : 'Add Policy' }}
            </button>
          </div>
        </div>
      </div>

      <div v-if="toast.show" :class="['toast', `toast-${toast.type}`]">{{ toast.msg }}</div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

interface Policy { id: string; principal_id: string; principal_type: string; resource_type: string; actions: string[]; scope_type: string; scope_id?: string; expires_at?: string }
interface User { id: string; username: string; display_name?: string; email?: string; is_active: boolean; last_login_at?: string }

const activeTab = ref<'policies' | 'users' | 'audit'>('policies')
const policies = ref<Policy[]>([])
const users = ref<User[]>([])
const loading = ref(false)
const loadingUsers = ref(false)
const showModal = ref(false)
const saving = ref(false)

const meta = reactive({ resource_types: [] as string[], actions: [] as string[], scope_types: [] as string[] })
const form = reactive({ principal_id: '', principal_type: 'user', resource_type: 'inventory', actions: [] as string[], scope_type: 'global', scope_id: '' })

const toast = reactive({ show: false, msg: '', type: 'success' })
function showToast(msg: string, type = 'success') { toast.msg = msg; toast.type = type; toast.show = true; setTimeout(() => { toast.show = false }, 3500) }

async function load() {
  loading.value = true
  try { policies.value = (await axios.get('/api/v1/rbac/policies')).data } catch { }
  finally { loading.value = false }
  loadingUsers.value = true
  try { users.value = (await axios.get('/api/v1/rbac/users')).data } catch { }
  finally { loadingUsers.value = false }
  try { const m = (await axios.get('/api/v1/rbac/meta')).data; Object.assign(meta, m) } catch { }
}

onMounted(load)

function openCreate() {
  Object.assign(form, { principal_id: '', principal_type: 'user', resource_type: meta.resource_types[0] || 'inventory', actions: [], scope_type: 'global', scope_id: '' })
  showModal.value = true
}

async function savePolicy() {
  saving.value = true
  try {
    let pid = form.principal_id.trim()
    await axios.post('/api/v1/rbac/policies', { ...form, principal_id: pid, scope_id: form.scope_id || undefined })
    await load(); showModal.value = false; showToast('Policy added')
  } catch { showToast('Failed to add policy', 'error') }
  finally { saving.value = false }
}

async function deletePolicy(p: Policy) {
  if (!confirm('Delete this policy?')) return
  await axios.delete(`/api/v1/rbac/policies/${p.id}`)
  await load(); showToast('Policy deleted')
}

function principalBadge(t: string) {
  const m: Record<string, string> = { user: 'badge badge-primary', group: 'badge badge-info', service_account: 'badge badge-inactive' }
  return m[t] || 'badge badge-inactive'
}

function formatDate(iso: string) {
  try { return new Date(iso).toLocaleString(undefined, { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }
  catch { return iso }
}

// ── Audit Log ─────────────────────────────────────────────────────────────────

interface AuditEntry { id: string; timestamp: string; actor_id: string | null; actor_type: string; action: string; resource_type: string; resource_id: string | null; outcome: string; details: Record<string, any>; ip_address: string | null }

const auditLogs = ref<AuditEntry[]>([])
const auditTotal = ref(0)
const auditOffset = ref(0)
const loadingAudit = ref(false)
const auditFilters = reactive({ outcome: '', resource_type: '' })

async function loadAudit(append = false) {
  if (!append) auditOffset.value = 0
  loadingAudit.value = true
  try {
    const params: Record<string, any> = { limit: 100, offset: auditOffset.value }
    if (auditFilters.outcome) params.outcome = auditFilters.outcome
    if (auditFilters.resource_type) params.resource_type = auditFilters.resource_type
    const r = (await axios.get('/api/v1/audit', { params })).data
    if (append) auditLogs.value.push(...r.items)
    else auditLogs.value = r.items
    auditTotal.value = r.total
  } catch { }
  finally { loadingAudit.value = false }
}

function outcomeBadge(outcome: string) {
  return { success: 'badge badge-success', failure: 'badge badge-danger', denied: 'badge badge-warning' }[outcome] || 'badge badge-inactive'
}
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.header-actions { display: flex; gap: 8px; }
.tab-bar { display: flex; border-bottom: 1px solid var(--color-border); padding: 0 28px; background: var(--color-surface); }
.tab-btn { padding: 10px 18px; font-size: 13px; font-weight: 500; color: var(--color-text-muted); border: none; background: none; cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; }
.tab-btn.active { color: var(--color-blue); border-bottom-color: var(--color-blue); }
.tab-btn:hover:not(.active) { color: var(--color-text); }
.tab-count { background: #eef2f7; border-radius: 10px; padding: 1px 7px; font-size: 11px; margin-left: 6px; }
.content-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 16px 28px 0; overflow: auto; }
.info-banner { display: flex; align-items: flex-start; gap: 8px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 6px; margin: 12px 28px 16px; padding: 12px 16px; font-size: 13px; color: #0369a1; }
.info-banner svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 64px 24px; gap: 12px; }
.empty-icon { width: 48px; height: 48px; }
.empty-text { font-size: 14px; font-weight: 500; color: var(--color-text); margin: 0; }
.empty-sub { font-size: 12px; color: var(--color-text-muted); text-align: center; max-width: 400px; margin: 0; }
.data-table { width: 100%; border-collapse: collapse; }
.data-table th { padding: 10px 14px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); background: #f8f9fb; text-align: left; white-space: nowrap; }
.data-table td { padding: 11px 14px; font-size: 13px; color: var(--color-text); border-bottom: 1px solid #f0f2f5; vertical-align: middle; }
.data-table tbody tr:hover { background: #f8fafc; }
.data-table tbody tr:last-child td { border-bottom: none; }
.fw-500 { font-weight: 500; }
.text-muted { color: var(--color-text-muted); }
.mono-sm { font-family: 'Consolas', monospace; font-size: 12px; }
.action-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.action-chip { background: #f0f2f5; color: #374151; font-size: 11px; padding: 2px 7px; border-radius: 3px; font-weight: 500; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-success { background: #e8f8f1; color: #1a7a4a; }
.badge-info { background: #e6f6fc; color: #0369a1; }
.badge-primary { background: #e0edfa; color: #1e4d8c; }
.badge-inactive { background: #f0f2f5; color: #6b7a8f; }
.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: var(--color-blue); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover { background: #f5f7fa; }
.btn-danger-ghost { background: none; color: #e2231a; border: 1px solid #fcd3d1; }
.btn-danger-ghost:hover { background: #fff5f5; }
.btn-sm { padding: 4px 10px; font-size: 12px; }
.btn-icon { width: 16px; height: 16px; }
.modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.4); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.modal-dialog { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.18); width: 520px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; }
.modal-header { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); }
.modal-title { font-size: 15px; font-weight: 600; color: var(--color-text); }
.modal-close { background: none; border: none; font-size: 16px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-close:hover { background: #f0f2f5; }
.modal-body { padding: 20px; overflow-y: auto; flex: 1; }
.modal-footer { padding: 14px 20px; border-top: 1px solid var(--color-border); display: flex; justify-content: flex-end; gap: 8px; }
.form-group { margin-bottom: 14px; }
.form-label { display: block; font-size: 12px; font-weight: 600; color: var(--color-text-muted); margin-bottom: 5px; text-transform: uppercase; letter-spacing: 0.04em; }
.form-input { width: 100%; padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; }
.form-input:focus { outline: none; border-color: var(--color-blue); }
.form-select { width: 100%; padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; }
.form-check { width: 14px; height: 14px; accent-color: var(--color-blue); }
.action-checkboxes { display: flex; flex-wrap: wrap; gap: 10px; }
.check-label { display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--color-text); cursor: pointer; }
.spinner { width: 20px; height: 20px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.toast { position: fixed; bottom: 24px; right: 24px; padding: 12px 20px; border-radius: 5px; font-size: 13px; font-weight: 500; z-index: 9999; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
.toast-success { background: #2bb573; color: #fff; }
.toast-error { background: #e2231a; color: #fff; }
/* Audit */
.audit-toolbar { display: flex; align-items: center; justify-content: space-between; padding: 10px 14px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; gap: 10px; }
.audit-filters { display: flex; gap: 8px; }
.form-select-sm { padding: 5px 8px; font-size: 12px; width: auto; }
.audit-table td { font-size: 12px; }
.audit-more { padding: 10px 14px; font-size: 12px; color: var(--color-text-muted); border-top: 1px solid var(--color-border); }
.link-btn { background: none; border: none; color: var(--color-blue); cursor: pointer; font-size: 12px; padding: 0; }
.link-btn:hover { text-decoration: underline; }
.badge-inactive { background: #f0f2f5; color: #6b7a8f; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
</style>
