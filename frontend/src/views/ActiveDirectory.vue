<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">Single Sign-On</h1>
          <div class="page-sub">LDAP / Active Directory authentication, user management, and group role mapping</div>
        </div>
        <div class="header-right">
          <div class="conn-badge" :class="connBadgeClass">
            <span class="conn-dot"></span>
            {{ devMode ? 'DEV MODE' : config.configured ? 'Configured' : 'Not Configured' }}
          </div>
        </div>
      </div>

      <!-- Tab bar -->
      <div class="tab-bar">
        <button :class="['tab-btn', activeTab === 'users' && 'active']" @click="activeTab = 'users'">
          <svg viewBox="0 0 16 16" fill="none" class="tab-icon"><circle cx="8" cy="5.5" r="2.5" stroke="currentColor" stroke-width="1.2"/><path d="M2 14c0-3.314 2.686-6 6-6s6 2.686 6 6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
          Users
          <span class="tab-count">{{ users.length }}</span>
        </button>
        <button :class="['tab-btn', activeTab === 'groups' && 'active']" @click="activeTab = 'groups'">
          <svg viewBox="0 0 16 16" fill="none" class="tab-icon"><circle cx="5" cy="5.5" r="2" stroke="currentColor" stroke-width="1.2"/><path d="M1 13c0-2.21 1.79-4 4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><circle cx="11" cy="5.5" r="2" stroke="currentColor" stroke-width="1.2"/><path d="M15 13c0-2.21-1.79-4-4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M8 10c-1.657 0-3 1.343-3 3h6c0-1.657-1.343-3-3-3z" stroke="currentColor" stroke-width="1.2"/></svg>
          Groups
        </button>
        <button :class="['tab-btn', activeTab === 'config' && 'active']" @click="activeTab = 'config'; loadConfig()">
          <svg viewBox="0 0 16 16" fill="none" class="tab-icon"><circle cx="8" cy="8" r="2.5" stroke="currentColor" stroke-width="1.2"/><path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3.1 3.1l1.06 1.06M11.84 11.84l1.06 1.06M3.1 12.9l1.06-1.06M11.84 4.16l1.06-1.06" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
          Configuration
        </button>
      </div>

      <!-- ── USERS TAB ───────────────────────────────────────────────── -->
      <div v-if="activeTab === 'users'" class="tab-content">
        <div class="toolbar">
          <div class="search-wrap">
            <svg viewBox="0 0 16 16" fill="none" class="search-icon"><circle cx="6.5" cy="6.5" r="4" stroke="currentColor" stroke-width="1.2"/><path d="M10 10l3.5 3.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
            <input v-model="userSearch" class="search-input" placeholder="Search users…" />
          </div>
          <div class="filter-group">
            <select v-model="userFilter" class="select-sm">
              <option value="">All Status</option>
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
            </select>
          </div>
          <button class="btn btn-secondary btn-sm" @click="loadUsers">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M3 8a5 5 0 1 0 5-5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M3 4v4h4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>

        <div class="card">
          <div v-if="loadingUsers" class="empty-state"><div class="spinner"></div></div>
          <div v-else-if="!filteredUsers.length" class="empty-state">
            <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><circle cx="24" cy="16" r="8" stroke="#9ba8b8" stroke-width="1.5"/><path d="M8 40c0-8.837 7.163-16 16-16s16 7.163 16 16" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
            <p class="empty-text">{{ userSearch ? 'No users match search' : 'No users recorded' }}</p>
            <p class="empty-sub">Users appear here after their first successful login via Active Directory.</p>
          </div>
          <table v-else class="data-table">
            <thead>
              <tr>
                <th>Username</th>
                <th>Display Name</th>
                <th>Email</th>
                <th>Groups</th>
                <th>Last Login</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in filteredUsers" :key="u.id" :class="{ 'row-inactive': !u.is_active }">
                <td class="fw-500 mono-sm">{{ u.username }}</td>
                <td>{{ u.display_name || '—' }}</td>
                <td class="text-muted">{{ u.email || '—' }}</td>
                <td>
                  <div class="group-chips">
                    <span v-for="g in (u.groups || [])" :key="g" :class="['chip', g === 'Zenith-Admins' ? 'chip-admin' : 'chip-default']">{{ g }}</span>
                    <span v-if="!(u.groups || []).length" class="text-muted">—</span>
                  </div>
                </td>
                <td class="text-muted mono-sm">{{ u.last_login_at ? fmtDate(u.last_login_at) : 'Never' }}</td>
                <td>
                  <span :class="u.is_active ? 'badge badge-success' : 'badge badge-muted'">
                    {{ u.is_active ? 'Active' : 'Disabled' }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="tab-footer-info">
          {{ filteredUsers.length }} of {{ users.length }} users
          <span v-if="devMode"> · DEV MODE: users who logged in with dev credentials appear here</span>
        </div>
      </div>

      <!-- ── GROUPS TAB ──────────────────────────────────────────────── -->
      <div v-if="activeTab === 'groups'" class="tab-content">
        <div class="card" style="margin-bottom:16px">
          <div class="card-head">
            <div class="card-title">Group → Role Mapping</div>
            <div class="card-sub">Groups are read from Active Directory on each login. Membership is not cached.</div>
          </div>
          <table class="data-table">
            <thead><tr><th>AD Group</th><th>Zenith Role</th><th>Access Level</th><th>Source</th></tr></thead>
            <tbody>
              <tr>
                <td class="fw-500 mono-sm">Zenith-Admins</td>
                <td><span class="badge badge-danger">Administrator</span></td>
                <td class="text-muted">Full access — all resources, operations, system configuration</td>
                <td><span class="badge badge-info">Built-in</span></td>
              </tr>
              <tr>
                <td class="text-muted mono-sm">Any other group</td>
                <td><span class="badge badge-muted">User</span></td>
                <td class="text-muted">Access controlled by RBAC policies (no access by default)</td>
                <td><span class="badge badge-muted">Default</span></td>
              </tr>
              <tr v-for="p in groupPolicies" :key="p.id" v-if="groupPolicies.length">
                <td class="fw-500 mono-sm">{{ p.principal_id }}</td>
                <td><span class="badge badge-info">Policy-Granted</span></td>
                <td>
                  <div class="action-chips">
                    <span v-for="a in p.actions" :key="a" class="chip chip-default">{{ a }}</span>
                  </div>
                  <span class="text-muted" style="font-size:11px">on {{ p.resource_type }} ({{ p.scope_type }})</span>
                </td>
                <td><span class="badge badge-success">RBAC Policy</span></td>
              </tr>
            </tbody>
          </table>
          <div class="card-footer-hint">
            Add fine-grained group permissions in <router-link to="/rbac" class="link">RBAC → Policies</router-link>.
            Only <strong>Zenith-Admins</strong> is a built-in mapping.
          </div>
        </div>

        <div class="card">
          <div class="card-head">
            <div class="card-title">Groups Seen at Login</div>
            <div class="card-sub">AD groups observed across all user logins</div>
          </div>
          <div v-if="!seenGroups.length" class="empty-inline">No group data yet — users must log in to populate this list.</div>
          <div v-else class="group-grid">
            <div v-for="g in seenGroups" :key="g.name" class="group-card">
              <div class="group-name" :class="g.name === 'Zenith-Admins' && 'group-admin'">{{ g.name }}</div>
              <div class="group-members">{{ g.count }} member{{ g.count !== 1 ? 's' : '' }}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- ── CONFIGURATION TAB ───────────────────────────────────────── -->
      <div v-if="activeTab === 'config'" class="tab-content">

        <!-- Dev mode banner -->
        <div v-if="devMode" class="banner banner-warn">
          <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M8 5v4M8 11.5v.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
          <div>
            <strong>DEV MODE active</strong> — AD authentication is bypassed.
            Any username with password "admin" is accepted. Set <code>DEV_MODE=false</code> to enable real AD auth.
          </div>
        </div>

        <!-- Connection test -->
        <div class="card" style="margin-bottom:16px">
          <div class="card-head">
            <div>
              <div class="card-title">Connection Status</div>
              <div class="card-sub" v-if="config.server">{{ config.server }}</div>
              <div class="card-sub" v-else>No server configured</div>
            </div>
            <button class="btn btn-secondary btn-sm" @click="testConn" :disabled="testing || !form.server">
              <span v-if="testing" class="spinner-sm"></span>
              {{ testing ? 'Testing…' : 'Test Connection' }}
            </button>
          </div>
          <div v-if="testResult" class="test-result" :class="testResult.ok ? 'result-ok' : 'result-fail'">
            <svg v-if="testResult.ok" viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M5 8l2 2 4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M6 6l4 4M10 6l-4 4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
            {{ testResult.message }}
          </div>
        </div>

        <!-- Config form -->
        <div class="card">
          <div class="card-head"><div class="card-title">LDAP Configuration</div></div>
          <div class="form-body">
            <div class="form-section">
              <div class="form-section-title">Server</div>
              <div class="form-grid">
                <div class="form-group span-2">
                  <label class="form-label">Server URL</label>
                  <input v-model="form.server" class="form-input" placeholder="ldaps://dc01.corp.local:636" />
                  <div class="form-hint">Use <code>ldaps://</code> with port 636 for TLS (recommended). Plain LDAP: <code>ldap://</code> port 389.</div>
                </div>
                <div class="form-group span-2">
                  <label class="form-label">Base DN</label>
                  <input v-model="form.base_dn" class="form-input" placeholder="DC=corp,DC=local" />
                </div>
                <div class="form-group span-2">
                  <label class="form-label">
                    <label class="check-row">
                      <input v-model="form.use_tls" type="checkbox" class="form-check" />
                      Enable TLS / LDAPS
                    </label>
                  </label>
                </div>
              </div>
            </div>

            <div class="form-section">
              <div class="form-section-title">Service Account</div>
              <div class="form-grid">
                <div class="form-group span-2">
                  <label class="form-label">Bind User DN or UPN</label>
                  <input v-model="form.bind_user" class="form-input" placeholder="CN=svc-zenith,CN=Users,DC=corp,DC=local" />
                  <div class="form-hint">Service account used to query the directory. Read-only permissions are sufficient.</div>
                </div>
                <div class="form-group span-2">
                  <label class="form-label">Bind Password</label>
                  <div class="pass-wrap">
                    <input v-model="form.bind_password" :type="showPass ? 'text' : 'password'" class="form-input" :placeholder="config.configured ? '●●●●●●●● (leave blank to keep current)' : 'Service account password'" />
                    <button class="pass-eye" @click="showPass = !showPass" type="button">
                      <svg v-if="!showPass" viewBox="0 0 16 16" fill="none"><path d="M1 8s3-5 7-5 7 5 7 5-3 5-7 5-7-5-7-5z" stroke="currentColor" stroke-width="1.2"/><circle cx="8" cy="8" r="2" stroke="currentColor" stroke-width="1.2"/></svg>
                      <svg v-else viewBox="0 0 16 16" fill="none"><path d="M2 2l12 12M6.7 6.8A2 2 0 0010 10" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M1 8s3-5 7-5c1.3 0 2.5.4 3.5 1M15 8s-1.2 2-3.5 3.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
                    </button>
                  </div>
                </div>
              </div>
            </div>

            <div class="form-section">
              <div class="form-section-title">Search Bases (optional — defaults to Base DN)</div>
              <div class="form-grid">
                <div class="form-group">
                  <label class="form-label">User Search Base</label>
                  <input v-model="form.user_search_base" class="form-input" placeholder="OU=Users,DC=corp,DC=local" />
                </div>
                <div class="form-group">
                  <label class="form-label">Group Search Base</label>
                  <input v-model="form.group_search_base" class="form-input" placeholder="OU=Groups,DC=corp,DC=local" />
                </div>
              </div>
            </div>

            <div class="form-section">
              <div class="form-section-title">Admin Group</div>
              <div class="form-grid">
                <div class="form-group span-2">
                  <label class="form-label">Administrator Group Name</label>
                  <input value="Zenith-Admins" disabled class="form-input form-input-disabled" />
                  <div class="form-hint">Fixed. Members of <strong>Zenith-Admins</strong> in AD receive full administrator access in Zenith.</div>
                </div>
              </div>
            </div>
          </div>

          <div v-if="saveError" class="save-msg save-error">{{ saveError }}</div>
          <div v-if="saveOk" class="save-msg save-ok">
            <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M5 8l2 2 4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            {{ saveOk }}
          </div>

          <div class="form-actions">
            <button class="btn btn-secondary" @click="loadConfig">Reset</button>
            <button class="btn btn-primary" :disabled="saving" @click="save">
              <span v-if="saving" class="spinner-sm spinner-white"></span>
              {{ saving ? 'Saving…' : 'Save Configuration' }}
            </button>
          </div>
        </div>
      </div>

    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

const router = useRouter()

type Tab = 'users' | 'groups' | 'config'
const activeTab = ref<Tab>('users')

// ── Users ────────────────────────────────────────────────────────────────────

interface UserRow {
  id: string; username: string; display_name?: string; email?: string
  is_active: boolean; last_login_at?: string; groups?: string[]
}

const users = ref<UserRow[]>([])
const loadingUsers = ref(false)
const userSearch = ref('')
const userFilter = ref('')

const filteredUsers = computed(() => {
  let list = users.value
  if (userFilter.value === 'active') list = list.filter(u => u.is_active)
  if (userFilter.value === 'inactive') list = list.filter(u => !u.is_active)
  if (userSearch.value.trim()) {
    const q = userSearch.value.toLowerCase()
    list = list.filter(u =>
      u.username.toLowerCase().includes(q) ||
      (u.display_name || '').toLowerCase().includes(q) ||
      (u.email || '').toLowerCase().includes(q)
    )
  }
  return list
})

async function loadUsers() {
  loadingUsers.value = true
  try { users.value = (await axios.get('/api/v1/rbac/users')).data }
  catch { users.value = [] }
  finally { loadingUsers.value = false }
}

// ── Groups ───────────────────────────────────────────────────────────────────

interface PolicyRow { id: string; principal_id: string; resource_type: string; actions: string[]; scope_type: string }

const groupPolicies = ref<PolicyRow[]>([])

const seenGroups = computed(() => {
  const counts: Record<string, number> = {}
  for (const u of users.value) {
    for (const g of (u.groups || [])) {
      counts[g] = (counts[g] || 0) + 1
    }
  }
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .map(([name, count]) => ({ name, count }))
})

async function loadGroups() {
  try {
    const all = (await axios.get('/api/v1/rbac/policies')).data
    groupPolicies.value = all.filter((p: any) => p.principal_type === 'group')
  } catch { groupPolicies.value = [] }
}

// ── Configuration ────────────────────────────────────────────────────────────

interface ADCfg {
  configured: boolean; server: string; base_dn: string; bind_user: string
  bind_password: string; user_search_base: string; group_search_base: string
  use_tls: boolean; dev_mode: boolean; updated_at?: string
}

const config = ref<ADCfg>({ configured: false, server: '', base_dn: '', bind_user: '', bind_password: '', user_search_base: '', group_search_base: '', use_tls: true, dev_mode: false })
const form = ref({ server: '', base_dn: '', bind_user: '', bind_password: '', user_search_base: '', group_search_base: '', use_tls: true })

const devMode = computed(() => config.value.dev_mode)
const showPass = ref(false)
const saving = ref(false)
const saveError = ref('')
const saveOk = ref('')
const testing = ref(false)
const testResult = ref<{ ok: boolean; message: string } | null>(null)

const connBadgeClass = computed(() => {
  if (devMode.value) return 'badge-warn'
  if (!config.value.configured) return 'badge-unknown'
  return 'badge-ok'
})

async function loadConfig() {
  try {
    const r = (await axios.get('/api/v1/auth/config/ad')).data
    config.value = r
    form.value = { server: r.server, base_dn: r.base_dn, bind_user: r.bind_user, bind_password: '', user_search_base: r.user_search_base || '', group_search_base: r.group_search_base || '', use_tls: r.use_tls }
  } catch { }
}

async function save() {
  saveError.value = ''; saveOk.value = ''
  saving.value = true
  try {
    const payload: any = { ...form.value }
    if (!payload.bind_password) delete payload.bind_password
    const r = (await axios.put('/api/v1/auth/config/ad', payload)).data
    saveOk.value = r.message || 'Configuration saved'
    await loadConfig()
  } catch (e: any) {
    saveError.value = e.response?.data?.detail || 'Save failed'
  } finally { saving.value = false }
}

async function testConn() {
  testResult.value = null
  testing.value = true
  try {
    const payload: any = { ...form.value }
    const r = (await axios.post('/api/v1/auth/config/ad/test', payload)).data
    testResult.value = r
  } catch (e: any) {
    testResult.value = { ok: false, message: e.response?.data?.detail || 'Test failed' }
  } finally { testing.value = false }
}

function fmtDate(iso: string) { return new Date(iso).toLocaleString() }

onMounted(() => { loadUsers(); loadGroups(); loadConfig() })
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); overflow: hidden; }
.page-header { display: flex; align-items: center; justify-content: space-between; padding: 20px 28px 0; flex-shrink: 0; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }

