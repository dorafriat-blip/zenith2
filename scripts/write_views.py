"""Write Login, Dashboard, AdapterManagement, Inventory views."""
from pathlib import Path

BASE = Path("G:/Other computers/My Computer/Claude-projects/Project-Zenith2/frontend/src/views")

# ── Login.vue ──────────────────────────────────────────────────────────────────
(BASE / "Login.vue").write_text(r'''<template>
  <div class="login-page">
    <div class="login-left">
      <div class="left-content">
        <div class="brand">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="#049fd4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <span class="brand-name">ZENITH</span>
        </div>
        <h1 class="hero-title">Infrastructure<br>Control Plane</h1>
        <p class="hero-sub">Unified management for VMware, Kubernetes, NetApp, network devices, and backup systems — air-gapped, enterprise-ready.</p>
        <ul class="feature-list">
          <li v-for="f in features" :key="f.text">
            <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#049fd4" stroke-width="1.5"/><path d="M6 10l3 3 5-5" stroke="#049fd4" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            {{ f.text }}
          </li>
        </ul>
        <div class="version-tag">v0.1.0 · Air-Gapped Edition</div>
      </div>
    </div>

    <div class="login-right">
      <div class="login-form-card">
        <div class="form-header">
          <h2>Sign In</h2>
          <p>Sign in with your Active Directory credentials</p>
        </div>

        <div v-if="devMode" class="dev-banner">
          <svg viewBox="0 0 20 20" fill="none"><path d="M10 2a8 8 0 100 16A8 8 0 0010 2zm0 4v4m0 3v1" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
          <div><strong>DEV MODE</strong> — Use <code>admin / admin</code> or any username with password <code>dev</code></div>
        </div>

        <form @submit.prevent="handleLogin" class="form-body">
          <div class="form-group">
            <label class="form-label">Username</label>
            <input v-model="username" type="text" class="form-input" placeholder="domain\username" autocomplete="username" :disabled="loading" required />
          </div>
          <div class="form-group">
            <label class="form-label">Password</label>
            <div class="pw-wrap">
              <input v-model="password" :type="showPw ? 'text' : 'password'" class="form-input" placeholder="••••••••••" autocomplete="current-password" :disabled="loading" required />
              <button type="button" class="pw-toggle" @click="showPw = !showPw" tabindex="-1">
                <svg v-if="!showPw" viewBox="0 0 20 20" fill="none"><path d="M1 10s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z" stroke="currentColor" stroke-width="1.5"/><circle cx="10" cy="10" r="2.5" stroke="currentColor" stroke-width="1.5"/></svg>
                <svg v-else viewBox="0 0 20 20" fill="none"><path d="M3 3l14 14M12.5 12.7A2.5 2.5 0 017.3 7.5M5 5.3C3 6.8 1 10 1 10s3.5 6 9 6c1.8 0 3.4-.5 4.7-1.3M9 4.1C9.3 4 9.6 4 10 4c5.5 0 9 6 9 6s-.9 1.6-2.3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
              </button>
            </div>
          </div>

          <div v-if="errorMsg" class="error-msg">
            <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#e2231a" stroke-width="1.5"/><path d="M10 6v4m0 3v1" stroke="#e2231a" stroke-width="1.5" stroke-linecap="round"/></svg>
            {{ errorMsg }}
          </div>

          <button type="submit" class="btn btn-primary submit-btn" :disabled="loading || !username || !password">
            <svg v-if="!loading" viewBox="0 0 20 20" fill="none"><path d="M3 10h14M10 4l7 6-7 6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else class="spinner" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="8" stroke="currentColor" stroke-width="2" stroke-dasharray="40 14"/></svg>
            {{ loading ? 'Signing in...' : 'Sign In' }}
          </button>
        </form>

        <div class="form-footer">
          <svg viewBox="0 0 16 16" fill="none"><rect x="2" y="7" width="12" height="8" rx="1" stroke="#9aa5b4" stroke-width="1.2"/><path d="M5 7V5a3 3 0 016 0v2" stroke="#9aa5b4" stroke-width="1.2" stroke-linecap="round"/></svg>
          Secured by Active Directory (LDAP/TLS)
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const username = ref('')
const password = ref('')
const loading = ref(false)
const errorMsg = ref('')
const showPw = ref(false)
const devMode = ref(import.meta.env.DEV || true)

const features = [
  { text: 'Air-Gapped — Zero external dependencies' },
  { text: 'Multi-Domain — VMware, K8s, NetApp, Network, Backup' },
  { text: 'Enterprise RBAC — Active Directory integrated' },
  { text: 'Dependency Graph — Blast radius & root cause analysis' },
  { text: 'AES-256-GCM Vault — Credentials encrypted at rest' },
]

async function handleLogin() {
  loading.value = true
  errorMsg.value = ''
  try {
    await auth.login(username.value, password.value)
    const redirect = new URLSearchParams(window.location.search).get('redirect') || '/dashboard'
    router.push(redirect)
  } catch {
    errorMsg.value = 'Invalid credentials. Check username and password.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page { display:flex; min-height:100vh; }
.login-left { flex:0 0 58%; background:#1b2a38; display:flex; align-items:center; justify-content:center; padding:48px; position:relative; overflow:hidden; }
.login-left::before { content:''; position:absolute; top:-100px; right:-100px; width:400px; height:400px; background:radial-gradient(circle, rgba(4,159,212,0.08) 0%, transparent 70%); }
.left-content { max-width:480px; position:relative; z-index:1; }
.brand { display:flex; align-items:center; gap:12px; margin-bottom:40px; }
.brand-name { font-size:22px; font-weight:700; color:#fff; letter-spacing:0.12em; }
.hero-title { font-size:40px; font-weight:700; color:#fff; line-height:1.15; margin:0 0 16px; }
.hero-sub { font-size:15px; color:rgba(255,255,255,0.55); line-height:1.6; margin:0 0 32px; }
.feature-list { list-style:none; padding:0; margin:0 0 40px; display:flex; flex-direction:column; gap:12px; }
.feature-list li { display:flex; align-items:center; gap:10px; font-size:14px; color:rgba(255,255,255,0.75); }
.feature-list svg { width:18px; height:18px; flex-shrink:0; }
.version-tag { font-size:11px; color:rgba(255,255,255,0.25); letter-spacing:0.06em; }
.login-right { flex:1; display:flex; align-items:center; justify-content:center; padding:48px; background:#f5f7fa; }
.login-form-card { width:100%; max-width:400px; background:#fff; border:1px solid #dde3ea; border-radius:6px; box-shadow:0 4px 16px rgba(0,0,0,0.06); overflow:hidden; }
.form-header { padding:28px 28px 0; }
.form-header h2 { font-size:22px; font-weight:700; color:#1a2332; margin:0 0 6px; }
.form-header p { font-size:13px; color:#6b7a8f; margin:0; }
.dev-banner { margin:16px 28px 0; background:#fef8ee; border:1px solid #f5d68a; border-radius:4px; padding:10px 12px; display:flex; align-items:flex-start; gap:8px; font-size:12px; color:#856404; line-height:1.5; }
.dev-banner svg { width:16px; height:16px; flex-shrink:0; margin-top:1px; }
.dev-banner code { background:rgba(0,0,0,0.07); padding:1px 4px; border-radius:3px; font-size:11px; }
.form-body { padding:20px 28px 0; display:flex; flex-direction:column; gap:16px; }
.form-group { display:flex; flex-direction:column; gap:5px; }
.pw-wrap { position:relative; }
.pw-wrap .form-input { padding-right:38px; }
.pw-toggle { position:absolute; right:10px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer; color:#9aa5b4; display:flex; }
.pw-toggle:hover { color:#6b7a8f; }
.pw-toggle svg { width:16px; height:16px; }
.error-msg { display:flex; align-items:flex-start; gap:8px; background:#fdecea; border:1px solid #f5b8b6; border-radius:4px; padding:10px 12px; font-size:13px; color:#c62b27; }
.error-msg svg { width:16px; height:16px; flex-shrink:0; margin-top:1px; }
.submit-btn { width:100%; justify-content:center; height:40px; font-size:14px; }
.submit-btn svg { width:16px; height:16px; }
.spinner { animation:spin 0.8s linear infinite; }
@keyframes spin { to { transform:rotate(360deg); } }
.form-footer { padding:16px 28px 20px; display:flex; align-items:center; justify-content:center; gap:6px; font-size:11px; color:#9aa5b4; border-top:1px solid #f0f2f5; margin-top:20px; }
.form-footer svg { width:13px; height:13px; }
</style>
''', encoding='utf-8')
print("Login.vue written")

