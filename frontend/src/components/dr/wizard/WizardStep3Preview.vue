<template>
  <div class="step3">

    <!-- Summary header -->
    <div class="summary-bar card">
      <div class="sb-stat">
        <div class="sb-label">Total</div>
        <div class="sb-value">{{ summaryLocal.total }}</div>
      </div>
      <div class="sb-stat ok">
        <div class="sb-label">Resolved</div>
        <div class="sb-value">{{ summaryLocal.resolved }}</div>
      </div>
      <div class="sb-stat warn" v-if="summaryLocal.warnings">
        <div class="sb-label">Warnings</div>
        <div class="sb-value">{{ summaryLocal.warnings }}</div>
      </div>
      <div class="sb-stat danger" v-if="summaryLocal.missing">
        <div class="sb-label">Missing</div>
        <div class="sb-value">{{ summaryLocal.missing }}</div>
      </div>
      <div class="sb-spacer"></div>
      <div class="sb-score">
        <div class="sb-label">Recoverability score</div>
        <div class="score-meter">
          <div class="score-fill" :style="{ width: summaryLocal.score + '%', background: scoreColor }"></div>
          <div class="score-text">{{ summaryLocal.score }}/100</div>
        </div>
      </div>
      <div class="sb-actions">
        <button class="btn btn-secondary btn-sm" @click="rebuild" :disabled="loading">
          <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
          {{ loading ? 'Resolving…' : 'Refresh' }}
        </button>
        <button class="btn btn-primary btn-sm" @click="snapToCommon" :disabled="loading || !summaryLocal.earliest_common">
          <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M3 8h10M9 4l4 4-4 4" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
          Snap to common point
        </button>
      </div>
    </div>

    <!-- Snap result banner -->
    <div v-if="snapBanner" class="banner" :class="snapBanner.kind">
      <span>{{ snapBanner.text }}</span>
      <button class="banner-x" @click="snapBanner = null">×</button>
    </div>

    <!-- Preview table -->
    <div class="card preview-card">
      <div v-if="loading && !rowsLocal.length" class="loading-state">Building recovery preview…</div>
      <div v-else-if="!rowsLocal.length" class="loading-state">No workloads to preview.</div>
      <table v-else class="preview-table">
        <thead>
          <tr>
            <th>Object</th>
            <th>Requested</th>
            <th>Selected Point</th>
            <th>Delta</th>
            <th>Consistency</th>
            <th>Source</th>
            <th>Score</th>
            <th>Status</th>
            <th class="col-actions"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rowsLocal" :key="r.entity_id" :class="rowClass(r)">
            <td>
              <div class="obj-cell">
                <div class="obj-name">{{ r.entity_name }}</div>
                <div class="obj-type">{{ humanize(r.entity_type) }}</div>
              </div>
            </td>
            <td class="ts-cell">{{ shortTs(r.requested_timestamp) }}</td>
            <td class="ts-cell">
              <div class="ts-with-action">
                <template v-if="r.selected_timestamp">
                  <span :title="r.selected_timestamp">{{ shortTs(r.selected_timestamp) }}</span>
                </template>
                <span v-else class="muted">—</span>
                <button class="ts-pick-btn" @click="openPicker(r)" title="Choose a different restore point from Veeam">Select…</button>
              </div>
            </td>
            <td>
              <span v-if="r.delta_human" class="delta-chip" :class="deltaClass(r.delta_seconds)">
                {{ r.delta_human }}
              </span>
              <span v-else class="muted">—</span>
            </td>
            <td>
              <span v-if="r.consistency" class="consistency-pill" :class="`con-${r.consistency}`">
                {{ r.consistency }}
              </span>
              <span v-else class="muted">—</span>
            </td>
            <td>
              <span v-if="r.source" class="source-chip">{{ humanizeSource(r.source) }}</span>
              <span v-else class="muted">—</span>
            </td>
            <td>
              <div class="score-mini">
                <div class="score-mini-bar" :style="{ width: r.recoverability_score + '%', background: scoreColorFor(r.recoverability_score) }"></div>
                <span>{{ r.recoverability_score }}</span>
              </div>
            </td>
            <td>
              <span class="status-pill" :class="`row-${r.status}`">{{ r.status }}</span>
              <div v-if="r.overridden" class="override-mark">override</div>
            </td>
            <td class="col-actions">
              <button class="action-btn" @click="openOverride(r)" title="Override / pick different point">
                <svg viewBox="0 0 16 16" fill="none"><path d="M11.5 2.5l2 2-8 8-3 1 1-3 8-8z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>
              </button>
              <button class="action-btn" v-if="r.status !== 'skipped'" @click="skipWorkload(r)" title="Exclude from plan">
                <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.3"/><path d="M5 5l6 6M11 5l-6 6" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
              </button>
              <button class="action-btn" v-else @click="unskipWorkload(r)" title="Re-include">
                <svg viewBox="0 0 16 16" fill="none"><path d="M3 8l3 3 7-7" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Warnings list -->
    <div v-if="warningRows.length" class="warnings-card card">
      <h4>Warnings</h4>
      <ul>
        <li v-for="r in warningRows" :key="r.entity_id">
          <strong>{{ r.entity_name }}</strong>: {{ r.warnings.join(' · ') }}
        </li>
      </ul>
    </div>

    <!-- Override modal -->
    <div v-if="overrideTarget" class="modal-backdrop" @click.self="overrideTarget = null">
      <div class="modal-card card">
        <div class="modal-head"><h3>Override recovery point</h3></div>
        <div class="modal-body">
          <p class="modal-text"><strong>{{ overrideTarget.entity_name }}</strong></p>
          <p class="modal-sub">Provide a custom recovery point. Leave timestamp blank to clear an existing override.</p>
          <div class="form-row">
            <label>Recovery point timestamp</label>
            <input type="datetime-local" v-model="overrideForm.ts" />
          </div>
          <div class="form-row">
            <label>Consistency type</label>
            <select v-model="overrideForm.consistency">
              <option value="application">application</option>
              <option value="crash">crash</option>
              <option value="unknown">unknown</option>
            </select>
          </div>
          <div class="form-row">
            <label>Source</label>
            <select v-model="overrideForm.source">
              <option value="veeam_replica">veeam_replica</option>
              <option value="ontap_snapshot">ontap_snapshot</option>
              <option value="snapmirror">snapmirror</option>
            </select>
          </div>
          <div class="form-row">
            <label>Recovery point ID (optional)</label>
            <input v-model="overrideForm.id" placeholder="restore_point_id / snapshot_id" />
          </div>
        </div>
        <div class="modal-foot">
          <button class="btn btn-secondary" @click="clearOverride">Clear override</button>
          <button class="btn btn-secondary" @click="overrideTarget = null">Cancel</button>
          <button class="btn btn-primary" :disabled="!overrideForm.ts" @click="applyOverride">Apply</button>
        </div>
      </div>
    </div>

    <!-- Restore point picker modal -->
    <div v-if="pickerTarget" class="modal-backdrop" @click.self="pickerTarget = null">
      <div class="modal-card card">
        <div class="modal-head">
          <h3>Choose restore point</h3>
          <div class="picker-sub">{{ pickerTarget.entity_name }}</div>
        </div>
        <div class="modal-body picker-body">
          <div class="picker-source">
            <label class="picker-radio"><input type="radio" v-model="pickerSource" value="replica" @change="loadPickerPoints"/> Replicas</label>
            <label class="picker-radio"><input type="radio" v-model="pickerSource" value="backup"  @change="loadPickerPoints"/> Backups</label>
            <label class="picker-radio"><input type="radio" v-model="pickerSource" value="all"     @change="loadPickerPoints"/> All</label>
            <button class="btn btn-secondary btn-sm" @click="loadPickerPoints" :disabled="pickerLoading">↻ Refresh</button>
          </div>
          <div v-if="pickerLoading" class="picker-empty">Loading…</div>
          <div v-else-if="!pickerPoints.length" class="picker-empty">No restore points found.</div>
          <table v-else class="picker-table">
            <thead>
              <tr><th>Creation Time</th><th>Source</th><th>Consistency</th><th>Name</th><th></th></tr>
            </thead>
            <tbody>
              <tr v-for="p in pickerPoints" :key="p.id" :class="{ 'is-current': p.id === pickerTarget.recovery_point?.id }">
                <td class="ts-cell" :title="p.timestamp || ''">{{ p.timestamp ? shortTs(p.timestamp) : '—' }}</td>
                <td><span class="source-chip">{{ humanizeSource(p.source) }}</span></td>
                <td><span class="consistency-pill" :class="`con-${p.consistency}`">{{ p.consistency }}</span></td>
                <td class="picker-name">{{ p.name }}</td>
                <td><button class="btn btn-primary btn-sm" @click="pickPoint(p)">Use</button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="modal-foot">
          <button class="btn btn-secondary" @click="pickerTarget = null">Close</button>
        </div>
      </div>
    </div>

    <!-- Footer -->
    <div class="step-footer">
      <button class="btn btn-secondary" @click="$emit('back')">← Back</button>
      <button class="btn btn-primary"
              :disabled="!canProceed"
              @click="$emit('next')">
        Next: Approve & Save →
      </button>
    </div>

  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { drApi, type FilterRule, type PreviewRow } from '@/api/client'

