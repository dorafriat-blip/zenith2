<template>
  <div class="dag-wrap">
    <!-- Toolbar -->
    <div class="dag-toolbar">
      <div class="zoom-controls">
        <button class="zb" @click="zoomBy(-0.15)" title="Zoom out">−</button>
        <span class="zoom-text">{{ Math.round(zoom * 100) }}%</span>
        <button class="zb" @click="zoomBy(0.15)" title="Zoom in">+</button>
        <button class="zb" @click="resetView" title="Reset view">⌂</button>
      </div>
      <div class="legend">
        <span class="lg"><span class="lg-dot status-pending"></span> Pending</span>
        <span class="lg"><span class="lg-dot status-running"></span> Running</span>
        <span class="lg"><span class="lg-dot status-completed"></span> Completed</span>
        <span class="lg"><span class="lg-dot status-failed"></span> Failed</span>
      </div>
    </div>

    <!-- DAG canvas -->
    <div class="canvas-wrap" ref="canvasWrap"
         @wheel.prevent="onWheel"
         @mousedown="onMouseDown"
         @mousemove="onMouseMove"
         @mouseup="onMouseUp"
         @mouseleave="onMouseUp">
      <svg :viewBox="viewBox" class="dag-svg" preserveAspectRatio="xMidYMid meet">

        <!-- Stage headers -->
        <g class="stage-headers">
          <g v-for="col in layout.columns" :key="`hdr-${col.stage}`"
             :transform="`translate(${col.x}, 8)`">
            <rect x="-90" y="0" width="180" height="36" rx="6" class="stage-header-bg"/>
            <text x="0" y="14" text-anchor="middle" class="stage-hdr-num">STAGE {{ col.stage }}</text>
            <text x="0" y="29" text-anchor="middle" class="stage-hdr-name">{{ col.name }}</text>
          </g>
        </g>

        <!-- Stage flow connectors (between columns) -->
        <g class="stage-connectors">
          <path v-for="(c, i) in layout.stageConnectors" :key="`sc-${i}`"
                :d="c" class="stage-flow"/>
        </g>

        <!-- Dependency edges -->
        <g class="dep-edges">
          <path v-for="(e, i) in layout.depEdges" :key="`de-${i}`"
                :d="e.path"
                :class="['dep-edge', `dep-${e.kind}`]"
                :marker-end="e.kind === 'forward' ? 'url(#arrow-fwd)' : 'url(#arrow-dep)'"/>
        </g>

        <!-- Step nodes -->
        <g class="step-nodes">
          <g v-for="node in layout.nodes" :key="node.id"
             :transform="`translate(${node.x}, ${node.y})`"
             :class="['node', `n-${node.execStatus}`, { hovered: hoveredId === node.id }]"
             @mouseenter="onHover(node, $event)"
             @mouseleave="hoveredId = null">
            <rect x="-78" y="-22" width="156" height="44" rx="5" class="node-bg"/>
            <rect x="-78" y="-22" width="3" height="44" rx="2" :class="`node-bar bar-${node.kind}`"/>
            <text x="-66" y="-6" class="node-type">{{ node.shortType }}</text>
            <text x="-66" y="10" class="node-name">{{ truncate(node.label, 18) }}</text>

            <!-- Status icon -->
            <g :transform="`translate(62, 0)`">
              <circle r="9" :class="`node-status n-${node.execStatus}`"/>
              <g v-if="node.execStatus === 'completed'">
                <path d="M-4 0 l3 3 l5 -5" stroke="#fff" stroke-width="1.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
              </g>
              <g v-else-if="node.execStatus === 'failed'">
                <path d="M-3 -3 l6 6 M3 -3 l-6 6" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>
              </g>
              <g v-else-if="node.execStatus === 'running'" class="spin-icon">
                <circle r="5" stroke="#fff" stroke-width="1.5" fill="none" stroke-dasharray="6 4"/>
              </g>
              <g v-else>
                <circle r="2.5" fill="#fff"/>
              </g>
            </g>
          </g>
        </g>

        <!-- Arrow markers -->
        <defs>
          <marker id="arrow-fwd" viewBox="0 0 10 10" refX="9" refY="5"
                  markerWidth="6" markerHeight="6" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill="#9aa6b2"/>
          </marker>
          <marker id="arrow-dep" viewBox="0 0 10 10" refX="9" refY="5"
                  markerWidth="5" markerHeight="5" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill="#7e3ff2"/>
          </marker>
        </defs>
      </svg>

      <!-- Tooltip -->
      <div v-if="hovered" class="tooltip" :style="{ left: tipX + 'px', top: tipY + 'px' }">
        <div class="tt-head">
          <span class="tt-stage">STAGE {{ hovered.stage }}</span>
          <span class="tt-status" :class="`status-${hovered.execStatus}`">{{ hovered.execStatus }}</span>
        </div>
        <div class="tt-title">{{ hovered.label }}</div>
        <div class="tt-meta">{{ hovered.type }}</div>
        <div v-if="hovered.attempts" class="tt-row">attempts: {{ hovered.attempts }}</div>
        <div v-if="hovered.duration" class="tt-row">duration: {{ hovered.duration }}</div>
        <div v-if="hovered.error" class="tt-error">{{ hovered.error }}</div>
        <div v-if="hovered.dependencies?.length" class="tt-row">
          {{ hovered.dependencies.length }} dependenc{{ hovered.dependencies.length === 1 ? 'y' : 'ies' }}
        </div>
      </div>
    </div>

    <!-- Stats footer -->
    <div class="dag-stats">
      <span><strong>{{ layout.nodes.length }}</strong> steps</span>
      <span><strong>{{ layout.columns.length }}</strong> stages</span>
      <span><strong>{{ statusCounts.completed }}</strong> done</span>
      <span v-if="statusCounts.running"><strong>{{ statusCounts.running }}</strong> running</span>
      <span v-if="statusCounts.failed"><strong>{{ statusCounts.failed }}</strong> failed</span>
      <span v-if="statusCounts.pending"><strong>{{ statusCounts.pending }}</strong> pending</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { FailoverPlan, PlanExecution } from '@/api/client'

