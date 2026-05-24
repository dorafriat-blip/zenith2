<template>
  <div class="topo-tab">

    <!-- View toggle -->
    <div class="view-toggle card">
      <button :class="{ active: view === 'dag' }" @click="view = 'dag'">
        <svg viewBox="0 0 16 16" fill="none"><rect x="1" y="3" width="4" height="3" rx="1" stroke="currentColor" stroke-width="1.3"/><rect x="6" y="6" width="4" height="3" rx="1" stroke="currentColor" stroke-width="1.3"/><rect x="11" y="3" width="4" height="3" rx="1" stroke="currentColor" stroke-width="1.3"/><rect x="11" y="10" width="4" height="3" rx="1" stroke="currentColor" stroke-width="1.3"/></svg>
        Execution DAG
      </button>
      <button :class="{ active: view === 'deps' }" @click="view = 'deps'">
        <svg viewBox="0 0 16 16" fill="none"><circle cx="3" cy="8" r="2" stroke="currentColor" stroke-width="1.3"/><circle cx="13" cy="4" r="2" stroke="currentColor" stroke-width="1.3"/><circle cx="13" cy="12" r="2" stroke="currentColor" stroke-width="1.3"/><path d="M5 7l6-3M5 9l6 3" stroke="currentColor" stroke-width="1.3"/></svg>
        Workload Dependencies
      </button>

      <div v-if="liveExec" class="live-indicator">
        <span class="li-dot"></span>
        Live execution overlay
        <span class="li-stage">stage {{ liveExec.current_stage }} / {{ liveExec.total_stages }}</span>
      </div>
    </div>

    <ExecutionDag v-if="view === 'dag'" :plan="plan" :execution="liveExec" />
    <WorkloadDependencyGraph v-else :plan="plan" />
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import ExecutionDag from '@/components/dr/ExecutionDag.vue'
import WorkloadDependencyGraph from '@/components/dr/WorkloadDependencyGraph.vue'
import type { FailoverPlan, PlanExecution } from '@/api/client'

const props = defineProps<{ plan: FailoverPlan; executions: PlanExecution[] }>()

const view = ref<'dag' | 'deps'>('dag')

// Pick most recent or active execution for status overlay
const liveExec = computed<PlanExecution | null>(() => {
  if (!props.executions.length) return null
  return props.executions[0]
})
</script>

<style scoped>
.topo-tab { display:flex; flex-direction:column; gap:12px; }

.view-toggle { display:flex; align-items:center; padding:6px 10px; gap:4px; }
.view-toggle button { display:flex; align-items:center; gap:6px; padding:6px 12px; border:none; background:transparent; color:var(--color-text-muted); font-size:13px; border-radius:5px; cursor:pointer; transition:all 0.12s; }
.view-toggle button:hover { color:var(--color-text); background:var(--color-surface-2); }
.view-toggle button.active { background:#049fd4; color:#fff; }
.view-toggle button svg { width:14px; height:14px; }

.live-indicator { margin-left:auto; display:flex; align-items:center; gap:6px; padding:4px 10px; background:#eef2ff; color:#4f6ef5; border-radius:11px; font-size:11px; font-weight:600; }
.li-dot { width:7px; height:7px; border-radius:50%; background:currentColor; animation:pulse 1.4s ease-in-out infinite; }
.li-stage { color:#7e8fa6; font-weight:500; }
@keyframes pulse { 0%, 100% { opacity:1; } 50% { opacity:0.4; } }
</style>
