<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">Secrets Vault</h1>
          <div class="page-sub">AES-256-GCM encrypted credential storage. Values never leave the vault unencrypted.</div>
        </div>
        <div class="header-actions">
          <button class="btn btn-secondary" @click="load">
            <svg viewBox="0 0 20 20" fill="none" class="btn-icon"><path d="M4 10a6 6 0 1 0 6-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M4 6v4h4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
          <button class="btn btn-primary" @click="openAdd">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon" style="width:13px;height:13px"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Add Secret
          </button>
        </div>
      </div>

      <!-- Stats row -->
      <div class="stats-row">
        <div class="stat-chip">
          <span class="stat-num">{{ secrets.length }}</span>
          <span class="stat-lbl">Total Secrets</span>
        </div>
        <div class="stat-chip">
          <span class="stat-num">{{ sshKeyCount }}</span>
          <span class="stat-lbl">SSH Keys</span>
        </div>
        <div class="stat-chip">
          <span class="stat-num">{{ adapterCredCount }}</span>
          <span class="stat-lbl">Adapter Credentials</span>
        </div>
        <div class="stat-chip">
          <span class="stat-num">{{ otherCount }}</span>
          <span class="stat-lbl">Other</span>
        </div>
      </div>

      <!-- Secrets table -->
      <div class="card">
        <div v-if="loading" class="empty-state"><div class="spinner"></div></div>
        <div v-else-if="!secrets.length" class="empty-state">
          <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><rect x="8" y="14" width="32" height="26" rx="2" stroke="#9ba8b8" stroke-width="1.5"/><path d="M16 14v-2a8 8 0 0116 0v2" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/><circle cx="24" cy="27" r="3" stroke="#9ba8b8" stroke-width="1.5"/><path d="M24 30v4" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
          <p class="empty-text">No secrets stored</p>
          <p class="empty-sub">Add adapter credentials, SSH keys, or API tokens to the vault.</p>
        </div>
        <table v-else class="data-table">
          <thead>
            <tr>
              <th>Name / Path</th>
              <th>Category</th>
              <th>ID</th>
              <th>Value</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="s in secrets" :key="s.id">
              <td>
                <div class="secret-path">
                  <svg viewBox="0 0 16 16" fill="none" class="path-icon"><rect x="4" y="9" width="8" height="6" rx="1" stroke="currentColor" stroke-width="1.2"/><path d="M5.5 9V7a2.5 2.5 0 015 0v2" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
                  {{ s.name }}
                </div>
              </td>
              <td>
                <span :class="categoryBadge(s.name)">{{ categoryLabel(s.name) }}</span>
              </td>
              <td class="mono-sm text-muted">{{ s.id.slice(0, 8) }}…</td>
              <td>
                <div class="value-mask">
                  <span class="mask-dots">●●●●●●●●</span>
                  <button class="reveal-btn" @click="revealSecret(s)" :title="revealed[s.id] ? 'Hide' : 'Reveal'">
                    <svg v-if="!revealed[s.id]" viewBox="0 0 16 16" fill="none"><path d="M1 8s3-5 7-5 7 5 7 5-3 5-7 5-7-5-7-5z" stroke="currentColor" stroke-width="1.2"/><circle cx="8" cy="8" r="2" stroke="currentColor" stroke-width="1.2"/></svg>
                    <svg v-else viewBox="0 0 16 16" fill="none"><path d="M2 2l12 12M6.7 6.8A2 2 0 0010 10" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M1 8s3-5 7-5c1.3 0 2.5.4 3.5 1M15 8s-1.2 2-3.5 3.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
                  </button>
                  <span v-if="revealed[s.id]" class="revealed-val mono-sm">{{ revealed[s.id] }}</span>
                </div>
              </td>
              <td class="row-actions">
                <button class="icon-action danger" title="Delete" @click="confirmDelete(s)">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M3 4h10M6 4V2.5a.5.5 0 01.5-.5h3a.5.5 0 01.5.5V4M6.5 7v5M9.5 7v5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M4 4l.5 9h7l.5-9" stroke="currentColor" stroke-width="1.2"/></svg>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <div class="vault-info">
        <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#049fd4" stroke-width="1.2"/><path d="M8 7v4" stroke="#049fd4" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="5.5" r="0.7" fill="#049fd4"/></svg>
        Secrets are encrypted at rest with AES-256-GCM. The master key is derived from a hardware-bound seed at first boot.
        SSH Terminal auto-detects private keys by PEM header — store them here and reference by path.
      </div>
    </div>

    <!-- Add Secret Modal -->
    <Teleport to="body">
      <div v-if="showAdd" class="modal-backdrop" @click.self="closeAdd">
        <div class="modal-box">
          <div class="modal-head">
            <span class="modal-title">Add Secret</span>
            <button class="modal-x" @click="closeAdd">&#x2715;</button>
          </div>
          <div class="modal-body">
            <div class="field">
              <label class="field-label">Name / Path</label>
              <input v-model="form.name" class="field-input" placeholder="e.g. ssh/prod-server, adapters/my-api/token" ref="nameInput" />
              <div class="field-hint">Use path format: <code>ssh/hostname</code>, <code>adapters/type/name</code>, <code>tokens/service</code></div>
            </div>
            <div class="field">
              <label class="field-label">Secret Type</label>
              <div class="type-group">
                <button v-for="t in SECRET_TYPES" :key="t.value" :class="['type-btn', form.type === t.value && 'active']" @click="form.type = t.value; form.value = ''">
                  {{ t.label }}
                </button>
              </div>
            </div>
            <div v-if="form.type === 'sshkey'" class="field">
              <label class="field-label">SSH Private Key</label>
              <textarea v-model="form.value" class="field-input mono-input" rows="8" placeholder="-----BEGIN OPENSSH PRIVATE KEY-----
