<template>
  <AppLayout>
    <div class="graph-page">

      <!-- Page header -->
      <div class="page-header">
        <div>
          <h1 class="page-title">Dependency Graph</h1>
          <p class="page-sub">{{ nodeCount }} nodes &nbsp;·&nbsp; {{ edgeCount }} edges</p>
        </div>
        <div class="header-actions">
          <div class="search-wrap">
            <svg viewBox="0 0 16 16" fill="none"><circle cx="6.5" cy="6.5" r="4.5" stroke="currentColor" stroke-width="1.2"/><path d="M10 10l3.5 3.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
            <input v-model="searchNode" type="text" placeholder="Search node…" @input="highlightSearch" />
            <span v-if="searchNode" class="search-clear" @click="searchNode=''; renderChart()">×</span>
          </div>
          <select v-model="filterType" class="form-select filter-sel" @change="renderChart">
            <option value="">All Types</option>
            <option v-for="t in nodeTypes" :key="t" :value="t">{{ t.replace(/_/g,' ') }}</option>
          </select>
          <select v-model="filterTag" class="form-select filter-sel" @change="renderChart">
            <option value="">All Tags</option>
            <option v-for="tag in allTags" :key="tag" :value="tag">{{ tag }}</option>
          </select>
          <button class="btn btn-secondary" @click="resetView">Reset</button>
          <button class="btn btn-secondary" @click="loadData">
            <svg viewBox="0 0 16 16" fill="none"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
        </div>
      </div>

      <!-- Legend -->
      <div class="legend-bar">
        <div class="legend-group">
          <span class="legend-label">Status:</span>
          <span v-for="(color, status) in STATUS_COLORS" :key="status" class="legend-item">
            <span class="legend-dot" :style="{ background: color }"></span>
            {{ status }}
          </span>
        </div>
        <div class="legend-group">
          <span class="legend-label">Size:</span>
          <span class="legend-item">larger = more connections</span>
        </div>
        <div class="legend-group" v-if="blastResult">
          <span class="legend-dot" style="background:#e2231a;border-radius:2px;width:10px;height:4px;display:inline-block"></span>
          <span class="legend-item">blast radius</span>
        </div>
      </div>

      <!-- Canvas + detail panel -->
      <div class="graph-body">
        <!-- ECharts -->
        <div class="chart-card">
          <div v-if="!allNodes.length" class="chart-empty">
            <svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="10" stroke="#dde3ea" stroke-width="2"/><circle cx="10" cy="16" r="6" stroke="#dde3ea" stroke-width="2"/><circle cx="54" cy="16" r="6" stroke="#dde3ea" stroke-width="2"/><circle cx="32" cy="54" r="6" stroke="#dde3ea" stroke-width="2"/><path d="M18 20l8 8M46 20l-8 8M32 42v6" stroke="#dde3ea" stroke-width="2" stroke-linecap="round"/></svg>
            <p>No graph data</p>
            <span class="empty-hint">Connect adapters and reconcile inventory to populate the graph</span>
          </div>
          <div ref="chartEl" class="chart-canvas" />
        </div>

        <!-- Detail panel -->
        <Transition name="slide">
          <div v-if="selectedNode" class="detail-panel">
            <div class="dp-header">
              <div class="dp-header-left">
                <div class="dp-name">{{ selectedNode.name }}</div>
                <div class="dp-type">{{ selectedNode.node_type?.replace(/_/g,' ') }}</div>
              </div>
              <button class="dp-close" @click="selectedNode = null; blastResult = null">
                <svg viewBox="0 0 20 20" fill="none"><path d="M5 5l10 10M15 5L5 15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
              </button>
            </div>

            <div class="dp-body">
              <!-- Status -->
              <div class="dp-section">
                <div class="dp-section-label">Status</div>
                <span class="badge" :class="statusBadgeClass(selectedNode.status)">
                  <span class="badge-dot"></span>{{ selectedNode.status || 'unknown' }}
                </span>
              </div>

              <!-- Tags -->
              <div class="dp-section" v-if="selectedNode.tags?.length">
                <div class="dp-section-label">Tags</div>
                <div class="tag-list">
                  <span v-for="tag in selectedNode.tags" :key="tag" class="tag">{{ tag }}</span>
                </div>
              </div>

              <!-- Blast radius -->
              <div class="dp-section">
                <div class="dp-section-label">Blast Radius Analysis</div>
                <button class="btn btn-primary" style="width:100%" :disabled="loadingBlast" @click="fetchBlastRadius">
                  <div v-if="loadingBlast" class="spinner-circle sm"></div>
                  <svg v-else viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M5 8h6M8 5l3 3-3 3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  {{ loadingBlast ? 'Analyzing…' : 'Analyze Blast Radius' }}
                </button>

                <template v-if="blastResult">
                  <div class="blast-score-card">
                    <div class="bsc-label">Impact Score</div>
                    <div class="bsc-value" :style="{ color: impactColor(blastResult.impact_score) }">
                      {{ Math.round(blastResult.impact_score * 100) }}%
                    </div>
                    <div class="bsc-bar">
                      <div class="bsc-fill" :style="{ width: (blastResult.impact_score*100)+'%', background: impactColor(blastResult.impact_score) }"></div>
                    </div>
                    <div class="bsc-count">{{ blastResult.affected_nodes?.length || 0 }} nodes affected</div>
                  </div>

                  <div v-if="blastResult.recommendations?.length" class="dp-section" style="margin-top:0">
                    <div class="dp-section-label">Recommendations</div>
                    <div v-for="(r, i) in blastResult.recommendations" :key="i" class="rec-item">
                      <svg viewBox="0 0 16 16" fill="none" style="width:12px;height:12px;flex-shrink:0;margin-top:2px"><path d="M6 3l4 5-4 5" stroke="var(--color-blue)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
                      {{ r }}
                    </div>
                  </div>
                </template>
              </div>

              <!-- Identity -->
              <div class="dp-section">
                <div class="dp-section-label">Identity</div>
                <table class="kv-table">
                  <tr><td class="kv-key">ID</td><td class="kv-val mono">{{ selectedNode.id?.slice(0,18) }}…</td></tr>
                  <tr><td class="kv-key">Type</td><td class="kv-val">{{ selectedNode.node_type?.replace(/_/g,' ') }}</td></tr>
                  <tr v-if="selectedNode.adapter_id"><td class="kv-key">Adapter</td><td class="kv-val mono">{{ selectedNode.adapter_id?.slice(0,8) }}…</td></tr>
                </table>
              </div>
            </div>
          </div>
        </Transition>
      </div>

    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch, computed } from 'vue'