const props = defineProps<{
  plan: FailoverPlan
  execution?: PlanExecution | null
}>()

// ── Layout constants ────────────────────────────────────────────────────────
const COL_W = 220
const COL_GAP = 60
const NODE_H = 44
const NODE_GAP = 12
const HEADER_H = 60
const SIDE_PAD = 30

// ── Build layout ────────────────────────────────────────────────────────────
interface DagNode {
  id: string
  stage: number
  x: number
  y: number
  label: string
  type: string
  shortType: string
  kind: string
  execStatus: 'pending' | 'running' | 'completed' | 'failed' | 'skipped'
  entityId?: string
  dependencies?: string[]
  attempts?: number
  duration?: string
  error?: string
}

const layout = computed(() => {
  const stages = props.plan.stages || []

  // Group nodes by stage
  const columns: { stage: number; name: string; x: number; nodes: DagNode[] }[] = []
  const allNodes: DagNode[] = []

  // Build step result lookup by stage+index for status overlay
  const stepResults = props.execution?.step_results || []
  const resultByKey = new Map<string, any>()
  for (const r of stepResults) {
    resultByKey.set(`${r.stage}::${r.name}`, r)
  }

  let colX = SIDE_PAD + 90  // 90 = half stage header width

  stages.forEach((stage: any, colIdx: number) => {
    const col = {
      stage: stage.stage,
      name: stage.name,
      x: colX,
      nodes: [] as DagNode[],
    }
    const steps = stage.steps || []
    const startY = HEADER_H + 20
    steps.forEach((step: any, i: number) => {
      const id = `${stage.stage}-${i}`
      const result = resultByKey.get(`${stage.stage}::${step.name}`)
      const execStatus = mapStatus(result?.status, stage.stage, colIdx)

      const node: DagNode = {
        id,
        stage: stage.stage,
        x: colX,
        y: startY + i * (NODE_H + NODE_GAP) + NODE_H / 2,
        label: step.name,
        type: step.type,
        shortType: shortType(step.type),
        kind: stepKind(step.type),
        execStatus,
        entityId: step.entity_id,
        dependencies: depsFor(step.entity_id),
        attempts: result?.attempts,
        duration: formatDuration(result),
        error: result?.error,
      }
      col.nodes.push(node)
      allNodes.push(node)
    })
    columns.push(col)
    colX += COL_W + COL_GAP
  })

  // Stage flow connectors (one curve per stage transition, center to center)
  const stageConnectors: string[] = []
  for (let i = 0; i < columns.length - 1; i++) {
    const a = columns[i]
    const b = columns[i + 1]
    if (!a.nodes.length || !b.nodes.length) continue
    const midA = (a.nodes[0].y + a.nodes[a.nodes.length - 1].y) / 2
    const midB = (b.nodes[0].y + b.nodes[b.nodes.length - 1].y) / 2
    const x1 = a.x + 78
    const x2 = b.x - 78
    const cx = (x1 + x2) / 2
    stageConnectors.push(`M ${x1} ${midA} C ${cx} ${midA}, ${cx} ${midB}, ${x2} ${midB}`)
  }

  // Dependency edges (workload → workload)
  const depEdges: { path: string; kind: 'forward' | 'cross' }[] = []
  const nodeByEntity = new Map<string, DagNode>()
  for (const n of allNodes) {
    if (n.entityId) nodeByEntity.set(n.entityId, n)
  }
  for (const n of allNodes) {
    for (const depId of n.dependencies || []) {
      const src = nodeByEntity.get(depId)
      if (!src || src.id === n.id) continue
      // Edge from src → n
      const kind: 'forward' | 'cross' = src.stage < n.stage ? 'forward' : 'cross'
      const x1 = src.x + 78
      const y1 = src.y
      const x2 = n.x - 78
      const y2 = n.y
      const cx = (x1 + x2) / 2
      depEdges.push({
        path: `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`,
        kind,
      })
    }
  }

  const totalW = colX + 90 + SIDE_PAD
  const maxNodes = Math.max(1, ...columns.map((c) => c.nodes.length))
  const totalH = HEADER_H + 20 + maxNodes * (NODE_H + NODE_GAP) + 30

  return { columns, nodes: allNodes, stageConnectors, depEdges, totalW, totalH }
})

