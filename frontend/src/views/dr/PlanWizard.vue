<template>
  <AppLayout>
    <div class="wizard-page">

      <!-- Header -->
      <div class="page-header">
        <div>
          <router-link to="/dr/plans" class="back-link">← All plans</router-link>
          <h1 class="page-title">New Failover Plan</h1>
          <p class="page-sub">Guided wizard · discover → anchor → preview → approve</p>
        </div>
        <div class="refresh-state">
          <button class="btn btn-secondary" :disabled="refreshing" @click="refreshSources">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
            {{ refreshing ? 'Refreshing inventory…' : 'Refresh inventory' }}
          </button>
          <div v-if="lastRefresh" class="refresh-meta">Last refresh: {{ lastRefresh }}</div>
        </div>
      </div>

      <!-- Stepper -->
      <div class="stepper card">
        <div
          v-for="(s, idx) in STEPS"
          :key="s.key"
          class="step"
          :class="{
            'step-active': currentStep === idx,
            'step-done':   currentStep > idx,
            'step-locked': idx > furthestStep,
          }"
          @click="jumpTo(idx)"
        >
          <div class="step-num">
            <svg v-if="currentStep > idx" viewBox="0 0 16 16" fill="none"><path d="M4 8l3 3 5-6" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <span v-else>{{ idx + 1 }}</span>
          </div>
          <div class="step-body">
            <div class="step-name">{{ s.label }}</div>
            <div class="step-sub">{{ s.sub }}</div>
          </div>
          <div v-if="idx < STEPS.length - 1" class="step-connector"></div>
        </div>
      </div>

      <!-- Step content -->
      <div class="step-content">
        <WizardStep1Workloads
          v-if="currentStep === 0"
          v-model:rule="state.rule"
          v-model:selectedIds="state.selectedIds"
          v-model:useDynamic="state.useDynamic"
          @next="goToStep(1)"
        />
        <WizardStep2Anchor
          v-else-if="currentStep === 1"
          v-model:timestamp="state.timestamp"
          :workload-count="state.selectedIds.length || previewSummary.total"
          :earliest-common="previewSummary.earliest_common"
          @back="goToStep(0)"
          @next="onAnchorNext"
        />
        <WizardStep3Preview
          v-else-if="currentStep === 2"
          :rule="state.rule"
          :workload-ids="state.useDynamic ? null : state.selectedIds"
          :timestamp="state.timestamp"
          v-model:overrides="state.overrides"
          v-model:summary="previewSummary"
          v-model:rows="previewRows"
          @back="goToStep(1)"
          @next="goToStep(3)"
        />
        <WizardStep4Approve
          v-else-if="currentStep === 3"
          v-model:name="state.name"
          v-model:description="state.description"
          v-model:preScripts="state.preScripts"
          v-model:postScripts="state.postScripts"
          :is-dynamic="state.useDynamic"
          :rule="state.rule"
          :workload-ids="state.useDynamic ? null : state.selectedIds"
          :timestamp="state.timestamp"
          :preview-rows="previewRows"
          @back="goToStep(2)"
          @created="onCreated"
        />
      </div>

    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '@/components/shared/AppLayout.vue'
import WizardStep1Workloads from '@/components/dr/wizard/WizardStep1Workloads.vue'
import WizardStep2Anchor from '@/components/dr/wizard/WizardStep2Anchor.vue'
import WizardStep3Preview from '@/components/dr/wizard/WizardStep3Preview.vue'
import WizardStep4Approve from '@/components/dr/wizard/WizardStep4Approve.vue'
import { drApi, type FilterRule, type PreviewRow } from '@/api/client'

const refreshing = ref(false)
const lastRefresh = ref<string | null>(null)

async function refreshSources() {
  refreshing.value = true
  try {
    await drApi.refreshSources()
    lastRefresh.value = new Date().toLocaleTimeString()
  } catch {
    /* ignore — adapter may be offline; cached data still usable */
  } finally {
    refreshing.value = false
  }
}