.conn-badge { display: flex; align-items: center; gap: 7px; font-size: 12px; font-weight: 600; padding: 5px 12px; border-radius: 20px; }
.badge-ok { background: #edf8f3; color: #166534; }
.badge-warn { background: #fef8ee; color: #92400e; }
.badge-unknown { background: #f0f2f5; color: #6b7a8f; }
.conn-dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; }

/* Tab bar */
.tab-bar { display: flex; border-bottom: 1px solid var(--color-border); padding: 0 28px; background: var(--color-surface); margin-top: 16px; flex-shrink: 0; }
.tab-btn { display: flex; align-items: center; gap: 6px; padding: 10px 16px; font-size: 13px; font-weight: 500; color: var(--color-text-muted); border: none; background: none; cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; }
.tab-btn.active { color: var(--color-blue); border-bottom-color: var(--color-blue); }
.tab-btn:hover:not(.active) { color: var(--color-text); }
.tab-icon { width: 14px; height: 14px; flex-shrink: 0; }
.tab-count { background: #eef2f7; border-radius: 10px; padding: 1px 7px; font-size: 11px; margin-left: 2px; }

/* Tab content */
.tab-content { flex: 1; overflow-y: auto; padding: 20px 28px; min-height: 0; display: flex; flex-direction: column; gap: 16px; }

/* Toolbar */
.toolbar { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.search-wrap { position: relative; flex: 1; max-width: 300px; }
.search-icon { position: absolute; left: 10px; top: 50%; transform: translateY(-50%); width: 14px; height: 14px; color: #9ba8b8; }
.search-input { width: 100%; padding: 7px 10px 7px 32px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; background: #fff; color: var(--color-text); box-sizing: border-box; }
.search-input:focus { outline: none; border-color: var(--color-blue); }
.filter-group { display: flex; gap: 6px; }
.select-sm { padding: 6px 10px; font-size: 12px; border: 1px solid var(--color-border); border-radius: 4px; background: #fff; color: var(--color-text); }

/* Card */
.card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; overflow: hidden; }
.card-head { display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; }
.card-title { font-size: 13px; font-weight: 600; color: var(--color-text); }
.card-sub { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; }
.card-footer-hint { padding: 10px 16px; font-size: 12px; color: var(--color-text-muted); border-top: 1px solid var(--color-border); background: #f8f9fb; }

/* Table */
.data-table { width: 100%; border-collapse: collapse; }
.data-table th { padding: 9px 14px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); background: #f8f9fb; text-align: left; }
.data-table td { padding: 10px 14px; font-size: 13px; border-bottom: 1px solid #f0f2f5; vertical-align: middle; }
.data-table tbody tr:hover { background: #f8fafc; }
.data-table tbody tr:last-child td { border-bottom: none; }
.row-inactive td { opacity: 0.6; }
.fw-500 { font-weight: 500; }
.mono-sm { font-family: 'Consolas', monospace; font-size: 12px; }
.text-muted { color: var(--color-text-muted); }

/* Chips / badges */
.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-success { background: #edf8f3; color: #166534; }
.badge-danger { background: #fdecea; color: #e2231a; }
.badge-info { background: #e6f5fb; color: #0369a1; }
.badge-muted { background: #f0f2f5; color: #6b7a8f; }
.group-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.chip { display: inline-block; padding: 2px 7px; border-radius: 10px; font-size: 11px; font-weight: 500; }
.chip-admin { background: #fdecea; color: #e2231a; }
.chip-default { background: #e6f5fb; color: #0369a1; }
.action-chips { display: flex; flex-wrap: wrap; gap: 3px; margin-bottom: 3px; }

/* Group grid */
.group-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(180px, 1fr)); gap: 10px; padding: 14px 16px; }
.group-card { background: #f8f9fb; border: 1px solid var(--color-border); border-radius: 5px; padding: 10px 14px; }
.group-name { font-size: 13px; font-weight: 600; color: var(--color-text); margin-bottom: 3px; word-break: break-word; }
.group-admin { color: #e2231a; }
.group-members { font-size: 11px; color: var(--color-text-muted); }
.empty-inline { padding: 20px 16px; font-size: 13px; color: var(--color-text-muted); }

/* Config form */
.form-body { padding: 0 20px; }
.form-section { padding: 16px 0; border-bottom: 1px solid #f0f2f5; }
.form-section:last-child { border-bottom: none; }
.form-section-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--color-text-muted); margin-bottom: 12px; }
.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.form-group { display: flex; flex-direction: column; gap: 5px; }
.span-2 { grid-column: span 2; }
.form-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--color-text-muted); }
.form-input { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; width: 100%; }
.form-input:focus { outline: none; border-color: var(--color-blue); }
.form-input-disabled { background: #f5f7fa; color: #6b7a8f; }
.form-hint { font-size: 11px; color: var(--color-text-muted); line-height: 1.5; }
.form-hint code { background: #f0f2f5; padding: 1px 4px; border-radius: 3px; font-size: 10px; }
.form-hint strong { color: var(--color-text); }
.check-row { display: flex; align-items: center; gap: 7px; font-size: 13px; color: var(--color-text); cursor: pointer; font-weight: 500; text-transform: none; letter-spacing: 0; }
.form-check { width: 14px; height: 14px; accent-color: var(--color-blue); }
.pass-wrap { position: relative; display: flex; }
.pass-wrap .form-input { padding-right: 36px; }
.pass-eye { position: absolute; right: 8px; top: 50%; transform: translateY(-50%); background: none; border: none; cursor: pointer; color: #9ba8b8; }
.pass-eye:hover { color: var(--color-text); }
.pass-eye svg { width: 14px; height: 14px; }
.form-actions { display: flex; justify-content: flex-end; gap: 8px; padding: 16px 20px; border-top: 1px solid var(--color-border); }

/* Banners */
.banner { display: flex; align-items: flex-start; gap: 10px; padding: 12px 16px; border-radius: 6px; font-size: 13px; border: 1px solid; }
.banner svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }
.banner-warn { background: #fef8ee; border-color: #fcd3a0; color: #92400e; }
.banner-warn code { background: rgba(0,0,0,0.08); padding: 1px 5px; border-radius: 3px; font-family: 'Consolas', monospace; font-size: 12px; }

/* Test result */
.test-result { display: flex; align-items: center; gap: 8px; margin: 12px 16px 0; padding: 9px 12px; border-radius: 4px; font-size: 13px; }
.result-ok { background: #f0fdf7; border: 1px solid #a7f3d0; color: #166534; }
.result-fail { background: #fff5f5; border: 1px solid #fcd3d1; color: #e2231a; }
.result-ok svg, .result-fail svg { width: 15px; height: 15px; flex-shrink: 0; }

/* Save feedback */
.save-msg { display: flex; align-items: center; gap: 8px; margin: 0 20px 12px; padding: 9px 12px; border-radius: 4px; font-size: 13px; }
.save-ok { background: #f0fdf7; border: 1px solid #a7f3d0; color: #166534; }
.save-ok svg { width: 14px; height: 14px; }
.save-error { background: #fff5f5; border: 1px solid #fcd3d1; color: #e2231a; }

/* Footer info */
.tab-footer-info { font-size: 12px; color: var(--color-text-muted); padding: 4px 0; }

/* Buttons */
.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; }
.btn-sm { padding: 5px 10px; font-size: 12px; }
.btn-primary { background: var(--color-blue); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover:not(:disabled) { background: #f5f7fa; }
.btn-secondary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-icon { width: 13px; height: 13px; }
.spinner { width: 20px; height: 20px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
.spinner-sm { width: 13px; height: 13px; border: 2px solid rgba(0,0,0,0.15); border-top-color: var(--color-text); border-radius: 50%; animation: spin 0.7s linear infinite; }
.spinner-white { border-color: rgba(255,255,255,0.3); border-top-color: #fff; }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 48px 24px; gap: 12px; }
.empty-icon { width: 48px; height: 48px; }
.empty-text { font-size: 14px; font-weight: 500; color: var(--color-text); margin: 0; }
.empty-sub { font-size: 12px; color: var(--color-text-muted); text-align: center; max-width: 400px; margin: 0; }
.link { color: var(--color-blue); text-decoration: none; }
.link:hover { text-decoration: underline; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