function depsFor(entityId?: string): string[] {
  if (!entityId) return []
  const w: any = props.plan.resolved_workloads.find((x: any) => x.entity_id === entityId)
  return w?.dependencies || []
}

function mapStatus(s: string | undefined, stageNum: number, colIdx: number): DagNode['execStatus'] {
  if (s === 'completed') return 'completed'
  if (s === 'failed') return 'failed'
  if (s === 'running') return 'running'
  // No result yet — infer from execution.current_stage
  const cur = props.execution?.current_stage || 0
  const execStatus = props.execution?.status
  if (!props.execution) return 'pending'
  if (execStatus === 'cancelled' || execStatus === 'rolled_back') return 'pending'
  if (cur > stageNum) return 'completed'
  if (cur === stageNum && (execStatus === 'running' || execStatus === 'pending')) return 'running'
  return 'pending'
}

const statusCounts = computed(() => {
  const c = { pending: 0, running: 0, completed: 0, failed: 0 }
  for (const n of layout.value.nodes) {
    if (n.execStatus in c) (c as any)[n.execStatus]++
  }
  return c
})

// ── Pan / zoom ──────────────────────────────────────────────────────────────
const zoom = ref(1)
const pan = ref({ x: 0, y: 0 })
const viewBox = computed(() => {
  const w = layout.value.totalW / zoom.value
  const h = layout.value.totalH / zoom.value
  return `${-pan.value.x} ${-pan.value.y} ${w} ${h}`
})

