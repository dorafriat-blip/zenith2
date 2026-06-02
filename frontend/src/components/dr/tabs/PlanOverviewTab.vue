<template>
  <div class="overview-tab">

    <!-- Live Task Log (always visible — shows latest execution) -->
    <TaskLogTable :plan-id="plan.id" />

    <!-- Top metrics row -->
    <div class="metric-row">
      <div class="card metric-tile">
        <div class="mt-label">Workloads</div>
        <div class="mt-value">{{ plan.workload_count }}</div>
        <div class="mt-sub">{{ resolvedCount }} resolved, {{ missingCount }} missing</div>
      </div>
      <div class="card metric-tile">
        <div class="mt-label">Stages / Steps</div>
        <div class="mt-value">{{ plan.stage_count }} / {{ totalSteps }}</div>
        <div class="mt-sub">avg {{ avgStepsPerStage }} per stage</div>
      </div>
      <div class="card metric-tile">
        <div class="mt-label">Est runtime</div>
        <div class="mt-value">{{ formatDuration(plan.estimated_duration_seconds) }}</div>
        <div class="mt-sub">based on {{ totalSteps }} step{{ totalSteps === 1 ? '' : 's' }}</div>
      </div>
      <div class="card metric-tile score-tile">
        <div class="mt-label">Avg recoverability</div>
        <div class="mt-value" :style="{ color: scoreColor }">{{ avgScore }}/100</div>
        <div class="score-bar">
          <div class="score-fill" :style="{ width: avgScore + '%', background: scoreColor }"></div>
        </div>
      </div>
    </div>

    <!-- Metadata grid -->
    <div class="card meta-card">
      <h3 class="section-title">Plan metadata</h3>
      <dl class="kv-grid">
        <div><dt>Plan ID</dt><dd class="mono">{{ plan.id }}</dd></div>
        <div><dt>Mode</dt><dd>{{ plan.is_dynamic ? 'Dynamic (rediscover on execute)' : 'Fixed workload set' }}</dd></div>
        <div><dt>Recovery anchor</dt><dd>{{ plan.desired_timestamp ? new Date(plan.desired_timestamp).toLocaleString() : '—' }}</dd></div>
        <div><dt>Status</dt><dd><span class="status-pill" :class="`status-${plan.status}`">{{ plan.status }}</span></dd></div>
        <div><dt>Created</dt><dd>{{ new Date(plan.created_at).toLocaleString() }}</dd></div>
        <div><dt>Updated</dt><dd>{{ new Date(plan.updated_at).toLocaleString() }}</dd></div>
        <div><dt>Last executed</dt><dd>{{ plan.last_executed_at ? new Date(plan.last_executed_at).toLocaleString() : 'Never' }}</dd></div>
      </dl>
    </div>

    <!-- Tag rule (if dynamic) -->
    <div v-if="plan.is_dynamic && ruleObj" class="card rule-card">
      <h3 class="section-title">Dynamic tag rule</h3>
      <div class="rule-body">
        <div v-if="ruleObj.include_tags?.length" class="rule-row">
          <span class="rule-label rule-include">Include</span>
          <div class="chips"><span v-for="t in ruleObj.include_tags" :key="t" class="chip chip-include">{{ t }}</span></div>
        </div>
        <div v-if="ruleObj.exclude_tags?.length" class="rule-row">
          <span class="rule-label rule-exclude">Exclude</span>
          <div class="chips"><span v-for="t in ruleObj.exclude_tags" :key="t" class="chip chip-exclude">{{ t }}</span></div>
        </div>
        <div v-if="ruleObj.entity_types?.length" class="rule-row">
          <span class="rule-label">Types</span>
          <div class="chips"><span v-for="t in ruleObj.entity_types" :key="t" class="chip chip-type">{{ t }}</span></div>
        </div>
        <div class="rule-row">
          <span class="rule-label">Mode</span>
          <span class="chip">match {{ ruleObj.match_mode || 'all' }}</span>
        </div>
      </div>
    </div>

    <!-- Pre/post scripts -->
    <div v-if="plan.pre_scripts.length || plan.post_scripts.length" class="card scripts-card">
      <h3 class="section-title">Pre / Post scripts</h3>
      <div class="scripts-row">
        <div class="script-col">
          <div class="sc-title">Pre-execution ({{ plan.pre_scripts.length }})</div>
          <div v-for="(s, i) in plan.pre_scripts" :key="`pre-${i}`" class="script-entry">
            <span class="se-name">{{ s.name || 'unnamed' }}</span>
            <code class="se-cmd">{{ s.command || '—' }}</code>
          </div>
          <div v-if="!plan.pre_scripts.length" class="muted">none</div>
        </div>
        <div class="script-col">
          <div class="sc-title">Post-execution ({{ plan.post_scripts.length }})</div>
          <div v-for="(s, i) in plan.post_scripts" :key="`post-${i}`" class="script-entry">
            <span class="se-name">{{ s.name || 'unnamed' }}</span>
            <code class="se-cmd">{{ s.command || '—' }}</code>
          </div>
          <div v-if="!plan.post_scripts.length" class="muted">none</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import TaskLogTable from '@/components/dr/TaskLogTable.vue'
import type { FailoverPlan } from '@/api/client'

const props = defineProps<{ plan: FailoverPlan }>()

const resolvedCount = computed(() =>
  props.plan.resolved_workloads.filter((w: any) => w.status === 'resolved').length)
