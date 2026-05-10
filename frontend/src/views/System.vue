<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">System Health</h1>
          <div class="page-sub">Service status, version, and diagnostics</div>
        </div>
        <div class="header-actions">
          <button class="btn btn-secondary" @click="loadAll">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M4 10a6 6 0 1 0 6-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M4 6v4h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>
      </div>

      <!-- Overall health summary -->
      <div class="health-banner" :class="overallClass">
        <svg v-if="allHealthy" viewBox="0 0 20 20" fill="none" class="health-icon"><circle cx="10" cy="10" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M7 10l2 2 4-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <svg v-else viewBox="0 0 20 20" fill="none" class="health-icon"><circle cx="10" cy="10" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M10 7v4M10 13.5v.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
        <div>
          <div class="health-title">{{ allHealthy ? 'All systems operational' : `${unhealthyCount} service${unhealthyCount !== 1 ? 's' : ''} degraded` }}</div>
          <div class="health-sub">Last checked: {{ lastChecked }}</div>
        </div>
      </div>

      <!-- Services Grid -->
      <div class="section-header">Core Services</div>
      <div class="services-grid">
        <div v-for="svc in services" :key="svc.name" class="service-card" :class="svc.status">
          <div class="svc-header">
            <div class="svc-indicator" :class="svc.status"></div>
            <span class="svc-name">{{ svc.name }}</span>
            <span class="svc-port">:{{ svc.port }}</span>
          </div>
          <div class="svc-status-text">{{ svc.statusText }}</div>
          <div v-if="svc.detail" class="svc-detail">{{ svc.detail }}</div>
          <div class="svc-latency" v-if="svc.latencyMs !== null">{{ svc.latencyMs }}ms</div>
        </div>
      </div>

      <!-- Version Info -->
      <div class="section-header">Version Information</div>
      <div class="info-card">
        <div class="info-grid">
          <div class="kv-row"><span class="kv-key">Platform</span><span class="kv-val">Project Zenith</span></div>
          <div class="kv-row"><span class="kv-key">Version</span><span class="kv-val mono">{{ systemVersion }}</span></div>
          <div class="kv-row"><span class="kv-key">Build Date</span><span class="kv-val">{{ buildDate }}</span></div>
          <div class="kv-row"><span class="kv-key">Deployment</span><span class="kv-val">Docker Compose</span></div>
          <div class="kv-row"><span class="kv-key">Mode</span><span class="kv-val"><span class="badge badge-warning">Development</span></span></div>
        </div>
      </div>

      <!-- Graph Stats -->
      <div v-if="graphStats" class="section-header">Dependency Graph</div>
      <div v-if="graphStats" class="info-card">
        <div class="info-grid">
          <div class="kv-row"><span class="kv-key">Nodes</span><span class="kv-val">{{ graphStats.nodes }}</span></div>
          <div class="kv-row"><span class="kv-key">Edges</span><span class="kv-val">{{ graphStats.edges }}</span></div>
        </div>
      </div>

      <!-- Upgrade Management -->
      <div class="section-header">Upgrade Management</div>
      <div class="upgrade-card">
        <div v-if="upgrade.state !== 'idle' && upgrade.state !== 'done' && upgrade.state !== 'failed'" class="upgrade-progress">
          <div class="spinner"></div>
          <div>
            <div class="upgrade-state">{{ upgrade.state.toUpperCase() }}</div>
            <div class="upgrade-msg">{{ upgrade.progress }}</div>
          </div>
        </div>
        <div v-else>
          <div v-if="upgrade.state === 'done'" class="upgrade-result success">
            <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#2bb573" stroke-width="1.2"/><path d="M5 8l2 2 4-4" stroke="#2bb573" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Upgrade completed successfully.
          </div>
          <div v-if="upgrade.state === 'failed'" class="upgrade-result error">
            <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#e2231a" stroke-width="1.2"/><path d="M8 5v4M8 11v.5" stroke="#e2231a" stroke-width="1.2" stroke-linecap="round"/></svg>
            {{ upgrade.error || 'Upgrade failed' }}
          </div>
          <div class="upgrade-form">
            <div class="upgrade-row">
              <div class="upgrade-label">Bundle (.tar)</div>
              <div class="file-pick" @click="$refs.bundleInput.click()" :class="{ 'has-file': upgradeFiles.bundle }">
                {{ upgradeFiles.bundle ? upgradeFiles.bundle.name : 'Click to select bundle file' }}
                <input ref="bundleInput" type="file" accept=".tar,.tar.gz,.tgz" style="display:none" @change="(e) => upgradeFiles.bundle = e.target.files[0]" />
              </div>
            </div>
            <div class="upgrade-row">
              <div class="upgrade-label">Signature (.sig)</div>
              <div class="file-pick" @click="$refs.sigInput.click()" :class="{ 'has-file': upgradeFiles.sig }">
                {{ upgradeFiles.sig ? upgradeFiles.sig.name : 'Click to select signature file' }}
                <input ref="sigInput" type="file" accept=".sig" style="display:none" @change="(e) => upgradeFiles.sig = e.target.files[0]" />
              </div>
            </div>
            <div class="upgrade-info">
              <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#049fd4" stroke-width="1.2"/><path d="M8 7v4" stroke="#049fd4" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="5.5" r="0.7" fill="#049fd4"/></svg>
              Bundle must be signed with Ed25519 key. Upgrade will: verify signature → docker load → run migrations → restart services.
            </div>
            <button class="upgrade-btn" :disabled="!upgradeFiles.bundle || !upgradeFiles.sig || applyingUpgrade" @click="applyUpgrade">
              {{ applyingUpgrade ? 'Uploading…' : 'Upload &amp; Apply Bundle' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

interface ServiceStatus { name: string; port: number; status: 'healthy' | 'degraded' | 'unknown'; statusText: string; detail?: string; latencyMs: number | null }

const services = ref<ServiceStatus[]>([])
const graphStats = ref<{ nodes: number; edges: number } | null>(null)
const systemVersion = ref('0.1.0')
const buildDate = ref('2026-05-05')
const lastChecked = ref('—')

const SERVICES = [
  { name: 'API Gateway', port: 8000, path: '/health' },
  { name: 'Auth Service', port: 8002, path: '/api/v1/auth/health' },
  { name: 'Vault Service', port: 8003, path: '/api/v1/health' },
  { name: 'Core Service', port: 8001, path: '/api/v1/health' },
  { name: 'Graph Service', port: 8004, path: '/api/v1/graph/health' },
  { name: 'Metrics Service', port: 8005, path: '/api/v1/metrics/health' },
  { name: 'Terminal Service', port: 8006, path: '/api/v1/terminal/health' },
  { name: 'Orchestration', port: 8007, path: '/api/v1/workflows/health' },
]

const allHealthy = computed(() => services.value.every(s => s.status === 'healthy'))
const unhealthyCount = computed(() => services.value.filter(s => s.status !== 'healthy').length)
const overallClass = computed(() => allHealthy.value ? 'banner-healthy' : 'banner-degraded')

async function checkService(svc: typeof SERVICES[0]): Promise<ServiceStatus> {
  const start = Date.now()
  try {
    const resp = await axios.get(svc.path, { timeout: 5000 })
    const ms = Date.now() - start
    const data = resp.data || {}
    return {
      name: svc.name,
      port: svc.port,
      status: data.status === 'ok' ? 'healthy' : 'degraded',
      statusText: data.status === 'ok' ? 'Healthy' : 'Degraded',
      detail: data.nodes != null ? `${data.nodes} nodes, ${data.edges} edges` : undefined,
      latencyMs: ms,
    }
  } catch {
    return { name: svc.name, port: svc.port, status: 'unknown', statusText: 'Unreachable', latencyMs: null }
  }
}

async function loadAll() {
  lastChecked.value = 'Checking…'
  const results = await Promise.allSettled(SERVICES.map(checkService))
  services.value = results.map((r, i) =>
    r.status === 'fulfilled' ? r.value : { name: SERVICES[i].name, port: SERVICES[i].port, status: 'unknown' as const, statusText: 'Error', latencyMs: null }
  )
  lastChecked.value = new Date().toLocaleTimeString()
  try {
    const g = (await axios.get('/api/v1/graph/health')).data
    graphStats.value = { nodes: g.nodes ?? 0, edges: g.edges ?? 0 }
  } catch { }
}

onMounted(loadAll)

// ── Upgrade Management ────────────────────────────────────────────────────────

const upgrade = reactive({ state: 'idle', progress: '', error: '' })
const upgradeFiles = reactive<{ bundle: File | null; sig: File | null }>({ bundle: null, sig: null })
const applyingUpgrade = ref(false)

async function applyUpgrade() {
  if (!upgradeFiles.bundle || !upgradeFiles.sig) return
  applyingUpgrade.value = true
  try {
    const fd = new FormData()
    fd.append('bundle', upgradeFiles.bundle)
    await axios.post('/api/v1/system/upgrade/upload', fd)

    const fd2 = new FormData()
    fd2.append('sig', upgradeFiles.sig)
    await axios.post('/api/v1/system/upgrade/upload-sig', fd2)

    await axios.post('/api/v1/system/upgrade/apply', null, { params: { filename: upgradeFiles.bundle.name } })
    pollUpgrade()
  } catch (e: any) {
    upgrade.state = 'failed'
    upgrade.error = e.response?.data?.detail || e.message
  } finally {
    applyingUpgrade.value = false
  }
}

async function pollUpgrade() {
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 3000))
    try {
      const r = (await axios.get('/api/v1/system/upgrade/status')).data
      upgrade.state = r.state
      upgrade.progress = r.progress
      upgrade.error = r.error || ''
      if (r.state === 'done' || r.state === 'failed') return
    } catch { }
  }
}
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); padding-bottom: 28px; }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.header-actions { display: flex; gap: 8px; }