function zoomBy(delta: number) {
  zoom.value = Math.min(2.5, Math.max(0.3, zoom.value + delta))
}
function resetView() { zoom.value = 1; pan.value = { x: 0, y: 0 } }

function onWheel(ev: WheelEvent) {
  zoomBy(ev.deltaY > 0 ? -0.1 : 0.1)
}

const dragging = ref(false)
const dragStart = ref({ x: 0, y: 0, panX: 0, panY: 0 })
function onMouseDown(ev: MouseEvent) {
  dragging.value = true
  dragStart.value = { x: ev.clientX, y: ev.clientY, panX: pan.value.x, panY: pan.value.y }
}
function onMouseMove(ev: MouseEvent) {
  if (!dragging.value) return
  const dx = (ev.clientX - dragStart.value.x) / zoom.value
  const dy = (ev.clientY - dragStart.value.y) / zoom.value
  pan.value = { x: dragStart.value.panX + dx, y: dragStart.value.panY + dy }
}
function onMouseUp() { dragging.value = false }

// ── Hover tooltip ───────────────────────────────────────────────────────────
const hovered = ref<DagNode | null>(null)
const hoveredId = ref<string | null>(null)
const tipX = ref(0)
const tipY = ref(0)
const canvasWrap = ref<HTMLElement | null>(null)

function onHover(node: DagNode, ev: MouseEvent) {
  hovered.value = node
  hoveredId.value = node.id
  const rect = canvasWrap.value?.getBoundingClientRect()
  if (rect) {
    tipX.value = ev.clientX - rect.left + 12
    tipY.value = ev.clientY - rect.top + 12
  }
}

// Reset view when plan changes
watch(() => props.plan?.id, resetView)

// ── Helpers ─────────────────────────────────────────────────────────────────
function shortType(t: string): string {
  return t.split('.').slice(-1)[0].replace(/_/g, ' ').toUpperCase()
}
function stepKind(t: string): string {
  if (t.startsWith('storage')) return 'storage'
  if (t.startsWith('vm') || t.startsWith('backup')) return 'vm'
  if (t.startsWith('host')) return 'host'
  if (t.startsWith('run_script')) return 'script'
  return 'other'
}
function truncate(s: string, n: number): string {
  if (!s) return ''
  return s.length > n ? s.slice(0, n - 1) + '…' : s
}
function formatDuration(r: any): string | undefined {
  if (!r?.started_at || !r?.completed_at) return undefined
  const ms = new Date(r.completed_at).getTime() - new Date(r.started_at).getTime()
  if (ms < 1000) return `${ms}ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`
  return `${Math.floor(ms / 60_000)}m ${Math.round((ms % 60_000) / 1000)}s`
}
</script>

<style scoped>
.dag-wrap { display:flex; flex-direction:column; gap:8px; }

.dag-toolbar { display:flex; justify-content:space-between; align-items:center; padding:8px 12px; background:var(--color-surface); border:1px solid var(--color-border); border-radius:5px; }
.zoom-controls { display:flex; align-items:center; gap:4px; }
.zb { width:26px; height:26px; border:1px solid var(--color-border); background:var(--color-surface); border-radius:4px; cursor:pointer; font-size:14px; color:var(--color-text-muted); display:flex; align-items:center; justify-content:center; }
.zb:hover { background:var(--color-surface-2); color:var(--color-text); }
.zoom-text { font-size:11px; color:var(--color-text-muted); min-width:40px; text-align:center; }

