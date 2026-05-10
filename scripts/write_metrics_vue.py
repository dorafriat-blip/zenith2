
content = r'''<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">Metrics</h1>
          <div class="page-sub">Infrastructure performance &amp; health metrics</div>
        </div>
        <div class="header-actions">
          <select v-model="timeRange" class="form-select">
            <option value="15m">Last 15 min</option>
            <option value="1h">Last 1 hour</option>
            <option value="6h">Last 6 hours</option>
            <option value="24h">Last 24 hours</option>
          </select>
          <button class="btn btn-secondary" @click="loadAll">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M4 10a6 6 0 1 0 6-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M4 6v4h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>
      </div>

      <!-- PromQL Query Box -->
      <div class="query-card">
        <div class="query-label">PromQL Query</div>
        <div class="query-row">
          <input v-model="customQuery" type="text" class="query-input" placeholder="e.g. zenith_vm_cpu_usage_percent" @keyup.enter="runQuery" />
          <button class="btn btn-primary" @click="runQuery" :disabled="querying">
            {{ querying ? 'Running…' : 'Run Query' }}
          </button>
        </div>
        <div v-if="queryError" class="query-error">{{ queryError }}</div>
        <div v-if="queryResult.length > 0" class="query-results">
          <div class="result-count">{{ queryResult.length }} series</div>
          <div v-for="(series, i) in queryResult.slice(0, 10)" :key="i" class="series-row">
            <span class="series-metric">{{ formatMetric(series.metric) }}</span>
            <span class="series-value">{{ latestValue(series.values) }}</span>
          </div>
        </div>
      </div>

      <!-- Built-in panels -->
      <div class="panels-grid">
        <div v-for="panel in panels" :key="panel.title" class="metric-panel">
          <div class="panel-header">
            <span class="panel-title">{{ panel.title }}</span>
            <span class="panel-unit">{{ panel.unit }}</span>
          </div>
          <div v-if="panel.loading" class="panel-loading"><div class="spinner"></div></div>
          <div v-else-if="panel.series.length === 0" class="panel-empty">No data</div>
          <div v-else class="panel-table">
            <div v-for="s in panel.series.slice(0, 8)" :key="JSON.stringify(s.metric)" class="panel-row">
              <span class="panel-label">{{ formatLabel(s.metric, panel.labelKey) }}</span>
              <div class="panel-bar-wrap">
                <div class="panel-bar" :style="{ width: barWidth(latestVal(s.values), panel.max) + '%', background: barColor(latestVal(s.values), panel.max, panel.warn) }"></div>
              </div>
              <span class="panel-val">{{ fmtVal(latestVal(s.values), panel.decimals) }}{{ panel.unit }}</span>
            </div>
          </div>
        </div>
      </div>

      <div class="vm-info">
        <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#049fd4" stroke-width="1.2"/><path d="M8 7v4" stroke="#049fd4" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="5.5" r="0.7" fill="#049fd4"/></svg>
        Metrics are stored in VictoriaMetrics. Adapters must be running and collecting entity metrics for data to appear.
        For advanced dashboards, access Grafana at <strong>http://localhost:3000</strong> (proxied from <code>/api/v1/grafana</code>).
      </div>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted, watch } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

interface Series { metric: Record<string, string>; values: [number, string][] }
interface Panel { title: string; query: string; unit: string; labelKey: string; decimals: number; max: number; warn: number; loading: boolean; series: Series[] }

const timeRange = ref('1h')
const customQuery = ref('')
const querying = ref(false)
const queryError = ref('')
const queryResult = ref<Series[]>([])

const panels = reactive<Panel[]>([
  { title: 'VM CPU Usage', query: 'zenith_vm_cpu_usage_percent', unit: '%', labelKey: 'entity_name', decimals: 1, max: 100, warn: 80, loading: false, series: [] },
  { title: 'VM Memory Usage', query: 'zenith_vm_memory_usage_percent', unit: '%', labelKey: 'entity_name', decimals: 1, max: 100, warn: 80, loading: false, series: [] },
  { title: 'Host CPU Usage', query: 'zenith_host_cpu_usage_percent', unit: '%', labelKey: 'entity_name', decimals: 1, max: 100, warn: 75, loading: false, series: [] },
  { title: 'Host Memory Usage', query: 'zenith_host_memory_usage_percent', unit: '%', labelKey: 'entity_name', decimals: 1, max: 100, warn: 80, loading: false, series: [] },
  { title: 'Volume Utilization', query: 'zenith_volume_utilization_ratio', unit: '%', labelKey: 'entity_name', decimals: 1, max: 1, warn: 0.8, loading: false, series: [] },
  { title: 'Volume Size', query: 'zenith_volume_size_gb', unit: ' GB', labelKey: 'entity_name', decimals: 0, max: 0, warn: 0, loading: false, series: [] },
])

async function queryMetric(promql: string, duration: string): Promise<Series[]> {
  try {
    const resp = await axios.post('/api/v1/metrics/query', null, {
      params: { promql, start: `now-${duration}`, end: 'now', step: '60s' }
    })
    return resp.data?.data?.result || []
  } catch {
    return []
  }
}

async function loadPanel(p: Panel) {
  p.loading = true
  p.series = await queryMetric(p.query, timeRange.value)
  p.loading = false
}

async function loadAll() {
  await Promise.all(panels.map(loadPanel))
}

async function runQuery() {
  if (!customQuery.value.trim()) return
  querying.value = true; queryError.value = ''
  try {
    const result = await queryMetric(customQuery.value.trim(), timeRange.value)
    queryResult.value = result
    if (result.length === 0) queryError.value = 'No data returned for this query in the selected time range.'
  } catch (e: any) { queryError.value = e.message }
  finally { querying.value = false }
}

onMounted(loadAll)
watch(timeRange, loadAll)

function latestValue(vals: [number, string][]): string {
  if (!vals?.length) return '—'
  return vals[vals.length - 1][1]
}
function latestVal(vals: [number, string][]): number {
  if (!vals?.length) return 0
  return parseFloat(vals[vals.length - 1][1]) || 0
}
function fmtVal(v: number, dec: number): string {
  if (isNaN(v)) return '—'
  return v.toFixed(dec)
}
function barWidth(v: number, max: number): number {
  if (!max) return 0
  return Math.min(100, (v / max) * 100)
}
function barColor(v: number, max: number, warn: number): string {
  if (!max) return '#049fd4'
  const pct = v / max
  if (pct >= 0.9) return '#e2231a'
  if (pct >= warn / max) return '#f5a623'
  return '#2bb573'
}
function formatMetric(m: Record<string, string>): string {
  const { __name__, ...rest } = m
  return Object.entries(rest).map(([k, v]) => `${k}="${v}"`).join(', ') || __name__ || '?'
}
function formatLabel(m: Record<string, string>, key: string): string {
  return m[key] || m['entity_id']?.slice(0, 8) || '?'
}
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); padding-bottom: 28px; overflow-y: auto; }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.header-actions { display: flex; gap: 8px; align-items: center; }
.form-select { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; }

.query-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 0 28px 20px; padding: 16px; }
.query-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--color-text-muted); margin-bottom: 8px; }
.query-row { display: flex; gap: 8px; }
.query-input { flex: 1; padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); font-family: 'Consolas', monospace; }
.query-input:focus { outline: none; border-color: var(--color-blue); }
.query-error { margin-top: 8px; font-size: 12px; color: #e2231a; }
.query-results { margin-top: 12px; border: 1px solid var(--color-border); border-radius: 4px; overflow: hidden; }
.result-count { font-size: 11px; color: var(--color-text-muted); padding: 6px 10px; background: #f8f9fb; border-bottom: 1px solid var(--color-border); }
.series-row { display: flex; justify-content: space-between; align-items: center; padding: 7px 10px; border-bottom: 1px solid #f0f2f5; font-size: 12px; }
.series-row:last-child { border-bottom: none; }
.series-metric { color: var(--color-text-muted); font-family: 'Consolas', monospace; flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.series-value { font-weight: 600; color: var(--color-text); margin-left: 12px; flex-shrink: 0; }

.panels-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 16px; padding: 0 28px 20px; }
.metric-panel { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; padding: 16px; }
.panel-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.panel-title { font-size: 13px; font-weight: 600; color: var(--color-text); }
.panel-unit { font-size: 11px; color: var(--color-text-muted); }
.panel-loading { display: flex; justify-content: center; padding: 20px; }
.panel-empty { font-size: 12px; color: var(--color-text-muted); text-align: center; padding: 20px; }
.panel-table { display: flex; flex-direction: column; gap: 6px; }
.panel-row { display: flex; align-items: center; gap: 10px; font-size: 12px; }
.panel-label { width: 130px; flex-shrink: 0; color: var(--color-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.panel-bar-wrap { flex: 1; height: 6px; background: #eef2f7; border-radius: 3px; overflow: hidden; }
.panel-bar { height: 100%; border-radius: 3px; transition: width 0.3s; min-width: 2px; }
.panel-val { width: 60px; text-align: right; color: var(--color-text-muted); flex-shrink: 0; }

.vm-info { display: flex; align-items: flex-start; gap: 8px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 6px; margin: 0 28px; padding: 12px 16px; font-size: 13px; color: #0369a1; }
.vm-info svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }
.vm-info code { font-family: 'Consolas', monospace; font-size: 12px; background: rgba(4,159,212,0.1); padding: 1px 4px; border-radius: 3px; }

.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: var(--color-blue); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover { background: #f5f7fa; }
.btn-icon { width: 16px; height: 16px; }

.spinner { width: 20px; height: 20px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
'''

with open(r"G:\Other computers\My Computer\Claude-projects\Project-Zenith2\frontend\src\views\Metrics.vue", "w", encoding="utf-8") as f:
    f.write(content)
print(f"Written: {len(content)} bytes")
