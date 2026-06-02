<template>
  <div class="task-log-list card">
    <!-- Header -->
    <div class="tll-head">
      <div class="tll-title">
        <svg viewBox="0 0 16 16" fill="none" class="tll-icon"><rect x="2" y="3" width="12" height="10" rx="1" stroke="currentColor" stroke-width="1.4"/><path d="M5 7h6M5 9h4" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>
        <h3>Live Task Log</h3>
        <span v-if="liveExec" class="tll-status" :class="`tll-st-${liveExec.status}`">
          <span class="tll-dot"></span>{{ liveExec.status }}
        </span>
      </div>
      <div class="tll-meta">
        <span class="tll-elapsed" v-if="executionElapsed">
          <svg viewBox="0 0 14 14" fill="none"><circle cx="7" cy="7" r="6" stroke="currentColor" stroke-width="1.4"/><path d="M7 4v3.2L9 9" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>
          {{ executionElapsed }}
        </span>
        <span v-if="runningCount" class="tll-cnt running">{{ runningCount }} running</span>
        <span v-if="failedCount" class="tll-cnt failed">{{ failedCount }} failed</span>
        <span v-if="completedCount" class="tll-cnt completed">{{ completedCount }} done</span>
      </div>
    </div>

    <!-- Body -->
    <div v-if="!hasData" class="tll-empty">
      <svg viewBox="0 0 32 32" fill="none"><circle cx="16" cy="16" r="13" stroke="var(--color-text-light)" stroke-width="1.4"/><path d="M16 9v8l5 3" stroke="var(--color-text-light)" stroke-width="1.4" stroke-linecap="round"/></svg>
      <span>No execution yet — run the plan to see live progress.</span>
    </div>

    <div v-else class="tll-body">
      <!-- One section per stage -->
      <div v-for="(stage, sIdx) in stages" :key="stage.num" class="tll-stage">
        <button class="tll-stage-head" @click="toggleStage(stage.num)">
          <span class="tll-chev">
            <svg v-if="!collapsed[stage.num]" viewBox="0 0 12 12" fill="none"><path d="M3 5l3 3 3-3" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else viewBox="0 0 12 12" fill="none"><path d="M5 3l3 3-3 3" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </span>
          <span class="tll-stage-num">Stage {{ stage.num }}</span>
          <span class="tll-stage-summary">{{ stage.completed }}/{{ stage.total }} tasks</span>
          <span v-if="stage.running" class="tll-stage-running">
            <span class="tll-spin-dot"></span>{{ stage.running }} running
          </span>
          <span v-if="stage.failed" class="tll-stage-failed">{{ stage.failed }} failed</span>
          <div class="tll-stage-pg">
            <div class="tll-stage-pg-fill" :style="{ width: stage.progressPct + '%', background: stage.barColor }"></div>
          </div>
        </button>

        <!-- Task rows for this stage -->
        <div v-if="!collapsed[stage.num]" class="tll-task-rows">
          <div v-for="task in stage.tasks" :key="task.idx" class="tll-task" :class="`tll-task-${task.status}`">
            <!-- Left: status icon -->
            <div class="tll-task-icon">
              <svg v-if="task.status === 'completed'" viewBox="0 0 20 20" fill="none">
                <circle cx="10" cy="10" r="9" fill="var(--color-success-bg)"/>
                <path d="M6 10l2.7 2.7L14 7.5" stroke="var(--color-success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <svg v-else-if="task.status === 'failed'" viewBox="0 0 20 20" fill="none">
                <circle cx="10" cy="10" r="9" fill="var(--color-danger-bg)"/>
                <path d="M7 7l6 6M13 7l-6 6" stroke="var(--color-danger)" stroke-width="1.8" stroke-linecap="round"/>
              </svg>
              <svg v-else-if="task.status === 'running'" viewBox="0 0 20 20" fill="none" class="tll-spin">
                <circle cx="10" cy="10" r="7" stroke="var(--color-info)" stroke-width="2" stroke-dasharray="28 14" stroke-linecap="round"/>
              </svg>
              <svg v-else viewBox="0 0 20 20" fill="none">
                <circle cx="10" cy="10" r="9" stroke="var(--color-text-light)" stroke-width="1.4"/>
              </svg>
            </div>

            <!-- Middle: task name + meta -->
            <div class="tll-task-main">
              <div class="tll-task-name">{{ task.name }}</div>
              <div class="tll-task-meta">
                <span class="tll-task-type">{{ humanType(task.type) }}</span>
                <span v-if="task.entity_id" class="tll-task-target" :title="task.entity_id">· {{ shortId(task.entity_id) }}</span>
                <span v-if="task.attempts > 1" class="tll-task-retries">· {{ task.attempts }} attempts</span>
                <span v-if="task.started_at" class="tll-task-start">· started {{ shortTime(task.started_at) }}</span>
              </div>
              <!-- Last live log line for running tasks -->
              <div v-if="task.status === 'running' && task.log?.length" class="tll-task-log">{{ task.log[task.log.length - 1] }}</div>
              <!-- Error message for failed -->
              <div v-else-if="task.status === 'failed' && task.error" class="tll-task-err">{{ task.error }}</div>
            </div>

            <!-- Right: per-task live timer -->
            <div class="tll-task-timer">
              <span v-if="task.status === 'running'" class="tll-timer-live">
                <span class="tll-timer-pulse"></span>{{ liveElapsed(task.started_at) }}
              </span>
              <span v-else-if="task.duration_ms" class="tll-timer-done">{{ formatMs(task.duration_ms) }}</span>
              <span v-else class="tll-timer-pending">—</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { useExecutionStream } from '@/composables/useExecutionStream'