...
-----END OPENSSH PRIVATE KEY-----"></textarea>
              <div class="field-hint">Paste the full private key. The SSH Terminal will auto-detect and use key auth.</div>
            </div>
            <div v-else-if="form.type === 'password'" class="field">
              <label class="field-label">Password</label>
              <input v-model="form.value" type="password" class="field-input" placeholder="Enter password" />
            </div>
            <div v-else-if="form.type === 'token'" class="field">
              <label class="field-label">API Token / Bearer Token</label>
              <textarea v-model="form.value" class="field-input mono-input" rows="3" placeholder="eyJhbGciOiJ..."></textarea>
            </div>
            <div v-else class="field">
              <label class="field-label">Value</label>
              <textarea v-model="form.value" class="field-input" rows="3" placeholder="secret value"></textarea>
            </div>
            <div v-if="formError" class="form-err">{{ formError }}</div>
          </div>
          <div class="modal-foot">
            <button class="btn btn-secondary" @click="closeAdd">Cancel</button>
            <button class="btn btn-primary" :disabled="!form.name||!form.value||saving" @click="save">
              {{ saving ? 'Saving…' : 'Save Secret' }}
            </button>
          </div>
        </div>
      </div>

      <!-- Confirm delete -->
      <div v-if="deletingSecret" class="modal-backdrop" @click.self="deletingSecret=null">
        <div class="modal-sm">
          <div class="modal-title">Delete Secret</div>
          <p class="modal-body-text">Delete <strong>{{ deletingSecret.name }}</strong>? Adapters or terminal sessions referencing this path will lose credentials.</p>
          <div class="modal-foot">
            <button class="btn btn-secondary" @click="deletingSecret=null">Cancel</button>
            <button class="btn btn-danger" :disabled="deleteInProgress" @click="doDelete">{{ deleteInProgress ? 'Deleting…' : 'Delete' }}</button>
          </div>
        </div>
      </div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, nextTick } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

interface SecretMeta { id: string; name: string }

const SECRET_TYPES = [
  { value: 'password', label: 'Password' },
  { value: 'sshkey', label: 'SSH Private Key' },
  { value: 'token', label: 'API Token' },
  { value: 'other', label: 'Other' },
]

const secrets = ref<SecretMeta[]>([])
const loading = ref(false)
const revealed = ref<Record<string, string>>({})

const showAdd = ref(false)
const saving = ref(false)
const formError = ref('')
const nameInput = ref<HTMLInputElement | null>(null)
const form = ref({ name: '', value: '', type: 'password' })

