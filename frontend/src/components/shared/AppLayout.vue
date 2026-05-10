<template>
  <div class="app-shell">
    <aside class="sidebar">
      <div class="sidebar-logo">
        <div class="logo-icon">
          <svg viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="#049fd4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </div>
        <div><div class="logo-name">ZENITH</div><div class="logo-sub">Control Plane</div></div>
      </div>

      <nav class="sidebar-nav">
        <div class="nav-group">
          <div class="nav-group-label">INFRASTRUCTURE</div>
          <router-link to="/dashboard" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><rect x="2" y="2" width="7" height="7" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="11" y="2" width="7" height="7" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="2" y="11" width="7" height="7" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="11" y="11" width="7" height="7" rx="1" stroke="currentColor" stroke-width="1.5"/></svg>
            Dashboard
          </router-link>
          <router-link to="/inventory" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><rect x="2" y="3" width="16" height="3" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="2" y="8.5" width="16" height="3" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="2" y="14" width="16" height="3" rx="1" stroke="currentColor" stroke-width="1.5"/></svg>
            Inventory
          </router-link>
          <router-link to="/adapters" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="3" stroke="currentColor" stroke-width="1.5"/><path d="M10 2v2M10 16v2M2 10h2M16 10h2M4.22 4.22l1.41 1.41M14.37 14.37l1.41 1.41M4.22 15.78l1.41-1.41M14.37 5.63l1.41-1.41" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Adapters
            <span v-if="adapterStore.failedCount > 0" class="nav-badge">{{ adapterStore.failedCount }}</span>
          </router-link>
          <router-link to="/graph" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="2.5" stroke="currentColor" stroke-width="1.5"/><circle cx="3" cy="5" r="2" stroke="currentColor" stroke-width="1.5"/><circle cx="17" cy="5" r="2" stroke="currentColor" stroke-width="1.5"/><circle cx="10" cy="17" r="2" stroke="currentColor" stroke-width="1.5"/><path d="M5 6l3.5 3M15 6l-3.5 3M10 12.5V15" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Dependency Graph
          </router-link>
        </div>

        <div class="nav-group">
          <div class="nav-group-label">OPERATIONS</div>
          <router-link to="/terminal" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><rect x="2" y="3" width="16" height="14" rx="2" stroke="currentColor" stroke-width="1.5"/><path d="M6 8l3 3-3 3M11 14h3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            SSH Terminal
          </router-link>
          <router-link to="/workflows" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><rect x="2" y="3" width="5" height="4" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="13" y="3" width="5" height="4" rx="1" stroke="currentColor" stroke-width="1.5"/><rect x="7.5" y="12" width="5" height="4" rx="1" stroke="currentColor" stroke-width="1.5"/><path d="M4.5 7v2h5v3M15.5 7v2h-5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Workflows
          </router-link>
          <router-link to="/backup" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><path d="M10 3v9M7 9l3 3 3-3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/><path d="M4 13v3a1 1 0 001 1h10a1 1 0 001-1v-3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Backup
          </router-link>
          <router-link to="/metrics" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><path d="M2 14l4-5 3 3 4-6 5 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Metrics
          </router-link>
        </div>

        <div class="nav-group">
          <div class="nav-group-label">SECURITY</div>
          <router-link to="/rbac" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><rect x="4" y="9" width="12" height="9" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M7 9V6a3 3 0 016 0v3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            RBAC
          </router-link>
          <router-link to="/secrets" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><rect x="4" y="9" width="12" height="9" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M7 9V6.5a3 3 0 016 0V9" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><circle cx="10" cy="13.5" r="1.2" fill="currentColor"/></svg>
            Secrets Vault
          </router-link>
          <router-link to="/directory" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><circle cx="8" cy="7" r="3" stroke="currentColor" stroke-width="1.5"/><path d="M2 17c0-3.314 2.686-6 6-6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/><path d="M14 11v6M11 14h6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            Active Directory
          </router-link>
          <router-link to="/system" class="nav-item" active-class="is-active">
            <svg class="ni" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="3" stroke="currentColor" stroke-width="1.5"/><path d="M10 2v1.5M10 16.5V18M2 10h1.5M16.5 10H18M4.22 4.22l1.06 1.06M14.72 14.72l1.06 1.06M4.22 15.78l1.06-1.06M14.72 5.28l1.06-1.06" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            System
          </router-link>
        </div>
      </nav>

      <div class="sidebar-footer">
        <div class="user-row">
          <div class="user-avatar">{{ initial }}</div>
          <div class="user-meta">
            <div class="user-name">{{ authStore.username || 'admin' }}</div>
            <div class="user-role">Administrator</div>
          </div>
        </div>
        <button class="logout-btn" @click="logout" title="Sign out">
          <svg viewBox="0 0 20 20" fill="none"><path d="M13 15l3-3-3-3M16 12H7M12 5V4a1 1 0 00-1-1H5a1 1 0 00-1 1v12a1 1 0 001 1h6a1 1 0 001-1v-1" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        </button>
      </div>
    </aside>

    <div class="main-area">
      <header class="topbar">
        <div class="breadcrumb">
          <span class="bc-root">Zenith</span>
          <svg width="12" height="12" viewBox="0 0 12 12" fill="none"><path d="M4 2l4 4-4 4" stroke="#dde3ea" stroke-width="1.5" stroke-linecap="round"/></svg>
          <span class="bc-page">{{ pageTitle }}</span>
        </div>
        <div class="topbar-right">
          <div v-if="adapterStore.failedCount" class="alert-chip">
            <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="7" stroke="currentColor" stroke-width="1.2"/><path d="M8 5v3M8 10v.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
            {{ adapterStore.failedCount }} failed
          </div>
          <div class="status-chip" :class="allOk ? 'status-ok' : 'status-warn'">
            <div class="status-dot"></div>
            {{ allOk ? 'All Systems Operational' : 'Degraded' }}
          </div>
        </div>
      </header>
      <main class="page-main"><slot /></main>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useAdaptersStore } from '@/stores/adapters'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const adapterStore = useAdaptersStore()

