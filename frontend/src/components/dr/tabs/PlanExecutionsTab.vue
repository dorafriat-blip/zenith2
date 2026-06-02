<template>
  <div class="exec-tab">

    <div v-if="!executions.length" class="card empty">
      No executions yet. Run the plan to see live progress and history here.
    </div>

    <div v-else class="exec-layout">
      <!-- History list -->
      <div class="card history-card">
        <div class="hc-head">
          <h4>History</h4>
          <button class="btn-link" @click="$emit('refresh')">Refresh</button>
        </div>
        <div class="hc-list">
          <button v-for="e in executions" :key="e.id"
                  class="hc-row"
                  :class="{ 'hc-active': selectedId === e.id }"
                  @click="selectedId = e.id">
            <div class="hc-row-head">
              <span class="exec-status-pill" :class="`es-${e.status}`">
                <span class="es-dot"></span>{{ e.status }}
              </span>
              <span v-if="e.is_dry_run" class="dry-chip">DRY</span>
            </div>
            <div class="hc-row-meta">
              <span>{{ e.started_at ? relTime(e.started_at) : 'pending' }}</span>
              <span class="dot-sep">·</span>
              <span>Stage {{ e.current_stage }}/{{ e.total_stages }}</span>
            </div>
            <div class="hc-progress">
              <div class="hc-bar" :style="{ width: e.progress_pct + '%', background: barColor(e.status) }"></div>
            </div>
          </button>
        </div>
      </div>

      <!-- Selected detail (uses ExecutionMonitor in any mode — live or terminal) -->
      <div class="detail-pane">
        <ExecutionMonitor v-if="selectedId" :exec-id="selectedId" :plan="plan"
                          @cancel="abort" @rollback="rollback" />
        <div v-else class="card empty-detail">Select an execution to view details.</div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import ExecutionMonitor from '@/components/dr/ExecutionMonitor.vue'
import { drApi, type FailoverPlan, type PlanExecution } from '@/api/client'

const props = defineProps<{ plan: FailoverPlan; executions: PlanExecution[] }>()
const emit = defineEmits<{ (e: 'refresh'): void }>()

async function abort() {
  if (!selectedId.value) return
  try {
    await drApi.cancelExecution(selectedId.value)
    emit('refresh')
  } catch (e: any) {
    alert(e?.response?.data?.detail || 'Cancel failed')
  }
}

async function rollback() {
  if (!selectedId.value) return
  try {
    await drApi.rollbackExecution(selectedId.value)
    emit('refresh')
  } catch (e: any) {
    alert(e?.response?.data?.detail || 'Rollback failed')
  }
}

const selectedId = ref<string | null>(null)

// Auto-select first execution (most recent) when list loads/changes
watch(() => props.executions, (list) => {
  if (!selectedId.value && list.length) selectedId.value = list[0].id
}, { immediate: true })

function relTime(ts: string): string {
  const ms = Date.now() - new Date(ts).getTime()
  if (ms < 60_000) return 'just now'
  if (ms < 3_600_000) return `${Math.floor(ms / 60_000)}m ago`
  if (ms < 86_400_000) return `${Math.floor(ms / 3_600_000)}h ago`
  return new Date(ts).toLocaleDateString()
}

function barColor(status: string): string {
  if (status === 'completed' || status === 'dry_run_complete') return 'var(--color-success)'
  if (status === 'failed') return 'var(--color-danger)'
  if (status === 'cancelled' || status === 'rolled_back') return 'var(--color-warning)'
  return '#049fd4'
}
</script>

<style scoped>
.exec-tab { display:flex; flex-direction:column; gap:14px; }
.empty { padding:30px; text-align:center; color:var(--color-text-muted); }

.exec-layout { display:grid; grid-template-columns:300px 1fr; gap:14px; align-items:flex-start; }

.history-card { padding:0; overflow:hidden; }
.hc-head { display:flex; justify-content:space-between; align-items:baseline; padding:10px 14px; border-bottom:1px solid var(--color-border); }
.hc-head h4 { margin:0; font-size:12px; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); }
.btn-link { background:none; border:none; color:#049fd4; font-size:11px; cursor:pointer; padding:0; }
.btn-link:hover { text-decoration:underline; }

.hc-list { display:flex; flex-direction:column; max-height:540px; overflow-y:auto; }
.hc-row { display:flex; flex-direction:column; gap:4px; padding:10px 14px; border-bottom:1px solid var(--color-border); background:none; border-left:3px solid transparent; text-align:left; cursor:pointer; transition:background 0.1s; }
.hc-row:hover { background:var(--color-surface-2); }
.hc-row.hc-active { background:var(--color-info-bg); border-left-color:#049fd4; }
.hc-row-head { display:flex; align-items:center; gap:6px; }
.hc-row-meta { font-size:11px; color:var(--color-text-muted); display:flex; gap:5px; align-items:center; }
.dot-sep { opacity:0.4; }
.hc-progress { height:3px; background:var(--color-surface-2); border-radius:2px; overflow:hidden; }
.hc-bar { height:100%; transition:width 0.4s; }

.exec-status-pill { display:inline-flex; align-items:center; gap:4px; padding:1px 7px; border-radius:9px; font-size:10px; font-weight:600; text-transform:capitalize; }
.es-dot { width:6px; height:6px; border-radius:50%; background:currentColor; }
.es-pending,.es-running { background:#eef2ff; color:#4f6ef5; }
.es-completed,.es-dry_run_complete { background:var(--color-success-bg); color:var(--color-success); }
.es-failed { background:var(--color-danger-bg); color:var(--color-danger); }
.es-rolled_back,.es-cancelled { background:#fff5e6; color:#c66400; }
.dry-chip { padding:1px 5px; border-radius:7px; font-size:9px; font-weight:700; background:#eef2ff; color:#4f6ef5; letter-spacing:0.05em; }

.detail-pane { min-width:0; }
.empty-detail { padding:36px; text-align:center; color:var(--color-text-muted); }

@media (max-width: 900px) {
  .exec-layout { grid-template-columns:1fr; }
}
</style>
