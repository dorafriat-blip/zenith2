<template>
  <AppLayout>
    <div class="filters-page">

      <div class="page-header">
        <div>
          <h1 class="page-title">Saved Filters</h1>
          <p class="page-sub">Reusable tag-based workload selectors · {{ filters.length }} filter{{ filters.length === 1 ? '' : 's' }}</p>
        </div>
        <div class="header-actions">
          <button class="btn btn-secondary" @click="loadAll">Refresh</button>
          <button class="btn btn-primary" @click="openCreate">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            New Filter
          </button>
        </div>
      </div>

      <div v-if="!filters.length && !loading" class="empty-state card">
        <h3>No saved filters</h3>
        <p>Save reusable tag combinations so wizard steps can pre-select workload sets in one click.</p>
        <button class="btn btn-primary" @click="openCreate">Create first filter</button>
      </div>

      <div v-else class="filter-grid">
        <div v-for="f in filters" :key="f.id" class="filter-card card">
          <div class="filter-head">
            <div>
              <h3 class="filter-name">{{ f.name }}</h3>
              <p v-if="f.description" class="filter-desc">{{ f.description }}</p>
            </div>
            <div class="filter-actions">
              <button class="icon-btn" @click="openEdit(f)" title="Edit">
                <svg viewBox="0 0 16 16" fill="none"><path d="M11.5 2.5l2 2-8 8-3 1 1-3 8-8z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round"/></svg>
              </button>
              <button class="icon-btn danger" @click="confirmDelete(f)" title="Delete">
                <svg viewBox="0 0 16 16" fill="none"><path d="M4 4h8M6 4V3a1 1 0 011-1h2a1 1 0 011 1v1M5 4l1 9a1 1 0 001 1h2a1 1 0 001-1l1-9" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
              </button>
            </div>
          </div>

          <div class="rule-block">
            <div class="rule-row" v-if="f.rule.include_tags?.length">
              <span class="rule-label rule-include">Include</span>
              <div class="tag-chips">
                <span v-for="t in f.rule.include_tags" :key="t" class="tag-chip tag-include">{{ t }}</span>
              </div>
            </div>
            <div class="rule-row" v-if="f.rule.exclude_tags?.length">
              <span class="rule-label rule-exclude">Exclude</span>
              <div class="tag-chips">
                <span v-for="t in f.rule.exclude_tags" :key="t" class="tag-chip tag-exclude">{{ t }}</span>
              </div>
            </div>
            <div class="rule-row" v-if="f.rule.entity_types?.length">
              <span class="rule-label">Types</span>
              <div class="tag-chips">
                <span v-for="t in f.rule.entity_types" :key="t" class="tag-chip tag-type">{{ t }}</span>
              </div>
            </div>
            <div class="rule-row">
              <span class="rule-label">Mode</span>
              <span class="mode-pill" :class="`mode-${f.rule.match_mode}`">match {{ f.rule.match_mode }}</span>
            </div>
          </div>

          <div class="filter-foot">
            <button class="btn btn-secondary btn-sm" @click="testFilter(f)">
              <svg viewBox="0 0 16 16" fill="none"><circle cx="7" cy="7" r="4" stroke="currentColor" stroke-width="1.3"/><path d="M10 10l4 4" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
              Preview matches
            </button>
            <span v-if="previewResults[f.id] !== undefined" class="preview-result">
              {{ previewResults[f.id] }} workload{{ previewResults[f.id] === 1 ? '' : 's' }}
            </span>
            <span class="filter-date">Updated {{ relTime(f.updated_at) }}</span>
          </div>
        </div>
      </div>

      <!-- Create/Edit modal -->
      <div v-if="editingOpen" class="modal-backdrop" @click.self="closeEdit">
        <div class="modal-card card">
          <div class="modal-head">
            <h3>{{ editingId ? 'Edit' : 'New' }} Saved Filter</h3>
          </div>
          <div class="modal-body">
            <div class="form-row">
              <label>Name</label>
              <input v-model="form.name" placeholder="prod-databases" />
            </div>
            <div class="form-row">
              <label>Description</label>
              <input v-model="form.description" placeholder="All production DB workloads protected by Veeam" />
            </div>

            <FilterRuleEditor v-model="form.rule" />

            <p v-if="formError" class="error-msg">{{ formError }}</p>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" @click="closeEdit" :disabled="saving">Cancel</button>
            <button class="btn btn-primary" :disabled="!form.name || saving" @click="submit">
              {{ saving ? 'Saving…' : 'Save Filter' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Delete confirm -->
      <div v-if="deleteTarget" class="modal-backdrop" @click.self="deleteTarget = null">
        <div class="modal-card card modal-small">
          <div class="modal-head"><h3>Delete filter?</h3></div>
          <div class="modal-body">
            <p>Delete <strong>{{ deleteTarget.name }}</strong>? Existing plans referencing it will keep an embedded copy.</p>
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
import { onMounted, ref, reactive } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import FilterRuleEditor from '@/components/dr/FilterRuleEditor.vue'
import { drApi, type SavedFilter, type FilterRule } from '@/api/client'

const filters = ref<SavedFilter[]>([])
const loading = ref(false)
const previewResults = ref<Record<string, number>>({})

const editingOpen = ref(false)
const editingId = ref<string | null>(null)
const saving = ref(false)
const formError = ref<string | null>(null)

const form = reactive<{
  name: string
  description: string
  rule: FilterRule
}>({
  name: '',
  description: '',
  rule: { include_tags: [], exclude_tags: [], match_mode: 'all', entity_types: [], adapter_ids: [], name_query: '' },
})

const deleteTarget = ref<SavedFilter | null>(null)

async function loadAll() {
  loading.value = true
  try {
    const { data } = await drApi.listFilters()
    filters.value = data
  } finally {
    loading.value = false
  }
}

function openCreate() {
  editingId.value = null
  form.name = ''
  form.description = ''
  form.rule = { include_tags: [], exclude_tags: [], match_mode: 'all', entity_types: [], adapter_ids: [], name_query: '' }
  formError.value = null
  editingOpen.value = true
}

function openEdit(f: SavedFilter) {
  editingId.value = f.id
  form.name = f.name
  form.description = f.description || ''
  form.rule = JSON.parse(JSON.stringify(f.rule))
  formError.value = null
  editingOpen.value = true
}

function closeEdit() {
  editingOpen.value = false
  editingId.value = null
}

async function submit() {
  saving.value = true
  formError.value = null
  try {
    if (editingId.value) {
      await drApi.updateFilter(editingId.value, {
        name: form.name, description: form.description, rule: form.rule,
      })
    } else {
      await drApi.createFilter({
        name: form.name, description: form.description, rule: form.rule,
      })
    }
    await loadAll()
    closeEdit()
  } catch (e: any) {
    formError.value = e?.response?.data?.detail || e?.message || 'Save failed'
  } finally {
    saving.value = false
  }
}

function confirmDelete(f: SavedFilter) { deleteTarget.value = f }
async function submitDelete() {
  if (!deleteTarget.value) return
  await drApi.deleteFilter(deleteTarget.value.id)
  filters.value = filters.value.filter((f) => f.id !== deleteTarget.value!.id)
  deleteTarget.value = null
}

async function testFilter(f: SavedFilter) {
  try {
    const { data } = await drApi.previewFilter(f.rule, 1)
    previewResults.value[f.id] = data.total
  } catch {
    previewResults.value[f.id] = -1
  }
}

function relTime(ts: string): string {
  const ms = Date.now() - new Date(ts).getTime()
  if (ms < 60_000) return 'just now'
  if (ms < 3_600_000) return `${Math.floor(ms / 60_000)}m ago`
  if (ms < 86_400_000) return `${Math.floor(ms / 3_600_000)}h ago`
  return new Date(ts).toLocaleDateString()
}

onMounted(loadAll)
</script>

<style scoped>
.filters-page { display:flex; flex-direction:column; gap:18px; }
.page-header { display:flex; justify-content:space-between; align-items:flex-start; }
.page-title { font-size:22px; font-weight:700; margin:0; color:var(--color-text); }
.page-sub { font-size:12px; color:var(--color-text-muted); margin:2px 0 0; }
.header-actions { display:flex; gap:8px; }
.btn-icon { width:14px; height:14px; }

.empty-state { padding:48px 24px; text-align:center; display:flex; flex-direction:column; align-items:center; gap:10px; }
.empty-state h3 { margin:0; }
.empty-state p { font-size:13px; color:var(--color-text-muted); margin:0 0 12px; }

.filter-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(360px, 1fr)); gap:14px; }

