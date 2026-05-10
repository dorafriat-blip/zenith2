<template>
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

      <!-- Alert banner -->
      <div v-if="alertSummary.critical > 0" class="alert-banner">
        <svg viewBox="0 0 16 16" fill="none" class="alert-icon"><path d="M8 2L14 13H2L8 2z" stroke="#e2231a" stroke-width="1.2" stroke-linejoin="round"/><path d="M8 6v4" stroke="#e2231a" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="12" r="0.7" fill="#e2231a"/></svg>
        <span><strong>{{ alertSummary.critical }} critical alert{{ alertSummary.critical !== 1 ? 's' : '' }}</strong> — {{ alertSummary.warning }} warning{{ alertSummary.warning !== 1 ? 's' : '' }}</span>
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
              <td class="mono-cell">{{ entityName(op.target_entity_id) }}</td>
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
const alertSummary = ref({ total: 0, critical: 0, warning: 0, info: 0 })
const lastUpdated = ref('just now')
let timer: any

const stats = computed(() => [
  { label: 'Virtual Machines', value: inventoryStore.entities.vms.length, icon: '<rect x="2" y="3" width="16" height="12" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M7 15v2M13 15v2M5 17h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#e6f5fb', sub: adapterStore.activeCount ? `${adapterStore.activeCount} adapters active` : null, subColor: '#2bb573' },
  { label: 'Hosts', value: inventoryStore.entities.hosts.length, icon: '<rect x="1" y="4" width="18" height="12" rx="1" stroke="currentColor" stroke-width="1.5"/><path d="M5 8h2M5 11h2M9 8h6M9 11h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#f0f0ff', sub: null, subColor: '' },
  { label: 'Active Adapters', value: adapterStore.activeCount, icon: '<circle cx="10" cy="10" r="3" stroke="currentColor" stroke-width="1.5"/><path d="M10 2v2M10 16v2M2 10h2M16 10h2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#edf8f3', sub: adapterStore.failedCount ? `${adapterStore.failedCount} failed` : 'All healthy', subColor: adapterStore.failedCount ? '#e2231a' : '#2bb573' },
  { label: 'Active Alerts', value: alertSummary.value.total, icon: '<path d="M10 2a6 6 0 016 6c0 4 2 5 2 5H2s2-1 2-5a6 6 0 016-6zM8.5 17a1.5 1.5 0 003 0" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>', iconBg: '#fff8ee', sub: alertSummary.value.total ? `${alertSummary.value.critical} critical` : 'No active alerts', subColor: alertSummary.value.critical ? '#e2231a' : '#6b7a8f' },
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
  await Promise.all([adapterStore.fetch(), inventoryStore.fetchAll(), loadOps(), loadAlerts()])
  lastUpdated.value = new Date().toLocaleTimeString()
}
async function loadOps() {
  try { recentOps.value = (await axios.get('/api/v1/operations?limit=10')).data } catch {}
}
async function loadAlerts() {
  try { alertSummary.value = (await axios.get('/api/v1/alerts/summary')).data } catch {}
}

function entityName(id: string): string {
  const allEntities = Object.values(inventoryStore.entities).flat() as any[]
  const e = allEntities.find((e: any) => e.id === id)
  return e ? e.name : id?.slice(0, 12) + '…'
}

onMounted(() => {
  adapterStore.startPolling(30000)
  inventoryStore.fetchAll()
  loadOps()
  loadAlerts()
  timer = setInterval(() => { lastUpdated.value = new Date().toLocaleTimeString(); loadOps(); loadAlerts() }, 30000)
})
onUnmounted(() => { adapterStore.stopPolling(); clearInterval(timer) })
</script>

<style scoped>
.dashboard { display:flex; flex-direction:column; gap:20px; }
.alert-banner { display:flex; align-items:center; gap:10px; background:#fff5f5; border:1px solid #fcd3d1; border-radius:6px; padding:12px 16px; font-size:13px; color:#e2231a; }
.alert-icon { width:16px; height:16px; flex-shrink:0; }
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