import { drApi } from '@/api/client'

const props = defineProps<{ planId: string }>()

const execId = ref<string | null>(null)
const { live: liveExec } = useExecutionStream(execId)

const collapsed = reactive<Record<string | number, boolean>>({})
function toggleStage(num: number | string) {
  collapsed[num] = !collapsed[num]
}

// 1-second ticker drives live timers
const now = ref(Date.now())
let ticker: ReturnType<typeof setInterval> | null = null
let pollTimer: ReturnType<typeof setInterval> | null = null
onMounted(() => {
  ticker = setInterval(() => { now.value = Date.now() }, 1000)
  refreshExec()
  pollTimer = setInterval(refreshExec, 5000)
})
onUnmounted(() => {
  if (ticker) clearInterval(ticker)
  if (pollTimer) clearInterval(pollTimer)
})

async function refreshExec() {
  try {
    const { data } = await drApi.listExecutions(props.planId)
    if (!data.length) { execId.value = null; return }
    const active = data.find((e: any) => ['pending', 'running', 'rolling_back'].includes(e.status))
    const next = (active || data[0]).id
    if (next !== execId.value) execId.value = next
  } catch { /* ignore */ }
}
watch(() => props.planId, refreshExec)

interface Task {
  idx: number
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
  log: string[]
}

const tasks = computed<Task[]>(() => {
  const steps = liveExec.value?.step_results || []
  return steps.map((s: any, i: number) => {
    let dur = s.duration_ms || 0
    if (!dur && s.started_at && s.completed_at) {
      dur = Math.max(0, new Date(s.completed_at).getTime() - new Date(s.started_at).getTime())
    }
    return {
      idx: i,
      stage: s.stage ?? '-',
      name: s.name || s.type || `Task ${i + 1}`,
      type: s.type || '',
      entity_id: s.entity_id || '',
      status: s.status || 'pending',
      started_at: s.started_at || '',
      completed_at: s.completed_at || '',
      duration_ms: dur,
      attempts: s.attempts || 1,
      error: s.error || '',
      result: s.result,
      log: s.log || [],
    }
  })
})

interface StageGroup {
  num: number | string
  tasks: Task[]
  completed: number
  failed: number
  running: number
  pending: number
  total: number
  progressPct: number
  barColor: string
}