.filter-card { display:flex; flex-direction:column; padding:14px; gap:12px; }
.filter-head { display:flex; justify-content:space-between; align-items:flex-start; gap:8px; }
.filter-name { margin:0; font-size:15px; font-weight:600; color:var(--color-text); }
.filter-desc { margin:2px 0 0; font-size:12px; color:var(--color-text-muted); }
.filter-actions { display:flex; gap:4px; }
.icon-btn { width:28px; height:28px; display:flex; align-items:center; justify-content:center; border:1px solid var(--color-border); background:var(--color-surface); border-radius:5px; color:var(--color-text-muted); cursor:pointer; transition:all 0.12s; }
.icon-btn svg { width:14px; height:14px; }
.icon-btn:hover { color:var(--color-text); background:var(--color-surface-2); }
.icon-btn.danger:hover { color:var(--color-danger); background:var(--color-danger-bg); border-color:var(--color-danger); }

.rule-block { display:flex; flex-direction:column; gap:6px; padding:10px; background:var(--color-surface-2); border-radius:6px; }
.rule-row { display:flex; align-items:flex-start; gap:8px; font-size:12px; }
.rule-label { min-width:60px; font-weight:600; color:var(--color-text-muted); text-transform:uppercase; font-size:10px; letter-spacing:0.04em; padding-top:2px; }
.rule-include { color:var(--color-success); }
.rule-exclude { color:var(--color-danger); }
.tag-chips { display:flex; flex-wrap:wrap; gap:4px; }
.tag-chip { padding:2px 7px; border-radius:9px; font-size:11px; background:var(--color-surface); border:1px solid var(--color-border); }
.tag-include { background:var(--color-success-bg); color:var(--color-success); border-color:transparent; }
.tag-exclude { background:var(--color-danger-bg); color:var(--color-danger); border-color:transparent; }
.tag-type    { background:#eef2ff; color:#4f6ef5; border-color:transparent; }
.mode-pill { padding:1px 8px; border-radius:9px; font-size:11px; font-weight:600; background:var(--color-info-bg); color:var(--color-info); }
.mode-any { background:#fff5e6; color:#c66400; }

.filter-foot { display:flex; align-items:center; gap:10px; font-size:11px; color:var(--color-text-muted); margin-top:auto; }
.btn-sm { padding:4px 10px; font-size:12px; }
.btn-sm svg { width:12px; height:12px; }
.preview-result { font-weight:600; color:var(--color-info); }
.filter-date { margin-left:auto; }

.modal-backdrop { position:fixed; inset:0; background:rgba(20,28,38,0.5); z-index:200; display:flex; align-items:center; justify-content:center; padding:24px; }
.modal-card { width:100%; max-width:640px; max-height:90vh; overflow-y:auto; }
.modal-small { max-width:380px; }
.modal-head { padding:14px 18px; border-bottom:1px solid var(--color-border); }
.modal-head h3 { margin:0; font-size:15px; }
.modal-body { padding:18px; display:flex; flex-direction:column; gap:12px; }
.modal-foot { padding:12px 18px; border-top:1px solid var(--color-border); display:flex; justify-content:flex-end; gap:8px; }
.form-row { display:flex; flex-direction:column; gap:4px; }
.form-row label { font-size:11px; font-weight:600; text-transform:uppercase; color:var(--color-text-muted); letter-spacing:0.04em; }
.form-row input { padding:6px 10px; border:1px solid var(--color-border); border-radius:5px; background:var(--color-bg); color:var(--color-text); font-size:13px; }
.form-row input:focus { outline:none; border-color:#049fd4; }
.error-msg { font-size:12px; color:var(--color-danger); background:var(--color-danger-bg); padding:6px 10px; border-radius:4px; margin:0; }
.btn-danger { background:var(--color-danger); color:#fff; border:none; }
.btn-danger:hover { background:#c41e15; }
</style>