const deletingSecret = ref<SecretMeta | null>(null)
const deleteInProgress = ref(false)

const sshKeyCount = computed(() => secrets.value.filter(s => s.name.startsWith('ssh/')).length)
const adapterCredCount = computed(() => secrets.value.filter(s => s.name.startsWith('adapters/')).length)
const otherCount = computed(() => secrets.value.filter(s => !s.name.startsWith('ssh/') && !s.name.startsWith('adapters/')).length)

function categoryLabel(name: string): string {
  if (name.startsWith('ssh/')) return 'SSH'
  if (name.startsWith('adapters/')) return 'Adapter'
  if (name.startsWith('tokens/')) return 'Token'
  return 'Other'
}

function categoryBadge(name: string): string {
  if (name.startsWith('ssh/')) return 'badge badge-info'
  if (name.startsWith('adapters/')) return 'badge badge-success'
  if (name.startsWith('tokens/')) return 'badge badge-warning'
  return 'badge badge-muted'
}

async function load() {
  loading.value = true
  try { secrets.value = (await axios.get('/api/v1/secrets')).data }
  catch { secrets.value = [] }
  finally { loading.value = false }
}

async function revealSecret(s: SecretMeta) {
  if (revealed.value[s.id]) { delete revealed.value[s.id]; return }
  try {
    const r = (await axios.get(`/api/v1/secrets/${s.name}/value`)).data
    revealed.value[s.id] = r.value || '(empty)'
  } catch { revealed.value[s.id] = '(error fetching value)' }
}

function openAdd() {
  form.value = { name: '', value: '', type: 'password' }
  formError.value = ''
  showAdd.value = true
  nextTick(() => nameInput.value?.focus())
}

function closeAdd() { showAdd.value = false; saving.value = false; formError.value = '' }

async function save() {
  if (!form.value.name.trim()) { formError.value = 'Name is required'; return }
  if (!form.value.value.trim()) { formError.value = 'Value is required'; return }
  formError.value = ''
  saving.value = true
  try {
    await axios.post('/api/v1/secrets', { name: form.value.name.trim(), value: form.value.value })
    await load()
    closeAdd()
  } catch (e: any) {
    formError.value = e.response?.data?.detail || 'Failed to save secret'
  } finally { saving.value = false }
}

function confirmDelete(s: SecretMeta) { deletingSecret.value = s }

async function doDelete() {
  if (!deletingSecret.value) return
  deleteInProgress.value = true
  try {
    await axios.delete(`/api/v1/secrets/${deletingSecret.value.name}`)
    secrets.value = secrets.value.filter(s => s.id !== deletingSecret.value!.id)
    if (revealed.value[deletingSecret.value.id]) delete revealed.value[deletingSecret.value.id]
    deletingSecret.value = null
  } catch (e: any) { alert(e.response?.data?.detail || 'Delete failed') }
  finally { deleteInProgress.value = false }
}

onMounted(load)
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; max-width: 520px; }
.header-actions { display: flex; gap: 8px; }

.stats-row { display: flex; gap: 12px; padding: 0 28px 16px; }
.stat-chip { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; padding: 12px 16px; display: flex; flex-direction: column; gap: 2px; min-width: 110px; }
.stat-num { font-size: 22px; font-weight: 700; color: var(--color-text); }
.stat-lbl { font-size: 11px; color: var(--color-text-muted); }

.card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 0 28px; overflow: hidden; }
.empty-state { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 64px 24px; gap: 12px; }
.empty-icon { width: 48px; height: 48px; }
.empty-text { font-size: 14px; font-weight: 500; color: var(--color-text); margin: 0; }
.empty-sub { font-size: 12px; color: var(--color-text-muted); text-align: center; max-width: 400px; margin: 0; }