const stages = computed<StageGroup[]>(() => {
  const map = new Map<string | number, Task[]>()
  for (const t of tasks.value) {
    const k = t.stage
    if (!map.has(k)) map.set(k, [])
    map.get(k)!.push(t)
  }
  const out: StageGroup[] = []
  for (const [num, list] of map) {
    const c = list.filter((t) => t.status === 'completed').length
    const f = list.filter((t) => t.status === 'failed').length
    const r = list.filter((t) => t.status === 'running').length
    const p = list.filter((t) => !['completed', 'failed', 'running'].includes(t.status)).length
    const pct = list.length ? Math.round(((c + f) / list.length) * 100) : 0
    const color = f > 0 ? 'var(--color-danger)' : r > 0 ? 'var(--color-info)' : c === list.length ? 'var(--color-success)' : 'var(--color-warning)'
    out.push({ num, tasks: list, completed: c, failed: f, running: r, pending: p, total: list.length, progressPct: pct, barColor: color })
  }
  return out.sort((a, b) => Number(a.num) - Number(b.num))
})

const hasData = computed(() => tasks.value.length > 0)
const runningCount   = computed(() => tasks.value.filter((t) => t.status === 'running').length)
const failedCount    = computed(() => tasks.value.filter((t) => t.status === 'failed').length)
const completedCount = computed(() => tasks.value.filter((t) => t.status === 'completed').length)

const executionElapsed = computed(() => {
  const s = liveExec.value?.started_at
  if (!s) return ''
  const end = liveExec.value?.completed_at ? new Date(liveExec.value.completed_at).getTime() : now.value
  return formatMs(end - new Date(s).getTime())
})

function humanType(t: string): string { return (t || '').replace(/_/g, ' ') }
function shortId(id: string): string {
  if (!id) return '—'
  return id.length > 12 ? id.slice(0, 8) + '…' : id
}
function shortTime(iso: string): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString(undefined, { hour12: false })
}
function liveElapsed(startedAt: string): string {
  if (!startedAt) return ''
  return formatMs(now.value - new Date(startedAt).getTime())
}
function formatMs(ms: number): string {
  if (ms < 0 || !isFinite(ms)) return '—'
  const s = Math.floor(ms / 1000)
  if (s < 60) return `${s}s`
  const m = Math.floor(s / 60), rs = s % 60
  if (m < 60) return `${m}m ${String(rs).padStart(2, '0')}s`
  const h = Math.floor(m / 60), rm = m % 60
  return `${h}h ${String(rm).padStart(2, '0')}m`
}
</script>

<style scoped>
.task-log-list { padding: 0; overflow: hidden; }

