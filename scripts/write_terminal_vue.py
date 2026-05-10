
content = r'''<template>
  <AppLayout>
    <div class="ssh-page">

      <!-- Left sidebar: session manager -->
      <div class="ssh-sidebar">
        <div class="sidebar-header">
          <span class="sidebar-title">Sessions</span>
          <button class="icon-btn" title="New Connection" @click="openConnect(null)">
            <svg viewBox="0 0 16 16" fill="none"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
          </button>
        </div>

        <!-- Saved sessions tree -->
        <div class="sidebar-section">
          <div class="section-label">SAVED SESSIONS</div>
          <div v-if="!savedSessions.length" class="sidebar-empty">No saved sessions</div>
          <div v-for="group in sessionGroups" :key="group.name" class="session-group">
            <button class="group-toggle" @click="toggleGroup(group.name)">
              <svg viewBox="0 0 10 10" fill="none" :style="{ transform: expandedGroups.has(group.name) ? 'rotate(90deg)' : '' }" class="group-chevron">
                <path d="M3 2l4 3-4 3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/>
              </svg>
              <svg viewBox="0 0 16 16" fill="none" class="folder-icon"><path d="M2 4a1 1 0 011-1h3l2 2h5a1 1 0 011 1v6a1 1 0 01-1 1H3a1 1 0 01-1-1V4z" stroke="currentColor" stroke-width="1.2" fill="rgba(4,159,212,0.12)"/></svg>
              <span class="group-name">{{ group.name }}</span>
              <span class="group-count">{{ group.sessions.length }}</span>
            </button>
            <div v-if="expandedGroups.has(group.name)" class="group-items">
              <div
                v-for="ss in group.sessions" :key="ss.id"
                class="saved-item"
                :class="{ 'saved-item-active': isSessionOpen(ss) }"
                @click="connectSaved(ss)"
                @dblclick="editSaved(ss)"
              >
                <span class="saved-dot" :class="isSessionOpen(ss) ? 'dot-connected' : 'dot-saved'"></span>
                <div class="saved-info">
                  <div class="saved-name">{{ ss.name }}</div>
                  <div class="saved-host">{{ ss.username }}@{{ ss.hostname }}:{{ ss.port }}</div>
                </div>
                <div class="saved-actions">
                  <button class="icon-btn-xs" title="Edit" @click.stop="editSaved(ss)">
                    <svg viewBox="0 0 12 12" fill="none"><path d="M8.5 1.5l2 2-7 7H1.5v-2l7-7z" stroke="currentColor" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  </button>
                  <button class="icon-btn-xs danger" title="Delete" @click.stop="deleteSaved(ss.id)">
                    <svg viewBox="0 0 12 12" fill="none"><path d="M2 3h8M5 3V2h2v1M4 3v6M8 3v6M3 3l.5 7h5L9 3" stroke="currentColor" stroke-width="1" stroke-linecap="round"/></svg>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Quick connect from inventory -->
        <div class="sidebar-section" v-if="inventoryHosts.length">
          <div class="section-label">FROM INVENTORY</div>
          <div
            v-for="host in inventoryHosts.slice(0,8)" :key="host.id"
            class="saved-item"
            @click="openConnect({ hostname: host.name, username: 'root' })"
          >
            <span class="saved-dot dot-inventory"></span>
            <div class="saved-info">
              <div class="saved-name">{{ host.name }}</div>
              <div class="saved-host">{{ host.type }}</div>
            </div>
          </div>
        </div>

        <div class="sidebar-footer">
          <button class="sidebar-new-btn" @click="openConnect(null)">
            <svg viewBox="0 0 16 16" fill="none"><path d="M8 3v10M3 8h10" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            New Connection
          </button>
        </div>
      </div>

      <!-- Main terminal area -->
      <div class="ssh-main">
        <!-- Tab bar -->
        <div class="tab-bar" v-if="tabs.length">
          <div class="tabs-scroll">
            <div
              v-for="tab in tabs" :key="tab.id"
              class="tab-item"
              :class="{ 'tab-active': activeTabId === tab.id, 'tab-disconnected': !tab.connected }"
              @click="setActive(tab.id)"
            >
              <span class="tab-dot" :class="tab.connected ? 'dot-ok' : 'dot-off'"></span>
              <span class="tab-label" :title="tab.label">{{ tab.label }}</span>
              <button class="tab-close" @click.stop="closeTab(tab.id)" title="Close">
                <svg viewBox="0 0 10 10" fill="none"><path d="M2 2l6 6M8 2l-6 6" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
              </button>
            </div>
          </div>
          <div class="tab-bar-right">
            <button class="tab-new-btn" @click="openConnect(null)" title="New tab">
              <svg viewBox="0 0 16 16" fill="none"><path d="M8 4v8M4 8h8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            </button>
            <div class="tab-conn-info" v-if="activeTab">
              <span :class="['status-badge', activeTab.connected ? 'status-connected' : 'status-disconnected']">
                <span class="status-dot"></span>
                {{ activeTab.connected ? 'Connected' : 'Disconnected' }}
              </span>
              <button v-if="!activeTab.connected" class="btn-reconnect" @click="reconnectTab(activeTab)">Reconnect</button>
            </div>
          </div>
        </div>

        <!-- Terminal containers (one per tab, shown/hidden) -->
        <div class="term-area">
          <!-- Empty state -->
          <div v-if="!tabs.length" class="term-empty">
            <svg viewBox="0 0 64 64" fill="none">
              <rect x="4" y="10" width="56" height="44" rx="3" stroke="#2d3f52" stroke-width="1.5"/>
              <path d="M4 22h56" stroke="#2d3f52" stroke-width="1.5"/>
              <circle cx="14" cy="16" r="2.5" fill="#e2231a" opacity="0.6"/>
              <circle cx="23" cy="16" r="2.5" fill="#f5a623" opacity="0.6"/>
              <circle cx="32" cy="16" r="2.5" fill="#2bb573" opacity="0.6"/>
              <path d="M14 36l6 4-6 4M24 44h18" stroke="#2d3f52" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
            </svg>
            <p class="empty-title">No active sessions</p>
            <p class="empty-sub">Start by opening a connection from the sidebar<br>or click New Connection</p>
            <button class="btn-connect-cta" @click="openConnect(null)">
              <svg viewBox="0 0 20 20" fill="none"><path d="M2 10h16M12 5l5 5-5 5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
              Open Connection
            </button>
          </div>

          <!-- One div per tab — xterm mounts inside -->
          <div
            v-for="tab in tabs" :key="tab.id"
            :ref="el => registerTermEl(tab.id, el)"
            class="xterm-pane"
            :class="{ 'xterm-active': activeTabId === tab.id }"
          />
        </div>
      </div>
    </div>

    <!-- Connect / Edit modal -->
    <Teleport to="body">
      <div v-if="showModal" class="modal-overlay" @click.self="closeModal">
        <div class="modal-dialog">
          <div class="modal-header">
            <span class="modal-title">{{ modalMode === 'edit' ? 'Edit Session' : 'New SSH Connection' }}</span>
            <button class="modal-x" @click="closeModal">&#x2715;</button>
          </div>
          <div class="modal-body">
            <!-- Session name + group -->
            <div class="form-row">
              <div class="form-group flex-2">
                <label class="form-label">Session Name</label>
                <input v-model="form.name" class="form-input" placeholder="e.g. prod-web-01" />
              </div>
              <div class="form-group flex-1">
                <label class="form-label">Group</label>
                <input v-model="form.group" class="form-input" placeholder="Default" list="groups-list" />
                <datalist id="groups-list">
                  <option v-for="g in existingGroups" :key="g" :value="g"/>
                </datalist>
              </div>
            </div>

            <div class="form-row">
              <div class="form-group flex-3">
                <label class="form-label">Host / IP Address</label>
                <input v-model="form.hostname" class="form-input" placeholder="192.168.1.100" required autofocus />
              </div>
              <div class="form-group" style="width:90px;flex-shrink:0">
                <label class="form-label">Port</label>
                <input v-model.number="form.port" type="number" class="form-input" min="1" max="65535" />
              </div>
            </div>

            <div class="form-row">
              <div class="form-group flex-1">
                <label class="form-label">Username</label>
                <input v-model="form.username" class="form-input" placeholder="root" />
              </div>
            </div>

            <!-- Auth method -->
            <div class="form-group">
              <label class="form-label">Authentication</label>
              <div class="auth-tabs">
                <button :class="['auth-tab', form.authMethod === 'password' && 'auth-tab-active']" @click="form.authMethod = 'password'">Password</button>
                <button :class="['auth-tab', form.authMethod === 'vault' && 'auth-tab-active']" @click="form.authMethod = 'vault'">Vault Secret</button>
              </div>
            </div>

            <div v-if="form.authMethod === 'password'" class="form-group">
              <label class="form-label">Password <span class="label-hint">(not saved)</span></label>
              <input v-model="form.password" type="password" class="form-input" placeholder="Enter password" />
            </div>
            <div v-else class="form-group">
              <label class="form-label">Vault Secret Ref</label>
              <input v-model="form.secret_ref" class="form-input" placeholder="ssh/server-name" />
              <div class="field-hint">Path to secret in Zenith Vault — credentials fetched at connect time</div>
            </div>

            <div v-if="formError" class="form-error">{{ formError }}</div>
          </div>
          <div class="modal-footer">
            <button class="btn-secondary" @click="closeModal">Cancel</button>
            <div class="footer-right">
              <button v-if="modalMode !== 'edit'" class="btn-save-only" @click="saveAndConnect(false)" title="Save for later">
                Save
              </button>
              <button class="btn-connect" :disabled="connecting" @click="saveAndConnect(true)">
                <div v-if="connecting" class="spinner"></div>
                {{ connecting ? 'Connecting…' : (modalMode === 'edit' ? 'Save Changes' : 'Connect') }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Teleport>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, nextTick, watch } from 'vue'
import { Terminal } from 'xterm'
import { FitAddon } from 'xterm-addon-fit'
import { WebLinksAddon } from 'xterm-addon-web-links'
import 'xterm/css/xterm.css'
import axios from 'axios'
import { useAuthStore } from '@/stores/auth'
import AppLayout from '@/components/shared/AppLayout.vue'

// ── Types ─────────────────────────────────────────────────────────────────────

interface SavedSession {
  id: string
  name: string
  hostname: string
  port: number
  username: string
  secret_ref: string
  group: string
  authMethod: 'password' | 'vault'
}

interface Tab {
  id: string          // session_id from backend
  label: string
  hostname: string
  port: number
  username: string
  password?: string
  secret_ref?: string
  connected: boolean
  savedId?: string    // link to SavedSession if opened from saved
}

interface TermState {
  term: Terminal
  fit: FitAddon
  ws: WebSocket | null
  el: HTMLElement | null
}

interface InventoryHost { id: string; name: string; type: string }

// ── State ─────────────────────────────────────────────────────────────────────

const authStore = useAuthStore()
const tabs = ref<Tab[]>([])
const activeTabId = ref<string | null>(null)
const termStates = new Map<string, TermState>()
const termEls = new Map<string, HTMLElement>()
const savedSessions = ref<SavedSession[]>([])
const expandedGroups = ref(new Set<string>(['Default']))
const inventoryHosts = ref<InventoryHost[]>([])

const showModal = ref(false)
const modalMode = ref<'new' | 'edit'>('new')
const editingId = ref<string | null>(null)
const connecting = ref(false)
const formError = ref('')

const defaultForm = () => ({
  name: '', hostname: '', port: 22, username: 'root',
  password: '', secret_ref: '', group: 'Default', authMethod: 'password' as 'password' | 'vault',
})
const form = ref(defaultForm())

// ── Computed ──────────────────────────────────────────────────────────────────

const activeTab = computed(() => tabs.value.find(t => t.id === activeTabId.value) ?? null)

const sessionGroups = computed(() => {
  const map = new Map<string, SavedSession[]>()
  for (const ss of savedSessions.value) {
    const g = ss.group || 'Default'
    if (!map.has(g)) map.set(g, [])
    map.get(g)!.push(ss)
  }
  return [...map.entries()].map(([name, sessions]) => ({ name, sessions }))
})

const existingGroups = computed(() => [...new Set(savedSessions.value.map(s => s.group || 'Default'))])

// ── Saved session persistence ─────────────────────────────────────────────────

function loadSaved() {
  try { savedSessions.value = JSON.parse(localStorage.getItem('zenith_ssh_sessions') || '[]') }
  catch { savedSessions.value = [] }
}

function persistSaved() {
  localStorage.setItem('zenith_ssh_sessions', JSON.stringify(savedSessions.value))
}

function isSessionOpen(ss: SavedSession) {
  return tabs.value.some(t => t.savedId === ss.id && t.connected)
}

// ── Group toggle ──────────────────────────────────────────────────────────────

function toggleGroup(name: string) {
  if (expandedGroups.value.has(name)) expandedGroups.value.delete(name)
  else expandedGroups.value.add(name)
}

// ── Terminal per-tab ──────────────────────────────────────────────────────────

const TERM_THEME = {
  background: '#0d1117', foreground: '#e2e8f0', cursor: '#049fd4',
  cursorAccent: '#0d1117', selectionBackground: 'rgba(4,159,212,0.25)',
  black: '#0f1520', brightBlack: '#334155',
  red: '#e2231a', brightRed: '#f87171',
  green: '#2bb573', brightGreen: '#34d399',
  yellow: '#f5a623', brightYellow: '#fbbf24',
  blue: '#049fd4', brightBlue: '#38bdf8',
  magenta: '#8b5cf6', brightMagenta: '#a78bfa',
  cyan: '#06b6d4', brightCyan: '#22d3ee',
  white: '#94a3b8', brightWhite: '#f1f5f9',
}

function registerTermEl(tabId: string, el: Element | ComponentPublicInstance | null) {
  if (el && el instanceof HTMLElement) {
    termEls.set(tabId, el)
    // If xterm not yet created for this tab, mount it
    if (!termStates.has(tabId)) nextTick(() => mountTerm(tabId))
  }
}

function mountTerm(tabId: string) {
  const el = termEls.get(tabId)
  if (!el || termStates.has(tabId)) return
  const term = new Terminal({
    theme: TERM_THEME,
    fontFamily: '"Cascadia Code", "Fira Code", "JetBrains Mono", "Courier New", monospace',
    fontSize: 13,
    lineHeight: 1.45,
    cursorBlink: true,
    cursorStyle: 'block',
    scrollback: 10000,
    allowProposedApi: true,
  })
  const fit = new FitAddon()
  term.loadAddon(fit)
  term.loadAddon(new WebLinksAddon())
  term.open(el)
  fit.fit()
  termStates.set(tabId, { term, fit, ws: null, el })

  term.writeln('\x1b[38;5;31m╭──────────────────────────────────╮\x1b[0m')
  term.writeln('\x1b[38;5;31m│\x1b[0m  \x1b[1;36mZenith SSH Terminal\x1b[0m             \x1b[38;5;31m│\x1b[0m')
  term.writeln('\x1b[38;5;31m╰──────────────────────────────────╯\x1b[0m')
  term.writeln('')
}

function destroyTerm(tabId: string) {
  const s = termStates.get(tabId)
  if (!s) return
  s.ws?.close()
  s.term.dispose()
  termStates.delete(tabId)
  termEls.delete(tabId)
}

// ── Resize handling ───────────────────────────────────────────────────────────

const ro = new ResizeObserver(() => {
  if (activeTabId.value) termStates.get(activeTabId.value)?.fit.fit()
})

watch(activeTabId, (id) => {
  if (!id) return
  nextTick(() => {
    const s = termStates.get(id)
    if (s) { s.fit.fit(); s.term.focus() }
  })
})

// ── Connect ───────────────────────────────────────────────────────────────────

async function connectTab(tab: Tab) {
  let s = termStates.get(tab.id)
  // Wait for DOM element
  for (let i = 0; i < 20 && !s; i++) {
    await new Promise(r => setTimeout(r, 50))
    s = termStates.get(tab.id)
  }
  if (!s) return

  s.term.writeln(`\x1b[36m  Connecting to ${tab.username}@${tab.hostname}:${tab.port}…\x1b[0m`)

  try {
    const res = await axios.post('/api/v1/terminal/sessions', {
      hostname: tab.hostname,
      port: tab.port,
      username: tab.username,
      password: tab.password || undefined,
      secret_ref: tab.secret_ref || undefined,
      user_id: authStore.userId,
    })

    // Update tab id to the real session_id
    const sessionId = res.data.session_id
    const oldId = tab.id
    tab.id = sessionId

    // Move term state to new id
    termStates.set(sessionId, s)
    termStates.delete(oldId)
    termEls.set(sessionId, termEls.get(oldId)!)
    termEls.delete(oldId)

    if (activeTabId.value === oldId) activeTabId.value = sessionId

    const wsProto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${wsProto}://${window.location.host}/api/v1/terminal/ws/${sessionId}`)
    s.ws = ws

    ws.onopen = () => {
      tab.connected = true
      s!.term.writeln(`\x1b[32m● Connected\x1b[0m\r\n`)
      s!.fit.fit()
      ws.send(JSON.stringify({ type: 'resize', cols: s!.term.cols, rows: s!.term.rows }))
    }

    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data)
      if (msg.type === 'output') s!.term.write(msg.data)
    }

    ws.onerror = () => { tab.connected = false }

    ws.onclose = () => {
      tab.connected = false
      s!.term.writeln('\r\n\x1b[33m● Session closed\x1b[0m')
    }

    s.term.onData((data) => {
      if (ws.readyState === WebSocket.OPEN)
        ws.send(JSON.stringify({ type: 'input', data }))
    })

    s.term.onResize(({ cols, rows }) => {
      if (ws.readyState === WebSocket.OPEN)
        ws.send(JSON.stringify({ type: 'resize', cols, rows }))
    })

  } catch (err: any) {
    s.term.writeln(`\x1b[31m✗ Connection failed: ${err.response?.data?.detail || err.message}\x1b[0m`)
    tab.connected = false
  }
}

// ── Tab management ────────────────────────────────────────────────────────────

function setActive(id: string) { activeTabId.value = id }

function closeTab(id: string) {
  destroyTerm(id)
  const idx = tabs.value.findIndex(t => t.id === id)
  tabs.value.splice(idx, 1)
  if (activeTabId.value === id) {
    activeTabId.value = tabs.value[Math.max(0, idx - 1)]?.id ?? null
  }
}

async function reconnectTab(tab: Tab) {
  const s = termStates.get(tab.id)
  if (!s) return
  s.ws?.close()
  s.term.writeln('\r\n\x1b[36m  Reconnecting…\x1b[0m')
  // Generate temporary id, connectTab will update it
  const tmpId = 'tmp-' + Date.now()
  const oldId = tab.id
  tab.id = tmpId
  termStates.set(tmpId, s)
  termStates.delete(oldId)
  termEls.set(tmpId, termEls.get(oldId)!)
  termEls.delete(oldId)
  if (activeTabId.value === oldId) activeTabId.value = tmpId
  await connectTab(tab)
}

// ── Modal ─────────────────────────────────────────────────────────────────────

function openConnect(prefill: Partial<typeof form.value> | null) {
  form.value = { ...defaultForm(), ...(prefill || {}) }
  if (prefill?.hostname && !prefill.name) {
    form.value.name = prefill.hostname
  }
  modalMode.value = 'new'
  editingId.value = null
  formError.value = ''
  showModal.value = true
}

function editSaved(ss: SavedSession) {
  form.value = {
    name: ss.name, hostname: ss.hostname, port: ss.port,
    username: ss.username, password: '', secret_ref: ss.secret_ref,
    group: ss.group, authMethod: ss.authMethod,
  }
  modalMode.value = 'edit'
  editingId.value = ss.id
  formError.value = ''
  showModal.value = true
}

function closeModal() {
  showModal.value = false
  connecting.value = false
  formError.value = ''
}

async function saveAndConnect(doConnect: boolean) {
  if (!form.value.hostname.trim()) { formError.value = 'Host is required'; return }
  if (!form.value.username.trim()) { formError.value = 'Username is required'; return }
  formError.value = ''

  // Upsert saved session
  const name = form.value.name || `${form.value.username}@${form.value.hostname}`
  if (modalMode.value === 'edit' && editingId.value) {
    const idx = savedSessions.value.findIndex(s => s.id === editingId.value)
    if (idx >= 0) {
      savedSessions.value[idx] = {
        ...savedSessions.value[idx],
        name, hostname: form.value.hostname, port: form.value.port,
        username: form.value.username, secret_ref: form.value.secret_ref,
        group: form.value.group || 'Default', authMethod: form.value.authMethod,
      }
    }
    persistSaved()
    closeModal()
    return
  }

  // Save it (always)
  const savedId = crypto.randomUUID()
  savedSessions.value.push({
    id: savedId, name, hostname: form.value.hostname, port: form.value.port,
    username: form.value.username, secret_ref: form.value.secret_ref,
    group: form.value.group || 'Default', authMethod: form.value.authMethod,
  })
  expandedGroups.value.add(form.value.group || 'Default')
  persistSaved()

  if (!doConnect) { closeModal(); return }

  connecting.value = true
  try {
    const tempId = 'connecting-' + Date.now()
    const tab: Tab = {
      id: tempId,
      label: name,
      hostname: form.value.hostname,
      port: form.value.port,
      username: form.value.username,
      password: form.value.authMethod === 'password' ? form.value.password : undefined,
      secret_ref: form.value.authMethod === 'vault' ? form.value.secret_ref : undefined,
      connected: false,
      savedId,
    }
    tabs.value.push(tab)
    activeTabId.value = tempId
    closeModal()
    await nextTick()
    await connectTab(tab)
  } finally {
    connecting.value = false
  }
}

async function connectSaved(ss: SavedSession) {
  // If already open, just switch to it
  const existing = tabs.value.find(t => t.savedId === ss.id)
  if (existing) { setActive(existing.id); return }

  const tempId = 'connecting-' + Date.now()
  const tab: Tab = {
    id: tempId,
    label: ss.name,
    hostname: ss.hostname,
    port: ss.port,
    username: ss.username,
    secret_ref: ss.secret_ref || undefined,
    connected: false,
    savedId: ss.id,
  }
  tabs.value.push(tab)
  activeTabId.value = tempId
  await nextTick()
  await connectTab(tab)
}

function deleteSaved(id: string) {
  savedSessions.value = savedSessions.value.filter(s => s.id !== id)
  persistSaved()
}

// ── Inventory hosts ───────────────────────────────────────────────────────────

async function loadInventoryHosts() {
  try {
    const r = await axios.get('/api/v1/inventory/hosts')
    inventoryHosts.value = r.data.slice(0, 10).map((e: any) => ({
      id: e.id, name: e.name, type: e.type
    }))
  } catch { }
}

// ── Lifecycle ─────────────────────────────────────────────────────────────────

onMounted(() => {
  loadSaved()
  loadInventoryHosts()
})

onUnmounted(() => {
  ro.disconnect()
  for (const [id] of termStates) destroyTerm(id)
})

// Needed for registerTermEl ref binding
import type { ComponentPublicInstance } from 'vue'
</script>

<style scoped>
.ssh-page { display: flex; height: 100%; overflow: hidden; background: var(--color-bg); }

/* ── Sidebar ─────────────────────────────────────── */
.ssh-sidebar {
  width: 230px; flex-shrink: 0; background: #1b2a38; color: #c8d6e5;
  display: flex; flex-direction: column; overflow: hidden; border-right: 1px solid #0f1e29;
}
.sidebar-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 14px 14px 10px; border-bottom: 1px solid #243647;
}
.sidebar-title { font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; color: #7a95ac; }
.icon-btn {
  background: none; border: none; cursor: pointer; color: #7a95ac; padding: 4px;
  border-radius: 4px; display: flex; align-items: center;
}
.icon-btn:hover { background: #243647; color: #c8d6e5; }
.icon-btn svg { width: 14px; height: 14px; }

.sidebar-section { flex: 1; overflow-y: auto; padding: 8px 0; }
.sidebar-section::-webkit-scrollbar { width: 4px; }
.sidebar-section::-webkit-scrollbar-thumb { background: #243647; border-radius: 2px; }
.section-label { font-size: 10px; font-weight: 700; letter-spacing: 0.1em; color: #4a6175; padding: 4px 14px 6px; text-transform: uppercase; }
.sidebar-empty { font-size: 12px; color: #4a6175; padding: 6px 14px; }

.session-group { }
.group-toggle {
  display: flex; align-items: center; gap: 6px; width: 100%;
  padding: 5px 14px; background: none; border: none; cursor: pointer;
  color: #8aa3b8; font-size: 12px; font-weight: 500;
}
.group-toggle:hover { background: #1e3040; color: #c8d6e5; }
.group-chevron { width: 8px; height: 8px; transition: transform 0.15s; flex-shrink: 0; }
.folder-icon { width: 14px; height: 14px; flex-shrink: 0; }
.group-name { flex: 1; text-align: left; }
.group-count { font-size: 10px; background: #243647; border-radius: 10px; padding: 1px 5px; }
.group-items { padding: 0 0 4px 0; }

.saved-item {
  display: flex; align-items: center; gap: 8px; padding: 5px 14px 5px 28px;
  cursor: pointer; transition: background 0.1s;
}
.saved-item:hover { background: #1e3040; }
.saved-item:hover .saved-actions { opacity: 1; }
.saved-item-active { background: #1a3550; }
.saved-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.dot-connected { background: #2bb573; animation: pulse 2s infinite; }
.dot-saved { background: #4a6175; }
.dot-inventory { background: #049fd4; }
@keyframes pulse { 0%,100%{opacity:1}50%{opacity:0.4} }
.saved-info { flex: 1; min-width: 0; }
.saved-name { font-size: 12px; font-weight: 500; color: #b8cdd9; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.saved-host { font-size: 10px; color: #4a6175; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.saved-actions { display: flex; gap: 2px; opacity: 0; transition: opacity 0.1s; }
.icon-btn-xs { background: none; border: none; cursor: pointer; color: #4a6175; padding: 3px; border-radius: 3px; display: flex; }
.icon-btn-xs:hover { background: #243647; color: #c8d6e5; }
.icon-btn-xs.danger:hover { background: rgba(226,35,26,0.15); color: #e2231a; }
.icon-btn-xs svg { width: 11px; height: 11px; }

.sidebar-footer { padding: 12px 14px; border-top: 1px solid #243647; flex-shrink: 0; }
.sidebar-new-btn {
  display: flex; align-items: center; gap: 7px; width: 100%;
  padding: 8px 12px; background: #049fd4; color: #fff; border: none;
  border-radius: 4px; font-size: 12px; font-weight: 600; cursor: pointer;
}
.sidebar-new-btn:hover { background: #0376a0; }
.sidebar-new-btn svg { width: 13px; height: 13px; }

/* ── Main area ───────────────────────────────────── */
.ssh-main { flex: 1; display: flex; flex-direction: column; overflow: hidden; min-width: 0; }

/* Tab bar */
.tab-bar {
  display: flex; align-items: stretch; background: #f8f9fb;
  border-bottom: 1px solid var(--color-border); flex-shrink: 0; min-height: 38px;
}
.tabs-scroll { display: flex; overflow-x: auto; flex: 1; }
.tabs-scroll::-webkit-scrollbar { height: 3px; }
.tabs-scroll::-webkit-scrollbar-thumb { background: var(--color-border); }

.tab-item {
  display: flex; align-items: center; gap: 7px;
  padding: 0 12px; min-width: 130px; max-width: 200px;
  background: none; border: none; border-right: 1px solid var(--color-border);
  cursor: pointer; font-size: 12px; font-weight: 500; color: var(--color-text-muted);
  transition: background 0.1s; position: relative; white-space: nowrap; flex-shrink: 0;
}
.tab-item:hover { background: #eef2f7; }
.tab-active { background: #0d1117 !important; color: #c8d6e5 !important; }
.tab-active::after { content: ''; position: absolute; bottom: 0; left: 0; right: 0; height: 2px; background: #049fd4; }
.tab-disconnected .tab-label { opacity: 0.6; }
.tab-dot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
.dot-ok { background: #2bb573; }
.dot-off { background: #6b7a8f; }
.tab-label { overflow: hidden; text-overflow: ellipsis; flex: 1; text-align: left; }
.tab-close {
  background: none; border: none; padding: 2px; cursor: pointer;
  color: var(--color-text-muted); border-radius: 3px; display: flex;
  align-items: center; flex-shrink: 0; opacity: 0; transition: opacity 0.1s;
}
.tab-item:hover .tab-close, .tab-active .tab-close { opacity: 1; }
.tab-close svg { width: 8px; height: 8px; }
.tab-close:hover { background: rgba(226,35,26,0.12); color: #e2231a; }

.tab-bar-right {
  display: flex; align-items: center; gap: 8px; padding: 0 10px;
  border-left: 1px solid var(--color-border); flex-shrink: 0;
}
.tab-new-btn {
  background: none; border: 1px solid var(--color-border); border-radius: 4px;
  padding: 4px 6px; cursor: pointer; color: var(--color-text-muted);
  display: flex; align-items: center;
}
.tab-new-btn:hover { background: #eef2f7; color: var(--color-blue); border-color: var(--color-blue); }
.tab-new-btn svg { width: 13px; height: 13px; }

.status-badge { display: flex; align-items: center; gap: 5px; font-size: 12px; font-weight: 500; padding: 3px 8px; border-radius: 10px; }
.status-connected { background: #e8f8f1; color: #1a7a4a; }
.status-disconnected { background: #f0f2f5; color: #6b7a8f; }
.status-dot { width: 6px; height: 6px; border-radius: 50%; background: currentColor; flex-shrink: 0; }
.btn-reconnect {
  font-size: 11px; padding: 3px 8px; background: var(--color-blue); color: #fff;
  border: none; border-radius: 4px; cursor: pointer; font-weight: 500;
}
.btn-reconnect:hover { background: var(--color-blue-dark); }

/* Terminal area */
.term-area { flex: 1; position: relative; overflow: hidden; background: #0d1117; }

.term-empty {
  position: absolute; inset: 0; display: flex; flex-direction: column;
  align-items: center; justify-content: center; gap: 14px; background: #0d1117;
}
.term-empty svg { width: 60px; height: 60px; }
.empty-title { font-size: 15px; font-weight: 600; color: #475569; margin: 0; }
.empty-sub { font-size: 12px; color: #334155; text-align: center; line-height: 1.6; margin: 0; }
.btn-connect-cta {
  display: flex; align-items: center; gap: 7px; padding: 9px 18px;
  background: #049fd4; color: #fff; border: none; border-radius: 4px;
  font-size: 13px; font-weight: 600; cursor: pointer; margin-top: 4px;
}
.btn-connect-cta:hover { background: #0376a0; }
.btn-connect-cta svg { width: 16px; height: 16px; }

.xterm-pane { position: absolute; inset: 0; display: none; padding: 8px 12px; }
.xterm-pane.xterm-active { display: block; }
.xterm-pane :deep(.xterm) { height: 100%; }
.xterm-pane :deep(.xterm-viewport) { background: #0d1117 !important; }
.xterm-pane :deep(.xterm-screen) { background: #0d1117 !important; }

/* ── Modal ───────────────────────────────────────── */
.modal-overlay {
  position: fixed; inset: 0; background: rgba(0,0,0,0.45);
  display: flex; align-items: center; justify-content: center; z-index: 1000;
}
.modal-dialog {
  background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.2);
  width: 480px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column;
}
.modal-header {
  display: flex; align-items: center; justify-content: space-between;
  padding: 16px 20px; border-bottom: 1px solid var(--color-border);
}
.modal-title { font-size: 15px; font-weight: 600; color: var(--color-text); }
.modal-x { background: none; border: none; font-size: 15px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-x:hover { background: #f0f2f5; }
.modal-body { padding: 20px; overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 14px; }
.modal-footer { padding: 14px 20px; border-top: 1px solid var(--color-border); display: flex; align-items: center; justify-content: space-between; }
.footer-right { display: flex; gap: 8px; }

.form-row { display: flex; gap: 12px; }
.form-group { display: flex; flex-direction: column; gap: 5px; }
.flex-1 { flex: 1; }
.flex-2 { flex: 2; }
.flex-3 { flex: 3; }
.form-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); }
.label-hint { font-weight: 400; text-transform: none; letter-spacing: 0; color: #aaa; }
.form-input { padding: 8px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; width: 100%; box-sizing: border-box; }
.form-input:focus { outline: none; border-color: var(--color-blue); box-shadow: 0 0 0 2px rgba(4,159,212,0.15); }
.field-hint { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; }
.form-error { font-size: 12px; color: #e2231a; padding: 8px 12px; background: #fdecea; border: 1px solid #f5b4b0; border-radius: 4px; }

.auth-tabs { display: flex; border: 1px solid var(--color-border); border-radius: 4px; overflow: hidden; }
.auth-tab { flex: 1; padding: 7px; font-size: 12px; font-weight: 500; background: #f8f9fb; border: none; cursor: pointer; color: var(--color-text-muted); }
.auth-tab:first-child { border-right: 1px solid var(--color-border); }
.auth-tab-active { background: #fff; color: var(--color-blue); }

.btn-secondary { padding: 7px 16px; font-size: 13px; background: #fff; color: var(--color-text); border: 1px solid var(--color-border); border-radius: 4px; cursor: pointer; }
.btn-secondary:hover { background: #f5f7fa; }
.btn-save-only { padding: 7px 14px; font-size: 13px; background: #f0f8fd; color: var(--color-blue); border: 1px solid var(--color-blue); border-radius: 4px; cursor: pointer; font-weight: 500; }
.btn-save-only:hover { background: #ddf0fa; }
.btn-connect { display: flex; align-items: center; gap: 7px; padding: 7px 18px; font-size: 13px; font-weight: 600; background: var(--color-blue); color: #fff; border: none; border-radius: 4px; cursor: pointer; }
.btn-connect:hover:not(:disabled) { background: var(--color-blue-dark); }
.btn-connect:disabled { opacity: 0.5; cursor: not-allowed; }
.spinner { width: 14px; height: 14px; border: 2px solid rgba(255,255,255,0.3); border-top-color: #fff; border-radius: 50%; animation: spin 0.7s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
'''

with open(r"G:\Other computers\My Computer\Claude-projects\Project-Zenith2\frontend\src\views\Terminal.vue", "w", encoding="utf-8") as f:
    f.write(content)
print(f"Written: {len(content)} bytes")
