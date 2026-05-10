
content = r'''<template>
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
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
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
</style>
'''

with open(r"G:\Other computers\My Computer\Claude-projects\Project-Zenith2\frontend\src\views\System.vue", "w", encoding="utf-8") as f:
    f.write(content)
print(f"Written: {len(content)} bytes")
