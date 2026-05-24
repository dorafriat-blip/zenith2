<template>
  <div class="stages-tab">
    <div v-if="!plan.stages.length" class="card empty">
      No execution stages on this plan.
    </div>
    <div v-else class="card stages-card">
      <div class="stage-head">
        <h3>Execution sequence</h3>
        <div class="head-meta">{{ totalSteps }} step{{ totalSteps === 1 ? '' : 's' }} · {{ plan.stages.length }} stage{{ plan.stages.length === 1 ? '' : 's' }}</div>
      </div>

      <div class="stage-timeline">
        <div v-for="stage in plan.stages" :key="stage.stage" class="stage-block">
          <div class="stage-marker">
            <div class="stage-num">{{ stage.stage }}</div>
            <div class="stage-line"></div>
          </div>
          <div class="stage-body">
            <div class="stage-head-row">
              <span class="stage-name">{{ stage.name }}</span>
              <span class="step-count">{{ stage.steps.length }} step{{ stage.steps.length === 1 ? '' : 's' }}</span>
            </div>
            <div class="step-list">
              <div v-for="(step, i) in stage.steps" :key="i" class="step-row">
                <span class="step-type" :class="stepClass(step.type)">{{ shortType(step.type) }}</span>
                <div class="step-info">
                  <div class="step-name">{{ step.name }}</div>
                  <div v-if="step.params" class="step-meta">
                    <span v-if="step.adapter_id" class="meta-chip">adapter {{ step.adapter_id.slice(0, 8) }}…</span>
                    <span v-if="step.max_retries" class="meta-chip">retry × {{ step.max_retries }}</span>
                    <span v-if="step.rollback_type" class="meta-chip rollback">↺ {{ step.rollback_type }}</span>
                    <span v-if="step.continue_on_failure" class="meta-chip warn">continue on failure</span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { FailoverPlan } from '@/api/client'

const props = defineProps<{ plan: FailoverPlan }>()

const totalSteps = computed(() =>
  props.plan.stages.reduce((s: number, st: any) => s + (st.steps?.length || 0), 0))

function shortType(t: string): string {
  return t.split('.').slice(-1)[0].replace(/_/g, ' ')
}
function stepClass(t: string): string {
  if (t.startsWith('storage')) return 'st-storage'
  if (t.startsWith('vm') || t.startsWith('backup')) return 'st-vm'
  if (t.startsWith('host')) return 'st-host'
  if (t.startsWith('run_script')) return 'st-script'
  return ''
}
</script>

<style scoped>
.stages-tab { display:flex; flex-direction:column; gap:14px; }
.empty { padding:30px; text-align:center; color:var(--color-text-muted); }

.stages-card { padding:18px; }
.stage-head { display:flex; justify-content:space-between; align-items:baseline; margin-bottom:18px; }
.stage-head h3 { margin:0; font-size:14px; font-weight:600; }
.head-meta { font-size:12px; color:var(--color-text-muted); }

.stage-timeline { display:flex; flex-direction:column; gap:18px; }
.stage-block { display:flex; gap:14px; }
.stage-marker { display:flex; flex-direction:column; align-items:center; flex-shrink:0; }
.stage-num { width:32px; height:32px; border-radius:50%; background:#049fd4; color:#fff; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:14px; }
.stage-line { width:1px; flex:1; min-height:14px; background:var(--color-border); margin-top:4px; }
.stage-block:last-child .stage-line { display:none; }

.stage-body { flex:1; min-width:0; padding-bottom:8px; }
.stage-head-row { display:flex; align-items:baseline; gap:10px; margin-bottom:8px; }
.stage-name { font-size:14px; font-weight:700; }
.step-count { font-size:11px; color:var(--color-text-muted); }

.step-list { display:flex; flex-direction:column; gap:6px; }
.step-row { display:flex; align-items:flex-start; gap:10px; padding:8px 12px; background:var(--color-surface-2); border-radius:5px; }
.step-type { padding:1px 7px; border-radius:9px; font-size:10px; font-weight:600; text-transform:uppercase; background:var(--color-surface); color:var(--color-text-muted); border:1px solid var(--color-border); flex-shrink:0; margin-top:1px; }
.st-storage { background:#fff5e6; color:#c66400; border-color:transparent; }
.st-vm      { background:var(--color-info-bg); color:var(--color-info); border-color:transparent; }
.st-host    { background:#f0eafc; color:#7e3ff2; border-color:transparent; }
.st-script  { background:#eafff0; color:#1d8a4a; border-color:transparent; }
.step-info { flex:1; min-width:0; }
.step-name { font-size:13px; font-weight:600; }
.step-meta { display:flex; gap:5px; margin-top:3px; flex-wrap:wrap; }
.meta-chip { font-size:10px; padding:1px 6px; background:var(--color-surface); border:1px solid var(--color-border); border-radius:8px; color:var(--color-text-muted); }
.meta-chip.rollback { color:#7e3ff2; border-color:#dac9fb; }
.meta-chip.warn     { color:var(--color-warning); border-color:rgba(0,0,0,0.05); background:var(--color-warning-bg); }
</style>