/* Header */
.tll-head { display: flex; justify-content: space-between; align-items: center; padding: 14px 18px; border-bottom: 1px solid var(--color-border); flex-wrap: wrap; gap: 12px; }
.tll-title { display: flex; align-items: center; gap: 10px; }
.tll-title h3 { margin: 0; font-size: 14px; font-weight: 600; }
.tll-icon { width: 18px; height: 18px; color: var(--color-info); }
.tll-status { display: inline-flex; align-items: center; gap: 5px; padding: 2px 10px; border-radius: 11px; font-size: 11px; font-weight: 700; text-transform: capitalize; }
.tll-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.tll-st-running, .tll-st-pending { background: #eef2ff; color: #4f6ef5; }
.tll-st-completed, .tll-st-dry_run_complete { background: var(--color-success-bg); color: var(--color-success); }
.tll-st-failed { background: var(--color-danger-bg); color: var(--color-danger); }
.tll-st-cancelled, .tll-st-rolled_back, .tll-st-rolling_back { background: #fff5e6; color: #c66400; }

.tll-meta { display: flex; align-items: center; gap: 12px; font-size: 12px; }
.tll-elapsed { display: inline-flex; align-items: center; gap: 5px; padding: 3px 10px; border-radius: 11px; background: var(--color-surface-2); color: var(--color-text); font-weight: 700; font-variant-numeric: tabular-nums; }
.tll-elapsed svg { width: 13px; height: 13px; }
.tll-cnt { font-weight: 600; padding: 2px 10px; border-radius: 10px; font-size: 11px; }
.tll-cnt.running { background: var(--color-info-bg); color: var(--color-info); }
.tll-cnt.failed { background: var(--color-danger-bg); color: var(--color-danger); }
.tll-cnt.completed { background: var(--color-success-bg); color: var(--color-success); }

/* Empty */
.tll-empty { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 40px; color: var(--color-text-muted); font-size: 13px; }
.tll-empty svg { width: 30px; height: 30px; }

/* Stage section */
.tll-body { max-height: 600px; overflow-y: auto; }
.tll-stage { border-bottom: 1px solid var(--color-border); }
.tll-stage:last-child { border-bottom: none; }

.tll-stage-head { width: 100%; display: flex; align-items: center; gap: 10px; padding: 10px 18px; background: var(--color-surface-2); border: none; cursor: pointer; text-align: left; transition: background 0.12s; }
.tll-stage-head:hover { background: color-mix(in srgb, var(--color-surface-2) 70%, var(--color-info-bg)); }
.tll-chev { display: flex; }
.tll-chev svg { width: 12px; height: 12px; color: var(--color-text-muted); }
.tll-stage-num { font-size: 12px; font-weight: 700; color: var(--color-text); letter-spacing: 0.04em; text-transform: uppercase; }
.tll-stage-summary { font-size: 11px; color: var(--color-text-muted); font-variant-numeric: tabular-nums; }
.tll-stage-running { display: inline-flex; align-items: center; gap: 5px; font-size: 11px; color: var(--color-info); font-weight: 600; }
.tll-spin-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; animation: tll-pulse 1.2s ease-in-out infinite; }
.tll-stage-failed { font-size: 11px; color: var(--color-danger); font-weight: 600; }
.tll-stage-pg { flex: 1; height: 5px; border-radius: 3px; background: var(--color-border-light); overflow: hidden; margin-left: 10px; max-width: 240px; }
.tll-stage-pg-fill { height: 100%; transition: width 0.4s; }

/* Task rows */
.tll-task-rows { background: var(--color-surface); }
.tll-task { display: grid; grid-template-columns: 26px 1fr auto; gap: 12px; align-items: center; padding: 12px 18px 12px 38px; border-bottom: 1px solid var(--color-border-light); transition: background 0.1s; }
.tll-task:last-child { border-bottom: none; }
.tll-task:hover { background: var(--color-surface-2); }
.tll-task-running { background: color-mix(in srgb, var(--color-info-bg) 22%, transparent); }
.tll-task-failed { background: color-mix(in srgb, var(--color-danger-bg) 22%, transparent); }

.tll-task-icon { display: flex; align-items: center; }
.tll-task-icon svg { width: 20px; height: 20px; }
.tll-spin { animation: tll-spin 1.2s linear infinite; }
@keyframes tll-spin { from { transform: rotate(0); } to { transform: rotate(360deg); } }
@keyframes tll-pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.35; } }

.tll-task-main { min-width: 0; }
.tll-task-name { font-size: 13px; font-weight: 600; color: var(--color-text); }
.tll-task-meta { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; }
.tll-task-type { text-transform: capitalize; }
.tll-task-target { font-family: 'Consolas', monospace; }
.tll-task-log { font-size: 12px; color: var(--color-warning); margin-top: 4px; font-family: 'Consolas', monospace; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.tll-task-err { font-size: 12px; color: var(--color-danger); margin-top: 4px; font-weight: 500; }

/* Timer */
.tll-task-timer { font-variant-numeric: tabular-nums; font-weight: 700; min-width: 70px; text-align: right; }
.tll-timer-live { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; border-radius: 11px; background: var(--color-info-bg); color: var(--color-info); font-size: 13px; }
.tll-timer-pulse { width: 7px; height: 7px; border-radius: 50%; background: currentColor; animation: tll-pulse 1s ease-in-out infinite; }
.tll-timer-done { font-size: 12px; color: var(--color-text-muted); }
.tll-timer-pending { font-size: 12px; color: var(--color-text-light); }
</style>
