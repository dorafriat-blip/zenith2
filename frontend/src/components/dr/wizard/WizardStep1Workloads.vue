<template>
  <div class="step1">

    <!-- Saved filter quick-load -->
    <div v-if="savedFilters.length" class="quick-load card">
      <div class="ql-label">Quick-load saved filter:</div>
      <button
        v-for="f in savedFilters"
        :key="f.id"
        class="ql-chip"
        @click="loadSaved(f)"
      >
        {{ f.name }}
        <span class="ql-meta">{{ f.rule.include_tags.length }}+/{{ f.rule.exclude_tags.length }}-</span>
      </button>
    </div>

    <!-- Mode toggle -->
    <div class="card mode-card">
      <div class="mode-row">
        <label class="mode-radio">
          <input type="radio" :value="false" v-model="useDynamicLocal" />
          <div>
            <div class="mode-title">Fixed plan</div>
            <div class="mode-desc">Lock to the workloads selected below. Manual updates only.</div>
          </div>
        </label>
        <label class="mode-radio">
          <input type="radio" :value="true" v-model="useDynamicLocal" />
          <div>
            <div class="mode-title">Dynamic plan</div>
            <div class="mode-desc">Re-discover by tag rule at every execution — auto-include new matches.</div>
          </div>
        </label>
      </div>
    </div>

    <!-- Filter rule editor -->
    <div class="card editor-card">
      <h3 class="card-title">Tag filter rule</h3>
      <FilterRuleEditor v-model="ruleLocal" />
      <div class="rule-actions">
        <button class="btn btn-secondary btn-sm" @click="previewFilter">
          <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><circle cx="7" cy="7" r="4" stroke="currentColor" stroke-width="1.3"/><path d="M10 10l4 4" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
          Preview matches
        </button>
        <span v-if="loadingPreview" class="loading-hint">Searching…</span>
        <span v-else-if="previewResult" class="preview-summary">
          <strong>{{ previewResult.total }}</strong> match{{ previewResult.total === 1 ? '' : 'es' }}
          <span v-for="(c, t) in previewResult.counts" :key="t" class="count-chip">
            {{ c }} {{ humanize(t) }}
          </span>
        </span>
      </div>
    </div>

    <!-- Workload table (only for fixed mode) -->
    <div v-if="!useDynamicLocal" class="card workloads-card">
      <div class="wc-head">
        <div>
          <h3 class="card-title">Matching workloads</h3>
          <p class="card-sub">Check the workloads to include in the plan.</p>
        </div>
        <div class="wc-actions">
          <span class="selected-count">{{ selectedIdsLocal.length }} selected</span>
          <button v-if="previewResult?.sample.length" class="btn-link" @click="selectAll">Select all</button>
          <button v-if="selectedIdsLocal.length" class="btn-link" @click="selectNone">Clear</button>
        </div>
      </div>

      <div v-if="!previewResult" class="hint-empty">Run "Preview matches" to load workloads.</div>
      <div v-else-if="!previewResult.sample.length" class="hint-empty">No workloads matched the rule.</div>
      <table v-else class="wl-table">
        <thead>
          <tr>
            <th class="col-check"></th>
            <th>Name</th>
            <th>Type</th>
            <th>Status</th>
            <th>Tags</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="w in previewResult.sample" :key="w.id"
              :class="{ selected: selectedIdsLocal.includes(w.id) }"
              @click="toggle(w.id)">
            <td class="col-check">
              <input type="checkbox" :checked="selectedIdsLocal.includes(w.id)" @click.stop="toggle(w.id)" />
            </td>
            <td class="wl-name">{{ w.name }}</td>
            <td><span class="type-chip" :class="`type-${w.type}`">{{ typeLabel(w.type) }}</span></td>
            <td><span class="status-dot" :class="`status-${w.status}`"></span> {{ w.status }}</td>
            <td>
              <span v-for="t in (w.all_tags || []).slice(0, 4)" :key="t" class="tag-chip">{{ t }}</span>
              <span v-if="(w.all_tags || []).length > 4" class="tag-more">+{{ w.all_tags.length - 4 }}</span>
            </td>
          </tr>
        </tbody>
      </table>
      <div v-if="previewResult?.truncated" class="trunc-note">
        Showing first {{ previewResult.sample.length }} matches.
      </div>
    </div>

    <!-- Footer -->
    <div class="step-footer">
      <div class="footer-status">
        <template v-if="useDynamicLocal">
          Dynamic mode — plan will re-evaluate {{ previewResult?.total || 0 }} workload{{ previewResult?.total === 1 ? '' : 's' }} at execution time.
        </template>
        <template v-else>
          {{ selectedIdsLocal.length }} workload{{ selectedIdsLocal.length === 1 ? '' : 's' }} selected.
        </template>
      </div>
      <button class="btn btn-primary" :disabled="!canProceed" @click="$emit('next')">
        Next: Recovery Anchor →
      </button>
    </div>

  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import FilterRuleEditor from '@/components/dr/FilterRuleEditor.vue'