.health-banner { display: flex; align-items: center; gap: 14px; margin: 0 28px 20px; padding: 14px 18px; border-radius: 6px; border: 1px solid; }
.banner-healthy { background: #f0fdf7; border-color: #a7f3d0; color: #166534; }
.banner-degraded { background: #fff8f0; border-color: #fcd3a0; color: #92400e; }
.health-icon { width: 24px; height: 24px; flex-shrink: 0; }
.health-title { font-size: 14px; font-weight: 600; }
.health-sub { font-size: 12px; opacity: 0.75; margin-top: 2px; }

.section-header { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em; color: var(--color-text-muted); padding: 0 28px 10px; }

.services-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 12px; padding: 0 28px 24px; }
.service-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; padding: 14px 16px; }
.service-card.healthy { border-left: 3px solid #2bb573; }
.service-card.degraded { border-left: 3px solid #f5a623; }
.service-card.unknown { border-left: 3px solid #9ba8b8; }
.svc-header { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.svc-indicator { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.svc-indicator.healthy { background: #2bb573; }
.svc-indicator.degraded { background: #f5a623; }
.svc-indicator.unknown { background: #9ba8b8; }
.svc-name { font-size: 13px; font-weight: 600; color: var(--color-text); flex: 1; }
.svc-port { font-size: 11px; color: var(--color-text-muted); font-family: 'Consolas', monospace; }
.svc-status-text { font-size: 12px; color: var(--color-text-muted); }
.svc-detail { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; }
.svc-latency { font-size: 11px; color: var(--color-text-muted); margin-top: 6px; }

.info-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 0 28px 20px; }
.info-grid { }
.kv-row { display: flex; justify-content: space-between; align-items: center; padding: 10px 16px; border-bottom: 1px solid #f0f2f5; font-size: 13px; }
.kv-row:last-child { border-bottom: none; }
.kv-key { font-weight: 600; color: var(--color-text-muted); font-size: 12px; }
.kv-val { color: var(--color-text); }
.mono { font-family: 'Consolas', monospace; }

.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-warning { background: #fef3cd; color: #92400e; }

.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover { background: #f5f7fa; }
.btn-icon { width: 16px; height: 16px; }

/* Secrets */
.secrets-header { display: flex; align-items: center; justify-content: space-between; padding: 12px 16px; border-bottom: 1px solid #f0f2f5; }
.secrets-info { display: flex; align-items: center; gap: 7px; font-size: 12px; color: #0369a1; }
.btn-sm { padding: 4px 10px; font-size: 12px; }
.secrets-loading, .secrets-empty { padding: 20px 16px; font-size: 13px; color: var(--color-text-muted); }
.secrets-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.secrets-table th { padding: 8px 14px; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid #f0f2f5; text-align: left; }
.secrets-table td { padding: 9px 14px; border-bottom: 1px solid #f5f7fa; vertical-align: middle; }
.secrets-table tr:last-child td { border-bottom: none; }
.secret-name { font-family: 'Consolas', monospace; font-size: 12px; color: var(--color-text); }
.secret-id { color: var(--color-text-muted); font-size: 11px; }
.secret-actions { text-align: right; width: 40px; }
.btn-danger-sm { background: none; border: none; color: #9ba8b8; cursor: pointer; padding: 4px; border-radius: 3px; display: inline-flex; align-items: center; }
.btn-danger-sm:hover { color: #e2231a; background: #fff5f5; }
.btn-danger-sm svg { width: 14px; height: 14px; }

/* Modal */
.modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.35); z-index: 1000; display: flex; align-items: center; justify-content: center; }
.modal-sm { background: #fff; border-radius: 8px; padding: 24px; max-width: 400px; width: 100%; box-shadow: 0 16px 40px rgba(0,0,0,0.18); }
.modal-title { font-size: 16px; font-weight: 700; color: var(--color-text); margin-bottom: 10px; }
.modal-body { font-size: 13px; color: var(--color-text-muted); margin-bottom: 20px; line-height: 1.5; }
.modal-body strong { color: var(--color-text); }
.modal-footer { display: flex; justify-content: flex-end; gap: 8px; }
.btn-danger { background: #e2231a; color: #fff; }
.btn-danger:hover:not(:disabled) { background: #c41d14; }
.btn-danger:disabled { opacity: 0.5; cursor: not-allowed; }

.btn-primary { background: var(--color-blue); color: #fff; border: none; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.add-secret-form { margin-top: 16px; display: flex; flex-direction: column; gap: 14px; }
.form-group { display: flex; flex-direction: column; gap: 5px; }
.form-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--color-text-muted); }
.form-input { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; width: 100%; }
.form-input:focus { outline: none; border-color: var(--color-blue); }
.form-textarea { resize: vertical; font-family: 'Consolas', monospace; font-size: 12px; }
.form-hint { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; }
.form-hint code { background: #f0f2f5; padding: 1px 4px; border-radius: 3px; }
.type-btns { display: flex; gap: 6px; }
.type-btn { padding: 5px 12px; font-size: 12px; border: 1px solid var(--color-border); border-radius: 4px; background: #fff; cursor: pointer; color: var(--color-text-muted); }
.type-btn.active { background: #e6f5fb; border-color: var(--color-blue); color: var(--color-blue); font-weight: 600; }
.type-btn:hover:not(.active) { background: #f5f7fa; }
.secret-hint { display: flex; align-items: flex-start; gap: 7px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 4px; padding: 9px 12px; font-size: 12px; color: #0369a1; line-height: 1.5; }

/* Upgrade */
.upgrade-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 0 28px 20px; padding: 20px; }
.upgrade-progress { display: flex; align-items: center; gap: 16px; padding: 8px 0; }
.upgrade-state { font-size: 13px; font-weight: 600; color: var(--color-text); }
.upgrade-msg { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.upgrade-result { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-radius: 4px; font-size: 13px; margin-bottom: 16px; }
.upgrade-result.success { background: #f0fdf7; border: 1px solid #a7f3d0; color: #166534; }
.upgrade-result.error { background: #fff5f5; border: 1px solid #fcd3d1; color: #e2231a; }
.upgrade-result svg { width: 16px; height: 16px; flex-shrink: 0; }
.upgrade-form { display: flex; flex-direction: column; gap: 12px; }
.upgrade-row { display: flex; align-items: center; gap: 12px; }
.upgrade-label { font-size: 12px; font-weight: 600; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.04em; width: 110px; flex-shrink: 0; }
.file-pick { flex: 1; border: 1px dashed var(--color-border); border-radius: 4px; padding: 8px 12px; font-size: 13px; color: var(--color-text-muted); cursor: pointer; transition: border-color 0.15s; }
.file-pick:hover { border-color: var(--color-blue); }
.file-pick.has-file { border-style: solid; border-color: #2bb573; color: #166534; background: #f0fdf7; }
.upgrade-info { display: flex; align-items: flex-start; gap: 8px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 4px; padding: 10px 12px; font-size: 12px; color: #0369a1; }
.upgrade-info svg { width: 14px; height: 14px; flex-shrink: 0; margin-top: 1px; }
.upgrade-btn { padding: 8px 18px; font-size: 13px; font-weight: 600; background: var(--color-blue); color: #fff; border: none; border-radius: 4px; cursor: pointer; align-self: flex-start; }
.upgrade-btn:hover:not(:disabled) { background: var(--color-blue-dark); }
.upgrade-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.spinner { width: 20px; height: 20px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