const props = defineProps<{
  rule: FilterRule
  workloadIds: string[] | null
  timestamp: string
  overrides: Record<string, any>
  summary: any
  rows: PreviewRow[]
}>()

const emit = defineEmits<{
  (e: 'update:overrides', v: Record<string, any>): void
  (e: 'update:summary', v: any): void
  (e: 'update:rows', v: PreviewRow[]): void
  (e: 'back'): void
  (e: 'next'): void
}>()

const overridesLocal = computed({
  get: () => props.overrides,
  set: (v) => emit('update:overrides', v),
})
const summaryLocal = computed({
  get: () => props.summary,
  set: (v) => emit('update:summary', v),
})
const rowsLocal = computed({
  get: () => props.rows,
  set: (v) => emit('update:rows', v),
})

const loading = ref(false)
const snapBanner = ref<{ kind: 'ok' | 'warn'; text: string } | null>(null)

const overrideTarget = ref<PreviewRow | null>(null)
const overrideForm = ref({ ts: '', consistency: 'application', source: 'veeam_replica', id: '' })

// Restore-point picker
const pickerTarget = ref<PreviewRow | null>(null)
const pickerSource = ref<'replica' | 'backup' | 'all'>('replica')
const pickerLoading = ref(false)
const pickerPoints = ref<{ id: string; name: string; object_name: string; timestamp: string | null; source: string; algorithm: string; consistency: string; backup_size_gb: number | null }[]>([])

