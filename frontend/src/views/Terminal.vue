<template>
  <AppLayout>
    <div class="ssh-page">

      <!-- ── Left sidebar ───────────────────────────────────────── -->
      <div class="ssh-sidebar">
        <div class="sidebar-header">
          <span class="sidebar-title">Sessions</span>
          <button class="icon-btn" title="New Connection" @click="openConnect(null)">
            <svg viewBox="0 0 16 16" fill="none"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
          </button>
        </div>

        <!-- Saved sessions -->
        <div class="sidebar-scroll">
          <div class="section-label">SAVED SESSIONS</div>
          <div v-if="!savedSessions.length" class="sidebar-empty">
            No saved sessions.<br/>Click <strong>+</strong> to add one.
          </div>
          <template v-for="group in sessionGroups" :key="group.name">
            <button class="group-toggle" @click="toggleGroup(group.name)">
              <svg viewBox="0 0 10 10" fill="none" class="group-chevron"
                :style="{ transform: expandedGroups.has(group.name) ? 'rotate(90deg)' : '' }">
                <path d="M3 2l4 3-4 3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <svg viewBox="0 0 16 16" fill="none" class="folder-icon">
                <path d="M2 4a1 1 0 011-1h3l2 2h5a1 1 0 011 1v6a1 1 0 01-1 1H3a1 1 0 01-1-1V4z"
                  stroke="#049fd4" stroke-width="1.2" fill="rgba(4,159,212,0.10)"/>
              </svg>
              <span class="group-name">{{ group.name }}</span>
              <span class="group-count">{{ group.sessions.length }}</span>
            </button>
            <div v-if="expandedGroups.has(group.name)" class="group-items">
              <div
                v-for="ss in group.sessions" :key="ss.id"
                class="saved-item"
                :class="{ 'saved-active': isSavedOpen(ss) }"
                @click="connectSaved(ss)"
              >
                <span class="saved-dot" :class="isSavedOpen(ss) ? 'dot-green' : 'dot-gray'"></span>
                <div class="saved-info">
                  <div class="saved-name">{{ ss.name }}</div>
                  <div class="saved-sub">{{ ss.username }}@{{ ss.hostname }}:{{ ss.port }}</div>
                </div>
                <div class="saved-btns">
                  <button class="xs-btn" title="Edit" @click.stop="editSaved(ss)">
                    <svg viewBox="0 0 12 12" fill="none"><path d="M8.5 1.5l2 2-7 7H1.5v-2l7-7z" stroke="currentColor" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  </button>
                  <button class="xs-btn danger" title="Delete" @click.stop="deleteSaved(ss.id)">
                    <svg viewBox="0 0 12 12" fill="none"><path d="M2 3h8M4 3V2h4v1M4 5v5M8 5v5M3 3l.5 6h5L9 3" stroke="currentColor" stroke-width="1" stroke-linecap="round"/></svg>
                  </button>
                </div>
              </div>
            </div>
          </template>

          <!-- Inventory hosts/VMs -->
          <template v-if="inventoryEntities.length">
            <div class="section-label" style="margin-top:12px">FROM INVENTORY</div>
            <div
              v-for="ent in inventoryEntities" :key="ent.id"
              class="saved-item"
              @click="openConnect({ hostname: ent.ip || ent.name, name: ent.name, username: 'root' })"
            >
              <span class="saved-dot dot-blue"></span>
              <div class="saved-info">
                <div class="saved-name">{{ ent.name }}</div>
                <div class="saved-sub">{{ ent.typeLabel }}{{ ent.ip ? ' · ' + ent.ip : '' }}</div>
              </div>
              <svg viewBox="0 0 12 12" fill="none" class="inv-arrow">
                <path d="M3 6h6M7 4l2 2-2 2" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
            </div>
          </template>
        </div>

        <div class="sidebar-footer">
          <button class="sidebar-new-btn" @click="openConnect(null)">
            <svg viewBox="0 0 16 16" fill="none"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            New Connection
          </button>
        </div>
      </div>

      <!-- ── Main area ──────────────────────────────────────────── -->
      <div class="ssh-main">

        <!-- Tab bar (only when tabs exist) -->
        <div v-if="tabs.length" class="tab-bar">
          <div class="tabs-scroll">
            <div
              v-for="tab in tabs" :key="tab.uid"
              class="tab-item"
              :class="{ 'tab-active': activeUid === tab.uid, 'tab-dead': !tab.connected }"
              @click="setActive(tab.uid)"
            >
              <span class="tab-dot" :class="tab.connected ? 'dot-green' : 'dot-gray'"></span>
              <span class="tab-label" :title="tab.label">{{ tab.label }}</span>
              <button class="tab-x" @click.stop="closeTab(tab.uid)">
                <svg viewBox="0 0 10 10" fill="none"><path d="M2 2l6 6M8 2l-6 6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
              </button>
            </div>
            <button class="tab-plus" @click="openConnect(null)" title="New tab">
              <svg viewBox="0 0 14 14" fill="none"><path d="M7 2v10M2 7h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            </button>
          </div>
          <div class="tab-right" v-if="activeTab">
            <span :class="['conn-badge', activeTab.connected ? 'conn-ok' : 'conn-off']">
              <span class="conn-dot"></span>
              {{ activeTab.connected ? 'Connected' : 'Disconnected' }}
            </span>
            <button v-if="!activeTab.connected" class="btn-reconnect" @click="reconnect(activeTab)">
              Reconnect
            </button>
          </div>
        </div>

        <!-- Terminal area -->
        <div class="term-area" ref="termAreaEl">
          <!-- Empty splash -->
          <div v-if="!tabs.length" class="term-splash">
            <svg viewBox="0 0 64 64" fill="none" class="splash-icon">
              <rect x="4" y="10" width="56" height="44" rx="3" stroke="#2d3f52" stroke-width="1.5"/>
              <path d="M4 22h56" stroke="#2d3f52" stroke-width="1.5"/>
              <circle cx="14" cy="16" r="2.5" fill="#e2231a" opacity="0.5"/>
              <circle cx="23" cy="16" r="2.5" fill="#f5a623" opacity="0.5"/>
              <circle cx="32" cy="16" r="2.5" fill="#2bb573" opacity="0.5"/>
              <path d="M14 36l6 4-6 4M26 44h16" stroke="#2d3f52" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <p class="splash-title">No active sessions</p>
            <p class="splash-sub">Pick a host from the sidebar or click New Connection</p>
            <button class="btn-open" @click="openConnect(null)">
              <svg viewBox="0 0 18 18" fill="none"><path d="M2 9h14M10 4l5 5-5 5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
              Open Connection
            </button>
          </div>

          <!-- One xterm pane per tab, toggled with display:block/none -->
          <div
            v-for="tab in tabs" :key="tab.uid"
            :data-uid="tab.uid"
            class="xterm-pane"
            :class="{ 'xterm-visible': activeUid === tab.uid }"
          />
        </div>
      </div>
    </div>

    <!-- ── Modal ──────────────────────────────────────────────── -->
    <Teleport to="body">
      <div v-if="showModal" class="modal-backdrop" @click.self="closeModal">
        <div class="modal-box">
          <div class="modal-head">
            <span class="modal-title">{{ reconnectMode ? 'Reconnect' : editingId ? 'Edit Session' : 'New SSH Connection' }}</span>
            <button class="modal-x" @click="closeModal">&#x2715;</button>
          </div>
          <div class="modal-body">
            <div v-if="reconnectMode" class="reconnect-banner">
              <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M8 7v4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><circle cx="8" cy="5.5" r="0.7" fill="currentColor"/></svg>
              Passwords aren't stored. Re-enter credentials to reconnect.
            </div>
            <div class="field-row">
              <div class="field flex-2">
                <label class="field-label">Session Name</label>
                <input v-model="form.name" class="field-input" placeholder="e.g. prod-web-01" />
              </div>
              <div class="field flex-1">
                <label class="field-label">Group</label>
                <input v-model="form.group" class="field-input" placeholder="Default" list="ssh-groups" />
                <datalist id="ssh-groups">
                  <option v-for="g in existingGroups" :key="g" :value="g"/>
                </datalist>
              </div>
            </div>

            <div class="field-row">
              <div class="field flex-1">
                <label class="field-label">Host / IP</label>
                <input v-model="form.hostname" class="field-input" placeholder="192.168.1.10" ref="hostnameInput" />
              </div>
              <div class="field" style="width:88px;flex-shrink:0">
                <label class="field-label">Port</label>
                <input v-model.number="form.port" type="number" class="field-input" min="1" max="65535" />
              </div>
              <div class="field flex-1">
                <label class="field-label">Username</label>
                <input v-model="form.username" class="field-input" placeholder="root" />
              </div>
            </div>

            <div class="field">
              <label class="field-label">Authentication</label>
              <div class="auth-switch">
                <button :class="['auth-btn', form.authMethod === 'password' && 'auth-active']" @click="form.authMethod = 'password'">Password</button>
                <button :class="['auth-btn', form.authMethod === 'vault' && 'auth-active']" @click="form.authMethod = 'vault'">Vault Secret</button>
              </div>
            </div>

            <div v-if="form.authMethod === 'password'" class="field">
              <label class="field-label">Password <span class="label-note">(not saved)</span></label>
              <input v-model="form.password" type="password" class="field-input" placeholder="Leave blank for key-based auth" />
            </div>
            <div v-else class="field">
              <label class="field-label">Vault Secret Ref</label>
              <input v-model="form.secret_ref" class="field-input" placeholder="ssh/my-server" />
              <div class="field-hint">Vault secret ref. Supports passwords and SSH private keys (auto-detected). Store keys via System → Secrets Vault.</div>
            </div>

            <div v-if="formError" class="form-err">{{ formError }}</div>
          </div>
          <div class="modal-foot">
            <button class="btn-cancel" @click="closeModal">Cancel</button>
            <div style="display:flex;gap:8px">
              <button v-if="!editingId" class="btn-save" @click="submit(false)" :disabled="connecting">Save</button>
              <button class="btn-conn" @click="submit(true)" :disabled="connecting">
                <span v-if="connecting" class="spinner"></span>
                {{ connecting ? 'Connecting…' : (reconnectMode ? 'Connect' : editingId ? 'Save Changes' : 'Connect') }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import type { ComponentPublicInstance } from 'vue'
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { WebLinksAddon } from 'xterm-addon-web-links'
import 'xterm/css/xterm.css'
import axios from 'axios'
import { useAuthStore } from '@/stores/auth'
import AppLayout from '@/components/shared/AppLayout.vue'

// ── Types ──────────────────────────────────────────────────────────────────────

interface SavedSession {
  id: string; name: string; hostname: string; port: number; username: string
  secret_ref: string; group: string; authMethod: 'password' | 'vault'
}

interface Tab {
  uid: string         // stable client-side key (never changes)
  sessionId: string   // backend session_id (set after POST /sessions)
  label: string; hostname: string; port: number; username: string
  password?: string; secret_ref?: string
  connected: boolean; savedId?: string
}

interface TermState { term: Terminal; fit: FitAddon; ws: WebSocket | null }
interface InvEntity { id: string; name: string; ip?: string; typeLabel: string }

// ── Auth + state ───────────────────────────────────────────────────────────────

const authStore = useAuthStore()
const tabs = ref<Tab[]>([])
const activeUid = ref<string | null>(null)
const activeTab = computed(() => tabs.value.find(t => t.uid === activeUid.value) ?? null)

const termStates = new Map<string, TermState>()   // keyed by tab.uid
const termAreaEl = ref<HTMLElement | null>(null)

const savedSessions = ref<SavedSession[]>([])
const expandedGroups = ref(new Set<string>(['Default']))
const inventoryEntities = ref<InvEntity[]>([])

// Modal
const showModal = ref(false)
const editingId = ref<string | null>(null)
const reconnectMode = ref(false)
const connecting = ref(false)
const formError = ref('')
const hostnameInput = ref<HTMLInputElement | null>(null)
const mkForm = () => ({ name: '', hostname: '', port: 22, username: 'root', password: '', secret_ref: '', group: 'Default', authMethod: 'password' as 'password' | 'vault' })
const form = ref(mkForm())

// ── Saved sessions ─────────────────────────────────────────────────────────────

const sessionGroups = computed(() => {
  const m = new Map<string, SavedSession[]>()
  for (const s of savedSessions.value) {
    const g = s.group || 'Default'
    if (!m.has(g)) m.set(g, [])
    m.get(g)!.push(s)
  }
  return [...m.entries()].map(([name, sessions]) => ({ name, sessions }))
})
const existingGroups = computed(() => [...new Set(savedSessions.value.map(s => s.group || 'Default'))])

function loadSaved() {
  try { savedSessions.value = JSON.parse(localStorage.getItem('zenith_ssh') || '[]') } catch { savedSessions.value = [] }
}
function saveSessions() { localStorage.setItem('zenith_ssh', JSON.stringify(savedSessions.value)) }
function isSavedOpen(ss: SavedSession) { return tabs.value.some(t => t.savedId === ss.id && t.connected) }
function toggleGroup(n: string) { expandedGroups.value.has(n) ? expandedGroups.value.delete(n) : expandedGroups.value.add(n) }
function deleteSaved(id: string) { savedSessions.value = savedSessions.value.filter(s => s.id !== id); saveSessions() }

// ── Inventory ──────────────────────────────────────────────────────────────────

async function loadInventory() {
  const TYPE_LABEL: Record<string, string> = {
    host: 'ESXi Host', virtual_machine: 'Virtual Machine',
    kubernetes_node: 'K8s Node', physical_server: 'Physical Server',
  }
  try {
    const [hostsR, vmsR] = await Promise.allSettled([
      axios.get('/api/v1/inventory/hosts'),
      axios.get('/api/v1/inventory/vms'),
    ])
    const entities: InvEntity[] = []
    if (hostsR.status === 'fulfilled') {
      for (const e of hostsR.value.data.slice(0, 5)) {
        entities.push({ id: e.id, name: e.name, ip: e.metadata?.ip_address || undefined, typeLabel: TYPE_LABEL[e.type] || e.type })
      }
    }
    if (vmsR.status === 'fulfilled') {
      for (const e of vmsR.value.data.slice(0, 10)) {
        const ip = e.metadata?.ip_address || e.metadata?.guest_ip || undefined
        if (ip || e.name.match(/^\d{1,3}\.\d{1,3}/)) {
          entities.push({ id: e.id, name: e.name, ip, typeLabel: TYPE_LABEL[e.type] || e.type })
        }
      }
    }
    inventoryEntities.value = entities
  } catch { }
}

// ── xterm per tab ──────────────────────────────────────────────────────────────

const THEME = {
  background: '#0d1117', foreground: '#e2e8f0', cursor: '#049fd4',
  cursorAccent: '#0d1117', selectionBackground: 'rgba(4,159,212,0.25)',
  black: '#0f1520', brightBlack: '#334155', red: '#e2231a', brightRed: '#f87171',
  green: '#2bb573', brightGreen: '#34d399', yellow: '#f5a623', brightYellow: '#fbbf24',
  blue: '#049fd4', brightBlue: '#38bdf8', magenta: '#8b5cf6', brightMagenta: '#a78bfa',
  cyan: '#06b6d4', brightCyan: '#22d3ee', white: '#94a3b8', brightWhite: '#f1f5f9',
}

function getPaneEl(uid: string): HTMLElement | null {
  return termAreaEl.value?.querySelector(`[data-uid="${uid}"]`) as HTMLElement | null
}

function ensureTerm(uid: string): TermState | null {
  if (termStates.has(uid)) return termStates.get(uid)!
  const el = getPaneEl(uid)
  if (!el) return null

  const term = new Terminal({
    theme: THEME,
    fontFamily: '"Cascadia Code","Fira Code","JetBrains Mono","Courier New",monospace',
    fontSize: 13, lineHeight: 1.45, cursorBlink: true, cursorStyle: 'block',
    scrollback: 10000, allowProposedApi: true,
  })
  const fit = new FitAddon()
  term.loadAddon(fit)
  term.loadAddon(new WebLinksAddon())
  term.open(el)
  fit.fit()

  const state: TermState = { term, fit, ws: null }
  termStates.set(uid, state)
  term.writeln('\x1b[38;5;31m╭──────────────────────────────────╮\x1b[0m')
  term.writeln('\x1b[38;5;31m│\x1b[0m  \x1b[1;36mZenith SSH Terminal\x1b[0m             \x1b[38;5;31m│\x1b[0m')
  term.writeln('\x1b[38;5;31m╰──────────────────────────────────╯\x1b[0m\r\n')
  return state
}

function destroyTerm(uid: string) {
  const s = termStates.get(uid)
  if (!s) return
  s.ws?.close()
  s.term.dispose()
  termStates.delete(uid)
}

// Fit active terminal on resize
const ro = new ResizeObserver(() => {
  if (activeUid.value) termStates.get(activeUid.value)?.fit.fit()
})

watch(activeUid, async (uid) => {
  if (!uid) return
  await nextTick()
  const s = termStates.get(uid)
  if (s) { s.fit.fit(); s.term.focus() }
})

// ── Connect ────────────────────────────────────────────────────────────────────

async function doConnect(tab: Tab) {
  // Wait for DOM + mount terminal
  let state: TermState | null = null
  for (let i = 0; i < 40 && !state; i++) {
    await nextTick()
    await new Promise(r => setTimeout(r, 50))
    state = ensureTerm(tab.uid)
  }
  if (!state) {
    console.error('[Terminal] ensureTerm failed for uid', tab.uid, '- termAreaEl:', termAreaEl.value)
    return
  }

  state.term.writeln(`\x1b[36m  Connecting to ${tab.username}@${tab.hostname}:${tab.port}…\x1b[0m`)

  try {
    const res = await axios.post('/api/v1/terminal/sessions', {
      hostname: tab.hostname, port: tab.port, username: tab.username,
      password: tab.password || undefined,
      secret_ref: tab.secret_ref || undefined,
      user_id: authStore.userId,
    })
    tab.sessionId = res.data.session_id

    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${window.location.host}/api/v1/terminal/ws/${tab.sessionId}`)
    state.ws = ws

    ws.onopen = () => {
      tab.connected = true
      state!.term.writeln('\x1b[32m● Connected\x1b[0m\r\n')
      state!.fit.fit()
      ws.send(JSON.stringify({ type: 'resize', cols: state!.term.cols, rows: state!.term.rows }))
    }
    ws.onmessage = (e) => {
      try {
        const msg = JSON.parse(e.data)
        if (msg.type === 'output') state!.term.write(msg.data)
      } catch { state!.term.write(e.data) }
    }
    ws.onerror = () => { tab.connected = false }
    ws.onclose = () => {
      tab.connected = false
      state!.term.writeln('\r\n\x1b[33m● Session closed\x1b[0m')
    }

    state.term.onData(d => {
      if (ws.readyState === WebSocket.OPEN)
        ws.send(JSON.stringify({ type: 'input', data: d }))
    })
    state.term.onResize(({ cols, rows }) => {
      if (ws.readyState === WebSocket.OPEN)
        ws.send(JSON.stringify({ type: 'resize', cols, rows }))
    })

  } catch (err: any) {
    const detail = err.response?.data?.detail || err.message || 'Unknown error'
    state.term.writeln(`\x1b[31m✗ ${detail}\x1b[0m`)
    if (detail.includes('Permission denied')) {
      state.term.writeln('\x1b[33m  Hint: check username/password, or try a different auth method (vault secret / key)\x1b[0m')
    } else if (detail.includes('Name or service not known') || detail.includes('Connection refused')) {
      state.term.writeln('\x1b[33m  Hint: host unreachable — verify IP and port\x1b[0m')
    }
    tab.connected = false
  }
}

// ── Tab management ─────────────────────────────────────────────────────────────

function setActive(uid: string) { activeUid.value = uid }

function closeTab(uid: string) {
  destroyTerm(uid)
  const idx = tabs.value.findIndex(t => t.uid === uid)
  tabs.value.splice(idx, 1)
  if (activeUid.value === uid) {
    activeUid.value = tabs.value[Math.max(0, idx - 1)]?.uid ?? null
  }
}

async function reconnect(tab: Tab) {
  const s = termStates.get(tab.uid)
  if (!s) return
  s.ws?.close()
  s.term.writeln('\r\n\x1b[36m  Reconnecting…\x1b[0m')
  tab.connected = false
  tab.sessionId = ''
  await doConnect(tab)
}

function newTab(opts: Partial<Tab> & { label: string; hostname: string; port: number; username: string }): Tab {
  const uid = crypto.randomUUID()
  const tab: Tab = { uid, sessionId: '', connected: false, ...opts }
  tabs.value.push(tab)
  activeUid.value = uid
  return tab
}

// ── Modal ──────────────────────────────────────────────────────────────────────

function openConnect(prefill: Partial<typeof form.value> | null) {
  form.value = { ...mkForm(), ...(prefill || {}) }
  if (!form.value.name && form.value.hostname) form.value.name = form.value.hostname
  editingId.value = null
  formError.value = ''
  showModal.value = true
  nextTick(() => hostnameInput.value?.focus())
}

function editSaved(ss: SavedSession) {
  form.value = { name: ss.name, hostname: ss.hostname, port: ss.port, username: ss.username, password: '', secret_ref: ss.secret_ref, group: ss.group, authMethod: ss.authMethod }
  editingId.value = ss.id
  formError.value = ''
  showModal.value = true
}

function closeModal() { showModal.value = false; connecting.value = false; formError.value = ''; reconnectMode.value = false }

async function submit(shouldConnect: boolean) {
  if (!form.value.hostname.trim()) { formError.value = 'Host is required'; return }
  if (!form.value.username.trim()) { formError.value = 'Username is required'; return }
  formError.value = ''

  const name = form.value.name.trim() || `${form.value.username}@${form.value.hostname}`

  // Edit existing
  if (editingId.value) {
    const savedId = editingId.value
    const idx = savedSessions.value.findIndex(s => s.id === savedId)
    if (idx >= 0) {
      savedSessions.value[idx] = { ...savedSessions.value[idx], name, hostname: form.value.hostname, port: form.value.port, username: form.value.username, secret_ref: form.value.secret_ref, group: form.value.group || 'Default', authMethod: form.value.authMethod }
      saveSessions()
    }
    editingId.value = null
    if (!shouldConnect) { closeModal(); return }
    // Connect with the provided credentials (password re-entry flow)
    connecting.value = true
    const tab = newTab({
      label: name, hostname: form.value.hostname, port: form.value.port,
      username: form.value.username,
      password: form.value.authMethod === 'password' ? form.value.password : undefined,
      secret_ref: form.value.authMethod === 'vault' ? form.value.secret_ref : undefined,
      savedId,
    })
    closeModal()
    await doConnect(tab)
    connecting.value = false
    return
  }

  // Save session
  const savedId = crypto.randomUUID()
  savedSessions.value.push({ id: savedId, name, hostname: form.value.hostname, port: form.value.port, username: form.value.username, secret_ref: form.value.secret_ref, group: form.value.group || 'Default', authMethod: form.value.authMethod })
  expandedGroups.value.add(form.value.group || 'Default')
  saveSessions()

  if (!shouldConnect) { closeModal(); return }

  connecting.value = true
  const tab = newTab({
    label: name, hostname: form.value.hostname, port: form.value.port,
    username: form.value.username,
    password: form.value.authMethod === 'password' ? form.value.password : undefined,
    secret_ref: form.value.authMethod === 'vault' ? form.value.secret_ref : undefined,
    savedId,
  })
  closeModal()
  await doConnect(tab)
  connecting.value = false
}

async function connectSaved(ss: SavedSession) {
  const existing = tabs.value.find(t => t.savedId === ss.id)
  if (existing) { setActive(existing.uid); return }

  // Vault auth — secret ref is persisted, connect directly
  if (ss.authMethod === 'vault' && ss.secret_ref) {
    const tab = newTab({ label: ss.name, hostname: ss.hostname, port: ss.port, username: ss.username, secret_ref: ss.secret_ref, savedId: ss.id })
    await doConnect(tab)
    return
  }

  // Password auth — passwords are never persisted; open modal pre-filled so user can re-enter
  reconnectMode.value = true
  editingId.value = ss.id
  form.value = { name: ss.name, hostname: ss.hostname, port: ss.port, username: ss.username, password: '', secret_ref: ss.secret_ref || '', group: ss.group, authMethod: ss.authMethod || 'password' }
  showModal.value = true
}

// ── Lifecycle ──────────────────────────────────────────────────────────────────

onMounted(() => {
  loadSaved()
  loadInventory()
  nextTick(() => { if (termAreaEl.value) ro.observe(termAreaEl.value) })
})

onUnmounted(() => {
  ro.disconnect()
  for (const [uid] of termStates) destroyTerm(uid)
})
</script>

<style scoped>
/* ── Page layout ───────────────────────────────────── */
.ssh-page { display: flex; height: 100%; overflow: hidden; }

/* ── Sidebar ───────────────────────────────────────── */
.ssh-sidebar { width: 226px; flex-shrink: 0; background: #1b2a38; display: flex; flex-direction: column; overflow: hidden; border-right: 1px solid #0f1e29; }
.sidebar-header { display: flex; align-items: center; justify-content: space-between; padding: 13px 13px 9px; border-bottom: 1px solid #243647; }
.sidebar-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; color: #7a95ac; }
.icon-btn { background: none; border: none; cursor: pointer; color: #7a95ac; padding: 4px; border-radius: 4px; display: flex; align-items: center; }
.icon-btn:hover { background: #243647; color: #c8d6e5; }
.icon-btn svg { width: 14px; height: 14px; }
.sidebar-scroll { flex: 1; overflow-y: auto; padding: 8px 0; }
.sidebar-scroll::-webkit-scrollbar { width: 4px; }
.sidebar-scroll::-webkit-scrollbar-thumb { background: #243647; border-radius: 2px; }
.section-label { font-size: 10px; font-weight: 700; letter-spacing: 0.1em; color: #4a6175; padding: 4px 14px 5px; text-transform: uppercase; }
.sidebar-empty { font-size: 11px; color: #4a6175; padding: 6px 14px 10px; line-height: 1.6; }
.group-toggle { display: flex; align-items: center; gap: 6px; width: 100%; padding: 5px 13px; background: none; border: none; cursor: pointer; color: #8aa3b8; font-size: 12px; font-weight: 500; }
.group-toggle:hover { background: #1e3040; color: #c8d6e5; }
.group-chevron { width: 8px; height: 8px; transition: transform 0.15s; flex-shrink: 0; }
.folder-icon { width: 14px; height: 14px; flex-shrink: 0; }
.group-name { flex: 1; text-align: left; }
.group-count { font-size: 10px; background: #243647; border-radius: 10px; padding: 1px 5px; }
.group-items { }
.saved-item { display: flex; align-items: center; gap: 7px; padding: 5px 13px 5px 26px; cursor: pointer; transition: background 0.1s; }
.saved-item:hover { background: #1e3040; }
.saved-item:hover .saved-btns { opacity: 1; }
.saved-active { background: #1a3550; }
.saved-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.dot-green { background: #2bb573; animation: pulse 2s infinite; }
.dot-gray { background: #4a6175; }
.dot-blue { background: #049fd4; }
@keyframes pulse { 0%,100%{opacity:1}50%{opacity:0.4} }
.saved-info { flex: 1; min-width: 0; }
.saved-name { font-size: 12px; font-weight: 500; color: #b8cdd9; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.saved-sub { font-size: 10px; color: #4a6175; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.saved-btns { display: flex; gap: 2px; opacity: 0; transition: opacity 0.1s; }
.xs-btn { background: none; border: none; cursor: pointer; color: #4a6175; padding: 3px; border-radius: 3px; display: flex; }
.xs-btn:hover { background: #243647; color: #c8d6e5; }
.xs-btn.danger:hover { background: rgba(226,35,26,0.15); color: #e2231a; }
.xs-btn svg { width: 11px; height: 11px; }
.inv-arrow { width: 11px; height: 11px; color: #4a6175; flex-shrink: 0; }
.saved-item:hover .inv-arrow { color: #049fd4; }
.sidebar-footer { padding: 11px 13px; border-top: 1px solid #243647; flex-shrink: 0; }
.sidebar-new-btn { display: flex; align-items: center; gap: 7px; width: 100%; padding: 8px 12px; background: #049fd4; color: #fff; border: none; border-radius: 4px; font-size: 12px; font-weight: 600; cursor: pointer; }
.sidebar-new-btn:hover { background: #0376a0; }
.sidebar-new-btn svg { width: 13px; height: 13px; }

/* ── Main area ─────────────────────────────────────── */
.ssh-main { flex: 1; display: flex; flex-direction: column; overflow: hidden; min-width: 0; }

/* Tab bar */
.tab-bar { display: flex; align-items: stretch; background: #f5f7fa; border-bottom: 1px solid var(--color-border); flex-shrink: 0; min-height: 38px; }
.tabs-scroll { display: flex; overflow-x: auto; flex: 1; align-items: stretch; }
.tabs-scroll::-webkit-scrollbar { height: 3px; }
.tabs-scroll::-webkit-scrollbar-thumb { background: var(--color-border); }
.tab-item { display: flex; align-items: center; gap: 7px; padding: 0 12px; min-width: 130px; max-width: 200px; background: none; border: none; border-right: 1px solid var(--color-border); cursor: pointer; font-size: 12px; font-weight: 500; color: var(--color-text-muted); transition: background 0.1s; position: relative; white-space: nowrap; flex-shrink: 0; }
.tab-item:hover { background: #eef2f7; }
.tab-active { background: #0d1117 !important; color: #c8d6e5 !important; }
.tab-active::after { content: ''; position: absolute; bottom: 0; left: 0; right: 0; height: 2px; background: var(--color-blue); }
.tab-dead .tab-label { opacity: 0.55; }
.tab-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.tab-label { overflow: hidden; text-overflow: ellipsis; flex: 1; text-align: left; }
.tab-x { background: none; border: none; padding: 2px; cursor: pointer; color: var(--color-text-muted); border-radius: 3px; display: flex; align-items: center; flex-shrink: 0; opacity: 0; transition: opacity 0.1s; }
.tab-item:hover .tab-x, .tab-active .tab-x { opacity: 1; }
.tab-x svg { width: 8px; height: 8px; }
.tab-x:hover { background: rgba(226,35,26,0.12); color: #e2231a; }
.tab-plus { display: flex; align-items: center; padding: 0 12px; background: none; border: none; border-right: 1px solid var(--color-border); cursor: pointer; color: var(--color-text-muted); }
.tab-plus:hover { background: #eef2f7; color: var(--color-blue); }
.tab-plus svg { width: 12px; height: 12px; }
.tab-right { display: flex; align-items: center; gap: 8px; padding: 0 12px; border-left: 1px solid var(--color-border); flex-shrink: 0; }
.conn-badge { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 500; padding: 3px 8px; border-radius: 10px; }
.conn-ok { background: #e8f8f1; color: #1a7a4a; }
.conn-off { background: #f0f2f5; color: #6b7a8f; }
.conn-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; flex-shrink: 0; }
.btn-reconnect { font-size: 11px; padding: 3px 8px; background: var(--color-blue); color: #fff; border: none; border-radius: 4px; cursor: pointer; font-weight: 500; }
.btn-reconnect:hover { background: var(--color-blue-dark); }

/* Terminal area */
.term-area { flex: 1; position: relative; overflow: hidden; background: #0d1117; }
.term-splash { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; background: #0d1117; }
.splash-icon { width: 58px; height: 58px; }
.splash-title { font-size: 15px; font-weight: 600; color: #475569; margin: 0; }
.splash-sub { font-size: 12px; color: #334155; text-align: center; line-height: 1.65; margin: 0; }
.btn-open { display: flex; align-items: center; gap: 7px; padding: 9px 20px; background: var(--color-blue); color: #fff; border: none; border-radius: 4px; font-size: 13px; font-weight: 600; cursor: pointer; margin-top: 4px; }
.btn-open:hover { background: var(--color-blue-dark); }
.btn-open svg { width: 16px; height: 16px; }

.xterm-pane { position: absolute; inset: 0; display: none; padding: 8px 12px; box-sizing: border-box; }
.xterm-visible { display: block; }
.xterm-pane :deep(.xterm) { height: 100%; }
.xterm-pane :deep(.xterm-viewport) { background: #0d1117 !important; }
.xterm-pane :deep(.xterm-screen) { background: #0d1117 !important; }

/* ── Modal ─────────────────────────────────────────── */
.modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.45); display: flex; align-items: center; justify-content: center; z-index: 1000; }
.modal-box { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.2); width: 500px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; }
.modal-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); }
.modal-title { font-size: 15px; font-weight: 600; color: var(--color-text); }
.modal-x { background: none; border: none; font-size: 15px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-x:hover { background: #f0f2f5; }
.modal-body { padding: 20px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 14px; }
.reconnect-banner { display: flex; align-items: center; gap: 8px; background: #e6f6fc; border: 1px solid #b8e4f5; border-radius: 4px; padding: 9px 12px; font-size: 12px; color: #0369a1; }
.reconnect-banner svg { width: 14px; height: 14px; flex-shrink: 0; }
.modal-foot { padding: 14px 20px; border-top: 1px solid var(--color-border); display: flex; align-items: center; justify-content: space-between; }
.field-row { display: flex; gap: 12px; }
.field { display: flex; flex-direction: column; gap: 5px; }
.flex-1 { flex: 1; }
.flex-2 { flex: 2; }
.field-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); }
.label-note { font-weight: 400; text-transform: none; letter-spacing: 0; color: #aaa; }
.field-input { padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; width: 100%; box-sizing: border-box; }
.field-input:focus { outline: none; border-color: var(--color-blue); box-shadow: 0 0 0 2px rgba(4,159,212,0.15); }
.field-hint { font-size: 11px; color: var(--color-text-muted); margin-top: 1px; }
.form-err { font-size: 12px; color: #e2231a; padding: 8px 12px; background: #fdecea; border: 1px solid #f5b4b0; border-radius: 4px; }
.auth-switch { display: flex; border: 1px solid var(--color-border); border-radius: 4px; overflow: hidden; }
.auth-btn { flex: 1; padding: 7px; font-size: 12px; font-weight: 500; background: #f8f9fb; border: none; cursor: pointer; color: var(--color-text-muted); }
.auth-btn:first-child { border-right: 1px solid var(--color-border); }
.auth-active { background: #fff; color: var(--color-blue); }
.btn-cancel { padding: 7px 16px; font-size: 13px; background: #fff; color: var(--color-text); border: 1px solid var(--color-border); border-radius: 4px; cursor: pointer; }
.btn-cancel:hover { background: #f5f7fa; }
.btn-save { padding: 7px 14px; font-size: 13px; background: #f0f8fd; color: var(--color-blue); border: 1px solid var(--color-blue); border-radius: 4px; cursor: pointer; font-weight: 500; }
.btn-save:hover { background: #ddf0fa; }
.btn-save:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-conn { display: flex; align-items: center; gap: 7px; padding: 7px 18px; font-size: 13px; font-weight: 600; background: var(--color-blue); color: #fff; border: none; border-radius: 4px; cursor: pointer; }
.btn-conn:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-conn:disabled { opacity: 0.5; cursor: not-allowed; }
.spinner { width: 13px; height: 13px; border: 2px solid rgba(255,255,255,0.3); border-top-color: #fff; border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>

<!-- Remove page-main padding for the terminal full-height layout -->
<style>
.page-main:has(.ssh-page) { padding: 0 !important; overflow: hidden !important; }
</style>
