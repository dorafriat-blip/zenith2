<template>
  <div class="exec-monitor card">

    <!-- Header bar -->
    <div class="monitor-head">
      <div class="head-left">
        <div class="status-cluster">
          <span class="exec-status-pill" :class="`es-${live?.status || 'pending'}`">
            <span class="es-dot" :class="{ 'es-pulse': isActive }"></span>
            {{ live?.status || 'pending' }}
          </span>
          <span v-if="live?.is_dry_run" class="dry-chip">DRY-RUN</span>
        </div>
        <div class="head-text">
          <div class="head-title">{{ headTitle }}</div>
          <div class="head-sub">{{ headSub }}</div>
        </div>
      </div>
      <div class="head-right">
        <div class="stream-state" :class="streamStateClass">
          <span class="ss-dot"></span>
          {{ streamStateLabel }}
        </div>
        <button v-if="canCancel" class="btn btn-secondary btn-sm" @click="$emit('cancel')">
          Abort
        </button>
        <button v-if="canRollback" class="btn btn-danger btn-sm" @click="confirmRollback">
          Revert (rollback)
        </button>
      </div>
    </div>

    <!-- Progress -->
    <div class="progress-section">
      <div class="progress-meta">
        <span>Stage <strong>{{ live?.current_stage || 0 }}</strong> / {{ live?.total_stages || plan.stage_count }}</span>
        <span>{{ completedSteps }} / {{ totalSteps }} steps</span>
        <span v-if="elapsed">{{ elapsed }} elapsed</span>
      </div>
      <div class="progress-bar">
        <div class="progress-fill" :class="progressClass" :style="{ width: progressPct + '%' }"></div>
        <div class="progress-text">{{ progressPct }}%</div>
      </div>
    </div>

    <!-- Stage rail -->
    <div v-if="plan.stages.length" class="stage-rail">
      <div v-for="stage in plan.stages" :key="stage.stage"
           class="rail-stage"
           :class="railStageClass(stage.stage)">
        <div class="rs-num">{{ stage.stage }}</div>
        <div class="rs-label">{{ stage.name }}</div>
      </div>
    </div>

    <!-- Error banner -->
    <div v-if="live?.error_message" class="exec-error">
      <strong>Error:</strong> {{ live.error_message }}
    </div>

    <!-- Task log table -->
    <div class="task-log card">
      <div class="tl-head">
        <h4>Task Log</h4>
        <div class="tl-actions">
          <div class="tl-filter">
            <label class="tl-filter-opt"><input type="radio" v-model="taskFilter" value="all"/> All <span class="tl-filter-count">{{ taskRows.length }}</span></label>
            <label class="tl-filter-opt"><input type="radio" v-model="taskFilter" value="running"/> Running <span class="tl-filter-count">{{ runningCount }}</span></label>
            <label class="tl-filter-opt"><input type="radio" v-model="taskFilter" value="failed"/> Failed <span class="tl-filter-count danger">{{ failedCount }}</span></label>
            <label class="tl-filter-opt"><input type="radio" v-model="taskFilter" value="completed"/> Completed <span class="tl-filter-count ok">{{ completedCount }}</span></label>
          </div>
          <button class="btn-link" @click="copyLog">Copy CSV</button>
        </div>
      </div>
      <div ref="logScrollEl" class="tl-table-wrap">
        <table v-if="filteredTasks.length" class="tl-table">
          <thead>
            <tr>
              <th class="tl-c-stage">Stage</th>
              <th class="tl-c-task">Task</th>
              <th class="tl-c-type">Type</th>
              <th class="tl-c-target">Target</th>
              <th class="tl-c-status">Status</th>
              <th class="tl-c-start">Started</th>
              <th class="tl-c-dur">Duration</th>
              <th class="tl-c-att">Attempts</th>
              <th class="tl-c-msg">Result / Error</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(t, i) in filteredTasks" :key="i" :class="`tlt-${t.status}`">
              <td class="tl-c-stage">S{{ t.stage }}</td>
              <td class="tl-c-task" :title="t.name">{{ t.name }}</td>
              <td class="tl-c-type"><span class="tl-pill tl-pill-type">{{ humanType(t.type) }}</span></td>
              <td class="tl-c-target" :title="t.entity_id">{{ shortId(t.entity_id) }}</td>
              <td class="tl-c-status">
                <span class="tl-pill" :class="`tl-pill-${t.status}`">
                  <span v-if="t.status === 'running'" class="tl-dot-spin"></span>
                  {{ t.status }}
                </span>
              </td>
              <td class="tl-c-start" :title="t.started_at">{{ shortTs(t.started_at) }}</td>
              <td class="tl-c-dur">{{ formatMs(t.duration_ms) }}</td>
              <td class="tl-c-att">{{ t.attempts || 1 }}</td>
              <td class="tl-c-msg">
                <span v-if="t.status === 'failed'" class="tl-err" :title="t.error">{{ t.error || '—' }}</span>
                <span v-else-if="t.result" class="tl-result" :title="taskResultStr(t)">{{ taskResultShort(t) }}</span>
                <span v-else class="muted">—</span>
              </td>
            </tr>
          </tbody>
        </table>
        <div v-else class="tl-empty">No tasks {{ taskFilter !== 'all' ? `with status "${taskFilter}"` : 'yet' }}.</div>
      </div>
    </div>

    <!-- Step results -->
    <div class="step-results">
      <div class="sr-head">
        <h4>Step results</h4>
        <button class="btn-link" @click="expandAll = !expandAll">{{ expandAll ? 'Collapse all' : 'Expand all' }}</button>
      </div>
      <div v-if="!stepResults.length" class="sr-empty">Waiting for first step…</div>
      <div v-else class="sr-list">
        <div v-for="(s, i) in stepResults" :key="i" class="sr-row" :class="`sr-${s.status}`">
          <button class="sr-toggle" @click="toggle(i)">
            <svg v-if="expanded[i] || expandAll" viewBox="0 0 12 12" fill="none"><path d="M3 5l3 3 3-3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else viewBox="0 0 12 12" fill="none"><path d="M5 3l3 3-3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </button>
          <div class="sr-icon" :class="`icon-${s.status}`">
            <svg v-if="s.status === 'completed'" viewBox="0 0 16 16" fill="none"><path d="M4 8l3 3 5-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else-if="s.status === 'failed'" viewBox="0 0 16 16" fill="none"><path d="M5 5l6 6M11 5l-6 6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>
            <svg v-else-if="s.status === 'running'" viewBox="0 0 16 16" fill="none" class="spin"><circle cx="8" cy="8" r="5" stroke="currentColor" stroke-width="1.6" stroke-dasharray="20 10"/></svg>
            <svg v-else viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="3" fill="currentColor"/></svg>
          </div>
          <div class="sr-main">
            <div class="sr-line">
              <span class="sr-stage">S{{ s.stage }}</span>
              <span class="sr-name">{{ s.name }}</span>
              <span v-if="s.attempts && s.attempts > 1" class="sr-attempts">{{ s.attempts }} attempts</span>
              <span v-if="s.duration_ms" class="sr-duration">{{ formatMs(s.duration_ms) }}</span>
            </div>
            <div v-if="expanded[i] || expandAll" class="sr-detail">
              <div v-if="s.error" class="sr-error-msg">{{ s.error }}</div>
              <div v-if="s.result" class="sr-result"><strong>Result:</strong> {{ JSON.stringify(s.result) }}</div>
              <div v-if="s.log?.length" class="sr-log">
                <div v-for="(l, li) in s.log" :key="li" class="log-line">{{ l }}</div>
              </div>
              <div class="sr-meta">
                <span v-if="s.started_at">started {{ formatTs(s.started_at) }}</span>
                <span v-if="s.completed_at">finished {{ formatTs(s.completed_at) }}</span>
                <span>type {{ s.type }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onUnmounted, ref, toRef, watch } from 'vue'