const missingCount = computed(() =>
  props.plan.resolved_workloads.filter((w: any) => w.status === 'missing').length)

const totalSteps = computed(() =>
  props.plan.stages.reduce((s: number, st: any) => s + (st.steps?.length || 0), 0))
const avgStepsPerStage = computed(() =>
  props.plan.stage_count ? (totalSteps.value / props.plan.stage_count).toFixed(1) : '0')

const avgScore = computed(() => {
  const ws = props.plan.resolved_workloads
  if (!ws.length) return 0
  // resolved_workloads do not store scores; approximate from status/consistency
  let sum = 0
  for (const w of ws) {
    if (w.status === 'missing' || w.status === 'skipped') continue
    let s = 100
    const c = w.recovery_point?.consistency
    if (c === 'crash') s -= 20
    else if (c === 'unknown') s -= 30
    const d = w.recovery_point?.delta_seconds || 0
    if (d > 14400) s -= 30
    else if (d > 3600) s -= 15
    sum += Math.max(0, s)
  }
  return Math.round(sum / ws.length)
})

const scoreColor = computed(() => {
  const s = avgScore.value
  if (s >= 80) return 'var(--color-success)'
  if (s >= 50) return 'var(--color-warning)'
  return 'var(--color-danger)'
})

const ruleObj = computed<any>(() => {
  const tf = props.plan.tag_filters
  if (!tf) return null
  if (Array.isArray(tf)) return tf[0] || null
  return tf
})

function formatDuration(sec: number | null): string {
  if (!sec) return '—'
  if (sec < 60) return `${sec}s`
  if (sec < 3600) return `${Math.round(sec / 60)} min`
  const h = Math.floor(sec / 3600)
  const m = Math.round((sec % 3600) / 60)
  return m ? `${h}h ${m}m` : `${h}h`
}
</script>

<style scoped>
.overview-tab { display:flex; flex-direction:column; gap:14px; }
.metric-row { display:grid; grid-template-columns:repeat(auto-fit, minmax(180px, 1fr)); gap:12px; }
.metric-tile { padding:14px; display:flex; flex-direction:column; gap:4px; }
.mt-label { font-size:11px; color:var(--color-text-muted); text-transform:uppercase; letter-spacing:0.04em; }
.mt-value { font-size:22px; font-weight:700; color:var(--color-text); line-height:1.1; }
.mt-sub { font-size:11px; color:var(--color-text-muted); }
.score-tile .mt-value { transition:color 0.3s; }
.score-bar { margin-top:4px; height:5px; background:var(--color-surface-2); border-radius:3px; overflow:hidden; }
.score-fill { height:100%; transition:width 0.3s, background 0.3s; }

.section-title { margin:0 0 12px; font-size:14px; font-weight:600; color:var(--color-text); }
.meta-card,.rule-card,.scripts-card { padding:16px 18px; }

.kv-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:10px 18px; margin:0; }
.kv-grid div { display:flex; flex-direction:column; gap:2px; }
.kv-grid dt { font-size:11px; color:var(--color-text-muted); text-transform:uppercase; letter-spacing:0.04em; }
.kv-grid dd { margin:0; font-size:13px; font-weight:500; color:var(--color-text); }
.mono { font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:11px; }

.status-pill { padding:2px 8px; border-radius:9px; font-size:11px; font-weight:600; text-transform:capitalize; }
.status-draft { background:#f1f3f5; color:#6c757d; }
.status-ready { background:var(--color-success-bg); color:var(--color-success); }
.status-executing { background:#eef2ff; color:#4f6ef5; }
.status-completed { background:var(--color-success-bg); color:var(--color-success); }
.status-failed { background:var(--color-danger-bg); color:var(--color-danger); }

.rule-body { display:flex; flex-direction:column; gap:8px; padding:10px; background:var(--color-surface-2); border-radius:6px; }
.rule-row { display:flex; align-items:flex-start; gap:8px; font-size:12px; }
.rule-label { min-width:60px; font-weight:600; color:var(--color-text-muted); text-transform:uppercase; font-size:10px; padding-top:2px; }
.rule-include { color:var(--color-success); }
.rule-exclude { color:var(--color-danger); }
.chips { display:flex; flex-wrap:wrap; gap:4px; }
.chip { padding:2px 8px; border-radius:9px; font-size:11px; background:var(--color-surface); border:1px solid var(--color-border); }
.chip-include { background:var(--color-success-bg); color:var(--color-success); border-color:transparent; }
.chip-exclude { background:var(--color-danger-bg); color:var(--color-danger); border-color:transparent; }
.chip-type    { background:#eef2ff; color:#4f6ef5; border-color:transparent; }

.scripts-row { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.script-col { display:flex; flex-direction:column; gap:6px; }
.sc-title { font-size:11px; font-weight:700; text-transform:uppercase; color:var(--color-text-muted); letter-spacing:0.04em; }
.script-entry { display:flex; flex-direction:column; gap:2px; padding:6px 8px; background:var(--color-surface-2); border-radius:4px; }
.se-name { font-size:12px; font-weight:600; }
.se-cmd { font-size:11px; color:var(--color-text-muted); font-family:ui-monospace, SFMono-Regular, Menlo, monospace; }
.muted { color:var(--color-text-muted); font-size:12px; padding:6px 0; }
</style>
