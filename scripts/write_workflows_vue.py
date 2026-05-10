
content = r'''<template>
  <AppLayout>
    <div class="page-wrap">
      <!-- Header -->
      <div class="page-header">
        <div>
          <h1 class="page-title">Workflows</h1>
          <div class="page-sub">Automation &amp; script execution</div>
        </div>
        <div class="header-actions">
          <button v-if="activeTab === 'scripts'" class="btn btn-primary" @click="openUpload">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M10 3v10M6 7l4-4 4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 14v2a1 1 0 001 1h10a1 1 0 001-1v-2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Upload Script
          </button>
          <button v-if="activeTab === 'workflows'" class="btn btn-primary" @click="openCreate">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M10 4v12M4 10h12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            New Workflow
          </button>
        </div>
      </div>

      <!-- Tabs -->
      <div class="tab-bar">
        <button :class="['tab-btn', activeTab === 'scripts' && 'active']" @click="activeTab = 'scripts'">
          Scripts <span class="tab-count">{{ scripts.length }}</span>
        </button>
        <button :class="['tab-btn', activeTab === 'workflows' && 'active']" @click="activeTab = 'workflows'">
          Workflows <span class="tab-count">{{ workflows.length }}</span>
        </button>
        <button :class="['tab-btn', activeTab === 'executions' && 'active']" @click="activeTab = 'executions'; loadExecutions()">
          Recent Executions
        </button>
      </div>

      <!-- Scripts Tab -->
      <div v-if="activeTab === 'scripts'" class="content-card">
        <div v-if="loadingScripts" class="empty-state"><div class="spinner"></div><span>Loading…</span></div>
        <div v-else-if="scripts.length === 0" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><rect x="10" y="6" width="28" height="36" rx="2" stroke="#9ba8b8" stroke-width="1.5"/><path d="M16 16h16M16 22h16M16 28h10" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
          <p class="empty-text">No scripts uploaded</p>
          <p class="empty-sub">Upload Python or PowerShell scripts to run them manually or use in workflows.</p>
        </div>
        <table v-else class="data-table">
          <thead><tr><th>Name</th><th>Language</th><th>Size</th><th>Description</th><th>Uploaded</th><th>Actions</th></tr></thead>
          <tbody>
            <tr v-for="s in scripts" :key="s.id">
              <td class="fw-500">{{ s.name }}</td>
              <td><span :class="['badge', s.language === 'python' ? 'badge-info' : 'badge-primary']">{{ s.language }}</span></td>
              <td class="text-muted">{{ formatSize(s.size) }}</td>
              <td class="text-muted">{{ s.description || '—' }}</td>
              <td class="text-muted">{{ formatDate(s.created_at) }}</td>
              <td>
                <div class="row-actions">
                  <button class="btn btn-sm btn-secondary" @click="viewScript(s)">View</button>
                  <button class="btn btn-sm btn-secondary" @click="runScriptNow(s)">Run</button>
                  <button class="btn btn-sm btn-danger-ghost" @click="deleteScript(s)">Delete</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Workflows Tab -->
      <div v-if="activeTab === 'workflows'" class="content-card">
        <div v-if="loadingWorkflows" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="workflows.length === 0" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><circle cx="10" cy="24" r="5" stroke="#9ba8b8" stroke-width="1.5"/><circle cx="38" cy="12" r="5" stroke="#9ba8b8" stroke-width="1.5"/><circle cx="38" cy="36" r="5" stroke="#9ba8b8" stroke-width="1.5"/><path d="M15 22l18-8M15 26l18 8" stroke="#9ba8b8" stroke-width="1.5"/></svg>
          <p class="empty-text">No workflows defined</p>
          <p class="empty-sub">Chain scripts, API calls, and conditions into automated sequences.</p>
        </div>
        <table v-else class="data-table">
          <thead><tr><th>Name</th><th>Trigger</th><th>Steps</th><th>Status</th><th>Created</th><th>Actions</th></tr></thead>
          <tbody>
            <tr v-for="w in workflows" :key="w.id">
              <td>
                <div class="fw-500">{{ w.name }}</div>
                <div v-if="w.description" class="name-sub">{{ w.description }}</div>
              </td>
              <td><span class="badge badge-info">{{ w.trigger_type }}</span></td>
              <td class="text-muted">{{ w.steps.length }} step{{ w.steps.length !== 1 ? 's' : '' }}</td>
              <td><span :class="w.enabled ? 'badge badge-success' : 'badge badge-inactive'">{{ w.enabled ? 'Enabled' : 'Disabled' }}</span></td>
              <td class="text-muted">{{ formatDate(w.created_at) }}</td>
              <td>
                <div class="row-actions">
                  <button class="btn btn-sm btn-primary" @click="triggerWorkflow(w)">Run Now</button>
                  <button class="btn btn-sm btn-secondary" @click="editWorkflow(w)">Edit</button>
                  <button class="btn btn-sm btn-secondary" @click="viewExecs(w)">History</button>
                  <button class="btn btn-sm btn-danger-ghost" @click="deleteWorkflow(w)">Delete</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Executions Tab -->
      <div v-if="activeTab === 'executions'" class="content-card">
        <div v-if="loadingExecs" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="executions.length === 0" class="empty-state"><p class="empty-text">No recent executions</p></div>
        <table v-else class="data-table">
          <thead><tr><th>ID</th><th>Workflow</th><th>Status</th><th>Started</th><th>Duration</th><th>Actions</th></tr></thead>
          <tbody>
            <tr v-for="e in executions" :key="e.id">
              <td class="mono text-muted">{{ e.id.slice(0,8) }}…</td>
              <td class="mono text-muted">{{ e.workflow_id.slice(0,8) }}…</td>
              <td><span :class="execStatusBadge(e.status)">{{ e.status }}</span></td>
              <td class="text-muted">{{ formatDate(e.started_at) }}</td>
              <td class="text-muted">{{ calcDuration(e) }}</td>
              <td><button class="btn btn-sm btn-secondary" @click="viewExecDetail(e)">View</button></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <Teleport to="body">
      <!-- Upload Script -->
      <div v-if="showUpload" class="modal-backdrop" @click.self="showUpload = false">
        <div class="modal-dialog">
          <div class="modal-header"><span class="modal-title">Upload Script</span><button class="modal-close" @click="showUpload = false">&#x2715;</button></div>
          <div class="modal-body">
            <div class="form-group">
              <label class="form-label">Script File</label>
              <div class="file-drop" :class="{ 'has-file': uploadForm.file }" @click="$refs.fileInput.click()" @dragover.prevent @drop.prevent="handleDrop">
                <svg v-if="!uploadForm.file" viewBox="0 0 24 24" fill="none" class="drop-icon"><path d="M12 4v12M8 8l4-4 4 4" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 17v2a1 1 0 001 1h14a1 1 0 001-1v-2" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
                <span v-if="!uploadForm.file" class="drop-text">Drop .py or .ps1 file here, or click to browse</span>
                <span v-else class="drop-file">{{ uploadForm.file.name }} ({{ formatSize(uploadForm.file.size) }})</span>
                <input ref="fileInput" type="file" accept=".py,.ps1,.sh" style="display:none" @change="handleFileSelect" />
              </div>
            </div>
            <div class="form-row">
              <div class="form-group" style="flex:1">
                <label class="form-label">Language</label>
                <select v-model="uploadForm.language" class="form-select">
                  <option value="python">Python</option>
                  <option value="powershell">PowerShell</option>
                  <option value="bash">Bash</option>
                </select>
              </div>
            </div>
            <div class="form-group">
              <label class="form-label">Description <span class="optional">(optional)</span></label>
              <input v-model="uploadForm.description" type="text" class="form-input" placeholder="What does this script do?" />
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="showUpload = false">Cancel</button>
            <button class="btn btn-primary" :disabled="!uploadForm.file || uploading" @click="submitUpload">{{ uploading ? 'Uploading…' : 'Upload' }}</button>
          </div>
        </div>
      </div>

      <!-- Script Viewer -->
      <div v-if="viewingScript" class="modal-backdrop" @click.self="viewingScript = null">
        <div class="modal-dialog modal-lg">
          <div class="modal-header"><span class="modal-title">{{ viewingScript.name }}</span><button class="modal-close" @click="viewingScript = null">&#x2715;</button></div>
          <div class="modal-body p0"><pre class="script-viewer">{{ viewingScript.content }}</pre></div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="viewingScript = null">Close</button>
            <button class="btn btn-primary" @click="runScriptNow(viewingScript); viewingScript = null">Run Now</button>
          </div>
        </div>
      </div>

      <!-- Quick Run -->
      <div v-if="runningScript" class="modal-backdrop" @click.self="runningScript = null">
        <div class="modal-dialog">
          <div class="modal-header"><span class="modal-title">Run: {{ runningScript.name }}</span><button class="modal-close" @click="runningScript = null">&#x2715;</button></div>
          <div class="modal-body">
            <div v-if="runForm.status === 'running'" class="exec-running"><div class="spinner"></div><span>Running…</span></div>
            <div v-else-if="runForm.result">
              <div class="result-header"><span :class="execStatusBadge(runForm.status)">{{ runForm.status }}</span></div>
              <pre class="exec-output">{{ formatExecOutput(runForm.result) }}</pre>
            </div>
            <div v-else>
              <p class="form-help">Script runs in an isolated Docker container.</p>
              <div class="info-box">
                <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#049fd4" stroke-width="1.2"/><path d="M8 7v4" stroke="#049fd4" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="5.5" r="0.7" fill="#049fd4"/></svg>
                No network access. Output limited to 10KB.
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="runningScript = null; resetRunForm()">Close</button>
            <button v-if="!runForm.result && runForm.status !== 'running'" class="btn btn-primary" @click="submitRun">Run</button>
          </div>
        </div>
      </div>

      <!-- Create/Edit Workflow -->
      <div v-if="showWorkflowModal" class="modal-backdrop" @click.self="closeWorkflowModal">
        <div class="modal-dialog modal-xl">
          <div class="modal-header"><span class="modal-title">{{ editingWorkflow ? 'Edit Workflow' : 'New Workflow' }}</span><button class="modal-close" @click="closeWorkflowModal">&#x2715;</button></div>
          <div class="modal-body">
            <div class="wf-grid">
              <div class="wf-meta">
                <div class="form-group">
                  <label class="form-label">Name <span class="required">*</span></label>
                  <input v-model="wfForm.name" type="text" class="form-input" placeholder="e.g. Daily Health Check" />
                </div>
                <div class="form-group">
                  <label class="form-label">Description</label>
                  <textarea v-model="wfForm.description" class="form-textarea" rows="2" placeholder="What does this workflow do?"></textarea>
                </div>
                <div class="form-group">
                  <label class="form-label">Trigger</label>
                  <select v-model="wfForm.trigger_type" class="form-select">
                    <option value="manual">Manual</option>
                    <option value="schedule">Scheduled</option>
                    <option value="entity_event">Entity Event</option>
                  </select>
                </div>
                <div v-if="wfForm.trigger_type === 'schedule'" class="form-group">
                  <label class="form-label">Cron</label>
                  <input v-model="wfForm.trigger_config.cron" type="text" class="form-input mono" placeholder="0 6 * * *" />
                </div>
                <div v-if="wfForm.trigger_type === 'entity_event'" class="form-group">
                  <label class="form-label">Event Type</label>
                  <input v-model="wfForm.trigger_config.event_type" type="text" class="form-input" placeholder="entity.created" />
                </div>
                <div class="form-group">
                  <label class="form-label" style="display:flex;align-items:center;gap:6px">
                    <input type="checkbox" v-model="wfForm.enabled" class="form-check" /> Enabled
                  </label>
                </div>
              </div>
              <div class="wf-steps">
                <div class="steps-header">
                  <span class="steps-title">Steps</span>
                  <button class="btn btn-sm btn-secondary" @click="addStep">+ Add Step</button>
                </div>
                <div v-if="wfForm.steps.length === 0" class="steps-empty">No steps yet. Add a step to define what this workflow does.</div>
                <div v-for="(step, idx) in wfForm.steps" :key="idx" class="step-card">
                  <div class="step-head">
                    <span class="step-num">{{ idx + 1 }}</span>
                    <select v-model="step.type" class="form-select step-type">
                      <option value="run-script">Run Script</option>
                      <option value="call-api">Call API</option>
                      <option value="wait-condition">Wait for Condition</option>
                      <option value="send-notification">Send Notification</option>
                    </select>
                    <button class="step-remove" @click="removeStep(idx)">&#x2715;</button>
                  </div>
                  <div v-if="step.type === 'run-script'" class="step-body">
                    <div class="form-group">
                      <label class="form-label">Script</label>
                      <select v-model="step.script_id" class="form-select">
                        <option value="">— select a script —</option>
                        <option v-for="s in scripts" :key="s.id" :value="s.id">{{ s.name }} ({{ s.language }})</option>
                      </select>
                    </div>
                  </div>
                  <div v-else-if="step.type === 'call-api'" class="step-body">
                    <div class="form-row">
                      <select v-model="step.method" class="form-select" style="width:90px;flex-shrink:0">
                        <option>GET</option><option>POST</option><option>PUT</option><option>DELETE</option>
                      </select>
                      <input v-model="step.url" type="text" class="form-input" style="flex:1" placeholder="https://..." />
                    </div>
                  </div>
                  <div v-else-if="step.type === 'wait-condition'" class="step-body">
                    <div class="form-group">
                      <label class="form-label">Health Check URL</label>
                      <input v-model="step.condition" type="text" class="form-input" placeholder="http://service/health" />
                    </div>
                    <div class="form-row">
                      <div class="form-group" style="flex:1"><label class="form-label">Timeout (s)</label><input v-model.number="step.timeout_seconds" type="number" class="form-input" /></div>
                      <div class="form-group" style="flex:1"><label class="form-label">Poll Interval (s)</label><input v-model.number="step.poll_interval_seconds" type="number" class="form-input" /></div>
                    </div>
                  </div>
                  <div v-else-if="step.type === 'send-notification'" class="step-body">
                    <div class="form-group">
                      <label class="form-label">Message</label>
                      <input v-model="step.message" type="text" class="form-input" placeholder="Notification text" />
                    </div>
                  </div>
                  <div class="step-options">
                    <label class="form-label">Retries</label>
                    <input v-model.number="step.retries" type="number" min="0" max="5" class="form-input" style="width:60px;padding:4px 8px" />
                    <label class="form-label" style="margin-left:12px;display:flex;align-items:center;gap:4px">
                      <input type="checkbox" v-model="step.continue_on_failure" class="form-check" /> Continue on failure
                    </label>
                  </div>
                </div>
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="closeWorkflowModal">Cancel</button>
            <button class="btn btn-primary" :disabled="!wfForm.name.trim() || savingWf" @click="saveWorkflow">{{ savingWf ? 'Saving…' : (editingWorkflow ? 'Save Changes' : 'Create Workflow') }}</button>
          </div>
        </div>
      </div>

      <!-- Execution Detail -->
      <div v-if="detailExec" class="detail-overlay" @click.self="detailExec = null">
        <div class="detail-panel">
          <div class="dp-header"><span class="dp-title">Execution Detail</span><button class="modal-close" @click="detailExec = null">&#x2715;</button></div>
          <div class="dp-body">
            <div class="kv-row"><span class="kv-key">ID</span><span class="kv-val mono">{{ detailExec.id }}</span></div>
            <div class="kv-row"><span class="kv-key">Status</span><span :class="execStatusBadge(detailExec.status)">{{ detailExec.status }}</span></div>
            <div class="kv-row"><span class="kv-key">Started</span><span class="kv-val">{{ formatDate(detailExec.started_at) }}</span></div>
            <div class="kv-row"><span class="kv-key">Duration</span><span class="kv-val">{{ calcDuration(detailExec) }}</span></div>
            <div v-if="detailExec.error" class="error-box">{{ detailExec.error }}</div>
            <div v-if="detailExec.results?.length">
              <div class="section-label">Steps</div>
              <div v-for="(r, i) in detailExec.results" :key="i" class="step-result">
                <div class="step-result-head"><span class="step-num">{{ i + 1 }}</span><span :class="execStatusBadge(r.status)">{{ r.status }}</span></div>
                <pre v-if="r.result?.output" class="step-output">{{ r.result.output }}</pre>
                <div v-if="r.error" class="step-error">{{ r.error }}</div>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- History Modal -->
      <div v-if="historyWorkflow" class="modal-backdrop" @click.self="historyWorkflow = null">
        <div class="modal-dialog modal-lg">
          <div class="modal-header"><span class="modal-title">History: {{ historyWorkflow.name }}</span><button class="modal-close" @click="historyWorkflow = null">&#x2715;</button></div>
          <div class="modal-body p0">
            <div v-if="loadingHistory" class="empty-state"><div class="spinner"></div></div>
            <div v-else-if="history.length === 0" class="empty-state"><p class="empty-text">No executions yet</p></div>
            <table v-else class="data-table">
              <thead><tr><th>ID</th><th>Status</th><th>Started</th><th>Duration</th><th></th></tr></thead>
              <tbody>
                <tr v-for="e in history" :key="e.id">
                  <td class="mono text-muted">{{ e.id.slice(0,8) }}…</td>
                  <td><span :class="execStatusBadge(e.status)">{{ e.status }}</span></td>
                  <td class="text-muted">{{ formatDate(e.started_at) }}</td>
                  <td class="text-muted">{{ calcDuration(e) }}</td>
                  <td><button class="btn btn-sm btn-secondary" @click="historyWorkflow = null; viewExecDetail(e)">View</button></td>
                </tr>
              </tbody>
            </table>
          </div>
          <div class="modal-footer"><button class="btn btn-secondary" @click="historyWorkflow = null">Close</button></div>
        </div>
      </div>

      <div v-if="toast.show" :class="['toast', `toast-${toast.type}`]">{{ toast.msg }}</div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

interface Script { id: string; name: string; language: string; description: string; content: string; size: number; created_at: string; updated_at: string }
interface Workflow { id: string; name: string; description?: string; trigger_type: string; trigger_config: Record<string, any>; steps: any[]; enabled: boolean; created_at: string; updated_at: string }
interface Execution { id: string; workflow_id: string; status: string; started_at: string; completed_at?: string; results: any[]; error?: string }

const activeTab = ref<'scripts' | 'workflows' | 'executions'>('scripts')
const scripts = ref<Script[]>([])
const workflows = ref<Workflow[]>([])
const executions = ref<Execution[]>([])
const loadingScripts = ref(false)
const loadingWorkflows = ref(false)
const loadingExecs = ref(false)

const showUpload = ref(false)
const uploading = ref(false)
const uploadForm = reactive({ file: null as File | null, language: 'python', description: '' })

const viewingScript = ref<Script | null>(null)
const runningScript = ref<Script | null>(null)
const runForm = reactive<{ status: string; execId: string; result: any }>({ status: '', execId: '', result: null })

const showWorkflowModal = ref(false)
const savingWf = ref(false)
const editingWorkflow = ref<Workflow | null>(null)
const wfForm = reactive({ name: '', description: '', trigger_type: 'manual', trigger_config: {} as Record<string, any>, steps: [] as any[], enabled: true })

const detailExec = ref<Execution | null>(null)
const historyWorkflow = ref<Workflow | null>(null)
const history = ref<Execution[]>([])
const loadingHistory = ref(false)

const toast = reactive({ show: false, msg: '', type: 'success' })

function showToast(msg: string, type = 'success') {
  toast.msg = msg; toast.type = type; toast.show = true
  setTimeout(() => { toast.show = false }, 3500)
}

async function loadScripts() {
  loadingScripts.value = true
  try { scripts.value = (await axios.get('/api/v1/scripts')).data }
  catch { showToast('Failed to load scripts', 'error') }
  finally { loadingScripts.value = false }
}

async function loadWorkflows() {
  loadingWorkflows.value = true
  try { workflows.value = (await axios.get('/api/v1/workflows')).data }
  catch { showToast('Failed to load workflows', 'error') }
  finally { loadingWorkflows.value = false }
}

async function loadExecutions() {
  loadingExecs.value = true
  try { executions.value = (await axios.get('/api/v1/executions')).data }
  catch { }
  finally { loadingExecs.value = false }
}

onMounted(() => { loadScripts(); loadWorkflows() })

function openUpload() { uploadForm.file = null; uploadForm.language = 'python'; uploadForm.description = ''; showUpload.value = true }
function handleFileSelect(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0]
  if (f) { uploadForm.file = f; if (f.name.endsWith('.ps1')) uploadForm.language = 'powershell' }
}
function handleDrop(e: DragEvent) {
  const f = e.dataTransfer?.files?.[0]
  if (f) { uploadForm.file = f; if (f.name.endsWith('.ps1')) uploadForm.language = 'powershell' }
}
async function submitUpload() {
  if (!uploadForm.file) return
  uploading.value = true
  try {
    const fd = new FormData()
    fd.append('file', uploadForm.file)
    fd.append('language', uploadForm.language)
    fd.append('description', uploadForm.description)
    await axios.post('/api/v1/scripts', fd)
    await loadScripts(); showUpload.value = false; showToast('Script uploaded')
  } catch { showToast('Upload failed', 'error') }
  finally { uploading.value = false }
}
async function deleteScript(s: Script) {
  if (!confirm(`Delete script "${s.name}"?`)) return
  await axios.delete(`/api/v1/scripts/${s.id}`); await loadScripts(); showToast('Script deleted')
}
function viewScript(s: Script) { viewingScript.value = s }
function runScriptNow(s: Script) { runningScript.value = s; resetRunForm() }
function resetRunForm() { Object.assign(runForm, { status: '', execId: '', result: null }) }
async function submitRun() {
  if (!runningScript.value) return
  runForm.status = 'running'
  try {
    const r = (await axios.post(`/api/v1/scripts/${runningScript.value.id}/run`, {})).data
    runForm.execId = r.execution_id; pollExec(r.execution_id)
  } catch (e: any) { runForm.status = 'failed'; runForm.result = { error: e.message } }
}
async function pollExec(execId: string) {
  for (let i = 0; i < 60; i++) {
    await new Promise(r => setTimeout(r, 2000))
    try {
      const e = (await axios.get(`/api/v1/workflows/executions/${execId}`)).data
      if (e.status !== 'running') { runForm.status = e.status; runForm.result = e; return }
    } catch { }
  }
  runForm.status = 'timeout'
}
function formatExecOutput(result: any): string {
  const r = result?.results?.[0]?.result
  if (r?.output) return r.output
  if (result?.error) return result.error
  return JSON.stringify(result, null, 2)
}

function openCreate() { editingWorkflow.value = null; Object.assign(wfForm, { name: '', description: '', trigger_type: 'manual', trigger_config: {}, steps: [], enabled: true }); showWorkflowModal.value = true }
function editWorkflow(w: Workflow) { editingWorkflow.value = w; Object.assign(wfForm, { name: w.name, description: w.description ?? '', trigger_type: w.trigger_type, trigger_config: { ...w.trigger_config }, steps: w.steps.map(s => ({ ...s })), enabled: w.enabled }); showWorkflowModal.value = true }
function closeWorkflowModal() { showWorkflowModal.value = false }
function addStep() { wfForm.steps.push({ type: 'run-script', script_id: '', retries: 0, continue_on_failure: false }) }
function removeStep(idx: number) { wfForm.steps.splice(idx, 1) }
async function saveWorkflow() {
  if (!wfForm.name.trim()) return
  savingWf.value = true
  try {
    const payload = { name: wfForm.name, description: wfForm.description || undefined, trigger_type: wfForm.trigger_type, trigger_config: wfForm.trigger_config, steps: wfForm.steps, enabled: wfForm.enabled }
    if (editingWorkflow.value) { await axios.put(`/api/v1/workflows/${editingWorkflow.value.id}`, payload) }
    else { await axios.post('/api/v1/workflows', payload) }
    await loadWorkflows(); closeWorkflowModal(); showToast(editingWorkflow.value ? 'Workflow updated' : 'Workflow created')
  } catch { showToast('Save failed', 'error') }
  finally { savingWf.value = false }
}
async function deleteWorkflow(w: Workflow) {
  if (!confirm(`Delete workflow "${w.name}"?`)) return
  await axios.delete(`/api/v1/workflows/${w.id}`); await loadWorkflows(); showToast('Workflow deleted')
}
async function triggerWorkflow(w: Workflow) {
  try {
    const r = (await axios.post(`/api/v1/workflows/${w.id}/trigger`)).data
    showToast(`Execution started: ${r.execution_id.slice(0, 8)}`); activeTab.value = 'executions'; loadExecutions()
  } catch { showToast('Trigger failed', 'error') }
}
async function viewExecs(w: Workflow) {
  historyWorkflow.value = w; loadingHistory.value = true; history.value = []
  try { history.value = (await axios.get(`/api/v1/workflows/${w.id}/executions`)).data }
  catch { } finally { loadingHistory.value = false }
}
function viewExecDetail(e: Execution) { detailExec.value = e }

function execStatusBadge(s: string) {
  const m: Record<string, string> = { completed: 'badge badge-success', running: 'badge badge-info', failed: 'badge badge-danger', pending: 'badge badge-inactive' }
  return m[s] || 'badge badge-inactive'
}
function formatSize(b: number) { return b < 1024 ? `${b} B` : b < 1048576 ? `${(b/1024).toFixed(1)} KB` : `${(b/1048576).toFixed(1)} MB` }
function formatDate(iso: string) { return new Date(iso).toLocaleString(undefined, { month: 'short', day: '2-digit', hour: '2-digit', minute: '2-digit' }) }
function calcDuration(e: Execution) {
  if (!e.completed_at) return e.status === 'running' ? 'Running…' : '—'
  const ms = new Date(e.completed_at).getTime() - new Date(e.started_at).getTime()
  if (ms < 1000) return `${ms}ms`; if (ms < 60000) return `${(ms/1000).toFixed(1)}s`
  return `${Math.floor(ms/60000)}m ${Math.floor((ms%60000)/1000)}s`
}
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.header-actions { display: flex; gap: 8px; }
.tab-bar { display: flex; border-bottom: 1px solid var(--color-border); padding: 0 28px; background: var(--color-surface); }
.tab-btn { padding: 10px 18px; font-size: 13px; font-weight: 500; color: var(--color-text-muted); border: none; background: none; cursor: pointer; border-bottom: 2px solid transparent; margin-bottom: -1px; }
.tab-btn.active { color: var(--color-blue); border-bottom-color: var(--color-blue); }
.tab-btn:hover:not(.active) { color: var(--color-text); }
.tab-count { background: #eef2f7; border-radius: 10px; padding: 1px 7px; font-size: 11px; margin-left: 6px; }
.content-card { flex: 1; background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 16px 28px; overflow: auto; }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 64px 24px; gap: 12px; }
.empty-icon { width: 48px; height: 48px; }
.empty-text { font-size: 14px; font-weight: 500; color: var(--color-text); margin: 0; }
.empty-sub { font-size: 12px; color: var(--color-text-muted); text-align: center; max-width: 400px; margin: 0; }
.data-table { width: 100%; border-collapse: collapse; }
.data-table th { padding: 10px 14px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); background: #f8f9fb; text-align: left; white-space: nowrap; }
.data-table td { padding: 11px 14px; font-size: 13px; color: var(--color-text); border-bottom: 1px solid #f0f2f5; vertical-align: middle; }
.data-table tbody tr:hover { background: #f8fafc; }
.data-table tbody tr:last-child td { border-bottom: none; }
.fw-500 { font-weight: 500; }
.name-sub { font-size: 11px; color: var(--color-text-muted); }
.text-muted { color: var(--color-text-muted); }
.mono { font-family: 'Consolas', 'Courier New', monospace; font-size: 12px; }
.row-actions { display: flex; gap: 6px; align-items: center; }
.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; transition: background 0.15s; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-primary { background: var(--color-blue); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover { background: #f5f7fa; }
.btn-danger-ghost { background: none; color: #e2231a; border: 1px solid #fcd3d1; }
.btn-danger-ghost:hover { background: #fff5f5; }
.btn-sm { padding: 4px 10px; font-size: 12px; }
.btn-icon { width: 16px; height: 16px; }
.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-success { background: #e8f8f1; color: #1a7a4a; }
.badge-danger { background: #fce9e8; color: #b91c1c; }
.badge-info { background: #e6f6fc; color: #0369a1; }
.badge-primary { background: #e0edfa; color: #1e4d8c; }
.badge-inactive { background: #f0f2f5; color: #6b7a8f; }
.modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.4); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.modal-dialog { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.18); width: 520px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; }
.modal-lg { width: 720px; }
.modal-xl { width: 900px; }
.modal-header { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); }
.modal-title { font-size: 15px; font-weight: 600; color: var(--color-text); }
.modal-close { background: none; border: none; font-size: 16px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-close:hover { background: #f0f2f5; }
.modal-body { padding: 20px; overflow-y: auto; flex: 1; }
.modal-body.p0 { padding: 0; }
.modal-footer { padding: 14px 20px; border-top: 1px solid var(--color-border); display: flex; justify-content: flex-end; gap: 8px; }
.form-group { margin-bottom: 14px; }
.form-row { display: flex; gap: 12px; align-items: flex-start; }
.form-label { display: block; font-size: 12px; font-weight: 600; color: var(--color-text-muted); margin-bottom: 5px; text-transform: uppercase; letter-spacing: 0.04em; }
.form-input { width: 100%; padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; }
.form-input:focus { outline: none; border-color: var(--color-blue); box-shadow: 0 0 0 2px rgba(4,159,212,0.15); }
.form-select { width: 100%; padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; }
.form-textarea { width: 100%; padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); resize: vertical; box-sizing: border-box; }
.form-check { width: 14px; height: 14px; accent-color: var(--color-blue); }
.form-help { font-size: 12px; color: var(--color-text-muted); margin: 0 0 12px; }
.optional { font-weight: 400; color: #aaa; }
.required { color: #e2231a; }
.file-drop { border: 2px dashed var(--color-border); border-radius: 6px; padding: 32px 20px; text-align: center; cursor: pointer; transition: border-color 0.15s; }
.file-drop:hover { border-color: var(--color-blue); }
.file-drop.has-file { border-color: #2bb573; background: #f0fdf7; }
.drop-icon { width: 32px; height: 32px; margin: 0 auto 8px; display: block; }
.drop-text { font-size: 13px; color: var(--color-text-muted); }
.drop-file { font-size: 13px; font-weight: 500; color: #1a7a4a; }
.script-viewer { background: #0d1117; color: #c9d1d9; font-family: 'Consolas', monospace; font-size: 12px; padding: 20px; margin: 0; overflow: auto; max-height: 480px; white-space: pre; }
.exec-running { display: flex; align-items: center; gap: 12px; padding: 20px; color: var(--color-text-muted); }
.result-header { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.exec-output { background: #0d1117; color: #c9d1d9; font-family: 'Consolas', monospace; font-size: 12px; padding: 14px; border-radius: 4px; overflow: auto; max-height: 300px; white-space: pre-wrap; margin: 0; }
.info-box { display: flex; align-items: flex-start; gap: 8px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 4px; padding: 10px 12px; font-size: 12px; color: #0369a1; margin-top: 12px; }
.info-box svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }
.wf-grid { display: grid; grid-template-columns: 280px 1fr; gap: 24px; min-height: 420px; }
.wf-meta { border-right: 1px solid var(--color-border); padding-right: 24px; }
.steps-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.steps-title { font-size: 13px; font-weight: 600; color: var(--color-text); }
.steps-empty { font-size: 12px; color: var(--color-text-muted); padding: 24px; text-align: center; border: 1px dashed var(--color-border); border-radius: 4px; }
.step-card { border: 1px solid var(--color-border); border-radius: 4px; margin-bottom: 10px; overflow: hidden; }
.step-head { display: flex; align-items: center; gap: 8px; padding: 8px 12px; background: #f8f9fb; border-bottom: 1px solid var(--color-border); }
.step-num { width: 20px; height: 20px; background: var(--color-blue); color: #fff; border-radius: 50%; font-size: 11px; font-weight: 700; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.step-type { flex: 1; }
.step-remove { background: none; border: none; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; font-size: 13px; }
.step-remove:hover { background: #fee2e2; color: #e2231a; }
.step-body { padding: 12px; }
.step-options { display: flex; align-items: center; gap: 8px; padding: 8px 12px; border-top: 1px solid #f0f2f5; font-size: 12px; }
.detail-overlay { position: fixed; inset: 0; background: rgba(0,0,0,0.3); z-index: 1000; display: flex; justify-content: flex-end; }
.detail-panel { width: 480px; background: #fff; height: 100%; overflow-y: auto; box-shadow: -4px 0 16px rgba(0,0,0,0.12); display: flex; flex-direction: column; }
.dp-header { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; }
.dp-title { font-size: 14px; font-weight: 600; color: var(--color-text); }
.dp-body { padding: 20px; flex: 1; }
.kv-row { display: flex; justify-content: space-between; align-items: center; padding: 8px 0; border-bottom: 1px solid #f0f2f5; font-size: 13px; }
.kv-key { font-weight: 600; color: var(--color-text-muted); font-size: 12px; }
.kv-val { color: var(--color-text); }
.error-box { background: #fce9e8; border: 1px solid #f8b4b0; border-radius: 4px; padding: 10px 12px; font-size: 12px; color: #b91c1c; margin: 12px 0; white-space: pre-wrap; }
.section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--color-text-muted); margin: 16px 0 8px; }
.step-result { border: 1px solid var(--color-border); border-radius: 4px; margin-bottom: 8px; overflow: hidden; }
.step-result-head { display: flex; align-items: center; gap: 8px; padding: 8px 12px; background: #f8f9fb; border-bottom: 1px solid var(--color-border); }
.step-output { background: #0d1117; color: #c9d1d9; font-family: 'Consolas', monospace; font-size: 12px; padding: 10px; margin: 0; overflow: auto; max-height: 200px; white-space: pre-wrap; }
.step-error { padding: 8px 12px; font-size: 12px; color: #b91c1c; }
.spinner { width: 20px; height: 20px; border: 2px solid var(--color-border); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.toast { position: fixed; bottom: 24px; right: 24px; padding: 12px 20px; border-radius: 5px; font-size: 13px; font-weight: 500; z-index: 9999; box-shadow: 0 4px 12px rgba(0,0,0,0.15); }
.toast-success { background: #2bb573; color: #fff; }
.toast-error { background: #e2231a; color: #fff; }
</style>
'''

with open(r"G:\Other computers\My Computer\Claude-projects\Project-Zenith2\frontend\src\views\Workflows.vue", "w", encoding="utf-8") as f:
    f.write(content)
print(f"Written: {len(content)} bytes")
