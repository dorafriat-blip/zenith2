<template>
  <div class="login-page">
    <div class="login-left">
      <div class="left-content">
        <div class="brand">
          <svg width="40" height="40" viewBox="0 0 24 24" fill="none"><path d="M12 2L2 7l10 5 10-5-10-5zM2 17l10 5 10-5M2 12l10 5 10-5" stroke="#049fd4" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <span class="brand-name">ZENITH</span>
        </div>
        <h1 class="hero-title">Infrastructure<br>Control Plane</h1>
        <p class="hero-sub">Unified management for VMware, Kubernetes, NetApp, network devices, and backup systems — air-gapped, enterprise-ready.</p>
        <ul class="feature-list">
          <li v-for="f in features" :key="f.text">
            <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#049fd4" stroke-width="1.5"/><path d="M6 10l3 3 5-5" stroke="#049fd4" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            {{ f.text }}
          </li>
        </ul>
        <div class="version-tag">v0.1.0 · Air-Gapped Edition</div>
      </div>
    </div>

    <div class="login-right">
      <div class="login-form-card">
        <div class="form-header">
          <h2>Sign In</h2>
          <p>Sign in with your Active Directory credentials</p>
        </div>

        <div v-if="devMode" class="dev-banner">
          <svg viewBox="0 0 20 20" fill="none"><path d="M10 2a8 8 0 100 16A8 8 0 0010 2zm0 4v4m0 3v1" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
          <div><strong>DEV MODE</strong> — Use <code>admin / admin</code> or any username with password <code>dev</code></div>
        </div>

        <form @submit.prevent="handleLogin" class="form-body">
          <div class="form-group">
            <label class="form-label">Username</label>
            <input v-model="username" type="text" class="form-input" placeholder="domain\username" autocomplete="username" :disabled="loading" required />
          </div>
          <div class="form-group">
            <label class="form-label">Password</label>
            <div class="pw-wrap">
              <input v-model="password" :type="showPw ? 'text' : 'password'" class="form-input" placeholder="••••••••••" autocomplete="current-password" :disabled="loading" required />
              <button type="button" class="pw-toggle" @click="showPw = !showPw" tabindex="-1">
                <svg v-if="!showPw" viewBox="0 0 20 20" fill="none"><path d="M1 10s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z" stroke="currentColor" stroke-width="1.5"/><circle cx="10" cy="10" r="2.5" stroke="currentColor" stroke-width="1.5"/></svg>
                <svg v-else viewBox="0 0 20 20" fill="none"><path d="M3 3l14 14M12.5 12.7A2.5 2.5 0 017.3 7.5M5 5.3C3 6.8 1 10 1 10s3.5 6 9 6c1.8 0 3.4-.5 4.7-1.3M9 4.1C9.3 4 9.6 4 10 4c5.5 0 9 6 9 6s-.9 1.6-2.3 3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
              </button>
            </div>
          </div>

          <div v-if="errorMsg" class="error-msg">
            <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#e2231a" stroke-width="1.5"/><path d="M10 6v4m0 3v1" stroke="#e2231a" stroke-width="1.5" stroke-linecap="round"/></svg>
            {{ errorMsg }}
          </div>

          <button type="submit" class="btn btn-primary submit-btn" :disabled="loading || !username || !password">
            <svg v-if="!loading" viewBox="0 0 20 20" fill="none"><path d="M3 10h14M10 4l7 6-7 6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else class="spinner" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="8" stroke="currentColor" stroke-width="2" stroke-dasharray="40 14"/></svg>
            {{ loading ? 'Signing in...' : 'Sign In' }}
          </button>
        </form>

        <div class="form-footer">
          <svg viewBox="0 0 16 16" fill="none"><rect x="2" y="7" width="12" height="8" rx="1" stroke="#9aa5b4" stroke-width="1.2"/><path d="M5 7V5a3 3 0 016 0v2" stroke="#9aa5b4" stroke-width="1.2" stroke-linecap="round"/></svg>
          Secured by Active Directory (LDAP/TLS)
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const auth = useAuthStore()

const username = ref('')
const password = ref('')
const loading = ref(false)
const errorMsg = ref('')
const showPw = ref(false)
const devMode = ref(import.meta.env.DEV || true)