import { useExecutionStream } from '@/composables/useExecutionStream'
import type { FailoverPlan } from '@/api/client'

const props = defineProps<{
  execId: string
  plan: FailoverPlan
}>()

const emit = defineEmits<{
  (e: 'cancel'): void
  (e: 'rollback'): void
  (e: 'done'): void
}>()

const execIdRef = toRef(props, 'execId')
const idRef = computed(() => execIdRef.value || null)
const { live, status: streamStatus } = useExecutionStream(idRef)

const expanded = ref<Record<number, boolean>>({})
const expandAll = ref(false)

function toggle(i: number) {
  expanded.value = { ...expanded.value, [i]: !expanded.value[i] }
}

const TERMINAL = ['completed', 'failed', 'rolled_back', 'cancelled', 'dry_run_complete']

const isActive = computed(() =>
  !!live.value && !TERMINAL.includes(live.value.status))

const canCancel = computed(() =>
  isActive.value && (live.value?.status === 'pending' || live.value?.status === 'running'))

const canRollback = computed(() => {
  const s = live.value?.status
  if (!s || s === 'rolling_back' || s === 'rolled_back' || s === 'dry_run_complete') return false
  if (!['failed', 'cancelled', 'completed'].includes(s)) return false
  const hasRollback = stepResults.value.some(
    (r) => r.status === 'completed' && !String(r.name || '').startsWith('[ROLLBACK]'),
  )
  return hasRollback
})

