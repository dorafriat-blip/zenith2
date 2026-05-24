<template>
  <div class="step4">

    <!-- Plan metadata -->
    <div class="card meta-card">
      <h3 class="card-title">Plan details</h3>
      <div class="form-row">
        <label>Plan name *</label>
        <input v-model="nameLocal" placeholder="e.g. Production DB Failover — Site B" />
      </div>
      <div class="form-row">
        <label>Description</label>
        <textarea v-model="descLocal" rows="2" placeholder="Optional notes (RTO/RPO targets, owner, runbook reference)…"></textarea>
      </div>
      <div class="form-row dynamic-row">
        <div class="dynamic-meta">
          <div class="dyn-title">Plan mode: {{ isDynamic ? 'Dynamic' : 'Fixed' }}</div>
          <div class="dyn-desc" v-if="isDynamic">Workloads + recovery points will refresh from tag rule at every execution.</div>
          <div class="dyn-desc" v-else>Workload set and resolved recovery points are locked at save time.</div>
        </div>
      </div>
    </div>

    <!-- Stage preview -->
    <div class="card stage-card">
      <div class="stage-head">
        <h3 class="card-title">Execution plan</h3>
        <div class="stage-meta">
          <span v-if="compileResult">{{ compileResult.total_steps }} step{{ compileResult.total_steps === 1 ? '' : 's' }} · est {{ formatDuration(compileResult.estimated_duration_seconds) }}</span>
          <button class="btn btn-secondary btn-sm" @click="compile" :disabled="compiling">
            {{ compiling ? 'Compiling…' : 'Recompile' }}
          </button>
        </div>
      </div>

      <div v-if="!compileResult" class="loading-state">Press Recompile to build execution stages.</div>
      <div v-else-if="!compileResult.stages.length" class="loading-state">No executable stages produced.</div>
      <div v-else class="stage-timeline">
        <div v-for="stage in compileResult.stages" :key="stage.stage" class="stage-block">
          <div class="stage-marker">
            <div class="stage-num">{{ stage.stage }}</div>
            <div class="stage-line"></div>
          </div>
          <div class="stage-body">
            <div class="stage-name">{{ stage.name }}</div>
            <div class="stage-steps">
              <div v-for="(step, i) in stage.steps" :key="i" class="step-pill">
                <span class="step-type" :class="stepClass(step.type)">{{ shortType(step.type) }}</span>
                <span class="step-name">{{ step.name }}</span>
                <span v-if="step.max_retries" class="step-meta">retry×{{ step.max_retries }}</span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Pre/post scripts -->
    <div class="card scripts-card">
      <div class="scripts-head">
        <h3 class="card-title">Pre / Post scripts</h3>
        <span class="card-sub">Optional commands run before stage 1 and after the final stage.</span>
      </div>
      <div class="scripts-grid">
        <div class="script-col">
          <div class="sc-title">Pre-execution</div>
          <div v-for="(s, i) in preLocal" :key="i" class="script-entry">
            <input v-model="s.name" placeholder="script name" />
            <input v-model="s.command" placeholder="command / script path" />
            <button class="icon-btn" @click="preLocal.splice(i, 1)">×</button>
          </div>
          <button class="btn-link" @click="preLocal.push({ name: '', command: '' })">+ Add pre-script</button>
        </div>
        <div class="script-col">
          <div class="sc-title">Post-execution</div>
          <div v-for="(s, i) in postLocal" :key="i" class="script-entry">
            <input v-model="s.name" placeholder="script name" />
            <input v-model="s.command" placeholder="command / script path" />
            <button class="icon-btn" @click="postLocal.splice(i, 1)">×</button>
          </div>
          <button class="btn-link" @click="postLocal.push({ name: '', command: '' })">+ Add post-script</button>
        </div>
      </div>
    </div>

    <!-- Summary tile -->
    <div class="card summary-tile">
      <div class="st-item">
        <div class="st-label">Workloads</div>
        <div class="st-val">{{ resolvedCount }}</div>
      </div>
      <div class="st-item">
        <div class="st-label">Stages</div>
        <div class="st-val">{{ compileResult?.stages.length || 0 }}</div>
      </div>
      <div class="st-item">
        <div class="st-label">Steps</div>
        <div class="st-val">{{ compileResult?.total_steps || 0 }}</div>
      </div>
      <div class="st-item">
        <div class="st-label">Est runtime</div>
        <div class="st-val">{{ formatDuration(compileResult?.estimated_duration_seconds || 0) }}</div>
      </div>
    </div>

    <p v-if="saveError" class="error-msg">{{ saveError }}</p>

    <!-- Footer -->
    <div class="step-footer">
      <button class="btn btn-secondary" @click="$emit('back')">← Back</button>
      <div class="footer-actions">
        <button class="btn btn-secondary" :disabled="!canSave || saving" @click="save('draft')">
          Save as draft
        </button>
        <button class="btn btn-primary" :disabled="!canSave || saving" @click="save('ready')">
          {{ saving ? 'Creating…' : 'Create Failover Plan' }}
        </button>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { drApi, type FilterRule, type PreviewRow } from '@/api/client'

