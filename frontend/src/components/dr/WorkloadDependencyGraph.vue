<template>
  <div class="wdg-wrap">
    <div class="wdg-toolbar">
      <div class="legend">
        <span class="lg"><span class="lg-dot kind-vm"></span> VM</span>
        <span class="lg"><span class="lg-dot kind-volume"></span> Volume / Datastore</span>
        <span class="lg"><span class="lg-dot kind-replication"></span> SnapMirror</span>
        <span class="lg"><span class="lg-dot kind-other"></span> Other</span>
      </div>
      <div class="hint">{{ nodes.length }} workloads · {{ edges.length }} dependenc{{ edges.length === 1 ? 'y' : 'ies' }}</div>
    </div>

    <div class="canvas-wrap">
      <svg :viewBox="viewBox" class="wdg-svg" preserveAspectRatio="xMidYMid meet">

        <!-- Edges -->
        <g class="edges">
          <path v-for="(e, i) in renderEdges" :key="`e-${i}`"
                :d="e.path" class="dep-edge" marker-end="url(#wdg-arrow)"/>
        </g>

        <!-- Nodes -->
        <g class="nodes">
          <g v-for="n in renderNodes" :key="n.id"
             :transform="`translate(${n.x}, ${n.y})`"
             :class="['node', `kind-${n.kind}`, { hovered: hoveredId === n.id }]"
             @mouseenter="hoveredId = n.id"
             @mouseleave="hoveredId = null">
            <circle r="22" class="node-circle"/>
            <text y="4" text-anchor="middle" class="node-letter">{{ n.letter }}</text>
            <text y="42" text-anchor="middle" class="node-label">{{ truncate(n.name, 16) }}</text>
          </g>
        </g>

        <defs>
          <marker id="wdg-arrow" viewBox="0 0 10 10" refX="9" refY="5"
                  markerWidth="6" markerHeight="6" orient="auto">
            <path d="M0,0 L10,5 L0,10 z" fill="#9aa6b2"/>
          </marker>
        </defs>
      </svg>

      <div v-if="!nodes.length" class="wdg-empty">
        No dependency relationships available for this plan.
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { FailoverPlan } from '@/api/client'

const props = defineProps<{ plan: FailoverPlan }>()

interface NodeIn {
  id: string
  name: string
  type: string
  deps: string[]
}

const nodes = computed<NodeIn[]>(() =>
  props.plan.resolved_workloads.map((w: any) => ({
    id: w.entity_id,
    name: w.entity_name,
    type: w.entity_type,
    deps: w.dependencies || [],
  })),
)

const edges = computed(() => {
  const ids = new Set(nodes.value.map((n) => n.id))
  const out: { from: string; to: string }[] = []
  for (const n of nodes.value) {
    for (const d of n.deps) {
      if (ids.has(d) && d !== n.id) out.push({ from: d, to: n.id })
    }
  }
  return out
})

// Force-ish layout: tiered by type (volume/replication left, VM right), spread vertically
const W = 800
const H = 520
const renderNodes = computed(() => {
  const TIER_X = { replication: 100, volume: 280, vm: 540, other: 700 }
  const buckets: Record<string, NodeIn[]> = { replication: [], volume: [], vm: [], other: [] }
  for (const n of nodes.value) {
    const k = kindOf(n.type)
    buckets[k].push(n)
  }
  const out: { id: string; name: string; kind: string; x: number; y: number; letter: string }[] = []
  for (const k of Object.keys(buckets)) {
    const list = buckets[k]
    list.forEach((n, i) => {
      const gap = (H - 80) / Math.max(1, list.length)
      out.push({
        id: n.id,
        name: n.name,
        kind: k,
        x: (TIER_X as any)[k],
        y: 50 + gap * (i + 0.5),
        letter: letterFor(n.type),
      })
    })
  }
  return out
})

const renderEdges = computed(() => {
  const byId = new Map(renderNodes.value.map((n) => [n.id, n]))
  const out: { path: string }[] = []
  for (const e of edges.value) {
    const a = byId.get(e.from)
    const b = byId.get(e.to)
    if (!a || !b) continue
    const cx = (a.x + b.x) / 2
    out.push({ path: `M ${a.x + 22} ${a.y} C ${cx} ${a.y}, ${cx} ${b.y}, ${b.x - 22} ${b.y}` })
  }
  return out
})

const viewBox = `0 0 ${W} ${H}`
const hoveredId = ref<string | null>(null)

function kindOf(t: string): string {
  if (t === 'virtual_machine' || t === 'kubernetes_pod') return 'vm'
  if (t === 'volume' || t === 'datastore') return 'volume'
  if (t === 'replication_job') return 'replication'
  return 'other'
}

function letterFor(t: string): string {
  switch (t) {
    case 'virtual_machine': return 'VM'
    case 'volume':          return 'V'
    case 'datastore':       return 'DS'
    case 'replication_job': return 'SM'
    case 'kubernetes_pod':  return 'K'
    default:                return '?'
  }
}

function truncate(s: string, n: number): string {
  if (!s) return ''
  return s.length > n ? s.slice(0, n - 1) + '…' : s
}
</script>

<style scoped>
.wdg-wrap { display:flex; flex-direction:column; gap:8px; }
.wdg-toolbar { display:flex; justify-content:space-between; align-items:center; padding:8px 12px; background:var(--color-surface); border:1px solid var(--color-border); border-radius:5px; }
.legend { display:flex; gap:14px; font-size:11px; color:var(--color-text-muted); }
.lg { display:flex; align-items:center; gap:5px; }
.lg-dot { width:10px; height:10px; border-radius:50%; }
.lg-dot.kind-vm { background:#049fd4; }
.lg-dot.kind-volume { background:#c66400; }
.lg-dot.kind-replication { background:#7e3ff2; }
.lg-dot.kind-other { background:#9aa6b2; }
.hint { font-size:11px; color:var(--color-text-muted); }

.canvas-wrap { position:relative; height:540px; background:var(--color-surface-2); border:1px solid var(--color-border); border-radius:5px; overflow:hidden; }
.wdg-svg { width:100%; height:100%; display:block; }

.dep-edge { fill:none; stroke:#9aa6b2; stroke-width:1.5; opacity:0.55; }

.node { cursor:pointer; transition:filter 0.12s; }
.node:hover, .node.hovered { filter:drop-shadow(0 3px 8px rgba(0,0,0,0.18)); }
.node-circle { stroke:var(--color-surface); stroke-width:2; }
.node.kind-vm .node-circle { fill:#049fd4; }
.node.kind-volume .node-circle { fill:#c66400; }
.node.kind-replication .node-circle { fill:#7e3ff2; }
.node.kind-other .node-circle { fill:#9aa6b2; }
.node-letter { fill:#fff; font-size:11px; font-weight:700; letter-spacing:0.05em; }
.node-label { fill:var(--color-text); font-size:10px; font-weight:600; }

.wdg-empty { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; color:var(--color-text-muted); font-size:13px; }
</style>
