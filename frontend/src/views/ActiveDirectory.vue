<template>
  <AppLayout>
    <div class="page-wrap">
      <div class="page-header">
        <div>
          <h1 class="page-title">Active Directory</h1>
          <div class="page-sub">Configure LDAP/Active Directory authentication. All users must authenticate via AD in production mode.</div>
        </div>
      </div>

      <!-- Dev mode banner -->
      <div v-if="devMode" class="banner banner-warn">
        <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M8 5v4M8 11.5v.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
        <strong>DEV MODE active</strong> — AD authentication is bypassed. Any username with password "admin" is accepted. Set <code>DEV_MODE=false</code> in production.
      </div>

      <!-- Connection Status -->
      <div class="section-label">Connection Status</div>
      <div class="status-card">
        <div class="status-row">
          <div class="status-indicator" :class="connectionStatus.class"></div>
          <div>
            <div class="status-title">{{ connectionStatus.text }}</div>
            <div class="status-sub" v-if="config.server">{{ config.server }}</div>
          </div>
          <div class="status-actions">
            <button class="btn btn-secondary" @click="testConnection" :disabled="testing || !config.server">
              <span v-if="testing" class="spinner-inline"></span>
              {{ testing ? 'Testing…' : 'Test Connection' }}
            </button>
          </div>
        </div>
        <div v-if="testResult" class="test-result" :class="testResult.ok ? 'result-ok' : 'result-fail'">
          <svg v-if="testResult.ok" viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M5 8l2 2 4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <svg v-else viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M6 6l4 4M10 6l-4 4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
          {{ testResult.message }}
        </div>
      </div>

      <!-- Configuration Form -->
      <div class="section-label">LDAP Configuration</div>
      <div class="config-card">
        <div class="form-grid">
          <div class="form-group span-2">
            <label class="form-label">LDAP/AD Server URL</label>
            <input v-model="form.server" class="form-input" placeholder="ldaps://dc01.corp.local:636" />
            <div class="form-hint">Use <code>ldaps://</code> for TLS (recommended), <code>ldap://</code> for plaintext. Port 636 for TLS, 389 for plain.</div>
          </div>

          <div class="form-group span-2">
            <label class="form-label">Base DN</label>
            <input v-model="form.base_dn" class="form-input" placeholder="DC=corp,DC=local" />
          </div>

          <div class="form-group">
            <label class="form-label">Bind User (Service Account)</label>
            <input v-model="form.bind_user" class="form-input" placeholder="CN=svc-zenith,CN=Users,DC=corp,DC=local" />
            <div class="form-hint">Service account DN or UPN used to search the directory.</div>
          </div>

          <div class="form-group">
            <label class="form-label">Bind Password</label>
            <div class="pass-wrap">
              <input v-model="form.bind_password" :type="showPass ? 'text' : 'password'" class="form-input" :placeholder="config.configured ? '●●●●●●●● (unchanged)' : 'Service account password'" />
              <button class="pass-toggle" @click="showPass = !showPass" type="button">
                <svg v-if="!showPass" viewBox="0 0 16 16" fill="none"><path d="M1 8s3-5 7-5 7 5 7 5-3 5-7 5-7-5-7-5z" stroke="currentColor" stroke-width="1.2"/><circle cx="8" cy="8" r="2" stroke="currentColor" stroke-width="1.2"/></svg>
                <svg v-else viewBox="0 0 16 16" fill="none"><path d="M2 2l12 12" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M1 8s3-5 7-5c1.3 0 2.5.4 3.5 1M15 8s-1.2 2-3.5 3.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
              </button>
            </div>
          </div>

          <div class="form-group">
            <label class="form-label">User Search Base (optional)</label>
            <input v-model="form.user_search_base" class="form-input" placeholder="OU=Users,DC=corp,DC=local" />
            <div class="form-hint">Defaults to Base DN if empty.</div>
          </div>

          <div class="form-group">
            <label class="form-label">Group Search Base (optional)</label>
            <input v-model="form.group_search_base" class="form-input" placeholder="OU=Groups,DC=corp,DC=local" />
          </div>

          <div class="form-group span-2">
            <label class="form-label">Options</label>
            <label class="check-label">
              <input v-model="form.use_tls" type="checkbox" class="form-check" />
              Enable TLS / LDAPS (recommended)
            </label>
          </div>

          <div class="form-group span-2">
            <label class="form-label">Admin Group Name</label>
            <input value="Zenith-Admins" disabled class="form-input" style="background:#f5f7fa;color:#6b7a8f" />
            <div class="form-hint">Fixed: members of <strong>Zenith-Admins</strong> AD group receive admin access. Cannot be changed.</div>
          </div>
        </div>

        <div v-if="saveError" class="save-error">{{ saveError }}</div>
        <div v-if="saveOk" class="save-ok">
          <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M5 8l2 2 4-4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          {{ saveOk }}
        </div>

        <div class="form-actions">
          <button class="btn btn-secondary" @click="load">Reset</button>
          <button class="btn btn-primary" :disabled="saving" @click="save">
            <span v-if="saving" class="spinner-inline spinner-white"></span>
            {{ saving ? 'Saving…' : 'Save Configuration' }}
          </button>
        </div>
      </div>

      <!-- AD Group Mapping -->
      <div class="section-label">Group → Role Mapping</div>
      <div class="config-card">
        <table class="map-table">
          <thead><tr><th>AD Group</th><th>Zenith Role</th><th>Access Level</th></tr></thead>
          <tbody>
            <tr>
              <td class="mono-sm">Zenith-Admins</td>
              <td><span class="badge badge-danger">Administrator</span></td>
              <td class="text-muted">Full access to all resources, operations, and configuration</td>
            </tr>
            <tr>
              <td class="mono-sm text-muted">Any other group</td>
              <td><span class="badge badge-info">User</span></td>
              <td class="text-muted">Access determined by RBAC policies. No access by default.</td>
            </tr>
          </tbody>
        </table>
        <div class="map-hint">
          Define fine-grained permissions in the <router-link to="/rbac" class="link">RBAC</router-link> section.
          Group membership is checked on every login from AD directly.
        </div>
      </div>

      <!-- Login History -->
      <div class="section-label">Recent Logins</div>
      <div class="config-card">
        <div v-if="!users.length" class="empty-inline">No users have logged in yet.</div>
        <table v-else class="map-table">
          <thead><tr><th>Username</th><th>Display Name</th><th>Last Login</th><th>Status</th></tr></thead>
          <tbody>
            <tr v-for="u in users" :key="u.id">
              <td class="fw-500">{{ u.username }}</td>
              <td class="text-muted">{{ u.display_name || '—' }}</td>
              <td class="text-muted mono-sm">{{ u.last_login_at ? formatDate(u.last_login_at) : 'Never' }}</td>
              <td><span :class="u.is_active ? 'badge badge-success' : 'badge badge-muted'">{{ u.is_active ? 'Active' : 'Disabled' }}</span></td>
            </tr>
          </tbody>
        </table>
      </div>

    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'