function confirmRollback() {
  if (window.confirm('Revert this execution? Every completed step that has a rollback action will be undone in reverse order. This may take several minutes.')) {
    emit('rollback')
  }
}

// ── Task log table (derived from step_results) ─────────────────────────────
interface TaskRow {
  stage: number | string
  name: string
  type: string
  entity_id: string
  status: string
  started_at: string
  completed_at: string
  duration_ms: number
  attempts: number
  error: string
  result: any
}

const taskFilter = ref<'all' | 'running' | 'failed' | 'completed'>('all')
const logScrollEl = ref<HTMLElement | null>(null)

function shortTs(iso?: string): string {
  if (!iso) return '—'
  const d = new Date(iso)
  return d.toLocaleTimeString(undefined, { hour12: false }) + '.' + String(d.getMilliseconds()).padStart(3, '0')
}

function humanType(t: string): string { return (t || '').replace(/_/g, ' ') }

function shortId(id: string): string {
  if (!id) return '—'
  return id.length > 12 ? id.slice(0, 8) + '…' : id
}

const taskRows = computed<TaskRow[]>(() => {
  return stepResults.value.map((s: any) => {
    let dur = s.duration_ms || 0
    if (!dur && s.started_at && s.completed_at) {
      dur = Math.max(0, new Date(s.completed_at).getTime() - new Date(s.started_at).getTime())
    }
    return {
      stage: s.stage ?? '-',
      name: s.name || s.type || 'step',
      type: s.type || '',
      entity_id: s.entity_id || '',
      status: s.status || 'pending',
      started_at: s.started_at || '',
      completed_at: s.completed_at || '',
      duration_ms: dur,
      attempts: s.attempts || 1,
      error: s.error || '',
      result: s.result,
    }
  })
})

const runningCount   = computed(() => taskRows.value.filter((t) => t.status === 'running').length)
const failedCount    = computed(() => taskRows.value.filter((t) => t.status === 'failed').length)
const completedCount = computed(() => taskRows.value.filter((t) => t.status === 'completed').length)

const filteredTasks = computed(() => {
  if (taskFilter.value === 'all') return taskRows.value
  return taskRows.value.filter((t) => t.status === taskFilter.value)
})