import { drApi, type FilterRule, type SavedFilter } from '@/api/client'

const props = defineProps<{
  rule: FilterRule
  selectedIds: string[]
  useDynamic: boolean
}>()

const emit = defineEmits<{
  (e: 'update:rule', v: FilterRule): void
  (e: 'update:selectedIds', v: string[]): void
  (e: 'update:useDynamic', v: boolean): void
  (e: 'next'): void
}>()

// Two-way local mirrors
const ruleLocal = computed({
  get: () => props.rule,
  set: (v) => emit('update:rule', v),
})
const selectedIdsLocal = computed({
  get: () => props.selectedIds,
  set: (v) => emit('update:selectedIds', v),
})
const useDynamicLocal = computed({
  get: () => props.useDynamic,
  set: (v) => emit('update:useDynamic', v),
})

const savedFilters = ref<SavedFilter[]>([])
const previewResult = ref<{ total: number; counts: Record<string, number>; sample: any[]; truncated: boolean } | null>(null)
const loadingPreview = ref(false)

const canProceed = computed(() => {
  if (useDynamicLocal.value) {
    return ruleLocal.value.include_tags.length > 0
      || ruleLocal.value.entity_types.length > 0
      || (ruleLocal.value.name_query || '').trim().length > 0
  }
  return selectedIdsLocal.value.length > 0
})

function humanize(t: string): string {
  return t.replace(/_/g, ' ')
}

const TYPE_LABELS: Record<string, string> = {
  virtual_machine:  'Virtual Machine',
  kubernetes_pod:   'Pod',
  volume:           'Volume',
  datastore:        'Datastore',
  replication_job:  'Replication Job',
}
function typeLabel(t: string): string {
  return TYPE_LABELS[t] || humanize(t).replace(/\b\w/g, (c) => c.toUpperCase())
}

function toggle(id: string) {
  const idx = selectedIdsLocal.value.indexOf(id)
  if (idx >= 0) selectedIdsLocal.value = selectedIdsLocal.value.filter((x) => x !== id)
  else selectedIdsLocal.value = [...selectedIdsLocal.value, id]
}

function selectAll() {
  if (!previewResult.value) return
  selectedIdsLocal.value = previewResult.value.sample.map((w) => w.id)
}

function selectNone() {
  selectedIdsLocal.value = []
}

let previewSeq = 0
async function previewFilter() {
  const seq = ++previewSeq
  loadingPreview.value = true
  try {
    const { data } = await drApi.previewFilter(ruleLocal.value, 200)
    if (seq === previewSeq) previewResult.value = data
  } finally {
    if (seq === previewSeq) loadingPreview.value = false
  }
}

function loadSaved(f: SavedFilter) {
  emit('update:rule', JSON.parse(JSON.stringify(f.rule)))
  selectedIdsLocal.value = []
  previewResult.value = null
}

// Live auto-preview on any rule change (debounced)
let debounceTimer: ReturnType<typeof setTimeout> | null = null
watch(
  () => JSON.stringify(ruleLocal.value),
  () => {
    if (debounceTimer) clearTimeout(debounceTimer)
    debounceTimer = setTimeout(previewFilter, 300)
  },
  { immediate: true },
)

onMounted(async () => {
  try {
    const { data } = await drApi.listFilters()
    savedFilters.value = data
  } catch { /* ignore */ }
})
</script>

<style scoped>
.step1 { display:flex; flex-direction:column; gap:14px; }
.card-title { font-size:14px; margin:0 0 4px; font-weight:600; }
.card-sub { font-size:12px; color:var(--color-text-muted); margin:0 0 12px; }