import * as echarts from 'echarts'
import { graphApi } from '@/api/client'
import AppLayout from '@/components/shared/AppLayout.vue'

const chartEl = ref<HTMLElement | null>(null)
let chart: echarts.ECharts | null = null

const allNodes = ref<any[]>([])
const allEdges = ref<any[]>([])
const selectedNode = ref<any | null>(null)
const blastResult = ref<any | null>(null)
const loadingBlast = ref(false)
const searchNode = ref('')
const filterType = ref('')
const filterTag = ref('')

const nodeCount = computed(() => allNodes.value.length)
const edgeCount = computed(() => allEdges.value.length)
const nodeTypes = computed(() => [...new Set(allNodes.value.map(n => n.node_type).filter(Boolean))].sort())
const allTags = computed(() => {
  const tags = new Set<string>()
  allNodes.value.forEach(n => (n.tags || []).forEach((t: string) => tags.add(t)))
  return [...tags].sort()
})

const STATUS_COLORS: Record<string, string> = {
  active: '#2bb573', inactive: '#6b7a8f', error: '#e2231a', maintenance: '#f5a623', unknown: '#9ca3af',
}
const TYPE_COLORS: Record<string, string> = {
  virtual_machine: '#049fd4', host: '#7c3aed', volume: '#0891b2', lun: '#06b6d4',
  network_device: '#d97706', kubernetes_node: '#059669', kubernetes_cluster: '#0d9488',
  kubernetes_pod: '#10b981', backup_job: '#db2777', restore_point: '#ec4899',
  datastore: '#2563eb', storage_array: '#1d4ed8', physical_server: '#374151',
}