function taskResultStr(t: TaskRow): string {
  try { return JSON.stringify(t.result) } catch { return String(t.result) }
}
function taskResultShort(t: TaskRow): string {
  const s = taskResultStr(t)
  return s.length > 60 ? s.slice(0, 60) + '…' : s
}

watch(taskRows, async () => {
  await nextTick()
  const el = logScrollEl.value
  if (el) el.scrollTop = el.scrollHeight
})

function copyLog() {
  const header = ['stage', 'task', 'type', 'target', 'status', 'started_at', 'duration_ms', 'attempts', 'result_or_error']
  const lines = [header.join(',')]
  for (const t of taskRows.value) {
    const msg = (t.status === 'failed' ? t.error : taskResultStr(t)).replace(/"/g, '""')
    lines.push([t.stage, `"${t.name}"`, t.type, t.entity_id, t.status, t.started_at, t.duration_ms, t.attempts, `"${msg}"`].join(','))
  }
  navigator.clipboard?.writeText(lines.join('\n'))
}

const stepResults = computed<any[]>(() => live.value?.step_results || [])
const totalSteps = computed(() =>
  props.plan.stages.reduce((s: number, st: any) => s + (st.steps?.length || 0), 0))
const completedSteps = computed(() =>
  stepResults.value.filter((s) => s.status === 'completed').length)

const progressPct = computed(() => live.value?.progress_pct || 0)
const progressClass = computed(() => {
  const s = live.value?.status
  if (s === 'completed' || s === 'dry_run_complete') return 'p-success'
  if (s === 'failed' || s === 'rolled_back') return 'p-danger'
  if (s === 'cancelled') return 'p-muted'
  return 'p-active'
})

const headTitle = computed(() => {
  const s = live.value?.status
  if (s === 'completed') return 'Execution completed successfully'
  if (s === 'dry_run_complete') return 'Dry-run completed'
  if (s === 'failed') return 'Execution failed'
  if (s === 'rolled_back') return 'Execution failed — rolled back'
  if (s === 'cancelled') return 'Execution cancelled'
  if (s === 'running') return 'Executing failover plan…'
  return 'Execution pending'
})

const headSub = computed(() => {
  if (!live.value) return `Execution ${props.execId.slice(0, 8)}…`
  const parts = [`#${props.execId.slice(0, 8)}`]
  if (live.value.started_at) parts.push(`started ${formatTs(live.value.started_at)}`)
  if (live.value.completed_at) parts.push(`finished ${formatTs(live.value.completed_at)}`)
  return parts.join(' · ')
})

const streamStateLabel = computed(() => {
  if (TERMINAL.includes(live.value?.status || '')) return 'stream closed'
  if (streamStatus.value === 'streaming') return 'live'
  if (streamStatus.value === 'connecting') return 'connecting…'
  if (streamStatus.value === 'error') return 'reconnecting'
  return 'idle'
})

const streamStateClass = computed(() => {
  if (TERMINAL.includes(live.value?.status || '')) return 'ss-closed'
  if (streamStatus.value === 'streaming') return 'ss-live'
  if (streamStatus.value === 'error') return 'ss-warn'
  return 'ss-idle'
})

const elapsed = computed(() => {
  if (!live.value?.started_at) return ''
  const start = new Date(live.value.started_at).getTime()
  const end = live.value.completed_at ? new Date(live.value.completed_at).getTime() : Date.now()
  return formatMs(end - start)
})

function railStageClass(stageNum: number) {
  const cur = live.value?.current_stage || 0
  const s = live.value?.status
  if (cur > stageNum) return 'rs-done'
  if (cur === stageNum && (s === 'running' || s === 'pending')) return 'rs-active'
  if (cur === stageNum && s === 'failed') return 'rs-failed'
  if (cur === stageNum && (s === 'completed' || s === 'dry_run_complete')) return 'rs-done'
  return 'rs-pending'
}

function formatTs(ts: string): string {
  return new Date(ts).toLocaleTimeString()
}
function formatMs(ms: number): string {
  if (ms < 1000) return `${ms}ms`
  if (ms < 60_000) return `${(ms / 1000).toFixed(1)}s`
  return `${Math.floor(ms / 60_000)}m ${Math.round((ms % 60_000) / 1000)}s`
}

// Tick to keep "elapsed" live during run
const tickId = ref(0)
const interval = setInterval(() => { if (isActive.value) tickId.value++ }, 1000)
onUnmounted(() => clearInterval(interval))

// Emit done when terminal reached
watch(() => live.value?.status, (s) => {
  if (s && TERMINAL.includes(s)) {
    // Slight delay so SSE close + UI catches up
    setTimeout(() => emit('done'), 500)
  }
})
</script>

<style scoped>
.exec-monitor { padding:0; overflow:hidden; }

.monitor-head { display:flex; justify-content:space-between; align-items:center; padding:12px 16px; gap:14px; border-bottom:1px solid var(--color-border); }
.head-left { display:flex; align-items:center; gap:12px; flex:1; min-width:0; }
.status-cluster { display:flex; gap:6px; flex-shrink:0; }
.exec-status-pill { display:inline-flex; align-items:center; gap:5px; padding:3px 10px; border-radius:11px; font-size:11px; font-weight:600; text-transform:capitalize; }
.es-dot { width:7px; height:7px; border-radius:50%; background:currentColor; }
.es-pulse { animation:pulse 1.4s ease-in-out infinite; }
@keyframes pulse { 0%, 100% { opacity:1; } 50% { opacity:0.35; } }
.es-pending,.es-running { background:#eef2ff; color:#4f6ef5; }
.es-completed,.es-dry_run_complete { background:var(--color-success-bg); color:var(--color-success); }
.es-failed { background:var(--color-danger-bg); color:var(--color-danger); }
.es-rolled_back,.es-cancelled { background:#fff5e6; color:#c66400; }
.es-rolling_back { background:#fff5e6; color:#c66400; }
.btn-danger { background:#fef2f2; color:#b91c1c; border:1px solid #fca5a5; }
.btn-danger:hover { background:#fee2e2; }

/* Task Log table */
.task-log { padding:0; overflow:hidden; }
.tl-head { display:flex; justify-content:space-between; align-items:center; padding:10px 14px; border-bottom:1px solid var(--color-border); gap:12px; flex-wrap:wrap; }
.tl-head h4 { margin:0; font-size:13px; }
.tl-actions { display:flex; align-items:center; gap:14px; }
.tl-filter { display:flex; gap:10px; }
.tl-filter-opt { display:inline-flex; align-items:center; gap:4px; font-size:11px; color:var(--color-text-muted); cursor:pointer; }
.tl-filter-opt input { margin:0; }
.tl-filter-count { padding:1px 6px; background:var(--color-surface-2); border-radius:8px; font-weight:600; }
.tl-filter-count.danger { background:var(--color-danger-bg); color:var(--color-danger); }
.tl-filter-count.ok { background:var(--color-success-bg); color:var(--color-success); }

.tl-table-wrap { max-height:420px; overflow:auto; }
.tl-empty { padding:30px; text-align:center; color:var(--color-text-muted); font-size:13px; }

.tl-table { width:100%; border-collapse:collapse; font-size:12px; }
.tl-table th { position:sticky; top:0; z-index:2; background:var(--color-surface-2); text-align:left; padding:8px 10px; font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:0.05em; color:var(--color-text-muted); border-bottom:1px solid var(--color-border); }
.tl-table td { padding:7px 10px; border-bottom:1px solid var(--color-border-light); vertical-align:middle; }
.tl-table tbody tr:hover { background:var(--color-surface-2); }
.tl-table tbody tr.tlt-failed   { background:color-mix(in srgb, var(--color-danger-bg) 30%, transparent); }
.tl-table tbody tr.tlt-running  { background:color-mix(in srgb, var(--color-info-bg)   40%, transparent); }
.tl-table tbody tr.tlt-completed { background:transparent; }

.tl-c-stage { width:54px; font-weight:700; color:var(--color-text-muted); font-variant-numeric:tabular-nums; }
.tl-c-task  { font-weight:600; color:var(--color-text); max-width:260px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.tl-c-type  { width:120px; }
.tl-c-target { width:110px; font-family:'Consolas', monospace; font-size:11px; color:var(--color-text-muted); }
.tl-c-status { width:110px; }
.tl-c-start { width:120px; font-variant-numeric:tabular-nums; color:var(--color-text-muted); }
.tl-c-dur   { width:80px;  font-variant-numeric:tabular-nums; }
.tl-c-att   { width:70px;  font-variant-numeric:tabular-nums; text-align:center; }
.tl-c-msg   { max-width:360px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }

.tl-pill { display:inline-flex; align-items:center; gap:5px; padding:2px 8px; border-radius:10px; font-size:10px; font-weight:700; text-transform:capitalize; }
.tl-pill-type      { background:var(--color-surface-2); color:var(--color-text-muted); text-transform:none; font-family:'Consolas', monospace; }
.tl-pill-pending   { background:var(--color-surface-2); color:var(--color-text-muted); }
.tl-pill-running   { background:var(--color-info-bg);    color:var(--color-info); }
.tl-pill-completed { background:var(--color-success-bg); color:var(--color-success); }
.tl-pill-failed    { background:var(--color-danger-bg);  color:var(--color-danger); }
.tl-pill-skipped   { background:var(--color-surface-2);  color:var(--color-text-muted); }
.tl-dot-spin { width:6px; height:6px; border-radius:50%; background:currentColor; animation: tl-blink 1s ease-in-out infinite; }
@keyframes tl-blink { 0%,100% { opacity:1; } 50% { opacity:0.3; } }

.tl-err    { color:var(--color-danger); font-weight:500; }
.tl-result { color:var(--color-text-muted); font-family:'Consolas', monospace; }
.muted     { color:var(--color-text-light); }
.dry-chip { padding:3px 8px; border-radius:11px; font-size:10px; font-weight:700; background:#eef2ff; color:#4f6ef5; letter-spacing:0.05em; }

.head-text { min-width:0; }
.head-title { font-size:13px; font-weight:700; color:var(--color-text); }
.head-sub { font-size:11px; color:var(--color-text-muted); margin-top:1px; }

.head-right { display:flex; align-items:center; gap:10px; flex-shrink:0; }
.stream-state { display:flex; align-items:center; gap:5px; font-size:11px; color:var(--color-text-muted); padding:3px 8px; border-radius:9px; }
.ss-dot { width:7px; height:7px; border-radius:50%; background:currentColor; }
.ss-live { color:var(--color-success); background:var(--color-success-bg); }
.ss-warn { color:var(--color-warning); background:var(--color-warning-bg); }
.ss-closed { color:var(--color-text-muted); background:var(--color-surface-2); }
.btn-sm { padding:5px 10px; font-size:12px; }

.progress-section { padding:12px 16px; border-bottom:1px solid var(--color-border); }
.progress-meta { display:flex; gap:18px; font-size:11px; color:var(--color-text-muted); margin-bottom:6px; }
.progress-meta strong { color:var(--color-text); }
.progress-bar { position:relative; height:16px; background:var(--color-surface-2); border-radius:8px; overflow:hidden; }
.progress-fill { height:100%; transition:width 0.4s; }
.p-active   { background:linear-gradient(90deg, #049fd4, #4f6ef5); }
.p-success  { background:var(--color-success); }
.p-danger   { background:var(--color-danger); }
.p-muted    { background:var(--color-text-muted); }
.progress-text { position:absolute; inset:0; display:flex; align-items:center; justify-content:center; font-size:10px; font-weight:700; color:var(--color-text); }

.stage-rail { display:flex; padding:10px 16px; gap:0; align-items:center; border-bottom:1px solid var(--color-border); overflow-x:auto; }
.rail-stage { display:flex; align-items:center; gap:6px; padding:4px 10px; border-radius:14px; font-size:11px; flex-shrink:0; margin-right:4px; }
.rs-num { width:18px; height:18px; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:10px; font-weight:700; }
.rs-pending { background:var(--color-surface-2); color:var(--color-text-muted); }
.rs-pending .rs-num { background:var(--color-bg); border:1px solid var(--color-border); }
.rs-active { background:var(--color-info-bg); color:var(--color-info); }
.rs-active .rs-num { background:#049fd4; color:#fff; animation:pulse 1.4s ease-in-out infinite; }
.rs-done { background:var(--color-success-bg); color:var(--color-success); }
.rs-done .rs-num { background:var(--color-success); color:#fff; }
.rs-failed { background:var(--color-danger-bg); color:var(--color-danger); }
.rs-failed .rs-num { background:var(--color-danger); color:#fff; }
.rs-label { white-space:nowrap; }

.exec-error { padding:10px 16px; background:var(--color-danger-bg); color:var(--color-danger); font-size:12px; border-bottom:1px solid var(--color-border); }

.step-results { padding:14px 16px; }
.sr-head { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:10px; }
.sr-head h4 { margin:0; font-size:12px; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); }
.btn-link { background:none; border:none; color:#049fd4; font-size:11px; cursor:pointer; padding:0; }
.btn-link:hover { text-decoration:underline; }
.sr-empty { padding:18px; text-align:center; color:var(--color-text-muted); font-size:12px; }

.sr-list { display:flex; flex-direction:column; gap:4px; }
.sr-row { display:grid; grid-template-columns:24px 24px 1fr; gap:6px; align-items:flex-start; padding:8px 10px; background:var(--color-surface-2); border-radius:5px; font-size:12px; transition:background 0.1s; }
.sr-row.sr-failed { background:var(--color-danger-bg); }
.sr-row.sr-running { background:#eef2ff; }
.sr-toggle { width:24px; height:24px; display:flex; align-items:center; justify-content:center; background:none; border:none; color:var(--color-text-muted); cursor:pointer; }
.sr-toggle svg { width:11px; height:11px; }

.sr-icon { width:24px; height:24px; display:flex; align-items:center; justify-content:center; border-radius:50%; }
.sr-icon svg { width:14px; height:14px; }
.icon-completed { background:var(--color-success); color:#fff; }
.icon-failed { background:var(--color-danger); color:#fff; }
.icon-running { background:#049fd4; color:#fff; }
.icon-pending { background:var(--color-text-muted); color:#fff; }
.spin { animation:spin 1.5s linear infinite; transform-origin:center; }
@keyframes spin { to { transform:rotate(360deg); } }

.sr-main { min-width:0; }
.sr-line { display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; }
.sr-stage { font-size:10px; padding:0 5px; border-radius:7px; background:var(--color-bg); color:var(--color-text-muted); font-weight:700; }
.sr-name { font-weight:600; flex:1; }
.sr-attempts { font-size:10px; color:var(--color-warning); font-weight:600; }
.sr-duration { font-size:11px; color:var(--color-text-muted); margin-left:auto; }

.sr-detail { margin-top:6px; padding-top:6px; border-top:1px solid var(--color-border); display:flex; flex-direction:column; gap:5px; font-size:11px; }
.sr-error-msg { color:var(--color-danger); font-weight:600; }
.sr-result { color:var(--color-text-muted); font-family:ui-monospace, monospace; white-space:pre-wrap; word-break:break-all; }
.sr-log { background:#1b2a38; color:#cdd9e6; padding:6px 10px; border-radius:4px; font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:10px; max-height:160px; overflow-y:auto; }
.log-line { line-height:1.4; }
.sr-meta { display:flex; gap:12px; font-size:10px; color:var(--color-text-muted); }
</style>