const features = [
  { text: 'Air-Gapped — Zero external dependencies' },
  { text: 'Multi-Domain — VMware, K8s, NetApp, Network, Backup' },
  { text: 'Enterprise RBAC — Active Directory integrated' },
  { text: 'Dependency Graph — Blast radius & root cause analysis' },
  { text: 'AES-256-GCM Vault — Credentials encrypted at rest' },
]

async function handleLogin() {
  loading.value = true
  errorMsg.value = ''
  try {
    await auth.login(username.value, password.value)
    const redirect = new URLSearchParams(window.location.search).get('redirect') || '/dashboard'
    router.push(redirect)
  } catch {
    errorMsg.value = 'Invalid credentials. Check username and password.'
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.login-page { display:flex; min-height:100vh; }
.login-left { flex:0 0 58%; background:#1b2a38; display:flex; align-items:center; justify-content:center; padding:48px; position:relative; overflow:hidden; }
.login-left::before { content:''; position:absolute; top:-100px; right:-100px; width:400px; height:400px; background:radial-gradient(circle, rgba(4,159,212,0.08) 0%, transparent 70%); }
.left-content { max-width:480px; position:relative; z-index:1; }
.brand { display:flex; align-items:center; gap:12px; margin-bottom:40px; }
.brand-name { font-size:22px; font-weight:700; color:#fff; letter-spacing:0.12em; }
.hero-title { font-size:40px; font-weight:700; color:#fff; line-height:1.15; margin:0 0 16px; }
.hero-sub { font-size:15px; color:rgba(255,255,255,0.55); line-height:1.6; margin:0 0 32px; }
.feature-list { list-style:none; padding:0; margin:0 0 40px; display:flex; flex-direction:column; gap:12px; }
.feature-list li { display:flex; align-items:center; gap:10px; font-size:14px; color:rgba(255,255,255,0.75); }
.feature-list svg { width:18px; height:18px; flex-shrink:0; }
.version-tag { font-size:11px; color:rgba(255,255,255,0.25); letter-spacing:0.06em; }
.login-right { flex:1; display:flex; align-items:center; justify-content:center; padding:48px; background:#f5f7fa; }
.login-form-card { width:100%; max-width:400px; background:#fff; border:1px solid #dde3ea; border-radius:6px; box-shadow:0 4px 16px rgba(0,0,0,0.06); overflow:hidden; }
.form-header { padding:28px 28px 0; }
.form-header h2 { font-size:22px; font-weight:700; color:#1a2332; margin:0 0 6px; }
.form-header p { font-size:13px; color:#6b7a8f; margin:0; }
.dev-banner { margin:16px 28px 0; background:#fef8ee; border:1px solid #f5d68a; border-radius:4px; padding:10px 12px; display:flex; align-items:flex-start; gap:8px; font-size:12px; color:#856404; line-height:1.5; }
.dev-banner svg { width:16px; height:16px; flex-shrink:0; margin-top:1px; }
.dev-banner code { background:rgba(0,0,0,0.07); padding:1px 4px; border-radius:3px; font-size:11px; }
.form-body { padding:20px 28px 0; display:flex; flex-direction:column; gap:16px; }
.form-group { display:flex; flex-direction:column; gap:5px; }
.pw-wrap { position:relative; }
.pw-wrap .form-input { padding-right:38px; }
.pw-toggle { position:absolute; right:10px; top:50%; transform:translateY(-50%); background:none; border:none; cursor:pointer; color:#9aa5b4; display:flex; }
.pw-toggle:hover { color:#6b7a8f; }
.pw-toggle svg { width:16px; height:16px; }
.error-msg { display:flex; align-items:flex-start; gap:8px; background:#fdecea; border:1px solid #f5b8b6; border-radius:4px; padding:10px 12px; font-size:13px; color:#c62b27; }
.error-msg svg { width:16px; height:16px; flex-shrink:0; margin-top:1px; }
.submit-btn { width:100%; justify-content:center; height:40px; font-size:14px; }
.submit-btn svg { width:16px; height:16px; }
.spinner { animation:spin 0.8s linear infinite; }
@keyframes spin { to { transform:rotate(360deg); } }
.form-footer { padding:16px 28px 20px; display:flex; align-items:center; justify-content:center; gap:6px; font-size:11px; color:#9aa5b4; border-top:1px solid #f0f2f5; margin-top:20px; }
.form-footer svg { width:13px; height:13px; }
</style>