const TITLES: Record<string, string> = {
  '/dashboard': 'Dashboard', '/inventory': 'Inventory', '/adapters': 'Adapters',
  '/graph': 'Dependency Graph', '/terminal': 'SSH Terminal', '/workflows': 'Workflows',
  '/backup': 'Backup', '/metrics': 'Metrics', '/rbac': 'RBAC', '/secrets': 'Secrets Vault', '/directory': 'Active Directory', '/system': 'System',
}
const pageTitle = computed(() => TITLES[route.path] || '')
const initial = computed(() => (authStore.username || 'A').charAt(0).toUpperCase())
const allOk = computed(() => adapterStore.failedCount === 0 && adapterStore.degradedCount === 0)

function logout() { authStore.logout(); router.push('/login') }
</script>

<style scoped>
.app-shell { display:flex; height:100vh; overflow:hidden; }
.sidebar { width:224px; flex-shrink:0; background:#1b2a38; display:flex; flex-direction:column; position:sticky; top:0; height:100vh; overflow-y:auto; }
.sidebar-logo { display:flex; align-items:center; gap:10px; padding:14px 16px; border-bottom:1px solid rgba(255,255,255,0.08); flex-shrink:0; }
.logo-icon { width:30px; height:30px; background:rgba(4,159,212,0.15); border:1px solid rgba(4,159,212,0.3); border-radius:6px; display:flex; align-items:center; justify-content:center; flex-shrink:0; }
.logo-icon svg { width:16px; height:16px; }
.logo-name { font-size:14px; font-weight:700; color:#fff; letter-spacing:0.08em; line-height:1; }
.logo-sub { font-size:10px; color:rgba(255,255,255,0.35); margin-top:2px; }
.sidebar-nav { flex:1; padding:6px 0; }
.nav-group { margin-bottom:8px; }
.nav-group-label { padding:10px 16px 3px; font-size:10px; font-weight:700; letter-spacing:0.1em; color:rgba(255,255,255,0.28); }
.nav-item { display:flex; align-items:center; gap:8px; padding:7px 16px; font-size:13px; color:rgba(255,255,255,0.62); text-decoration:none; border-left:2px solid transparent; transition:all 0.12s; position:relative; }
.nav-item:hover { color:rgba(255,255,255,0.9); background:rgba(255,255,255,0.06); }
.is-active { color:#fff !important; background:rgba(4,159,212,0.14) !important; border-left-color:#049fd4 !important; }
.ni { width:16px; height:16px; flex-shrink:0; }
.nav-badge { margin-left:auto; background:#e2231a; color:#fff; font-size:10px; font-weight:700; padding:1px 6px; border-radius:10px; }
.sidebar-footer { padding:12px 16px; border-top:1px solid rgba(255,255,255,0.08); flex-shrink:0; }
.user-row { display:flex; align-items:center; gap:8px; margin-bottom:8px; }
.user-avatar { width:28px; height:28px; background:#049fd4; border-radius:50%; display:flex; align-items:center; justify-content:center; font-size:12px; font-weight:700; color:#fff; flex-shrink:0; }
.user-name { font-size:12px; font-weight:600; color:#fff; }
.user-role { font-size:10px; color:rgba(255,255,255,0.38); }
.logout-btn { width:100%; display:flex; align-items:center; justify-content:center; gap:6px; background:rgba(255,255,255,0.06); border:1px solid rgba(255,255,255,0.1); color:rgba(255,255,255,0.5); padding:6px; border-radius:4px; cursor:pointer; font-size:11px; transition:all 0.12s; }
.logout-btn svg { width:14px; height:14px; }
.logout-btn:hover { color:#fff; background:rgba(255,255,255,0.12); }
.main-area { flex:1; min-width:0; display:flex; flex-direction:column; background:#f5f7fa; overflow:hidden; }
.topbar { height:44px; background:#fff; border-bottom:1px solid #dde3ea; display:flex; align-items:center; justify-content:space-between; padding:0 24px; position:sticky; top:0; z-index:10; flex-shrink:0; }
.breadcrumb { display:flex; align-items:center; gap:6px; font-size:13px; }
.bc-root { color:#6b7a8f; }
.bc-page { color:#1a2332; font-weight:600; }
.topbar-right { display:flex; align-items:center; gap:10px; }
.alert-chip { display:flex; align-items:center; gap:4px; font-size:12px; color:#e2231a; font-weight:500; background:#fdecea; padding:3px 10px; border-radius:12px; }
.alert-chip svg { width:13px; height:13px; }
.status-chip { display:flex; align-items:center; gap:6px; font-size:12px; font-weight:500; padding:3px 10px; border-radius:12px; }
.status-ok { color:#2bb573; background:#edf8f3; }
.status-warn { color:#f5a623; background:#fef8ee; }
.status-dot { width:6px; height:6px; border-radius:50%; background:currentColor; }
.page-main { flex:1; padding:24px; overflow-y:auto; min-height:0; }
</style>
