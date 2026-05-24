<template>
  <div class="rule-editor">

    <!-- Name search -->
    <div class="editor-section">
      <div class="section-head">
        <label class="section-label">Name search</label>
        <span class="section-hint">case-insensitive substring on workload name (optional)</span>
      </div>
      <div class="name-input-wrap">
        <svg class="name-icon" viewBox="0 0 16 16" fill="none"><circle cx="7" cy="7" r="4" stroke="currentColor" stroke-width="1.3"/><path d="M10 10l4 4" stroke="currentColor" stroke-width="1.3" stroke-linecap="round"/></svg>
        <input
          type="text"
          class="name-input"
          placeholder="e.g. web- or db-prod"
          :value="modelValue.name_query"
          @input="update({ name_query: ($event.target as HTMLInputElement).value })"
        />
        <button
          v-if="modelValue.name_query"
          class="name-clear"
          title="Clear"
          @click="update({ name_query: '' })"
        >×</button>
      </div>
    </div>

    <!-- Include tags -->
    <div class="editor-section">
      <div class="section-head">
        <label class="section-label rule-include">Include tags</label>
        <span class="section-hint">workload must have {{ modelValue.match_mode === 'all' ? 'ALL' : 'ANY' }}</span>
      </div>
      <div class="tag-input-wrap">
        <div class="tag-chips">
          <span v-for="t in modelValue.include_tags" :key="t" class="tag-chip tag-include">
            {{ t }}
            <button class="chip-x" @click="removeTag('include_tags', t)">×</button>
          </span>
        </div>
        <input
          v-model="includeInput"
          class="tag-input"
          placeholder="add tag and press Enter (e.g. env=prod)"
          @keydown.enter.prevent="addTag('include_tags', includeInput); includeInput = ''"
          @keydown.comma.prevent="addTag('include_tags', includeInput); includeInput = ''"
          @focus="suggestFor = 'include'"
          @blur="setTimeout(() => suggestFor = null, 150)"
        />
        <div v-if="suggestFor === 'include' && filteredSuggestions(includeInput).length" class="suggest-pop">
          <button v-for="s in filteredSuggestions(includeInput)" :key="s"
                  class="suggest-item"
                  @mousedown.prevent="addTag('include_tags', s); includeInput = ''">
            {{ s }}
          </button>
        </div>
      </div>
    </div>

    <!-- Exclude tags -->
    <div class="editor-section">
      <div class="section-head">
        <label class="section-label rule-exclude">Exclude tags</label>
        <span class="section-hint">drop workloads with any of these</span>
      </div>
      <div class="tag-input-wrap">
        <div class="tag-chips">
          <span v-for="t in modelValue.exclude_tags" :key="t" class="tag-chip tag-exclude">
            {{ t }}
            <button class="chip-x" @click="removeTag('exclude_tags', t)">×</button>
          </span>
        </div>
        <input
          v-model="excludeInput"
          class="tag-input"
          placeholder="add exclude tag…"
          @keydown.enter.prevent="addTag('exclude_tags', excludeInput); excludeInput = ''"
          @keydown.comma.prevent="addTag('exclude_tags', excludeInput); excludeInput = ''"
          @focus="suggestFor = 'exclude'"
          @blur="setTimeout(() => suggestFor = null, 150)"
        />
        <div v-if="suggestFor === 'exclude' && filteredSuggestions(excludeInput).length" class="suggest-pop">
          <button v-for="s in filteredSuggestions(excludeInput)" :key="s"
                  class="suggest-item"
                  @mousedown.prevent="addTag('exclude_tags', s); excludeInput = ''">
            {{ s }}
          </button>
        </div>
      </div>
    </div>

    <!-- Match mode -->
    <div class="editor-section">
      <div class="section-head">
        <label class="section-label">Match mode</label>
      </div>
      <div class="seg-control">
        <button :class="{ active: modelValue.match_mode === 'all' }" @click="update({ match_mode: 'all' })">
          ALL (intersection)
        </button>
        <button :class="{ active: modelValue.match_mode === 'any' }" @click="update({ match_mode: 'any' })">
          ANY (union)
        </button>
      </div>
    </div>

    <!-- Entity types -->
    <div class="editor-section">
      <div class="section-head">
        <label class="section-label">Entity types</label>
        <span class="section-hint">restrict by workload kind (empty = all eligible)</span>
      </div>
      <div class="type-grid">
        <label v-for="t in ELIGIBLE_TYPES" :key="t" class="type-check">
          <input
            type="checkbox"
            :checked="modelValue.entity_types.includes(t)"
            @change="toggleType(t)"
          />
          <span>{{ humanizeType(t) }}</span>
        </label>
      </div>
    </div>

    <!-- Tag catalog hint -->
    <details v-if="catalog && Object.keys(catalog.tags_by_source).length" class="catalog-pop">
      <summary>Browse tag catalog ({{ catalog.all_tags.length }} tags)</summary>
      <div class="catalog-body">
        <div v-for="(tags, src) in catalog.tags_by_source" :key="src" class="catalog-src">
          <div class="catalog-src-label">{{ src }}</div>
          <div class="catalog-tags">
            <button v-for="t in tags" :key="t" class="catalog-tag" @click="addTag('include_tags', t)">
              {{ t }}
              <span class="catalog-count">{{ catalog.tag_counts[t] }}</span>
            </button>
          </div>
        </div>
      </div>
    </details>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { drApi, type FilterRule } from '@/api/client'

const props = defineProps<{ modelValue: FilterRule }>()
const emit = defineEmits<{ (e: 'update:modelValue', v: FilterRule): void }>()

const includeInput = ref('')
const excludeInput = ref('')
const suggestFor = ref<'include' | 'exclude' | null>(null)

