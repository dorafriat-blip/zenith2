<template>
  <div class="workloads-tab">
    <div v-if="!plan.resolved_workloads.length" class="card empty">
      No resolved workloads on this plan.
    </div>
    <div v-else class="card table-card">
      <div class="filter-row">
        <input v-model="search" class="search" placeholder="Search by name or type…" />
        <span class="count-meta">{{ visible.length }} of {{ plan.resolved_workloads.length }}</span>
      </div>
      <table class="wl-table">
        <thead>
          <tr>
            <th>Workload</th>
            <th>Type</th>
            <th>Stage</th>
            <th>Recovery point</th>
            <th>Consistency</th>
            <th>Source</th>
            <th>Status</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="w in visible" :key="w.entity_id">
            <td>
              <div class="wl-name">{{ w.entity_name }}</div>
              <div class="wl-id mono">{{ w.entity_id.slice(0, 8) }}…</div>
            </td>
            <td><span class="type-chip">{{ humanize(w.entity_type) }}</span></td>
            <td class="num">{{ w.stage }}</td>
            <td>
              <span v-if="w.recovery_point?.timestamp" class="ts-cell">
                {{ formatTs(w.recovery_point.timestamp) }}
              </span>
              <span v-else class="muted">—</span>
            </td>
            <td>
              <span v-if="w.recovery_point?.consistency" class="con-pill" :class="`con-${w.recovery_point.consistency}`">
                {{ w.recovery_point.consistency }}
              </span>
              <span v-else class="muted">—</span>
            </td>
            <td>
              <span v-if="w.recovery_point?.source" class="src-chip">{{ humanize(w.recovery_point.source) }}</span>
              <span v-else class="muted">—</span>
            </td>
            <td>
              <span class="status-pill" :class="`row-${w.status}`">{{ w.status }}</span>
              <div v-if="w.overridden" class="override-mark">override</div>
              <div v-if="w.warnings?.length" class="warn-mark" :title="w.warnings.join(' · ')">{{ w.warnings.length }} warning{{ w.warnings.length === 1 ? '' : 's' }}</div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import type { FailoverPlan } from '@/api/client'

const props = defineProps<{ plan: FailoverPlan }>()
const search = ref('')

const visible = computed(() => {
  const q = search.value.trim().toLowerCase()
  if (!q) return props.plan.resolved_workloads
  return props.plan.resolved_workloads.filter((w: any) =>
    w.entity_name.toLowerCase().includes(q) || w.entity_type.toLowerCase().includes(q),
  )
})

function humanize(t: string): string { return t.replace(/_/g, ' ') }

function formatTs(ts: string): string {
  return new Date(ts).toLocaleString(undefined, {
    month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
  })
}
</script>

<style scoped>
.workloads-tab { display:flex; flex-direction:column; gap:14px; }
.empty { padding:30px; text-align:center; color:var(--color-text-muted); }
.table-card { padding:0; overflow:hidden; }
.filter-row { display:flex; align-items:center; justify-content:space-between; padding:10px 14px; border-bottom:1px solid var(--color-border); }
.search { padding:6px 10px; border:1px solid var(--color-border); border-radius:5px; background:var(--color-bg); color:var(--color-text); font-size:12px; min-width:260px; }
.count-meta { font-size:11px; color:var(--color-text-muted); }

.wl-table { width:100%; border-collapse:collapse; font-size:13px; }
.wl-table th { text-align:left; padding:8px 12px; background:var(--color-surface-2); font-size:10px; text-transform:uppercase; color:var(--color-text-muted); font-weight:600; letter-spacing:0.04em; }
.wl-table td { padding:10px 12px; border-top:1px solid var(--color-border); vertical-align:middle; }
.wl-name { font-weight:600; }
.wl-id { font-size:10px; color:var(--color-text-muted); }
.mono { font-family:ui-monospace, SFMono-Regular, Menlo, monospace; }
.num { font-variant-numeric:tabular-nums; }
.muted { color:var(--color-text-muted); }
.ts-cell { font-variant-numeric:tabular-nums; }

.type-chip { padding:2px 8px; background:var(--color-surface-2); border-radius:9px; font-size:11px; color:var(--color-text-muted); text-transform:capitalize; }
.con-pill { padding:1px 7px; border-radius:9px; font-size:10px; font-weight:600; text-transform:uppercase; }
.con-application { background:var(--color-success-bg); color:var(--color-success); }
.con-crash       { background:var(--color-warning-bg); color:var(--color-warning); }
.con-unknown     { background:var(--color-surface-2);  color:var(--color-text-muted); }
.src-chip { padding:1px 7px; background:#eef2ff; color:#4f6ef5; border-radius:9px; font-size:10px; text-transform:capitalize; }

.status-pill { padding:1px 7px; border-radius:9px; font-size:10px; font-weight:600; text-transform:capitalize; }
.row-resolved { background:var(--color-success-bg); color:var(--color-success); }
.row-missing  { background:var(--color-danger-bg);  color:var(--color-danger); }
.row-skipped  { background:var(--color-surface-2);  color:var(--color-text-muted); }
.row-pending  { background:var(--color-warning-bg); color:var(--color-warning); }
.override-mark { font-size:9px; color:#c66400; margin-top:2px; }
.warn-mark { font-size:9px; color:var(--color-warning); margin-top:2px; cursor:help; }
</style>