.data-table { width: 100%; border-collapse: collapse; }
.data-table th { padding: 10px 14px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); background: #f8f9fb; text-align: left; }
.data-table td { padding: 11px 14px; font-size: 13px; border-bottom: 1px solid #f0f2f5; vertical-align: middle; }
.data-table tbody tr:hover { background: #f8fafc; }
.data-table tbody tr:last-child td { border-bottom: none; }

.secret-path { display: flex; align-items: center; gap: 7px; font-family: 'Consolas', monospace; font-size: 12px; font-weight: 600; color: var(--color-text); }
.path-icon { width: 14px; height: 14px; color: #6b7a8f; flex-shrink: 0; }

.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-info { background: #e6f5fb; color: #0369a1; }
.badge-success { background: #edf8f3; color: #166534; }
.badge-warning { background: #fef3cd; color: #92400e; }
.badge-muted { background: #f0f2f5; color: #6b7a8f; }

.mono-sm { font-family: 'Consolas', monospace; font-size: 12px; }
.text-muted { color: var(--color-text-muted); }

.value-mask { display: flex; align-items: center; gap: 8px; }
.mask-dots { color: var(--color-text-muted); letter-spacing: 2px; font-size: 12px; }
.reveal-btn { background: none; border: none; cursor: pointer; color: #9ba8b8; padding: 2px; border-radius: 3px; display: flex; align-items: center; }
.reveal-btn:hover { color: var(--color-blue); }
.reveal-btn svg { width: 14px; height: 14px; }
.revealed-val { font-family: 'Consolas', monospace; font-size: 12px; color: var(--color-text); max-width: 260px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.row-actions { text-align: right; }
.icon-action { background: none; border: none; cursor: pointer; padding: 4px; border-radius: 3px; color: #9ba8b8; display: inline-flex; align-items: center; }
.icon-action.danger:hover { color: #e2231a; background: #fff5f5; }
.icon-action svg { width: 14px; height: 14px; }

.vault-info { display: flex; align-items: flex-start; gap: 8px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 6px; margin: 12px 28px 0; padding: 12px 16px; font-size: 12px; color: #0369a1; line-height: 1.6; }
.vault-info svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }

/* Modal */
.modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.4); z-index: 1000; display: flex; align-items: center; justify-content: center; }
.modal-box { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.18); width: 480px; max-width: 96vw; display: flex; flex-direction: column; }
.modal-sm { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.18); width: 400px; max-width: 96vw; padding: 24px; }
.modal-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); }
.modal-title { font-size: 15px; font-weight: 700; color: var(--color-text); }
.modal-x { background: none; border: none; font-size: 15px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-x:hover { background: #f0f2f5; }
.modal-body { padding: 20px; display: flex; flex-direction: column; gap: 14px; }
.modal-body-text { font-size: 13px; color: var(--color-text-muted); margin: 8px 0 16px; line-height: 1.5; }
.modal-body-text strong { color: var(--color-text); }
.modal-foot { padding: 14px 20px; border-top: 1px solid var(--color-border); display: flex; justify-content: flex-end; gap: 8px; }

.field { display: flex; flex-direction: column; gap: 5px; }
.field-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--color-text-muted); }
.field-input { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; width: 100%; }
.field-input:focus { outline: none; border-color: var(--color-blue); }
.mono-input { font-family: 'Consolas', monospace; font-size: 12px; resize: vertical; }
.field-hint { font-size: 11px; color: var(--color-text-muted); }
.field-hint code { background: #f0f2f5; padding: 1px 4px; border-radius: 3px; }
.form-err { font-size: 12px; color: #e2231a; padding: 6px 10px; background: #fff5f5; border-radius: 4px; }

.type-group { display: flex; gap: 6px; flex-wrap: wrap; }
.type-btn { padding: 5px 12px; font-size: 12px; border: 1px solid var(--color-border); border-radius: 4px; background: #fff; cursor: pointer; color: var(--color-text-muted); }
.type-btn.active { background: #e6f5fb; border-color: var(--color-blue); color: var(--color-blue); font-weight: 600; }
.type-btn:hover:not(.active) { background: #f5f7fa; }

.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; }
.btn-primary { background: var(--color-blue); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover { background: #f5f7fa; }
.btn-danger { background: #e2231a; color: #fff; }
.btn-danger:hover:not(:disabled) { background: #c41d14; }
.btn-danger:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-icon { width: 14px; height: 14px; }
.spinner { width: 18px; height: 18px; border: 2px solid rgba(255,255,255,0.3); border-top-color: #fff; border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