interface ADConfigData {
  configured: boolean; server: string; base_dn: string; bind_user: string
  bind_password: string; user_search_base: string; group_search_base: string
  use_tls: boolean; dev_mode: boolean; updated_at?: string
}
interface UserRow { id: string; username: string; display_name?: string; last_login_at?: string; is_active: boolean }

const config = ref<ADConfigData>({ configured: false, server: '', base_dn: '', bind_user: '', bind_password: '', user_search_base: '', group_search_base: '', use_tls: true, dev_mode: false })
const form = ref({ server: '', base_dn: '', bind_user: '', bind_password: '', user_search_base: '', group_search_base: '', use_tls: true })

const users = ref<UserRow[]>([])
const devMode = computed(() => config.value.dev_mode)
const showPass = ref(false)
const saving = ref(false)
const saveError = ref('')
const saveOk = ref('')
const testing = ref(false)
const testResult = ref<{ ok: boolean; message: string } | null>(null)

const connectionStatus = computed(() => {
  if (devMode.value) return { text: 'DEV MODE — AD bypassed', class: 'status-warn' }
  if (!config.value.server) return { text: 'Not configured', class: 'status-unknown' }
  return { text: 'Configured', class: 'status-ok' }
})

async function load() {
  try {
    const r = (await axios.get('/api/v1/auth/config/ad')).data
    config.value = r
    form.value = {
      server: r.server, base_dn: r.base_dn, bind_user: r.bind_user,
      bind_password: '', user_search_base: r.user_search_base,
      group_search_base: r.group_search_base, use_tls: r.use_tls,
    }
  } catch { }
  try { users.value = (await axios.get('/api/v1/rbac/users')).data } catch { }
}

async function save() {
  saveError.value = ''; saveOk.value = ''
  saving.value = true
  try {
    const payload: any = { ...form.value }
    if (!payload.bind_password) delete payload.bind_password
    const r = (await axios.put('/api/v1/auth/config/ad', payload)).data
    saveOk.value = r.message || 'Configuration saved'
    await load()
  } catch (e: any) {
    saveError.value = e.response?.data?.detail || 'Save failed'
  } finally { saving.value = false }
}

async function testConnection() {
  testResult.value = null
  testing.value = true
  try {
    const payload: any = { ...form.value }
    if (!payload.bind_password && config.value.configured) {
      // use saved password from vault
    }
    const r = (await axios.post('/api/v1/auth/config/ad/test', payload)).data
    testResult.value = r
  } catch (e: any) {
    testResult.value = { ok: false, message: e.response?.data?.detail || 'Test failed' }
  } finally { testing.value = false }
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleString()
}

onMounted(load)
</script>

<style scoped>
.page-wrap { height: 100%; display: flex; flex-direction: column; background: var(--color-bg); overflow-y: auto; }
.page-header { display: flex; align-items: flex-start; justify-content: space-between; padding: 24px 28px 16px; }
.page-title { font-size: 20px; font-weight: 600; color: var(--color-text); margin: 0; }
.page-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }

.banner { display: flex; align-items: flex-start; gap: 10px; margin: 0 28px 16px; padding: 12px 16px; border-radius: 6px; font-size: 13px; border: 1px solid; }
.banner-warn { background: #fef8ee; border-color: #fcd3a0; color: #92400e; }
.banner-warn svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }
.banner-warn code { background: rgba(0,0,0,0.08); padding: 1px 5px; border-radius: 3px; font-family: 'Consolas', monospace; }

.section-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em; color: var(--color-text-muted); padding: 0 28px 8px; }

.status-card, .config-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; margin: 0 28px 20px; padding: 18px 20px; }
.status-row { display: flex; align-items: center; gap: 14px; }
.status-indicator { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.status-ok { background: #2bb573; }
.status-warn { background: #f5a623; }
.status-unknown { background: #9ba8b8; }
.status-title { font-size: 14px; font-weight: 600; color: var(--color-text); }
.status-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; font-family: 'Consolas', monospace; }
.status-actions { margin-left: auto; }
.test-result { display: flex; align-items: center; gap: 8px; margin-top: 12px; padding: 9px 12px; border-radius: 4px; font-size: 13px; }
.result-ok { background: #f0fdf7; border: 1px solid #a7f3d0; color: #166534; }
.result-fail { background: #fff5f5; border: 1px solid #fcd3d1; color: #e2231a; }
.result-ok svg, .result-fail svg { width: 15px; height: 15px; flex-shrink: 0; }

.form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }
.form-group { display: flex; flex-direction: column; gap: 5px; }
.span-2 { grid-column: span 2; }
.form-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--color-text-muted); }
.form-input { padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; width: 100%; }
.form-input:focus { outline: none; border-color: var(--color-blue); }
.form-hint { font-size: 11px; color: var(--color-text-muted); line-height: 1.5; }
.form-hint code, .form-hint strong { background: #f0f2f5; padding: 1px 4px; border-radius: 3px; font-size: 11px; }
.form-check { width: 14px; height: 14px; accent-color: var(--color-blue); }
.check-label { display: flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; }
.pass-wrap { position: relative; display: flex; }
.pass-wrap .form-input { padding-right: 36px; }
.pass-toggle { position: absolute; right: 8px; top: 50%; transform: translateY(-50%); background: none; border: none; cursor: pointer; color: #9ba8b8; padding: 2px; }
.pass-toggle:hover { color: var(--color-text); }
.pass-toggle svg { width: 15px; height: 15px; }

.form-actions { display: flex; justify-content: flex-end; gap: 8px; margin-top: 8px; padding-top: 16px; border-top: 1px solid var(--color-border); }
.save-error { padding: 9px 12px; background: #fff5f5; border: 1px solid #fcd3d1; border-radius: 4px; font-size: 13px; color: #e2231a; margin-bottom: 12px; }
.save-ok { display: flex; align-items: center; gap: 8px; padding: 9px 12px; background: #f0fdf7; border: 1px solid #a7f3d0; border-radius: 4px; font-size: 13px; color: #166534; margin-bottom: 12px; }
.save-ok svg { width: 15px; height: 15px; }

.map-table { width: 100%; border-collapse: collapse; font-size: 13px; }
.map-table th { padding: 8px 12px; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); text-align: left; }
.map-table td { padding: 10px 12px; border-bottom: 1px solid #f0f2f5; vertical-align: middle; }
.map-table tbody tr:last-child td { border-bottom: none; }
.map-hint { font-size: 12px; color: var(--color-text-muted); margin-top: 12px; padding-top: 12px; border-top: 1px solid #f0f2f5; }
.link { color: var(--color-blue); text-decoration: none; }
.link:hover { text-decoration: underline; }
.empty-inline { padding: 20px 4px; font-size: 13px; color: var(--color-text-muted); }

.badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.badge-danger { background: #fdecea; color: #e2231a; }
.badge-info { background: #e6f5fb; color: #0369a1; }
.badge-success { background: #edf8f3; color: #166534; }
.badge-muted { background: #f0f2f5; color: #6b7a8f; }

.fw-500 { font-weight: 500; }
.mono-sm { font-family: 'Consolas', monospace; font-size: 12px; }
.text-muted { color: var(--color-text-muted); }

.btn { display: inline-flex; align-items: center; gap: 6px; padding: 7px 14px; font-size: 13px; font-weight: 500; border: none; border-radius: 4px; cursor: pointer; }
.btn-primary { background: var(--color-blue); color: #fff; }
.btn-primary:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-secondary { background: #fff; color: var(--color-text); border: 1px solid var(--color-border); }
.btn-secondary:hover:not(:disabled) { background: #f5f7fa; }
.btn-secondary:disabled { opacity: 0.5; cursor: not-allowed; }
.spinner-inline { width: 14px; height: 14px; border: 2px solid rgba(0,0,0,0.15); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; }
.spinner-white { border-color: rgba(255,255,255,0.3); border-top-color: #fff; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
