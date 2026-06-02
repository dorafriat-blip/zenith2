<template>
  <AppLayout>
    <div class="plans-page">

      <!-- Header -->
      <div class="page-header">
        <div>
          <h1 class="page-title">Failover Plans</h1>
          <p class="page-sub">Intelligent recovery orchestration · {{ store.totalPlans }} plan{{ store.totalPlans === 1 ? '' : 's' }}</p>
        </div>
        <div class="header-actions">
          <button class="btn btn-secondary" @click="loadAll">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
          <router-link to="/dr/filters" class="btn btn-secondary">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M2 3h12l-4.5 6v4l-3-1.5V9L2 3z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>
            Saved Filters
          </router-link>
          <router-link to="/dr/plans/new" class="btn btn-primary">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            New Failover Plan
          </router-link>
        </div>
      </div>

      <!-- Stats -->
      <div class="stats-grid">
        <StatCard label="Total Plans"   :value="store.totalPlans"    color="info" :icon="ICONS.total" />
        <StatCard label="Ready"         :value="store.readyCount"    color="success" :icon="ICONS.ready" />
        <StatCard label="Draft"         :value="store.draftCount"    color="muted"  :icon="ICONS.draft" />
        <StatCard label="Executing"     :value="store.executingCount" color="primary" :icon="ICONS.running" />
        <StatCard label="Failed"        :value="store.failedCount"   color="danger" :icon="ICONS.failed" />
      </div>

      <!-- Filters bar -->
      <div class="filter-bar card">
        <input v-model="search" placeholder="Search plans by name or description…" class="search-input" />
        <div class="filter-chips">
          <button
            v-for="s in STATUSES" :key="s.value"
            class="chip"
            :class="{ 'chip-active': activeStatus === s.value }"
            @click="activeStatus = activeStatus === s.value ? '' : s.value"
          >
            <span class="chip-dot" :style="{ background: s.color }"></span>
            {{ s.label }}
            <span class="chip-count">{{ countByStatus(s.value) }}</span>
          </button>
        </div>
      </div>

      <!-- Empty state -->
      <div v-if="!store.loading && !visiblePlans.length" class="empty-state card">
        <svg viewBox="0 0 64 64" fill="none" class="empty-icon">
          <path d="M32 8l24 10v17c0 13-10 22-24 25-14-3-24-12-24-25V18l24-10z" stroke="var(--color-text-muted)" stroke-width="2" stroke-linejoin="round"/>
          <path d="M22 32l8 8 14-14" stroke="var(--color-text-muted)" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <h3>No failover plans yet</h3>
        <p>Build your first plan with the guided wizard — discover workloads by tag, pick a recovery point, approve.</p>
        <router-link to="/dr/plans/new" class="btn btn-primary">Create your first plan</router-link>
      </div>

      <!-- Plans table -->
      <div v-else class="plans-card card">
        <table class="plans-table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Status</th>
              <th>Workloads</th>
              <th>Stages</th>
              <th>Mode</th>
              <th>Last Executed</th>
              <th>Created</th>
              <th class="th-actions">Actions</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in visiblePlans" :key="p.id" @click="$router.push(`/dr/plans/${p.id}`)">
              <td>
                <div class="plan-name-cell">
                  <div class="plan-name">{{ p.name }}</div>
                  <div v-if="p.description" class="plan-desc">{{ p.description }}</div>
                </div>
              </td>
              <td>
                <span class="status-pill" :class="`status-${p.status}`">
                  <span class="status-dot"></span>
                  {{ p.status }}
                </span>
              </td>
              <td class="num">{{ p.workload_count }}</td>
              <td class="num">{{ p.stage_count }}</td>
              <td>
                <span class="mode-chip" :class="{ 'mode-dynamic': p.is_dynamic }">
                  {{ p.is_dynamic ? 'Dynamic' : 'Fixed' }}
                </span>
              </td>
              <td class="muted-cell">{{ relTime(p.last_executed_at) }}</td>
              <td class="muted-cell">{{ relTime(p.created_at) }}</td>
              <td class="actions-cell" @click.stop>
                <button
                  class="action-btn action-run"
                  :disabled="p.status === 'executing' || !p.stage_count"
                  :title="!p.stage_count ? 'Plan has no stages — complete wizard' : 'Execute plan'"
                  @click="openRun(p)"
                >
                  <svg viewBox="0 0 16 16" fill="none"><path d="M4 3l9 5-9 5V3z" fill="currentColor"/></svg>
                  Run
                </button>
                <button
                  class="action-btn action-dry"
                  :disabled="p.status === 'executing' || !p.stage_count"
                  title="Dry run (simulate without executing)"
                  @click="runDry(p)"
                >
                  <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.3"/><path d="M8 5v3l2 2" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
                  Dry-run
                </button>
                <button
                  v-if="p.status === 'executing'"
                  class="action-btn action-abort"
                  title="Abort current execution"
                  @click="abortPlan(p)"
                >
                  <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.4"/><path d="M5 5l6 6M11 5l-6 6" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/></svg>
                  Abort
                </button>
                <button class="action-btn action-delete" title="Delete plan" @click="confirmDelete(p)">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M4 4h8M6 4V3a1 1 0 011-1h2a1 1 0 011 1v1M5 4l1 9a1 1 0 001 1h2a1 1 0 001-1l1-9" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Run confirm modal -->
      <div v-if="runTarget" class="modal-backdrop" @click.self="runTarget = null">
        <div class="modal-card card">
          <div class="modal-head">
            <h3>Execute Failover Plan</h3>
          </div>
          <div class="modal-body">
            <p class="modal-text"><strong>{{ runTarget.name }}</strong></p>
            <p class="modal-warn">
              This will execute {{ runTarget.workload_count }} workload step{{ runTarget.workload_count === 1 ? '' : 's' }}
              across {{ runTarget.stage_count }} stage{{ runTarget.stage_count === 1 ? '' : 's' }}.
              Storage activation, VM power transitions, and SnapMirror breaks are <strong>not</strong> reversible
              without a rollback policy.
            </p>
            <label class="check-row">
              <input type="checkbox" v-model="runForm.is_dry_run" />
              Dry-run mode — simulate without invoking adapters
            </label>
            <label class="ts-row">
              <span>Anchor recovery to:</span>
              <input type="datetime-local" v-model="runForm.ts" />
            </label>
            <p v-if="runError" class="error-msg">{{ runError }}</p>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" @click="runTarget = null" :disabled="running">Cancel</button>
            <button class="btn btn-primary" @click="submitRun" :disabled="running">
              {{ running ? 'Starting…' : runForm.is_dry_run ? 'Start Dry Run' : 'Execute Plan' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Delete confirm -->
      <div v-if="deleteTarget" class="modal-backdrop" @click.self="deleteTarget = null">
        <div class="modal-card card modal-small">
          <div class="modal-head"><h3>Delete plan?</h3></div>
          <div class="modal-body">
            <p>Permanently delete <strong>{{ deleteTarget.name }}</strong>? Execution history will also be removed.</p>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" @click="deleteTarget = null">Cancel</button>
            <button class="btn btn-danger" @click="submitDelete">Delete</button>
          </div>
        </div>
      </div>

    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '@/components/shared/AppLayout.vue'
import StatCard from '@/components/dr/StatCard.vue'
import { useDrStore } from '@/stores/dr'
import { drApi, type FailoverPlan } from '@/api/client'

const store = useDrStore()
const router = useRouter()

const search = ref('')
const activeStatus = ref('')

const runTarget = ref<FailoverPlan | null>(null)
const deleteTarget = ref<FailoverPlan | null>(null)
const runForm = ref({ is_dry_run: false, ts: '' })
const running = ref(false)
const runError = ref<string | null>(null)

async function abortPlan(p: FailoverPlan) {
  if (!window.confirm(`Abort execution of "${p.name}"?`)) return
  try {
    const { data } = await drApi.listExecutions(p.id)
    const active = data.find((e: any) => ['pending', 'running', 'rolling_back'].includes(e.status))
    if (active) {
      await drApi.cancelExecution(active.id)
    } else {
      // Plan stuck without an active execution — force-clear at plan level
      await drApi.forceAbortPlan(p.id)
    }
    await store.fetchPlans()
  } catch (e: any) {
    alert(e?.response?.data?.detail || 'Abort failed')
  }
}

const STATUSES = [
  { value: 'draft',     label: 'Draft',     color: '#9aa6b2' },
  { value: 'ready',     label: 'Ready',     color: '#2bb673' },
  { value: 'executing', label: 'Executing', color: '#4f6ef5' },
  { value: 'completed', label: 'Completed', color: '#2bb673' },
  { value: 'failed',    label: 'Failed',    color: '#e2231a' },
]

const ICONS = {
  total:   '<path d="M3 4h14M3 10h14M3 16h14" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
  ready:   '<path d="M5 10l4 4 6-6" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>',
  draft:   '<rect x="4" y="4" width="12" height="12" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M7 8h6M7 11h4" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/>',
  running: '<circle cx="10" cy="10" r="3" stroke="currentColor" stroke-width="1.5"/><path d="M10 3v2M10 15v2M3 10h2M15 10h2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
  failed:  '<circle cx="10" cy="10" r="7" stroke="currentColor" stroke-width="1.5"/><path d="M10 7v4M10 12.5v.5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/>',
}

const visiblePlans = computed(() => {
  let list = store.plans
  if (activeStatus.value) list = list.filter((p) => p.status === activeStatus.value)
  if (search.value.trim()) {
    const q = search.value.toLowerCase()
    list = list.filter(
      (p) => p.name.toLowerCase().includes(q) || (p.description || '').toLowerCase().includes(q),
    )
  }
  return list
})

function countByStatus(s: string) {
  return store.plans.filter((p) => p.status === s).length
}

function relTime(ts: string | null): string {
  if (!ts) return '—'
  const ms = Date.now() - new Date(ts).getTime()
  if (ms < 60_000) return 'just now'
  if (ms < 3_600_000) return `${Math.floor(ms / 60_000)}m ago`
  if (ms < 86_400_000) return `${Math.floor(ms / 3_600_000)}h ago`
  if (ms < 604_800_000) return `${Math.floor(ms / 86_400_000)}d ago`
  return new Date(ts).toLocaleDateString()
}

async function loadAll() {
  await store.fetchPlans()
}

function openRun(p: FailoverPlan) {
  runTarget.value = p
  runForm.value = {
    is_dry_run: false,
    ts: (p.desired_timestamp || new Date().toISOString()).slice(0, 16),
  }
  runError.value = null
}

async function runDry(p: FailoverPlan) {
  runTarget.value = p
  runForm.value = {
    is_dry_run: true,
    ts: (p.desired_timestamp || new Date().toISOString()).slice(0, 16),
  }
}

async function submitRun() {
  if (!runTarget.value) return
  running.value = true
  runError.value = null
  try {
    const tsIso = runForm.value.ts ? new Date(runForm.value.ts).toISOString() : undefined
    const { data } = await drApi.executePlan(runTarget.value.id, {
      is_dry_run: runForm.value.is_dry_run,
      desired_timestamp: tsIso,
    })
    router.push(`/dr/plans/${runTarget.value.id}?exec=${data.id}`)
  } catch (e: any) {
    runError.value = e?.response?.data?.detail || e?.message || 'Execution failed'
  } finally {
    running.value = false
  }
}

function confirmDelete(p: FailoverPlan) { deleteTarget.value = p }
async function submitDelete() {
  if (!deleteTarget.value) return
  try {
    await store.deletePlan(deleteTarget.value.id)
  } finally {
    deleteTarget.value = null
  }
}

onMounted(loadAll)
</script>

<style scoped>
.plans-page { display:flex; flex-direction:column; gap:18px; }

.page-header { display:flex; justify-content:space-between; align-items:flex-start; gap:16px; }
.page-title { font-size:22px; font-weight:700; color:var(--color-text); margin:0; }
.page-sub { font-size:12px; color:var(--color-text-muted); margin:2px 0 0; }
.header-actions { display:flex; gap:8px; }
.btn-icon { width:14px; height:14px; }

.stats-grid { display:grid; grid-template-columns:repeat(5, 1fr); gap:12px; }

.filter-bar { display:flex; align-items:center; gap:12px; padding:10px 14px; }
.search-input { flex:1; max-width:360px; padding:7px 10px; border:1px solid var(--color-border); border-radius:6px; background:var(--color-bg); color:var(--color-text); font-size:13px; }
.search-input:focus { outline:none; border-color:#049fd4; }
.filter-chips { display:flex; gap:6px; flex-wrap:wrap; }
.chip { display:flex; align-items:center; gap:6px; padding:4px 10px; border:1px solid var(--color-border); background:var(--color-surface); border-radius:14px; font-size:12px; color:var(--color-text-muted); cursor:pointer; transition:all 0.12s; }
.chip:hover { color:var(--color-text); border-color:var(--color-text-light); }
.chip-active { background:var(--color-info-bg); border-color:var(--color-info); color:var(--color-info); }
.chip-dot { width:7px; height:7px; border-radius:50%; }
.chip-count { background:rgba(0,0,0,0.06); padding:0 6px; border-radius:8px; font-weight:600; }

.empty-state { padding:48px 24px; text-align:center; display:flex; flex-direction:column; align-items:center; gap:10px; }
.empty-icon { width:64px; height:64px; margin-bottom:6px; }
.empty-state h3 { font-size:16px; margin:0; color:var(--color-text); }
.empty-state p { font-size:13px; color:var(--color-text-muted); margin:0 0 12px; max-width:420px; }

.plans-card { padding:0; overflow:hidden; }
.plans-table { width:100%; border-collapse:collapse; }
.plans-table th { text-align:left; padding:10px 14px; font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); background:var(--color-surface-2); border-bottom:1px solid var(--color-border); }
.plans-table th.th-actions { text-align:right; }
.plans-table td { padding:12px 14px; font-size:13px; border-bottom:1px solid var(--color-border); color:var(--color-text); vertical-align:middle; }
.plans-table tbody tr { cursor:pointer; transition:background 0.1s; }
.plans-table tbody tr:hover { background:var(--color-surface-2); }
.plan-name-cell { display:flex; flex-direction:column; gap:2px; }
.plan-name { font-weight:600; }
.plan-desc { font-size:12px; color:var(--color-text-muted); }
.num { font-variant-numeric:tabular-nums; font-weight:600; }
.muted-cell { color:var(--color-text-muted); font-size:12px; }

.status-pill { display:inline-flex; align-items:center; gap:5px; padding:3px 9px; border-radius:11px; font-size:11px; font-weight:600; text-transform:capitalize; }
.status-pill .status-dot { width:6px; height:6px; border-radius:50%; background:currentColor; }
.status-draft     { background:#f1f3f5; color:#6c757d; }
.status-ready     { background:var(--color-success-bg); color:var(--color-success); }
.status-executing { background:#eef2ff; color:#4f6ef5; }
.status-completed { background:var(--color-success-bg); color:var(--color-success); }
.status-failed    { background:var(--color-danger-bg); color:var(--color-danger); }

.mode-chip { padding:2px 8px; border-radius:10px; font-size:11px; background:var(--color-surface-2); color:var(--color-text-muted); border:1px solid var(--color-border); }
.mode-dynamic { background:#fff5e6; color:#c66400; border-color:#ffd7a8; }

.actions-cell { text-align:right; white-space:nowrap; }
.action-btn { display:inline-flex; align-items:center; gap:4px; padding:4px 10px; border-radius:5px; border:1px solid var(--color-border); background:var(--color-surface); color:var(--color-text); font-size:12px; cursor:pointer; margin-left:5px; transition:all 0.1s; }
.action-btn svg { width:12px; height:12px; }
.action-btn:hover:not(:disabled) { background:var(--color-surface-2); }
.action-btn:disabled { opacity:0.45; cursor:not-allowed; }
.action-run { color:#fff; background:#049fd4; border-color:#049fd4; }
.action-run:hover:not(:disabled) { background:#0388b6 !important; }
.action-dry { color:var(--color-text-muted); }
.action-delete { color:var(--color-danger); border-color:transparent; padding:4px 7px; }
.action-abort { color:#b91c1c; background:#fef2f2; border-color:#fca5a5; }
.action-abort:hover { background:#fee2e2 !important; }
.action-delete:hover:not(:disabled) { background:var(--color-danger-bg); }

.modal-backdrop { position:fixed; inset:0; background:rgba(20,28,38,0.5); z-index:200; display:flex; align-items:center; justify-content:center; padding:24px; }
.modal-card { width:100%; max-width:520px; max-height:90vh; overflow-y:auto; }
.modal-small { max-width:380px; }
.modal-head { padding:14px 18px; border-bottom:1px solid var(--color-border); }
.modal-head h3 { margin:0; font-size:15px; }
.modal-body { padding:18px; display:flex; flex-direction:column; gap:12px; }
.modal-text { margin:0; font-size:14px; }
.modal-warn { margin:0; font-size:12px; color:var(--color-text-muted); background:var(--color-warning-bg); padding:8px 10px; border-radius:6px; border-left:3px solid var(--color-warning); }
.check-row { display:flex; align-items:center; gap:8px; font-size:13px; cursor:pointer; }
.ts-row { display:flex; flex-direction:column; gap:4px; font-size:12px; color:var(--color-text-muted); }
.ts-row input { padding:5px 8px; border:1px solid var(--color-border); border-radius:4px; background:var(--color-bg); color:var(--color-text); font-size:13px; }
.error-msg { font-size:12px; color:var(--color-danger); background:var(--color-danger-bg); padding:6px 10px; border-radius:4px; margin:0; }
.modal-foot { padding:12px 18px; border-top:1px solid var(--color-border); display:flex; justify-content:flex-end; gap:8px; }
.btn-danger { background:var(--color-danger); color:#fff; border:none; }
.btn-danger:hover { background:#c41e15; }
</style>