const catalog = ref<{ tags_by_source: Record<string, string[]>; tag_counts: Record<string, number>; all_tags: string[] } | null>(null)

const ELIGIBLE_TYPES = ['virtual_machine', 'datastore', 'volume', 'replication_job', 'kubernetes_pod']

function humanizeType(t: string): string {
  return t.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())
}

function update(patch: Partial<FilterRule>) {
  emit('update:modelValue', { ...props.modelValue, ...patch })
}

function addTag(field: 'include_tags' | 'exclude_tags', raw: string) {
  const v = raw.trim().toLowerCase()
  if (!v) return
  const list = props.modelValue[field]
  if (list.includes(v)) return
  update({ [field]: [...list, v] } as any)
}

function removeTag(field: 'include_tags' | 'exclude_tags', tag: string) {
  update({ [field]: props.modelValue[field].filter((t) => t !== tag) } as any)
}

function toggleType(t: string) {
  const list = props.modelValue.entity_types
  const next = list.includes(t) ? list.filter((x) => x !== t) : [...list, t]
  update({ entity_types: next })
}

function filteredSuggestions(input: string): string[] {
  if (!catalog.value) return []
  const q = input.trim().toLowerCase()
  const used = new Set([...props.modelValue.include_tags, ...props.modelValue.exclude_tags])
  return catalog.value.all_tags
    .filter((t) => !used.has(t) && (!q || t.includes(q)))
    .slice(0, 8)
}

onMounted(async () => {
  try {
    const { data } = await drApi.tagCatalog()
    catalog.value = data
  } catch {
    /* ignore */
  }
})
</script>

<style scoped>
.rule-editor { display:flex; flex-direction:column; gap:14px; padding:12px; background:var(--color-surface-2); border-radius:6px; }
.editor-section { display:flex; flex-direction:column; gap:6px; }
.section-head { display:flex; align-items:baseline; justify-content:space-between; }
.section-label { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); }
.rule-include { color:var(--color-success); }
.rule-exclude { color:var(--color-danger); }
.section-hint { font-size:11px; color:var(--color-text-muted); }

.tag-input-wrap { position:relative; display:flex; flex-wrap:wrap; gap:4px; padding:6px; background:var(--color-bg); border:1px solid var(--color-border); border-radius:5px; min-height:36px; align-items:center; }
.tag-chips { display:flex; flex-wrap:wrap; gap:4px; }
.tag-chip { display:inline-flex; align-items:center; gap:4px; padding:2px 6px 2px 8px; border-radius:9px; font-size:12px; }
.tag-include { background:var(--color-success-bg); color:var(--color-success); }
.tag-exclude { background:var(--color-danger-bg); color:var(--color-danger); }
.chip-x { background:none; border:none; color:inherit; opacity:0.6; cursor:pointer; padding:0 2px; font-size:14px; line-height:1; }
.chip-x:hover { opacity:1; }
.tag-input { flex:1; min-width:160px; padding:3px 4px; border:none; background:transparent; color:var(--color-text); font-size:13px; outline:none; }

.suggest-pop { position:absolute; top:100%; left:0; right:0; margin-top:2px; background:var(--color-surface); border:1px solid var(--color-border); border-radius:5px; box-shadow:0 4px 12px rgba(0,0,0,0.08); max-height:200px; overflow-y:auto; z-index:50; display:flex; flex-direction:column; }
.suggest-item { padding:6px 10px; background:none; border:none; text-align:left; cursor:pointer; font-size:12px; color:var(--color-text); }
.suggest-item:hover { background:var(--color-surface-2); }

.seg-control { display:flex; border:1px solid var(--color-border); border-radius:5px; overflow:hidden; }
.seg-control button { flex:1; padding:6px 10px; background:var(--color-surface); border:none; font-size:12px; color:var(--color-text-muted); cursor:pointer; transition:all 0.12s; }
.seg-control button.active { background:#049fd4; color:#fff; }

.type-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(160px, 1fr)); gap:6px; }
.type-check { display:flex; align-items:center; gap:6px; padding:6px 8px; background:var(--color-bg); border:1px solid var(--color-border); border-radius:5px; font-size:12px; cursor:pointer; }
.type-check:hover { border-color:var(--color-text-light); }
.type-check input { margin:0; }

.catalog-pop summary { font-size:12px; cursor:pointer; color:var(--color-text-muted); padding:4px 0; }
.catalog-pop summary:hover { color:var(--color-text); }
.catalog-body { display:flex; flex-direction:column; gap:8px; max-height:200px; overflow-y:auto; padding-top:6px; }
.catalog-src-label { font-size:10px; font-weight:700; text-transform:uppercase; color:var(--color-text-muted); margin-bottom:3px; }
.catalog-tags { display:flex; flex-wrap:wrap; gap:4px; }
.catalog-tag { display:inline-flex; align-items:center; gap:4px; padding:2px 6px; background:var(--color-surface); border:1px solid var(--color-border); border-radius:9px; font-size:11px; cursor:pointer; color:var(--color-text); }
.catalog-tag:hover { background:var(--color-info-bg); color:var(--color-info); border-color:var(--color-info); }
.catalog-count { font-size:9px; opacity:0.6; padding-left:2px; }

.name-input-wrap { display:flex; align-items:center; gap:6px; padding:4px 8px; background:var(--color-bg); border:1px solid var(--color-border); border-radius:5px; }
.name-icon { width:13px; height:13px; color:var(--color-text-muted); flex-shrink:0; }
.name-input { flex:1; padding:5px 0; border:none; background:transparent; color:var(--color-text); font-size:13px; outline:none; }
.name-clear { background:none; border:none; color:var(--color-text-muted); cursor:pointer; font-size:16px; line-height:1; padding:0 4px; }
.name-clear:hover { color:var(--color-text); }
</style>