.legend { display:flex; gap:12px; font-size:11px; color:var(--color-text-muted); }
.lg { display:flex; align-items:center; gap:4px; }
.lg-dot { width:9px; height:9px; border-radius:50%; }
.lg-dot.status-pending { background:#9aa6b2; }
.lg-dot.status-running { background:#4f6ef5; }
.lg-dot.status-completed { background:#2bb673; }
.lg-dot.status-failed { background:#e2231a; }

.canvas-wrap { position:relative; height:560px; background:var(--color-surface-2); border:1px solid var(--color-border); border-radius:5px; overflow:hidden; cursor:grab; }
.canvas-wrap:active { cursor:grabbing; }
.dag-svg { width:100%; height:100%; display:block; }

/* Stage headers */
.stage-header-bg { fill:var(--color-info-bg); stroke:#049fd4; stroke-width:1; }
.stage-hdr-num { font-size:10px; font-weight:700; fill:#049fd4; letter-spacing:0.06em; }
.stage-hdr-name { font-size:11px; fill:var(--color-text); font-weight:600; }

/* Stage flow connectors */
.stage-flow { fill:none; stroke:#9aa6b2; stroke-width:1; stroke-dasharray:4 3; opacity:0.5; }

/* Dependency edges */
.dep-edge { fill:none; stroke:#7e3ff2; stroke-width:1.5; opacity:0.55; }
.dep-edge.dep-cross { stroke-dasharray:3 3; opacity:0.4; }

/* Step nodes */
.node { cursor:pointer; transition:filter 0.12s; }
.node:hover, .node.hovered { filter:drop-shadow(0 3px 8px rgba(0,0,0,0.18)); }
.node-bg { fill:var(--color-surface); stroke:var(--color-border); stroke-width:1; }
.node.n-running .node-bg { stroke:#4f6ef5; stroke-width:1.5; }
.node.n-completed .node-bg { stroke:#2bb673; stroke-width:1.2; }
.node.n-failed .node-bg { stroke:#e2231a; stroke-width:1.5; }
.node.n-pending .node-bg { opacity:0.7; }
.node-bar { stroke:none; }
.bar-storage { fill:#c66400; }
.bar-vm { fill:#049fd4; }
.bar-host { fill:#7e3ff2; }
.bar-script { fill:#1d8a4a; }
.bar-other { fill:#9aa6b2; }
.node-type { font-size:9px; fill:var(--color-text-muted); font-weight:700; letter-spacing:0.05em; }
.node-name { font-size:11px; fill:var(--color-text); font-weight:600; }

.node-status { stroke:var(--color-surface); stroke-width:2; }
.node-status.n-pending   { fill:#9aa6b2; }
.node-status.n-running   { fill:#4f6ef5; }
.node-status.n-completed { fill:#2bb673; }
.node-status.n-failed    { fill:#e2231a; }
.spin-icon { animation:spin 1.4s linear infinite; transform-origin:center; }
@keyframes spin { to { transform:rotate(360deg); } }

/* Tooltip */
.tooltip { position:absolute; pointer-events:none; background:#1b2a38; color:#cdd9e6; padding:8px 12px; border-radius:5px; box-shadow:0 4px 14px rgba(0,0,0,0.3); font-size:12px; min-width:200px; max-width:320px; z-index:10; }
.tt-head { display:flex; justify-content:space-between; align-items:center; margin-bottom:4px; }
.tt-stage { font-size:10px; font-weight:700; color:#9aa6b2; letter-spacing:0.05em; }
.tt-status { font-size:10px; padding:1px 6px; border-radius:8px; text-transform:capitalize; font-weight:600; }
.tt-status.status-pending { background:#3d4f63; color:#cdd9e6; }
.tt-status.status-running { background:#4f6ef5; color:#fff; }
.tt-status.status-completed { background:#2bb673; color:#fff; }
.tt-status.status-failed { background:#e2231a; color:#fff; }
.tt-title { font-weight:600; color:#fff; margin-bottom:4px; }
.tt-meta { font-size:11px; color:#9aa6b2; font-family:ui-monospace, monospace; margin-bottom:6px; }
.tt-row { font-size:11px; color:#cdd9e6; margin-top:2px; }
.tt-error { font-size:11px; color:#ffb3ad; margin-top:6px; padding-top:6px; border-top:1px solid #2d3d51; }

.dag-stats { display:flex; gap:18px; font-size:12px; color:var(--color-text-muted); padding:8px 12px; background:var(--color-surface); border:1px solid var(--color-border); border-radius:5px; }
.dag-stats strong { color:var(--color-text); }
</style>