# ── Dashboard.vue ──────────────────────────────────────────────────────────────
(BASE / "Dashboard.vue").write_text(r'''<template>
  <AppLayout>
    <div class="dashboard">
      <!-- Page header -->
      <div class="page-header">
        <div>
          <h1 class="page-title">Dashboard</h1>
          <p class="page-sub">Last updated {{ lastUpdated }}</p>
        </div>
        <button class="btn btn-secondary" @click="refresh">
          <svg viewBox="0 0 20 20" fill="none"><path d="M17 10a7 7 0 11-1.5-4.3M17 2v4h-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
          Refresh
        </button>
      </div>

      <!-- Stat cards -->
      <div class="stat-row">
        <div v-for="s in stats" :key="s.label" class="stat-card card">
          <div class="stat-icon" :style="{ background: s.iconBg }">
            <svg viewBox="0 0 20 20" fill="none" v-html="s.icon" />
          </div>
          <div class="stat-body">
            <div class="stat-value">{{ s.value }}</div>
            <div class="stat-label">{{ s.label }}</div>
          </div>
          <div v-if="s.sub" class="stat-sub" :style="{ color: s.subColor }">{{ s.sub }}</div>
        </div>
      </div>

      <!-- Adapter health table -->
      <div class="card section-card">
        <div class="section-header">
          <span class="section-title">Adapter Health</span>
          <router-link to="/adapters" class="view-all">View All →</router-link>
        </div>
        <div v-if="!adapterStore.adapters.length" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none"><circle cx="24" cy="24" r="20" stroke="#dde3ea" stroke-width="2"/><path d="M24 16v8l4 4" stroke="#9aa5b4" stroke-width="2" stroke-linecap="round"/></svg>
          <p>No adapters registered. <router-link to="/adapters">Register one →</router-link></p>
        </div>
        <table v-else class="data-table">
          <thead><tr><th>Name</th><th>Type</th><th>State</th><th>Health</th><th>Circuit Breaker</th><th>Last Reconcile</th><th>Actions</th></tr></thead>
          <tbody>
            <tr v-for="a in adapterStore.adapters" :key="a.id">
              <td><span class="entity-name">{{ a.name }}</span></td>
              <td><span class="type-chip">{{ a.type }}</span></td>
              <td><span class="badge" :class="stateBadge(a.state)"><span class="badge-dot"></span>{{ a.state.toUpperCase() }}</span></td>
              <td>
                <div class="health-cell">
                  <div class="progress-bar" style="width:80px">
                    <div class="progress-fill" :style="{ width: (a.health_score*100)+'%', background: healthColor(a.health_score) }"></div>
                  </div>
                  <span class="health-pct" :style="{ color: healthColor(a.health_score) }">{{ Math.round(a.health_score*100) }}%</span>
                </div>
              </td>
              <td><span class="badge" :class="a.circuit_breaker_state === 'open' ? 'badge-danger' : 'badge-success'">{{ a.circuit_breaker_state.replace('_','-') }}</span></td>
              <td class="muted-cell">{{ a.last_reconcile_at ? relTime(a.last_reconcile_at) : '—' }}</td>
              <td>
                <button class="btn btn-ghost btn-sm" @click="adapterStore.reconnect(a.id)">Reconnect</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Recent ops -->
      <div class="card section-card">
        <div class="section-header">
          <span class="section-title">Recent Operations</span>
        </div>
        <div v-if="!recentOps.length" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none"><rect x="8" y="12" width="32" height="24" rx="2" stroke="#dde3ea" stroke-width="2"/><path d="M16 22h16M16 28h10" stroke="#9aa5b4" stroke-width="2" stroke-linecap="round"/></svg>
          <p>No operations yet.</p>
        </div>
        <table v-else class="data-table">
          <thead><tr><th>Type</th><th>Target</th><th>Status</th><th>Started</th><th>Duration</th></tr></thead>
          <tbody>
            <tr v-for="op in recentOps" :key="op.id">
              <td><span class="op-type">{{ op.type.replace(/\./g, ' › ').toUpperCase() }}</span></td>
              <td class="mono-cell">{{ op.target_entity_id?.slice(0,12) }}…</td>
              <td><span class="badge" :class="opBadge(op.status)">{{ op.status.toUpperCase() }}</span></td>
              <td class="muted-cell">{{ op.created_at ? relTime(op.created_at) : '—' }}</td>
              <td class="muted-cell">{{ op.duration_ms ? op.duration_ms+'ms' : '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'
import AppLayout from '@/components/shared/AppLayout.vue'
import { useAdaptersStore } from '@/stores/adapters'
import { useInventoryStore } from '@/stores/inventory'

const adapterStore = useAdaptersStore()
const inventoryStore = useInventoryStore()
const recentOps = ref<any[]>([])
const lastUpdated = ref('just now')
let timer: any

const stats = computed(() => [
  { label: 'Virtual Machines', value: inventoryStore.entities.vms.length, icon: '<rect x="2" y="3" width="16" height="12" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M7 15v2M13 15v2M5 17h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#e6f5fb', sub: adapterStore.activeCount ? `${adapterStore.activeCount} adapters active` : null, subColor: '#2bb573' },
  { label: 'Hosts', value: inventoryStore.entities.hosts.length, icon: '<rect x="1" y="4" width="18" height="12" rx="1" stroke="currentColor" stroke-width="1.5"/><path d="M5 8h2M5 11h2M9 8h6M9 11h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#f0f0ff', sub: null, subColor: '' },
  { label: 'Active Adapters', value: adapterStore.activeCount, icon: '<circle cx="10" cy="10" r="3" stroke="currentColor" stroke-width="1.5"/><path d="M10 2v2M10 16v2M2 10h2M16 10h2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#edf8f3', sub: adapterStore.failedCount ? `${adapterStore.failedCount} failed` : 'All healthy', subColor: adapterStore.failedCount ? '#e2231a' : '#2bb573' },
  { label: 'Alerts', value: 0, icon: '<path d="M10 2a6 6 0 016 6c0 4 2 5 2 5H2s2-1 2-5a6 6 0 016-6zM8.5 17a1.5 1.5 0 003 0" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#fff8ee', sub: 'No active alerts', subColor: '#6b7a8f' },
])

function stateBadge(state: string) {
  const m: Record<string, string> = { active: 'badge-success', degraded: 'badge-degraded', failed: 'badge-danger', connecting: 'badge-info', recovering: 'badge-info', reconciling: 'badge-info', disconnected: 'badge-muted' }
  return m[state] || 'badge-muted'
}
function opBadge(status: string) {
  const m: Record<string, string> = { completed: 'badge-success', failed: 'badge-danger', running: 'badge-info', pending: 'badge-muted' }
  return m[status] || 'badge-muted'
}
function healthColor(score: number) {
  return score >= 0.8 ? '#2bb573' : score >= 0.5 ? '#f5a623' : '#e2231a'
}
function relTime(ts: string) {
  const diff = Date.now() - new Date(ts).getTime()
  const m = Math.floor(diff / 60000)
  if (m < 1) return 'just now'
  if (m < 60) return `${m}m ago`
  return `${Math.floor(m/60)}h ago`
}

async function refresh() {
  await Promise.all([adapterStore.fetch(), inventoryStore.fetchAll(), loadOps()])
  lastUpdated.value = new Date().toLocaleTimeString()
}
async function loadOps() {
  try { recentOps.value = (await axios.get('/api/v1/operations?limit=8')).data } catch {}
}

onMounted(() => { adapterStore.startPolling(30000); inventoryStore.fetchAll(); loadOps(); timer = setInterval(() => lastUpdated.value = new Date().toLocaleTimeString(), 30000) })
onUnmounted(() => { adapterStore.stopPolling(); clearInterval(timer) })
</script>

<style scoped>
.dashboard { display:flex; flex-direction:column; gap:20px; }
.page-header { display:flex; align-items:flex-start; justify-content:space-between; }
.page-title { font-size:22px; font-weight:700; color:#1a2332; margin:0 0 4px; }
.page-sub { font-size:12px; color:#6b7a8f; margin:0; }
.stat-row { display:grid; grid-template-columns:repeat(4,1fr); gap:16px; }
.stat-card { display:flex; align-items:center; gap:14px; padding:18px 20px; }
.stat-icon { width:44px; height:44px; border-radius:8px; display:flex; align-items:center; justify-content:center; flex-shrink:0; }
.stat-icon svg { width:22px; height:22px; color:#049fd4; }
.stat-body { flex:1; min-width:0; }
.stat-value { font-size:28px; font-weight:700; color:#1a2332; line-height:1; }
.stat-label { font-size:12px; color:#6b7a8f; margin-top:3px; }
.stat-sub { font-size:11px; font-weight:500; text-align:right; white-space:nowrap; }
.section-card { overflow:hidden; }
.section-header { display:flex; align-items:center; justify-content:space-between; padding:14px 16px; border-bottom:1px solid #edf0f4; }
.section-title { font-size:14px; font-weight:600; color:#1a2332; }
.view-all { font-size:12px; color:#049fd4; text-decoration:none; font-weight:500; }
.view-all:hover { text-decoration:underline; }
.empty-state { display:flex; flex-direction:column; align-items:center; justify-content:center; gap:12px; padding:40px; color:#9aa5b4; }
.empty-state svg { width:48px; height:48px; }
.empty-state p { font-size:13px; margin:0; }
.empty-state a { color:#049fd4; }
.entity-name { font-weight:500; color:#1a2332; }
.type-chip { font-size:11px; background:#f0f2f5; color:#6b7a8f; padding:2px 8px; border-radius:4px; font-weight:500; text-transform:uppercase; letter-spacing:0.04em; }
.health-cell { display:flex; align-items:center; gap:8px; }
.health-pct { font-size:12px; font-weight:600; }
.muted-cell { color:#9aa5b4; font-size:12px; }
.mono-cell { font-family:monospace; font-size:12px; color:#6b7a8f; }
.op-type { font-size:11px; font-weight:600; letter-spacing:0.04em; color:#1a2332; }
</style>
''', encoding='utf-8')
print("Dashboard.vue written")