const props = defineProps<{
  name: string
  description: string
  preScripts: any[]
  postScripts: any[]
  isDynamic: boolean
  rule: FilterRule
  workloadIds: string[] | null
  timestamp: string
  previewRows: PreviewRow[]
}>()

const emit = defineEmits<{
  (e: 'update:name', v: string): void
  (e: 'update:description', v: string): void
  (e: 'update:preScripts', v: any[]): void
  (e: 'update:postScripts', v: any[]): void
  (e: 'back'): void
  (e: 'created', planId: string): void
}>()

const nameLocal = computed({ get: () => props.name, set: (v) => emit('update:name', v) })
const descLocal = computed({ get: () => props.description, set: (v) => emit('update:description', v) })
const preLocal = computed({ get: () => props.preScripts, set: (v) => emit('update:preScripts', v) })
const postLocal = computed({ get: () => props.postScripts, set: (v) => emit('update:postScripts', v) })

const compileResult = ref<{ resolved_workloads: any[]; stages: any[]; estimated_duration_seconds: number; total_steps: number } | null>(null)
const compiling = ref(false)
const saving = ref(false)
const saveError = ref<string | null>(null)

const resolvedCount = computed(() => props.previewRows.filter((r) => r.status === 'resolved').length)
const canSave = computed(() => !!nameLocal.value.trim() && resolvedCount.value > 0)

async function compile() {
  compiling.value = true
  try {
    const { data } = await drApi.wizardCompile({
      preview_rows: props.previewRows,
      pre_scripts: preLocal.value.filter((s) => s.name || s.command),
      post_scripts: postLocal.value.filter((s) => s.name || s.command),
    })
    compileResult.value = data
  } finally {
    compiling.value = false
  }
}

async function save(initialStatus: 'draft' | 'ready') {
  if (!compileResult.value) await compile()
  saving.value = true
  saveError.value = null
  try {
    const tsIso = new Date(props.timestamp).toISOString()
    const body: any = {
      name: nameLocal.value.trim(),
      description: descLocal.value.trim() || null,
      is_dynamic: props.isDynamic,
      tag_filters: props.isDynamic ? props.rule : [],
      workload_ids: props.workloadIds || [],
      resolved_workloads: compileResult.value!.resolved_workloads,
      stages: compileResult.value!.stages,
      pre_scripts: preLocal.value.filter((s) => s.name || s.command),
      post_scripts: postLocal.value.filter((s) => s.name || s.command),
      desired_timestamp: tsIso,
      estimated_duration_seconds: compileResult.value!.estimated_duration_seconds,
    }
    if (initialStatus === 'draft') body.status = 'draft'
    const { data } = await drApi.createPlan(body)
    emit('created', data.id)
  } catch (e: any) {
    saveError.value = e?.response?.data?.detail || e?.message || 'Save failed'
  } finally {
    saving.value = false
  }
}

function formatDuration(sec: number): string {
  if (!sec) return '—'
  if (sec < 60) return `${sec}s`
  if (sec < 3600) return `${Math.round(sec / 60)} min`
  const h = Math.floor(sec / 3600)
  const m = Math.round((sec % 3600) / 60)
  return m ? `${h}h ${m}m` : `${h}h`
}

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

onMounted(compile)
</script>

<style scoped>
.step4 { display:flex; flex-direction:column; gap:14px; }
.card-title { font-size:14px; margin:0; font-weight:600; }
.card-sub   { font-size:12px; color:var(--color-text-muted); }

