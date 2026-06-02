<template>
  <AppLayout>
    <div v-if="plan" class="detail-page">

      <!-- Header -->
      <div class="page-header">
        <div>
          <router-link to="/dr/plans" class="back-link">← All plans</router-link>
          <div class="title-row">
            <h1 class="page-title">{{ plan.name }}</h1>
            <span class="status-pill" :class="`status-${plan.status}`">
              <span class="status-dot"></span>{{ plan.status }}
            </span>
            <span v-if="plan.is_dynamic" class="mode-chip mode-dynamic">Dynamic</span>
            <span v-else class="mode-chip">Fixed</span>
          </div>
          <p class="page-sub">{{ plan.description || 'No description' }}</p>
        </div>
        <div class="header-actions">
          <button class="btn btn-secondary" @click="validate" :disabled="validating">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M3 8l3 3 7-7" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
            {{ validating ? 'Validating…' : 'Re-validate' }}
          </button>
          <button class="btn btn-secondary" @click="openRun(true)" :disabled="plan.status === 'executing' || !plan.stage_count">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.3"/><path d="M8 5v3l2 2" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
            Dry-run
          </button>
          <button class="btn btn-primary" @click="openRun(false)" :disabled="plan.status === 'executing' || !plan.stage_count">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M4 3l9 5-9 5V3z" fill="currentColor"/></svg>
            Execute Plan
          </button>
          <button v-if="hasActiveExecution" class="btn btn-secondary btn-abort" @click="cancelExecution">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.3"/><path d="M5 5l6 6M11 5l-6 6" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
            Abort execution
          </button>
        </div>
      </div>

      <!-- Validation issues banner -->
      <div v-if="validationResult" class="validation-banner card" :class="validationResult.valid ? 'banner-ok' : 'banner-danger'">
        <div class="vb-head">
          <strong>{{ validationResult.valid ? 'Plan ready' : 'Validation issues found' }}</strong>
          <span>{{ validationResult.checked }} workloads checked</span>
          <button class="banner-x" @click="validationResult = null">×</button>
        </div>
        <ul v-if="validationResult.issues.length" class="vb-list">
          <li v-for="(i, idx) in validationResult.issues" :key="idx" :class="`sev-${i.severity}`">
            <span class="sev-badge">{{ i.severity }}</span>
            {{ i.issue }}
            <span class="vb-entity">{{ entityName(i.entity_id) }}</span>
          </li>
        </ul>
      </div>

      <!-- Live monitor (if active execution) -->
      <ExecutionMonitor
        v-if="liveExecId"
        :exec-id="liveExecId"
        :plan="plan"
        @done="onExecutionDone"
        @cancel="cancelExecution"
        @rollback="rollbackExecution"
      />

      <!-- Tabs -->
      <div class="tabs-bar card">
        <button v-for="t in TABS" :key="t.value"
                class="tab"
                :class="{ 'tab-active': activeTab === t.value }"
                @click="activeTab = t.value">
          {{ t.label }}
          <span v-if="t.badge" class="tab-badge">{{ t.badge }}</span>
        </button>
      </div>

      <div class="tab-content">
        <PlanOverviewTab v-if="activeTab === 'overview'" :plan="plan" />
        <PlanWorkloadsTab v-else-if="activeTab === 'workloads'" :plan="plan" />
        <PlanStagesTab v-else-if="activeTab === 'stages'" :plan="plan" />
        <PlanTopologyTab v-else-if="activeTab === 'topology'" :plan="plan" :executions="executions" />
        <PlanExecutionsTab v-else-if="activeTab === 'executions'"
                           :plan="plan"
                           :executions="executions"
                           @refresh="loadExecutions" />
      </div>

      <!-- Run modal -->
      <div v-if="runOpen" class="modal-backdrop" @click.self="runOpen = false">
        <div class="modal-card card">
          <div class="modal-head">
            <h3>{{ runForm.is_dry_run ? 'Dry-run execution' : 'Execute Failover Plan' }}</h3>
          </div>
          <div class="modal-body">
            <p class="modal-text"><strong>{{ plan.name }}</strong></p>
            <p class="modal-warn" v-if="!runForm.is_dry_run">
              Live execution. {{ plan.workload_count }} workload step{{ plan.workload_count === 1 ? '' : 's' }}
              across {{ plan.stage_count }} stage{{ plan.stage_count === 1 ? '' : 's' }}.
              Storage and VM operations will hit production systems.
            </p>
            <label class="ts-row">
              <span>Recovery anchor</span>
              <input type="datetime-local" v-model="runForm.ts" />
            </label>
            <p v-if="runError" class="error-msg">{{ runError }}</p>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" @click="runOpen = false" :disabled="running">Cancel</button>
            <button class="btn btn-primary" @click="submitRun" :disabled="running">
              {{ running ? 'Starting…' : runForm.is_dry_run ? 'Start Dry-Run' : 'Execute' }}
            </button>
          </div>
        </div>
      </div>
    </div>
    <div v-else-if="loading" class="loading-state">Loading plan…</div>
    <div v-else class="error-state">{{ loadError || 'Plan not found' }}</div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppLayout from '@/components/shared/AppLayout.vue'