async function openPicker(r: PreviewRow) {
  pickerTarget.value = r
  pickerSource.value = 'replica'
  await loadPickerPoints()
}

async function loadPickerPoints() {
  if (!pickerTarget.value) return
  pickerLoading.value = true
  try {
    const { data } = await drApi.listWorkloadRestorePoints(pickerTarget.value.entity_id, pickerSource.value)
    pickerPoints.value = data.points
  } finally {
    pickerLoading.value = false
  }
}

async function pickPoint(p: { id: string; timestamp: string | null; source: string; consistency: string }) {
  if (!pickerTarget.value || !p.timestamp) return
  const eid = pickerTarget.value.entity_id
  const next = { ...overridesLocal.value }
  next[eid] = {
    recovery_point: { id: p.id, timestamp: p.timestamp, source: p.source, consistency: p.consistency },
  }
  overridesLocal.value = next
  pickerTarget.value = null
  await rebuild()
}

const canProceed = computed(() => rowsLocal.value.some((r) => r.status === 'resolved'))
const warningRows = computed(() => rowsLocal.value.filter((r) => r.warnings && r.warnings.length))

const scoreColor = computed(() => scoreColorFor(summaryLocal.value.score))

function scoreColorFor(score: number): string {
  if (score >= 80) return 'var(--color-success)'
  if (score >= 50) return 'var(--color-warning)'
  return 'var(--color-danger)'
}