.meta-card { padding:14px 18px; display:flex; flex-direction:column; gap:10px; }
.form-row { display:flex; flex-direction:column; gap:4px; }
.form-row label { font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); }
.form-row input, .form-row textarea { padding:7px 10px; border:1px solid var(--color-border); border-radius:5px; background:var(--color-bg); color:var(--color-text); font-size:13px; font-family:inherit; }
.dynamic-row { background:var(--color-info-bg); padding:10px 12px; border-radius:5px; border-left:3px solid #049fd4; }
.dyn-title { font-size:12px; font-weight:700; color:#049fd4; }
.dyn-desc { font-size:11px; color:var(--color-text-muted); margin-top:2px; }

.stage-card { padding:14px 18px; }
.stage-head { display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:14px; }
.stage-meta { display:flex; align-items:center; gap:10px; font-size:12px; color:var(--color-text-muted); }
.btn-sm { padding:4px 10px; font-size:12px; }
.loading-state { padding:30px; text-align:center; color:var(--color-text-muted); }

.stage-timeline { display:flex; flex-direction:column; gap:14px; }
.stage-block { display:flex; gap:14px; align-items:flex-start; }
.stage-marker { display:flex; flex-direction:column; align-items:center; flex-shrink:0; }
.stage-num { width:32px; height:32px; border-radius:50%; background:#049fd4; color:#fff; display:flex; align-items:center; justify-content:center; font-size:14px; font-weight:700; }
.stage-line { width:1px; flex:1; min-height:14px; background:var(--color-border); margin-top:4px; }
.stage-block:last-child .stage-line { display:none; }
.stage-body { flex:1; min-width:0; padding-bottom:8px; }
.stage-name { font-size:13px; font-weight:700; margin-bottom:6px; color:var(--color-text); }
.stage-steps { display:flex; flex-direction:column; gap:4px; }
.step-pill { display:flex; align-items:center; gap:8px; padding:6px 10px; background:var(--color-surface-2); border-radius:5px; font-size:12px; }
.step-type { padding:1px 6px; border-radius:9px; font-size:10px; font-weight:600; text-transform:uppercase; background:var(--color-surface); color:var(--color-text-muted); border:1px solid var(--color-border); }
.st-storage { background:#fff5e6; color:#c66400; border-color:transparent; }
.st-vm      { background:var(--color-info-bg); color:var(--color-info); border-color:transparent; }
.st-host    { background:#f0eafc; color:#7e3ff2; border-color:transparent; }
.st-script  { background:#eafff0; color:#1d8a4a; border-color:transparent; }
.step-name { flex:1; min-width:0; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.step-meta { font-size:10px; color:var(--color-text-muted); }

.scripts-card { padding:14px 18px; }
.scripts-head { display:flex; align-items:baseline; gap:10px; margin-bottom:10px; }
.scripts-grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.script-col { display:flex; flex-direction:column; gap:6px; }
.sc-title { font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); }
.script-entry { display:flex; gap:4px; }
.script-entry input { flex:1; min-width:0; padding:5px 8px; border:1px solid var(--color-border); border-radius:4px; font-size:12px; background:var(--color-bg); color:var(--color-text); }
.icon-btn { width:26px; height:26px; display:flex; align-items:center; justify-content:center; border:1px solid var(--color-border); background:var(--color-surface); border-radius:4px; color:var(--color-text-muted); cursor:pointer; }
.icon-btn:hover { color:var(--color-danger); }
.btn-link { background:none; border:none; color:#049fd4; cursor:pointer; font-size:12px; padding:4px 0; text-align:left; }

.summary-tile { padding:14px 18px; display:flex; gap:36px; }
.st-item { display:flex; flex-direction:column; gap:2px; }
.st-label { font-size:10px; color:var(--color-text-muted); text-transform:uppercase; letter-spacing:0.04em; }
.st-val { font-size:18px; font-weight:700; color:var(--color-text); }

.error-msg { font-size:12px; color:var(--color-danger); background:var(--color-danger-bg); padding:8px 12px; border-radius:5px; margin:0; }

.step-footer { display:flex; justify-content:space-between; padding:12px 0; }
.footer-actions { display:flex; gap:8px; }
</style>