import ExecutionMonitor from '@/components/dr/ExecutionMonitor.vue'
import PlanOverviewTab from '@/components/dr/tabs/PlanOverviewTab.vue'
import PlanWorkloadsTab from '@/components/dr/tabs/PlanWorkloadsTab.vue'
import PlanStagesTab from '@/components/dr/tabs/PlanStagesTab.vue'
import PlanTopologyTab from '@/components/dr/tabs/PlanTopologyTab.vue'
import PlanExecutionsTab from '@/components/dr/tabs/PlanExecutionsTab.vue'
import { drApi, type FailoverPlan, type PlanExecution } from '@/api/client'

const route = useRoute()
const router = useRouter()

const plan = ref<FailoverPlan | null>(null)
const executions = ref<PlanExecution[]>([])
const loading = ref(true)
const loadError = ref<string | null>(null)

const activeTab = ref<'overview' | 'workloads' | 'stages' | 'topology' | 'executions'>('overview')
const liveExecId = ref<string | null>(null)

const hasActiveExecution = computed(() => {
  if (liveExecId.value) return true
  if (plan.value?.status === 'executing') return true
  return executions.value.some((e) => ['pending', 'running', 'rolling_back'].includes(e.status))
})

const runOpen = ref(false)
const runForm = ref({ is_dry_run: false, ts: '' })
const running = ref(false)
const runError = ref<string | null>(null)

const validating = ref(false)
const validationResult = ref<{ valid: boolean; issues: { entity_id: string; severity: string; issue: string }[]; checked: number } | null>(null)

const TABS = computed(() => [
  { value: 'overview',   label: 'Overview',  badge: '' },
  { value: 'workloads',  label: 'Workloads', badge: String(plan.value?.workload_count || 0) },
  { value: 'stages',     label: 'Stages',    badge: String(plan.value?.stage_count || 0) },
  { value: 'topology',   label: 'Topology',  badge: '' },
  { value: 'executions', label: 'Executions', badge: String(executions.value.length) },
])

async function loadPlan() {
  try {
    const id = String(route.params.id)
    const { data } = await drApi.getPlan(id)
    plan.value = data
  } catch (e: any) {
    loadError.value = e?.response?.data?.detail || e?.message || 'Failed to load'
  } finally {
    loading.value = false
  }
}

async function loadExecutions() {
  if (!plan.value) return
  try {
    const { data } = await drApi.listExecutions(plan.value.id)
    executions.value = data
    // Prefer an active execution; fall back to the most recent so the monitor
    // (and live task log) stays visible even after the run terminates.
    const active = data.find((e) => ['pending', 'running', 'rolling_back'].includes(e.status))
    liveExecId.value = active?.id || data[0]?.id || null
  } catch { /* ignore */ }
}

function openRun(dry: boolean) {
  if (!plan.value) return
  runForm.value = {
    is_dry_run: dry,
    ts: (plan.value.desired_timestamp || new Date().toISOString()).slice(0, 16),
  }
  runError.value = null
  runOpen.value = true
}