function impactColor(score: number) {
  if (score >= 0.7) return '#e2231a'
  if (score >= 0.4) return '#f5a623'
  return '#2bb573'
}

function statusBadgeClass(status: string) {
  return {
    'badge-success': status === 'active',
    'badge-danger': status === 'error',
    'badge-warning': status === 'maintenance',
    'badge-default': !status || status === 'inactive' || status === 'unknown',
  }
}

async function loadData() {
  try {
    const res = await graphApi.topology()
    allNodes.value = res.data.nodes || []
    allEdges.value = res.data.edges || []
    renderChart()
  } catch {}
}

function buildChartData() {
  let filtered = filterType.value
    ? allNodes.value.filter(n => n.node_type === filterType.value)
    : allNodes.value
  if (filterTag.value) {
    filtered = filtered.filter(n => (n.tags || []).includes(filterTag.value))
  }
  const filteredIds = new Set(filtered.map(n => n.id))

  const nodes = filtered.map(n => ({
    id: n.id,
    name: n.name || n.id.slice(0, 14),
    value: n,
    symbolSize: nodeSize(n.node_type),
    itemStyle: {
      color: STATUS_COLORS[n.status] || '#6b7a8f',
      borderColor: TYPE_COLORS[n.node_type] || '#dde3ea',
      borderWidth: 2.5,
      shadowBlur: 4,
      shadowColor: 'rgba(0,0,0,0.2)',
    },
    label: {
      show: true,
      color: '#e2e8f0',
      fontSize: 10,
      fontFamily: "'Segoe UI', Arial, sans-serif",
      distance: 6,
      overflow: 'truncate',
      width: 90,
    },
  }))

  const edges = allEdges.value
    .filter(e => filteredIds.has(e.source) && filteredIds.has(e.target))
    .map(e => ({
      source: e.source,
      target: e.target,
      lineStyle: { color: 'rgba(255,255,255,0.12)', width: 1 },
      label: { show: false },
    }))

  return { nodes, edges }
}

function nodeSize(type: string) {
  const sizes: Record<string, number> = {
    host: 26, storage_array: 24, kubernetes_cluster: 24, network_device: 22,
    virtual_machine: 16, volume: 14, datastore: 14, kubernetes_node: 16,
    kubernetes_pod: 10, lun: 10, port: 8, backup_job: 14, restore_point: 10,
  }
  return sizes[type] || 14
}

function renderChart() {
  if (!chart || !chartEl.value) return
  const { nodes, edges } = buildChartData()

  chart.setOption({
    backgroundColor: '#0f172a',
    tooltip: {
      trigger: 'item',
      backgroundColor: '#1e293b',
      borderColor: '#334155',
      borderWidth: 1,
      padding: [10, 14],
      textStyle: { color: '#e2e8f0', fontSize: 12, fontFamily: "'Segoe UI', Arial, sans-serif" },
      formatter: (p: any) => {
        if (p.dataType === 'node') {
          const v = p.data.value
          const color = STATUS_COLORS[v.status] || '#6b7a8f'
          return `<div style="font-weight:600;margin-bottom:4px">${v.name}</div>`
               + `<div style="color:#94a3b8;font-size:11px;margin-bottom:6px">${(v.node_type||'').replace(/_/g,' ')}</div>`
               + `<div style="display:flex;align-items:center;gap:6px"><span style="width:7px;height:7px;border-radius:50%;background:${color};display:inline-block"></span><span style="color:${color}">${v.status||'unknown'}</span></div>`
        }
        return `<span style="color:#94a3b8">${p.data.edge_type || 'edge'}</span>`
      },
    },
    series: [{
      type: 'graph',
      layout: 'force',
      data: nodes,
      edges,
      roam: true,
      draggable: true,
      force: {
        repulsion: 200,
        edgeLength: [80, 200],
        gravity: 0.04,
        layoutAnimation: true,
        friction: 0.6,
      },
      emphasis: {
        focus: 'adjacency',
        lineStyle: { width: 2, color: '#049fd4', opacity: 1 },
        itemStyle: { borderWidth: 4, borderColor: '#049fd4' },
      },
      lineStyle: { curveness: 0.1, opacity: 0.6 },
      edgeSymbol: ['none', 'arrow'],
      edgeSymbolSize: 7,
    }],
  }, true)

  chart.off('click')
  chart.on('click', 'series.graph', (params: any) => {
    if (params.dataType === 'node') {
      selectedNode.value = params.data.value
      blastResult.value = null
    }
  })
}