function rowClass(r: PreviewRow) {
  if (r.status === 'missing') return 'row-missing'
  if (r.status === 'skipped') return 'row-skipped'
  if (r.warnings && r.warnings.length) return 'row-warn'
  return ''
}

function deltaClass(sec: number | null): string {
  if (sec == null) return ''
  if (sec > 14400) return 'delta-critical'
  if (sec > 3600) return 'delta-warn'
  return 'delta-ok'
}

function humanize(t: string): string { return t.replace(/_/g, ' ') }
function humanizeSource(s: string): string { return s.replace(/_/g, ' ') }
function shortTs(ts: string | null): string {
  if (!ts) return ''
  const d = new Date(ts)
  return d.toLocaleString(undefined, {
    month: 'short', day: 'numeric',
    hour: '2-digit', minute: '2-digit', second: '2-digit',
    hour12: false,
  })
}

async function rebuild() {
  loading.value = true
  try {
    const tsIso = new Date(props.timestamp).toISOString()
    const body: any = {
      desired_timestamp: tsIso,
      overrides: overridesLocal.value,
    }
    if (props.workloadIds) body.workload_ids = props.workloadIds
    else body.rule = props.rule
    const { data } = await drApi.wizardPreview(body)
    rowsLocal.value = data.preview_rows
    summaryLocal.value = data.summary
  } finally {
    loading.value = false
  }
}

async function snapToCommon() {
  loading.value = true
  try {
    const tsIso = new Date(props.timestamp).toISOString()
    const body: any = { desired_timestamp: tsIso }
    if (props.workloadIds) body.workload_ids = props.workloadIds
    else body.rule = props.rule
    const { data } = await drApi.wizardSnap(body) as any
    if (data.snap_status === 'snapped') {
      rowsLocal.value = data.preview_rows
      summaryLocal.value = data.summary
      snapBanner.value = { kind: 'ok',
        text: `Anchored to earliest common consistent point: ${new Date(data.snapped_to).toLocaleString()}` }
    } else {
      snapBanner.value = { kind: 'warn', text: 'No common consistent point found across all workloads.' }
    }
  } finally {
    loading.value = false
  }
}

function openOverride(r: PreviewRow) {
  overrideTarget.value = r
  const existing = overridesLocal.value[r.entity_id]?.recovery_point
  const seed = existing || r.recovery_point || { timestamp: props.timestamp, consistency: 'application', source: 'veeam_replica', id: '' }
  overrideForm.value = {
    ts: (seed.timestamp || '').slice(0, 16),
    consistency: seed.consistency || 'application',
    source: seed.source || 'veeam_replica',
    id: seed.id || '',
  }
}

function clearOverride() {
  if (!overrideTarget.value) return
  const next = { ...overridesLocal.value }
  delete next[overrideTarget.value.entity_id]
  overridesLocal.value = next
  overrideTarget.value = null
  rebuild()
}

function applyOverride() {
  if (!overrideTarget.value || !overrideForm.value.ts) return
  const tsIso = new Date(overrideForm.value.ts).toISOString()
  overridesLocal.value = {
    ...overridesLocal.value,
    [overrideTarget.value.entity_id]: {
      recovery_point: {
        id: overrideForm.value.id || `override-${Date.now()}`,
        timestamp: tsIso,
        consistency: overrideForm.value.consistency,
        source: overrideForm.value.source,
      },
    },
  }
  overrideTarget.value = null
  rebuild()
}

function skipWorkload(r: PreviewRow) {
  overridesLocal.value = { ...overridesLocal.value, [r.entity_id]: { skip: true } }
  rebuild()
}

function unskipWorkload(r: PreviewRow) {
  const next = { ...overridesLocal.value }
  delete next[r.entity_id]
  overridesLocal.value = next
  rebuild()
}

// Initial build on mount + when timestamp changes
onMounted(rebuild)
watch(() => props.timestamp, rebuild)
</script>