.quick-load { padding:10px 14px; display:flex; align-items:center; gap:8px; flex-wrap:wrap; }
.ql-label { font-size:11px; color:var(--color-text-muted); text-transform:uppercase; font-weight:600; letter-spacing:0.04em; }
.ql-chip { display:inline-flex; align-items:center; gap:6px; padding:4px 10px; border:1px solid var(--color-border); background:var(--color-surface); border-radius:14px; font-size:12px; cursor:pointer; color:var(--color-text); }
.ql-chip:hover { background:var(--color-info-bg); color:var(--color-info); border-color:var(--color-info); }
.ql-meta { font-size:10px; opacity:0.6; }

.mode-card { padding:12px 14px; }
.mode-row { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
.mode-radio { display:flex; gap:10px; padding:10px; border:1px solid var(--color-border); border-radius:6px; cursor:pointer; transition:all 0.12s; align-items:flex-start; }
.mode-radio:hover { border-color:var(--color-text-light); }
.mode-radio input { margin-top:3px; }
.mode-radio:has(input:checked) { border-color:#049fd4; background:var(--color-info-bg); }
.mode-title { font-size:13px; font-weight:600; }
.mode-desc { font-size:12px; color:var(--color-text-muted); margin-top:2px; }

.editor-card { padding:14px; }
.rule-actions { display:flex; align-items:center; gap:10px; margin-top:10px; flex-wrap:wrap; }
.btn-icon { width:13px; height:13px; }
.btn-sm { padding:5px 10px; font-size:12px; }
.loading-hint { font-size:12px; color:var(--color-text-muted); }
.preview-summary { font-size:13px; color:var(--color-text); display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
.count-chip { padding:1px 7px; background:var(--color-info-bg); color:var(--color-info); border-radius:9px; font-size:11px; font-weight:600; }

.workloads-card { padding:0; overflow:hidden; }
.wc-head { display:flex; justify-content:space-between; align-items:flex-start; padding:14px 14px 8px; }
.wc-actions { display:flex; align-items:center; gap:10px; font-size:12px; }
.selected-count { color:var(--color-info); font-weight:600; }
.btn-link { background:none; border:none; color:#049fd4; cursor:pointer; font-size:12px; padding:0; }
.btn-link:hover { text-decoration:underline; }
.hint-empty { padding:24px; text-align:center; color:var(--color-text-muted); font-size:13px; }

.wl-table { width:100%; border-collapse:collapse; font-size:13px; }
.wl-table th { text-align:left; padding:8px 12px; background:var(--color-surface-2); font-size:11px; text-transform:uppercase; color:var(--color-text-muted); font-weight:600; letter-spacing:0.04em; }
.wl-table td { padding:8px 12px; border-top:1px solid var(--color-border); vertical-align:middle; }
.wl-table tbody tr { cursor:pointer; transition:background 0.1s; }
.wl-table tbody tr:hover { background:var(--color-surface-2); }
.wl-table tr.selected { background:var(--color-info-bg); }
.col-check { width:32px; }
.wl-name { font-weight:600; }

.type-chip { display:inline-block; padding:2px 8px; background:var(--color-surface-2); border-radius:9px; font-size:11px; font-weight:600; color:var(--color-text-muted); white-space:nowrap; }
.type-chip.type-virtual_machine { background:#dbeafe; color:#1d4ed8; }
.type-chip.type-kubernetes_pod  { background:#ede9fe; color:#6d28d9; }
.type-chip.type-volume          { background:#dcfce7; color:#15803d; }
.type-chip.type-datastore       { background:#fef3c7; color:#a16207; }
.type-chip.type-replication_job { background:#fce7f3; color:#be185d; }
.status-dot { display:inline-block; width:7px; height:7px; border-radius:50%; margin-right:4px; background:var(--color-text-muted); }
.status-active { background:var(--color-success); }
.status-inactive,.status-unknown { background:var(--color-text-muted); }
.status-error { background:var(--color-danger); }
.status-maintenance { background:var(--color-warning); }
.tag-chip { display:inline-block; padding:1px 6px; background:var(--color-surface-2); border-radius:8px; font-size:10px; color:var(--color-text-muted); margin-right:3px; }
.tag-more { font-size:10px; color:var(--color-text-muted); }
.trunc-note { padding:8px 14px; font-size:11px; color:var(--color-text-muted); border-top:1px solid var(--color-border); background:var(--color-surface-2); }

.step-footer { display:flex; justify-content:space-between; align-items:center; padding:12px 0; }
.footer-status { font-size:13px; color:var(--color-text); }
</style>