function highlightSearch() {
  if (!chart) return
  if (!searchNode.value) { renderChart(); return }
  const { nodes, edges } = buildChartData()
  const q = searchNode.value.toLowerCase()
  const updated = nodes.map(n => ({
    ...n,
    itemStyle: { ...n.itemStyle, opacity: n.name.toLowerCase().includes(q) ? 1 : 0.1 },
    label: { ...n.label, color: n.name.toLowerCase().includes(q) ? '#f1f5f9' : 'rgba(255,255,255,0.1)' },
  }))
  chart.setOption({ series: [{ data: updated, edges }] })
}

function resetView() {
  filterType.value = ''
  filterTag.value = ''
  searchNode.value = ''
  selectedNode.value = null
  blastResult.value = null
  renderChart()
}

async function fetchBlastRadius() {
  if (!selectedNode.value) return
  loadingBlast.value = true
  try {
    const res = await graphApi.blastRadius(selectedNode.value.id)
    blastResult.value = res.data
    if (chart) {
      const affected = new Set((res.data.affected_nodes || []).map((n: any) => n.id))
      const { nodes, edges } = buildChartData()
      const updated = nodes.map(n => ({
        ...n,
        itemStyle: {
          ...n.itemStyle,
          opacity: n.id === selectedNode.value?.id ? 1 : affected.has(n.id) ? 0.95 : 0.15,
          borderColor: n.id === selectedNode.value?.id ? '#f5a623' : affected.has(n.id) ? '#e2231a' : n.itemStyle.borderColor,
          borderWidth: affected.has(n.id) || n.id === selectedNode.value?.id ? 3.5 : 1,
        },
      }))
      chart.setOption({ series: [{ data: updated }] })
    }
  } catch {}
  loadingBlast.value = false
}

const resizeHandler = () => chart?.resize()
watch([filterType, filterTag], renderChart)

onMounted(async () => {
  if (chartEl.value) {
    chart = echarts.init(chartEl.value, null, { renderer: 'canvas' })
    window.addEventListener('resize', resizeHandler)
  }
  await loadData()
})

onUnmounted(() => {
  chart?.dispose()
  window.removeEventListener('resize', resizeHandler)
})
</script>

<style scoped>
.graph-page { display: flex; flex-direction: column; height: 100%; gap: 0; }

/* Header */
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding-bottom: 16px; flex-shrink: 0; }
.page-title { font-size: 20px; font-weight: 700; color: var(--color-text); margin: 0 0 4px; }
.page-sub { font-size: 13px; color: var(--color-text-muted); margin: 0; }
.header-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }

.search-wrap {
  display: flex; align-items: center; gap: 8px;
  background: #fff; border: 1px solid var(--color-border); border-radius: 4px;
  padding: 0 12px; height: 34px; width: 200px; transition: border-color 0.15s;
}
.search-wrap:focus-within { border-color: var(--color-blue); }
.search-wrap svg { width: 13px; height: 13px; color: var(--color-text-muted); flex-shrink: 0; }
.search-wrap input { flex: 1; border: none; outline: none; font-size: 13px; color: var(--color-text); background: transparent; }
.search-wrap input::placeholder { color: #b0b8c4; }
.search-clear { color: var(--color-text-muted); cursor: pointer; font-size: 16px; }
.filter-sel { height: 34px; font-size: 12px; min-width: 130px; }

/* Legend bar */
.legend-bar {
  display: flex; align-items: center; gap: 20px; flex-wrap: wrap;
  padding: 8px 12px; background: #fff; border: 1px solid var(--color-border);
  border-radius: 6px 6px 0 0; border-bottom: none; flex-shrink: 0;
  font-size: 11px;
}
.legend-group { display: flex; align-items: center; gap: 8px; }
.legend-label { color: var(--color-text-muted); font-weight: 600; text-transform: uppercase; letter-spacing: 0.06em; font-size: 10px; }
.legend-item { display: flex; align-items: center; gap: 4px; color: var(--color-text-muted); }
.legend-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }

/* Graph body */
.graph-body { flex: 1; min-height: 0; display: flex; border: 1px solid var(--color-border); border-radius: 0 0 6px 6px; overflow: hidden; }

.chart-card { flex: 1; min-width: 0; position: relative; background: #0f172a; }
.chart-canvas { position: absolute; inset: 0; }
.chart-empty {
  position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 12px; background: #0f172a;
}
.chart-empty svg { width: 52px; height: 52px; opacity: 0.3; }
.chart-empty p { font-size: 14px; font-weight: 500; color: #475569; margin: 0; }
.empty-hint { font-size: 12px; color: #334155; max-width: 260px; text-align: center; }

/* Detail panel */
.detail-panel {
  width: 300px; flex-shrink: 0; background: #fff;
  border-left: 1px solid var(--color-border);
  display: flex; flex-direction: column; overflow: hidden;
}
.dp-header {
  display: flex; align-items: flex-start; justify-content: space-between;
  padding: 16px 18px; border-bottom: 1px solid var(--color-border); flex-shrink: 0;
  background: #f8f9fb;
}
.dp-header-left { flex: 1; min-width: 0; }
.dp-name { font-size: 14px; font-weight: 600; color: var(--color-text); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.dp-type { font-size: 11px; color: var(--color-text-muted); margin-top: 3px; text-transform: capitalize; }
.dp-close {
  background: none; border: none; cursor: pointer; color: var(--color-text-muted);
  width: 26px; height: 26px; display: flex; align-items: center; justify-content: center;
  border-radius: 4px; flex-shrink: 0; margin-left: 8px;
}
.dp-close svg { width: 14px; height: 14px; }
.dp-close:hover { background: var(--color-bg); color: var(--color-text); }

.dp-body { flex: 1; overflow-y: auto; display: flex; flex-direction: column; }
.dp-section { padding: 14px 18px; border-bottom: 1px solid #f5f7fa; }
.dp-section:last-child { border-bottom: none; }
.dp-section-label {
  font-size: 10px; font-weight: 700; color: var(--color-text-muted);
  text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 10px;
}

/* Blast radius card */
.blast-score-card {
  background: var(--color-bg); border: 1px solid var(--color-border);
  border-radius: 6px; padding: 12px 14px; margin-top: 10px;
  display: flex; flex-direction: column; gap: 6px;
}
.bsc-label { font-size: 10px; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.06em; }
.bsc-value { font-size: 28px; font-weight: 700; line-height: 1; }
.bsc-bar { height: 4px; background: var(--color-border); border-radius: 2px; overflow: hidden; }
.bsc-fill { height: 100%; border-radius: 2px; transition: width 0.4s ease; }
.bsc-count { font-size: 12px; color: var(--color-text-muted); }

.rec-item { display: flex; gap: 8px; font-size: 12px; color: var(--color-text); line-height: 1.5; margin-bottom: 6px; }
.rec-item:last-child { margin-bottom: 0; }

/* KV table */
.kv-table { width: 100%; border-collapse: collapse; }
.kv-table td { padding: 5px 0; border-bottom: 1px solid #f5f7fa; font-size: 12px; }
.kv-table tr:last-child td { border-bottom: none; }
.kv-key { color: var(--color-text-muted); width: 70px; padding-right: 8px; vertical-align: top; }
.kv-val { color: var(--color-text); word-break: break-all; }
.kv-val.mono { font-family: 'Courier New', monospace; font-size: 11px; }

/* Tags */
.tag-list { display: flex; flex-wrap: wrap; gap: 5px; }
.tag { background: var(--color-bg); border: 1px solid var(--color-border); color: var(--color-text-muted); font-size: 11px; padding: 2px 7px; border-radius: 3px; }

/* Spinner */
.spinner-circle.sm { width: 14px; height: 14px; border-width: 2px; }

/* Slide transition */
.slide-enter-active, .slide-leave-active { transition: transform 0.2s ease; }
.slide-enter-from, .slide-leave-to { transform: translateX(100%); }
</style>