<style scoped>
.step3 { display:flex; flex-direction:column; gap:14px; }

.summary-bar { display:flex; align-items:center; gap:24px; padding:12px 18px; flex-wrap:wrap; }
.sb-stat { display:flex; flex-direction:column; gap:2px; }
.sb-label { font-size:10px; color:var(--color-text-muted); text-transform:uppercase; letter-spacing:0.04em; }
.sb-value { font-size:20px; font-weight:700; color:var(--color-text); }
.sb-stat.ok .sb-value { color:var(--color-success); }
.sb-stat.warn .sb-value { color:var(--color-warning); }
.sb-stat.danger .sb-value { color:var(--color-danger); }
.sb-spacer { flex:1; }
.sb-score { min-width:200px; }
.score-meter { position:relative; height:18px; background:var(--color-surface-2); border-radius:9px; overflow:hidden; }
.score-fill { height:100%; transition:width 0.3s, background 0.3s; }
.score-text { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-size:11px; font-weight:700; color:var(--color-text); mix-blend-mode:luminosity; }
.sb-actions { display:flex; gap:6px; }
.btn-sm { padding:5px 10px; font-size:12px; }
.btn-icon { width:13px; height:13px; }

.banner { display:flex; justify-content:space-between; align-items:center; padding:8px 14px; border-radius:6px; font-size:13px; }
.banner.ok   { background:var(--color-success-bg); color:var(--color-success); border-left:3px solid var(--color-success); }
.banner.warn { background:var(--color-warning-bg); color:var(--color-warning); border-left:3px solid var(--color-warning); }
.banner-x { background:none; border:none; color:inherit; opacity:0.5; cursor:pointer; font-size:18px; line-height:1; }
.banner-x:hover { opacity:1; }

.preview-card { padding:0; overflow:hidden; }
.loading-state { padding:36px; text-align:center; color:var(--color-text-muted); }
.preview-table { width:100%; border-collapse:collapse; font-size:12px; }
.preview-table th { text-align:left; padding:8px 10px; background:var(--color-surface-2); font-size:10px; text-transform:uppercase; color:var(--color-text-muted); font-weight:600; letter-spacing:0.04em; }
.preview-table td { padding:8px 10px; border-top:1px solid var(--color-border); vertical-align:middle; }
.col-actions { text-align:right; width:80px; }
.preview-table tr.row-missing { background:var(--color-danger-bg); }
.preview-table tr.row-skipped { opacity:0.5; }
.preview-table tr.row-warn { background:var(--color-warning-bg); }

.obj-cell { display:flex; flex-direction:column; gap:1px; }
.obj-name { font-weight:600; }
.obj-type { font-size:10px; color:var(--color-text-muted); text-transform:capitalize; }
.ts-cell { font-variant-numeric:tabular-nums; color:var(--color-text-muted); }
.muted { color:var(--color-text-muted); }

.delta-chip { padding:1px 7px; border-radius:9px; font-size:11px; font-weight:600; }
.delta-ok { background:var(--color-success-bg); color:var(--color-success); }
.delta-warn { background:var(--color-warning-bg); color:var(--color-warning); }
.delta-critical { background:var(--color-danger-bg); color:var(--color-danger); }

.consistency-pill { padding:1px 7px; border-radius:9px; font-size:10px; font-weight:600; text-transform:uppercase; }
.con-application { background:var(--color-success-bg); color:var(--color-success); }
.con-crash       { background:var(--color-warning-bg); color:var(--color-warning); }
.con-unknown     { background:var(--color-surface-2); color:var(--color-text-muted); }