onMounted(() => { refreshSources() })

const router = useRouter()

const STEPS = [
  { key: 'workloads', label: 'Workloads', sub: 'Discover & select' },
  { key: 'anchor',    label: 'Recovery Anchor', sub: 'Pick timestamp / RPO' },
  { key: 'preview',   label: 'Recovery Preview', sub: 'Review consistency' },
  { key: 'approve',   label: 'Approve & Save',   sub: 'Compile plan' },
]

const currentStep = ref(0)
const furthestStep = ref(0)

const state = reactive<{
  rule: FilterRule
  selectedIds: string[]
  useDynamic: boolean
  timestamp: string
  overrides: Record<string, any>
  name: string
  description: string
  preScripts: any[]
  postScripts: any[]
}>({
  rule: { include_tags: [], exclude_tags: [], match_mode: 'all', entity_types: [], adapter_ids: [], name_query: '' },
  selectedIds: [],
  useDynamic: false,
  timestamp: defaultTimestamp(),
  overrides: {},
  name: '',
  description: '',
  preScripts: [],
  postScripts: [],
})

const previewSummary = ref<any>({
  total: 0, resolved: 0, missing: 0, skipped: 0, warnings: 0, score: 0, earliest_common: null,
})
const previewRows = ref<PreviewRow[]>([])

function defaultTimestamp(): string {
  // Default = now (rounded to minute) — LOCAL time components (datetime-local input expects local).
  const d = new Date()
  d.setSeconds(0, 0)
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

function goToStep(idx: number) {
  currentStep.value = idx
  if (idx > furthestStep.value) furthestStep.value = idx
}

function jumpTo(idx: number) {
  if (idx <= furthestStep.value) currentStep.value = idx
}

function onAnchorNext() {
  // Step 2 → 3: invalidate stale overrides if timestamp changed materially
  goToStep(2)
}

function onCreated(planId: string) {
  router.push(`/dr/plans/${planId}`)
}
</script>

<style scoped>
.wizard-page { display:flex; flex-direction:column; gap:16px; }
.page-header { display:flex; justify-content:space-between; align-items:flex-start; }
.refresh-state { display:flex; flex-direction:column; align-items:flex-end; gap:4px; }
.refresh-meta { font-size:11px; color:var(--color-text-muted); }
.btn-icon { width:14px; height:14px; margin-right:4px; }
.back-link { font-size:12px; color:var(--color-text-muted); text-decoration:none; }
.back-link:hover { color:var(--color-text); }
.page-title { margin:4px 0 0; font-size:22px; font-weight:700; }
.page-sub { font-size:12px; color:var(--color-text-muted); margin:2px 0 0; }

.stepper { display:flex; padding:14px 18px; gap:0; position:relative; }
.step { display:flex; align-items:center; gap:10px; flex:1; cursor:pointer; opacity:0.55; transition:opacity 0.15s; position:relative; }
.step:hover:not(.step-locked) { opacity:0.9; }
.step-active, .step-done { opacity:1; }
.step-locked { cursor:not-allowed; }
.step-num { width:30px; height:30px; border-radius:50%; background:var(--color-surface-2); color:var(--color-text-muted); display:flex; align-items:center; justify-content:center; font-size:13px; font-weight:700; border:2px solid var(--color-border); flex-shrink:0; transition:all 0.15s; }
.step-num svg { width:14px; height:14px; }
.step-active .step-num { background:#049fd4; color:#fff; border-color:#049fd4; }
.step-done .step-num { background:var(--color-success); color:#fff; border-color:var(--color-success); }
.step-body { display:flex; flex-direction:column; min-width:0; }
.step-name { font-size:13px; font-weight:600; color:var(--color-text); }
.step-sub { font-size:11px; color:var(--color-text-muted); }
.step-connector { position:absolute; left:42px; right:-50%; top:15px; height:2px; background:var(--color-border); z-index:-1; }
.step-done .step-connector { background:var(--color-success); }

.step-content { display:flex; flex-direction:column; gap:14px; }
</style>