async function submitRun() {
  if (!plan.value) return
  running.value = true
  runError.value = null
  try {
    const tsIso = runForm.value.ts ? new Date(runForm.value.ts).toISOString() : undefined
    const { data } = await drApi.executePlan(plan.value.id, {
      is_dry_run: runForm.value.is_dry_run,
      desired_timestamp: tsIso,
    })
    liveExecId.value = data.id
    runOpen.value = false
    await loadExecutions()
    activeTab.value = 'overview'
    router.replace({ query: { ...route.query, exec: data.id } })
  } catch (e: any) {
    runError.value = e?.response?.data?.detail || e?.message || 'Execution failed'
  } finally {
    running.value = false
  }
}

function _activeExecId(): string | null {
  // Must be a truly active execution — terminal executions (completed,
  // failed, cancelled, dry_run_complete, rolled_back) cannot be cancelled.
  const active = executions.value.find(
    (e) => e.status === 'pending' || e.status === 'running' || e.status === 'rolling_back',
  )
  return active?.id || null
}

async function cancelExecution() {
  if (!plan.value) return
  const eid = _activeExecId()
  try {
    if (eid) {
      await drApi.cancelExecution(eid)
    } else if (plan.value.status === 'executing') {
      // Plan stuck without active execution — force-clear via plan-level endpoint
      await drApi.forceAbortPlan(plan.value.id)
    }
    await loadExecutions()
    await loadPlan()
  } catch (e: any) {
    alert(e?.response?.data?.detail || 'Abort failed')
  }
}

async function rollbackExecution() {
  const eid = _activeExecId() || liveExecId.value
  if (!eid) return
  try {
    await drApi.rollbackExecution(eid)
    await loadExecutions()
  } catch (e: any) {
    alert(e?.response?.data?.detail || 'Rollback failed')
  }
}

async function onExecutionDone() {
  // Refresh plan + executions when stream completes
  await Promise.all([loadPlan(), loadExecutions()])
}

async function validate() {
  if (!plan.value) return
  validating.value = true
  try {
    const tsIso = (plan.value.desired_timestamp || new Date().toISOString())
    const { data } = await drApi.wizardValidate({
      resolved_workloads: plan.value.resolved_workloads,
      desired_timestamp: tsIso,
    })
    validationResult.value = data
  } finally {
    validating.value = false
  }
}

function entityName(eid: string): string {
  const w = plan.value?.resolved_workloads.find((w: any) => w.entity_id === eid)
  return w?.entity_name || eid
}

onMounted(async () => {
  await loadPlan()
  await loadExecutions()
  const qExec = route.query.exec
  if (typeof qExec === 'string' && qExec) {
    liveExecId.value = qExec
  }
})

// Watch route param change (navigate between plans)
watch(() => route.params.id, async (newId) => {
  if (!newId) return
  loading.value = true
  plan.value = null
  executions.value = []
  liveExecId.value = null
  await loadPlan()
  await loadExecutions()
})
</script>

<style scoped>
.detail-page { display:flex; flex-direction:column; gap:16px; }

.page-header { display:flex; justify-content:space-between; align-items:flex-start; gap:14px; }
.back-link { font-size:12px; color:var(--color-text-muted); text-decoration:none; }
.back-link:hover { color:var(--color-text); }
.title-row { display:flex; align-items:center; gap:10px; margin-top:4px; }
.page-title { margin:0; font-size:22px; font-weight:700; color:var(--color-text); }
.page-sub { font-size:12px; color:var(--color-text-muted); margin:2px 0 0; }
.header-actions { display:flex; gap:8px; flex-shrink:0; }
.btn-icon { width:13px; height:13px; }