.source-chip { padding:1px 7px; background:#eef2ff; color:#4f6ef5; border-radius:9px; font-size:10px; text-transform:capitalize; }

.score-mini { display:flex; align-items:center; gap:6px; }
.score-mini-bar { height:5px; width:50px; border-radius:3px; background:var(--color-text-muted); }
.score-mini span { font-size:11px; font-weight:600; color:var(--color-text); width:24px; }

.status-pill { padding:1px 7px; border-radius:9px; font-size:10px; font-weight:600; text-transform:capitalize; }
.row-resolved { background:var(--color-success-bg); color:var(--color-success); }
.row-missing  { background:var(--color-danger-bg);  color:var(--color-danger); }
.row-skipped  { background:var(--color-surface-2);  color:var(--color-text-muted); }
.row-pending,.row-inconsistent { background:var(--color-warning-bg); color:var(--color-warning); }
.override-mark { font-size:9px; color:#c66400; margin-top:2px; }

.action-btn { width:24px; height:24px; display:inline-flex; align-items:center; justify-content:center; border:1px solid var(--color-border); background:var(--color-surface); border-radius:4px; color:var(--color-text-muted); cursor:pointer; margin-left:3px; }
.action-btn:hover { background:var(--color-surface-2); color:var(--color-text); }
.action-btn svg { width:11px; height:11px; }

.warnings-card { padding:14px 18px; }
.warnings-card h4 { margin:0 0 8px; font-size:12px; text-transform:uppercase; color:var(--color-warning); letter-spacing:0.04em; }
.warnings-card ul { margin:0; padding-left:18px; font-size:12px; line-height:1.6; }

.modal-backdrop { position:fixed; inset:0; background:rgba(20,28,38,0.5); z-index:200; display:flex; align-items:center; justify-content:center; padding:24px; }
.modal-card { width:100%; max-width:480px; }
.modal-head { padding:14px 18px; border-bottom:1px solid var(--color-border); }
.modal-head h3 { margin:0; font-size:14px; }
.modal-body { padding:18px; display:flex; flex-direction:column; gap:10px; }
.modal-text { margin:0; font-size:14px; }
.modal-sub  { margin:0; font-size:12px; color:var(--color-text-muted); }
.form-row { display:flex; flex-direction:column; gap:3px; }
.form-row label { font-size:11px; font-weight:600; text-transform:uppercase; color:var(--color-text-muted); letter-spacing:0.04em; }
.form-row input, .form-row select { padding:6px 10px; border:1px solid var(--color-border); border-radius:5px; background:var(--color-bg); color:var(--color-text); font-size:13px; }
.modal-foot { padding:12px 18px; border-top:1px solid var(--color-border); display:flex; justify-content:flex-end; gap:8px; }

.step-footer { display:flex; justify-content:space-between; padding:12px 0; }

/* Selected-point Select… action */
.ts-with-action { display:flex; align-items:center; gap:6px; }
.ts-pick-btn { background:var(--color-info-bg); color:var(--color-info); border:none; padding:2px 8px; border-radius:6px; font-size:11px; font-weight:600; cursor:pointer; }
.ts-pick-btn:hover { background:var(--color-info); color:#fff; }

/* Picker modal */
.picker-sub { font-size:12px; color:var(--color-text-muted); margin-top:3px; }
.picker-body { max-height:60vh; overflow-y:auto; padding:14px 18px; }
.picker-source { display:flex; align-items:center; gap:14px; margin-bottom:12px; }
.picker-radio { display:flex; align-items:center; gap:5px; font-size:12px; color:var(--color-text); cursor:pointer; }
.btn-sm { padding:4px 10px; font-size:12px; }
.picker-empty { padding:30px; text-align:center; color:var(--color-text-muted); font-size:13px; }
.picker-table { width:100%; border-collapse:collapse; font-size:12px; }
.picker-table th { text-align:left; padding:6px 10px; background:var(--color-surface-2); font-size:10px; font-weight:600; text-transform:uppercase; color:var(--color-text-muted); letter-spacing:0.04em; border-bottom:1px solid var(--color-border); }
.picker-table td { padding:8px 10px; border-bottom:1px solid var(--color-border-light); vertical-align:middle; }
.picker-table tbody tr:hover { background:var(--color-surface-2); }
.picker-table tbody tr.is-current { background:var(--color-info-bg); }
.picker-name { font-family:'Consolas', monospace; font-size:11px; color:var(--color-text-muted); max-width:280px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
</style>