.status-pill { display:inline-flex; align-items:center; gap:5px; padding:3px 10px; border-radius:11px; font-size:11px; font-weight:600; text-transform:capitalize; }
.status-pill .status-dot { width:6px; height:6px; border-radius:50%; background:currentColor; }
.status-draft     { background:#f1f3f5; color:#6c757d; }
.status-ready     { background:var(--color-success-bg); color:var(--color-success); }
.status-executing { background:#eef2ff; color:#4f6ef5; }
.btn-abort { background:#fef2f2 !important; color:#b91c1c !important; border-color:#fca5a5 !important; }
.btn-abort:hover { background:#fee2e2 !important; }
.status-completed { background:var(--color-success-bg); color:var(--color-success); }
.status-failed    { background:var(--color-danger-bg);  color:var(--color-danger); }
.mode-chip { padding:2px 8px; border-radius:10px; font-size:11px; background:var(--color-surface-2); color:var(--color-text-muted); border:1px solid var(--color-border); }
.mode-dynamic { background:#fff5e6; color:#c66400; border-color:#ffd7a8; }

.validation-banner { padding:0; overflow:hidden; }
.vb-head { display:flex; align-items:center; gap:14px; padding:10px 14px; font-size:13px; border-left:4px solid; }
.banner-ok .vb-head { border-color:var(--color-success); background:var(--color-success-bg); color:var(--color-success); }
.banner-danger .vb-head { border-color:var(--color-danger); background:var(--color-danger-bg); color:var(--color-danger); }
.vb-head span { font-size:11px; opacity:0.8; }
.banner-x { margin-left:auto; background:none; border:none; color:inherit; opacity:0.5; cursor:pointer; font-size:18px; }
.banner-x:hover { opacity:1; }
.vb-list { margin:0; padding:8px 14px 12px 32px; list-style:disc; font-size:12px; line-height:1.6; }
.vb-list li.sev-critical { color:var(--color-danger); }
.vb-list li.sev-warning  { color:var(--color-warning); }
.vb-list li.sev-info     { color:var(--color-text-muted); }
.sev-badge { font-size:9px; padding:1px 5px; border-radius:8px; background:currentColor; color:#fff; margin-right:4px; text-transform:uppercase; opacity:0.9; }
.vb-entity { color:var(--color-text-muted); margin-left:6px; font-size:11px; }

.tabs-bar { display:flex; padding:0 6px; gap:0; }
.tab { background:none; border:none; padding:10px 14px; font-size:13px; color:var(--color-text-muted); cursor:pointer; position:relative; display:flex; align-items:center; gap:6px; border-bottom:2px solid transparent; transition:all 0.12s; }
.tab:hover { color:var(--color-text); }
.tab-active { color:#049fd4; border-bottom-color:#049fd4; font-weight:600; }
.tab-badge { font-size:10px; padding:1px 7px; border-radius:9px; background:var(--color-surface-2); color:var(--color-text-muted); font-weight:600; }
.tab-active .tab-badge { background:var(--color-info-bg); color:var(--color-info); }

.tab-content { display:flex; flex-direction:column; gap:14px; }

.modal-backdrop { position:fixed; inset:0; background:rgba(20,28,38,0.5); z-index:200; display:flex; align-items:center; justify-content:center; padding:24px; }
.modal-card { width:100%; max-width:520px; }
.modal-head { padding:14px 18px; border-bottom:1px solid var(--color-border); }
.modal-head h3 { margin:0; font-size:15px; }
.modal-body { padding:18px; display:flex; flex-direction:column; gap:12px; }
.modal-text { margin:0; font-size:14px; }
.modal-warn { margin:0; font-size:12px; color:var(--color-text-muted); background:var(--color-warning-bg); padding:8px 10px; border-radius:6px; border-left:3px solid var(--color-warning); }
.ts-row { display:flex; flex-direction:column; gap:4px; font-size:12px; color:var(--color-text-muted); }
.ts-row input { padding:6px 10px; border:1px solid var(--color-border); border-radius:4px; background:var(--color-bg); color:var(--color-text); font-size:13px; }
.error-msg { font-size:12px; color:var(--color-danger); background:var(--color-danger-bg); padding:6px 10px; border-radius:4px; margin:0; }
.modal-foot { padding:12px 18px; border-top:1px solid var(--color-border); display:flex; justify-content:flex-end; gap:8px; }

.loading-state,.error-state { padding:40px; text-align:center; color:var(--color-text-muted); }
.error-state { color:var(--color-danger); }
</style>
