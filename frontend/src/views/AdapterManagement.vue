<template>
  <AppLayout>
  <div class="adapters-page">

    <!-- Toast container -->
    <div class="toast-container">
      <div v-for="t in toasts" :key="t.id" class="toast" :class="`toast-${t.type}`">
        <svg v-if="t.type==='success'" width="16" height="16" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#2bb573" stroke-width="1.5"/><path d="M6 10l3 3 5-5" stroke="#2bb573" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
        <svg v-else-if="t.type==='error'" width="16" height="16" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#e2231a" stroke-width="1.5"/><path d="M10 6v4m0 3v1" stroke="#e2231a" stroke-width="1.5" stroke-linecap="round"/></svg>
        <svg v-else width="16" height="16" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#049fd4" stroke-width="1.5"/><path d="M10 8v5m0-7v.5" stroke="#049fd4" stroke-width="1.5" stroke-linecap="round"/></svg>
        <div>
          <div class="toast-title">{{ t.title }}</div>
          <div v-if="t.body" class="toast-body">{{ t.body }}</div>
        </div>
      </div>
    </div>

    <!-- Page header -->
    <div class="page-header">
      <div>
        <h1 class="page-title">Adapters</h1>
        <p class="page-sub">{{ store.adapters.length }} adapter{{ store.adapters.length !== 1 ? 's' : '' }} registered &nbsp;·&nbsp;
          <span class="ok-text">{{ store.activeCount }} active</span>
          <template v-if="store.degradedCount">&nbsp;·&nbsp;<span class="warn-text">{{ store.degradedCount }} degraded</span></template>
          <template v-if="store.failedCount">&nbsp;·&nbsp;<span class="err-text">{{ store.failedCount }} failed</span></template>
        </p>
      </div>
      <button class="btn btn-primary" @click="openRegister">
        <svg viewBox="0 0 20 20" fill="none"><path d="M10 4v12M4 10h12" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
        Register Adapter
      </button>
    </div>

    <!-- Info banner -->
    <div class="info-banner">
      <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#049fd4" stroke-width="1.5"/><path d="M10 8v5m0-6v.5" stroke="#049fd4" stroke-width="1.5" stroke-linecap="round"/></svg>
      <div>Adapter registration stores connection config in Zenith Vault (AES-256-GCM encrypted). To activate an adapter after registration, start its Docker container with the generated <code>ADAPTER_ID</code> environment variable.</div>
    </div>

    <!-- Adapter table -->
    <div class="card">
      <div v-if="store.loading && !store.adapters.length" class="loading-state">
        <div class="spinner-circle"></div> Loading adapters...
      </div>
      <div v-else-if="!store.adapters.length" class="empty-state">
        <svg viewBox="0 0 64 64" fill="none"><circle cx="32" cy="32" r="28" stroke="#dde3ea" stroke-width="2"/><circle cx="32" cy="32" r="10" stroke="#dde3ea" stroke-width="2"/><path d="M32 8v14M32 42v14M8 32h14M42 32h14" stroke="#dde3ea" stroke-width="2" stroke-linecap="round"/></svg>
        <p>No adapters registered yet</p>
        <button class="btn btn-primary" @click="openRegister">Register your first adapter</button>
      </div>
      <table v-else class="data-table">
        <thead>
          <tr>
            <th>Name</th><th>Type</th><th>Endpoint</th><th>State</th>
            <th>Health</th><th>Circuit Breaker</th><th>Errors</th><th>Last Reconcile</th><th>Actions</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="a in store.adapters" :key="a.id" class="adapter-row">
            <td>
              <div class="adapter-name">{{ a.name }}</div>
              <div class="adapter-id">ID: {{ a.id.slice(0,8) }}…</div>
            </td>
            <td><span class="type-chip" :class="`type-${a.type}`">{{ a.type.toUpperCase() }}</span></td>
            <td class="endpoint-cell">{{ a.endpoint }}</td>
            <td><span class="badge" :class="stateBadge(a.state)"><span class="badge-dot"></span>{{ a.state.toUpperCase() }}</span></td>
            <td>
              <div class="health-row">
                <div class="progress-bar" style="width:72px"><div class="progress-fill" :style="{ width:(a.health_score*100)+'%', background:healthColor(a.health_score) }"></div></div>
                <span class="health-pct" :style="{ color:healthColor(a.health_score) }">{{ Math.round(a.health_score*100) }}%</span>
              </div>
            </td>
            <td><span class="badge" :class="a.circuit_breaker_state==='open' ? 'badge-danger' : a.circuit_breaker_state==='half_open' ? 'badge-warning' : 'badge-success'">{{ a.circuit_breaker_state.replace('_','-') }}</span></td>
            <td class="errors-cell" :class="{ 'has-errors': a.error_count > 0 }">{{ a.error_count }}</td>
            <td class="muted-cell">{{ a.last_reconcile_at ? relTime(a.last_reconcile_at) : '—' }}</td>
            <td>
              <div class="action-menu-wrap" @click.stop>
                <button class="action-menu-trigger" @click="toggleMenu(a.id)" :class="{ active: openMenu === a.id }">
                  <svg viewBox="0 0 20 20" fill="currentColor"><circle cx="10" cy="4" r="1.5"/><circle cx="10" cy="10" r="1.5"/><circle cx="10" cy="16" r="1.5"/></svg>
                </button>
                <div v-if="openMenu === a.id" class="action-dropdown">
                  <button v-if="['disconnected','failed','recovering'].includes(a.state)"
                    class="dd-item dd-start" @click="lifecycle('start', a); openMenu = null" :disabled="actionBusy[a.id]">
                    <svg viewBox="0 0 16 16" fill="none"><path d="M4 3l9 5-9 5V3z" fill="currentColor"/></svg>
                    Start
                  </button>
                  <button v-if="['active','connecting','reconciling','degraded'].includes(a.state)"
                    class="dd-item dd-stop" @click="lifecycle('stop', a); openMenu = null" :disabled="actionBusy[a.id]">
                    <svg viewBox="0 0 16 16" fill="none"><rect x="3" y="3" width="10" height="10" rx="1.5" fill="currentColor"/></svg>
                    Stop
                  </button>
                  <button class="dd-item" @click="lifecycle('restart', a); openMenu = null" :disabled="actionBusy[a.id]">
                    <svg viewBox="0 0 16 16" fill="none"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
                    Restart
                  </button>
                  <button class="dd-item" @click="openEdit(a); openMenu = null">
                    <svg viewBox="0 0 16 16" fill="none"><path d="M11 2.5l2.5 2.5-8 8H3v-2.5l8-8z" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                    Edit
                  </button>
                  <button class="dd-item" @click="openErrors(a); openMenu = null">
                    <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6.5" stroke="currentColor" stroke-width="1.2"/><path d="M8 5v3M8 10v.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
                    View Errors
                    <span v-if="a.error_count > 0" class="dd-badge">{{ a.error_count }}</span>
                  </button>
                  <div class="dd-divider"></div>
                  <button class="dd-item dd-danger" @click="confirmDelete(a); openMenu = null">
                    <svg viewBox="0 0 16 16" fill="none"><path d="M3 4h10M6 4V3h4v1M5 4l.5 9h5L11 4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
                    Delete
                  </button>
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Delete confirm dialog -->
    <Transition name="modal">
      <div v-if="deleteTarget" class="modal-overlay" @click.self="deleteTarget = null">
        <div class="modal-dialog modal-sm">
          <div class="modal-header">
            <span class="modal-title">Remove Adapter</span>
            <button class="modal-close" @click="deleteTarget = null">×</button>
          </div>
          <div class="modal-body">
            <p>Remove adapter <strong>{{ deleteTarget.name }}</strong>?</p>
            <p class="muted">This will stop and remove the container, unregister the adapter, and delete all associated entity records.</p>
          </div>
          <div class="modal-footer">
            <button class="btn btn-secondary" @click="deleteTarget = null">Cancel</button>
            <button class="btn btn-danger" :disabled="deleting" @click="doDelete">
              {{ deleting ? 'Removing...' : 'Remove' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- Errors modal -->
    <Transition name="modal">
      <div v-if="errorsTarget" class="modal-overlay" @click.self="closeErrors">
        <div class="modal-dialog modal-lg errors-modal">
          <div class="modal-header">
            <div>
              <span class="modal-title">{{ errorsTarget.name }} — Errors &amp; Logs</span>
              <span class="errors-state-badge" :class="stateBadge(errorsTarget.state)">{{ errorsTarget.state }}</span>
            </div>
            <div style="display:flex;gap:8px;align-items:center">
              <button class="btn btn-secondary btn-sm" @click="refreshErrors" :disabled="errorsLoading">
                <svg viewBox="0 0 16 16" fill="none"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
                Refresh
              </button>
              <button class="modal-close" @click="closeErrors">×</button>
            </div>
          </div>

          <div class="modal-body errors-body">
            <!-- Stats row -->
            <div class="errors-stats">
              <div class="estat">
                <div class="estat-label">Container</div>
                <div class="estat-val">{{ errorsData?.container || errorsTarget.container_name }}</div>
              </div>
              <div class="estat">
                <div class="estat-label">Docker Status</div>
                <div class="estat-val" :class="errorsData?.docker_status === 'running' ? 'ok-text' : 'err-text'">
                  {{ errorsData?.docker_status || '—' }}
                </div>
              </div>
              <div class="estat">
                <div class="estat-label">Error Count</div>
                <div class="estat-val" :class="(errorsData?.error_count ?? errorsTarget.error_count) > 0 ? 'err-text' : 'ok-text'">
                  {{ errorsData?.error_count ?? errorsTarget.error_count }}
                </div>
              </div>
            </div>

            <!-- Last error -->
            <div v-if="errorsData?.last_error" class="errors-section">
              <div class="errors-section-label">Last Error</div>
              <div class="error-msg">{{ errorsData.last_error }}</div>
            </div>
            <div v-else-if="errorsData && !errorsData.last_error" class="errors-section">
              <div class="no-errors">
                <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="#2bb573" stroke-width="1.5"/><path d="M6 10l3 3 5-5" stroke="#2bb573" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
                No errors recorded
              </div>
            </div>

            <!-- Container logs -->
            <div class="errors-section">
              <div class="errors-section-label" style="display:flex;justify-content:space-between">
                Container Logs
                <span class="muted" style="font-weight:400;text-transform:none;letter-spacing:0">last 150 lines</span>
              </div>
              <div v-if="errorsLoading" class="log-loading">
                <div class="spinner-circle"></div> Loading logs…
              </div>
              <pre v-else class="log-pre">{{ errorsData?.logs || 'No logs available.' }}</pre>
            </div>
          </div>
        </div>
      </div>
    </Transition>

    <!-- Register modal (full wizard) -->
    <Transition name="modal">
      <div v-if="showRegister" class="modal-overlay">
        <div class="modal-dialog modal-xl">
          <div class="modal-header">
            <span class="modal-title">Register Adapter</span>
            <button class="modal-close" @click="closeRegister">×</button>
          </div>

          <!-- Step indicator -->
          <div class="step-indicator" style="padding:16px 24px; border-bottom:1px solid #edf0f4">
            <template v-for="(step, i) in steps" :key="i">
              <div class="step">
                <div class="step-circle" :class="stepCircleClass(i)">
                  <svg v-if="i < currentStep" width="12" height="12" viewBox="0 0 12 12" fill="none"><path d="M2 6l3 3 5-5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
                  <span v-else>{{ i+1 }}</span>
                </div>
                <span class="step-label" :class="stepLabelClass(i)">{{ step }}</span>
              </div>
              <div v-if="i < steps.length-1" class="step-line" :class="{ 'step-line-done': i < currentStep }"></div>
            </template>
          </div>

          <div class="modal-body">

            <!-- Step 0: Basic Info -->
            <div v-if="currentStep === 0">
              <h3 class="step-heading">Basic Information</h3>
              <div class="form-grid-2">
                <div class="form-group">
                  <label class="form-label">Adapter Name *</label>
                  <input v-model="form.name" class="form-input" placeholder="e.g. vcenter-prod" @input="autoFill" />
                  <p class="field-hint">Unique name to identify this adapter</p>
                </div>
                <div class="form-group">
                  <label class="form-label">Adapter Type *</label>
                  <select v-model="form.type" class="form-select" @change="onTypeChange">
                    <option value="">Select type...</option>
                    <option v-for="t in adapterTypes" :key="t.value" :value="t.value">{{ t.label }}</option>
                  </select>
                  <p v-if="form.type" class="field-hint">{{ adapterTypes.find(t=>t.value===form.type)?.description }}</p>
                </div>
                <div class="form-group" v-if="form.type && versionsForType.length">
                  <label class="form-label">Version *</label>
                  <select v-model="creds.api_version" class="form-select">
                    <option v-for="v in versionsForType" :key="v.value" :value="v.value">{{ v.label }}</option>
                  </select>
                  <p class="field-hint">Only listed versions are supported and tested.</p>
                </div>
                <div class="form-group">
                  <label class="form-label">Container Name *</label>
                  <input v-model="form.container_name" class="form-input" placeholder="e.g. vmware-adapter" @input="autoEndpoints" />
                  <p class="field-hint">Docker container name (must match running container)</p>
                </div>
                <div class="form-group">
                  <label class="form-label">Reconcile Interval</label>
                  <div class="slider-row">
                    <input type="range" v-model.number="form.reconcile_interval_seconds" min="30" max="3600" step="30" class="slider" />
                    <span class="slider-val">{{ formatInterval(form.reconcile_interval_seconds) }}</span>
                  </div>
                </div>
                <div class="form-group">
                  <label class="form-label">Adapter Endpoint *</label>
                  <input v-model="form.endpoint" class="form-input" placeholder="http://vmware-adapter:8081" />
                </div>
                <div class="form-group">
                  <label class="form-label">Metrics Endpoint *</label>
                  <input v-model="form.metrics_endpoint" class="form-input" placeholder="http://vmware-adapter:9091/metrics" />
                </div>
              </div>
            </div>

            <!-- Step 1: Connection Config -->
            <div v-if="currentStep === 1">
              <h3 class="step-heading">Connection Configuration</h3>
              <p class="step-sub">Credentials are stored in Zenith Vault (AES-256-GCM encrypted). They are never exposed in plaintext after storage.</p>

              <!-- VMware -->
              <div v-if="form.type === 'vmware'" class="creds-form">
                <div class="form-grid-2">
                  <div class="form-group">
                    <label class="form-label">vCenter Host *</label>
                    <input v-model="creds.host" class="form-input" placeholder="vcenter.corp.local" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Port</label>
                    <input v-model.number="creds.port" type="number" class="form-input" placeholder="443" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Username *</label>
                    <input v-model="creds.username" class="form-input" placeholder="administrator@vsphere.local" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Password *</label>
                    <input v-model="creds.password" type="password" class="form-input" placeholder="••••••••" />
                  </div>
                </div>
                <div class="toggle-row">
                  <label class="toggle"><input type="checkbox" v-model="creds.verify_ssl"><span class="toggle-track"></span><span class="toggle-thumb"></span></label>
                  <span>Verify SSL Certificate</span>
                </div>
              </div>

              <!-- Kubernetes -->
              <div v-else-if="form.type === 'kubernetes'" class="creds-form">
                <div class="form-group" style="margin-bottom:16px">
                  <label class="form-label">API Server URL *</label>
                  <input v-model="creds.api_server" class="form-input" placeholder="https://k8s-api.corp.local:6443" />
                </div>
                <div class="form-group" style="margin-bottom:16px">
                  <label class="form-label">Authentication Method</label>
                  <div class="radio-group">
                    <label class="radio-label"><input type="radio" v-model="creds.auth_method" value="token" /> Bearer Token</label>
                    <label class="radio-label"><input type="radio" v-model="creds.auth_method" value="kubeconfig" /> Kubeconfig</label>
                    <label class="radio-label"><input type="radio" v-model="creds.auth_method" value="incluster" /> In-Cluster</label>
                  </div>
                </div>
                <div v-if="creds.auth_method === 'token'" class="form-group">
                  <label class="form-label">Bearer Token *</label>
                  <textarea v-model="creds.token" class="form-textarea" rows="4" placeholder="eyJhbGciOiJSUzI1NiIsImtpZCI6..."></textarea>
                </div>
                <div v-else-if="creds.auth_method === 'kubeconfig'" class="form-group">
                  <label class="form-label">Kubeconfig *</label>
                  <textarea v-model="creds.kubeconfig" class="form-textarea" rows="10" placeholder="apiVersion: v1&#10;kind: Config&#10;clusters:..."></textarea>
                </div>
              </div>

              <!-- NetApp -->
              <div v-else-if="form.type === 'netapp'" class="creds-form">
                <div class="form-grid-2">
                  <div class="form-group">
                    <label class="form-label">ONTAP Management IP *</label>
                    <input v-model="creds.host" class="form-input" placeholder="192.168.1.10" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Username *</label>
                    <input v-model="creds.username" class="form-input" placeholder="admin" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Password *</label>
                    <input v-model="creds.password" type="password" class="form-input" placeholder="••••••••" />
                  </div>
                </div>
                <div class="toggle-row">
                  <label class="toggle"><input type="checkbox" v-model="creds.verify_ssl"><span class="toggle-track"></span><span class="toggle-thumb"></span></label>
                  <span>Verify SSL Certificate</span>
                </div>
              </div>

              <!-- Network -->
              <div v-else-if="form.type === 'network'" class="creds-form">
                <div class="form-group" style="margin-bottom:16px">
                  <label class="form-label">Default Device Type</label>
                  <select v-model="creds.default_device_type" class="form-select" style="width:250px">
                    <option value="cisco_ios">Cisco IOS</option>
                    <option value="cisco_nxos">Cisco NX-OS</option>
                    <option value="juniper">Juniper JunOS</option>
                    <option value="arista">Arista EOS</option>
                    <option value="aruba">Aruba / HP</option>
                  </select>
                </div>
                <div class="devices-section">
                  <div class="devices-header">
                    <span class="form-label" style="margin:0">Network Devices</span>
                    <button type="button" class="btn btn-secondary btn-sm" @click="addDevice">+ Add Device</button>
                  </div>
                  <table class="device-table" v-if="creds.devices && creds.devices.length">
                    <thead><tr><th>Hostname</th><th>IP Address</th><th>Username</th><th>Password</th><th>Type</th><th></th></tr></thead>
                    <tbody>
                      <tr v-for="(dev, di) in creds.devices" :key="di">
                        <td><input v-model="dev.hostname" class="form-input" placeholder="sw-core-01" style="width:130px"/></td>
                        <td><input v-model="dev.host" class="form-input" placeholder="10.0.0.1" style="width:120px"/></td>
                        <td><input v-model="dev.username" class="form-input" placeholder="admin" style="width:100px"/></td>
                        <td><input v-model="dev.password" type="password" class="form-input" placeholder="••••••" style="width:100px"/></td>
                        <td>
                          <select v-model="dev.device_type" class="form-select" style="width:130px">
                            <option value="cisco_ios">Cisco IOS</option>
                            <option value="cisco_nxos">Cisco NX-OS</option>
                            <option value="juniper">Juniper</option>
                            <option value="arista">Arista</option>
                            <option value="aruba">Aruba</option>
                          </select>
                        </td>
                        <td><button type="button" class="btn btn-ghost btn-sm danger-hover" @click="removeDevice(di)"><svg viewBox="0 0 16 16" fill="none"><path d="M4 4l8 8M12 4l-8 8" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg></button></td>
                      </tr>
                    </tbody>
                  </table>
                  <div v-else class="device-empty">No devices added yet. Click "+ Add Device" to start.</div>
                </div>
              </div>

              <!-- Veeam -->
              <div v-else-if="form.type === 'veeam'" class="creds-form">
                <div class="form-grid-2">
                  <div class="form-group">
                    <label class="form-label">Veeam Server Host *</label>
                    <input v-model="creds.host" class="form-input" placeholder="veeam.corp.local" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Port</label>
                    <input v-model.number="creds.port" type="number" class="form-input" placeholder="9419" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Username *</label>
                    <input v-model="creds.username" class="form-input" placeholder="CORP\veeam-svc" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Password *</label>
                    <input v-model="creds.password" type="password" class="form-input" placeholder="••••••••" />
                  </div>
                </div>
              </div>

              <!-- K10 -->
              <div v-else-if="form.type === 'k10'" class="creds-form">
                <div class="form-group" style="margin-bottom:16px">
                  <label class="form-label">K10 API Endpoint *</label>
                  <input v-model="creds.endpoint" class="form-input" placeholder="https://k10.apps.cluster.local/k10/v0" />
                </div>
                <div class="form-group">
                  <label class="form-label">Bearer Token *</label>
                  <textarea v-model="creds.token" class="form-textarea" rows="4" placeholder="eyJhbGciOiJSUzI1NiIs..."></textarea>
                </div>
              </div>

              <!-- Commvault -->
              <div v-else-if="form.type === 'commvault'" class="creds-form">
                <div class="form-grid-2">
                  <div class="form-group">
                    <label class="form-label">CommCell Hostname *</label>
                    <input v-model="creds.host" class="form-input" placeholder="commvault.corp.local" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Username *</label>
                    <input v-model="creds.username" class="form-input" placeholder="admin" />
                  </div>
                  <div class="form-group">
                    <label class="form-label">Password *</label>
                    <input v-model="creds.password" type="password" class="form-input" placeholder="••••••••" />
                  </div>
                </div>
              </div>

              <div v-else class="no-type-selected">
                <svg viewBox="0 0 48 48" fill="none"><circle cx="24" cy="24" r="20" stroke="#dde3ea" stroke-width="2"/><path d="M24 14v10l6 6" stroke="#9aa5b4" stroke-width="2" stroke-linecap="round"/></svg>
                <p>Go back and select an adapter type first.</p>
              </div>
            </div>

            <!-- Step 2: Review -->
            <div v-if="currentStep === 2">
              <h3 class="step-heading">Review &amp; Register</h3>
              <div class="vault-notice">
                <svg viewBox="0 0 20 20" fill="none"><rect x="4" y="9" width="12" height="9" rx="1.5" stroke="#2bb573" stroke-width="1.5"/><path d="M7 9V6a3 3 0 016 0v3" stroke="#2bb573" stroke-width="1.5" stroke-linecap="round"/></svg>
                <span>Credentials will be stored in <strong>Zenith Vault</strong> (AES-256-GCM encrypted). They cannot be retrieved after registration.</span>
              </div>
              <div class="review-grid">
                <div class="review-section">
                  <div class="review-title">Basic Configuration</div>
                  <div class="review-row"><span>Name</span><strong>{{ form.name }}</strong></div>
                  <div class="review-row"><span>Type</span><strong>{{ adapterTypes.find(t=>t.value===form.type)?.label || form.type }}</strong></div>
                  <div v-if="creds.api_version" class="review-row"><span>Version</span><strong>{{ (versionsForType.find(v=>v.value===creds.api_version)?.label) || creds.api_version }}</strong></div>
                  <div class="review-row"><span>Container</span><code>{{ form.container_name }}</code></div>
                  <div class="review-row"><span>Endpoint</span><code>{{ form.endpoint }}</code></div>
                  <div class="review-row"><span>Metrics</span><code>{{ form.metrics_endpoint }}</code></div>
                  <div class="review-row"><span>Reconcile</span><strong>{{ formatInterval(form.reconcile_interval_seconds) }}</strong></div>
                </div>
                <div class="review-section">
                  <div class="review-title">Credentials (masked)</div>
                  <template v-for="(val, key) in maskedCreds" :key="key">
                    <div class="review-row"><span>{{ key }}</span><code>{{ val }}</code></div>
                  </template>
                </div>
              </div>
              <div class="docker-hint">
                <div class="docker-hint-title">
                  <svg viewBox="0 0 20 20" fill="none"><rect x="2" y="3" width="16" height="14" rx="2" stroke="currentColor" stroke-width="1.5"/><path d="M6 8l3 3-3 3M11 14h3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
                  After registration — start the adapter container:
                </div>
                <pre class="code-block">docker compose up -d {{ form.container_name }}</pre>
                <p class="hint-sub">The adapter container will auto-register with core-service on startup using its ADAPTER_ID environment variable.</p>
              </div>
            </div>

          </div>

          <!-- Connectivity test result banner (step 1 only) -->
          <div v-if="currentStep === 1 && connTest.ran" class="conn-test-banner" :class="connTest.ok ? 'conn-ok' : 'conn-fail'">
            <svg v-if="connTest.ok" viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="currentColor" stroke-width="1.5"/><path d="M6 10l3 3 5-5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <svg v-else viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="9" stroke="currentColor" stroke-width="1.5"/><path d="M10 6v4m0 3v1" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            <div>
              <div class="conn-msg">{{ connTest.message }}</div>
              <div v-if="connTest.detail" class="conn-detail">{{ connTest.detail }}</div>
            </div>
          </div>

          <!-- Modal footer with step nav -->
          <div class="modal-footer">
            <button v-if="currentStep > 0" class="btn btn-secondary" @click="currentStep--">← Back</button>
            <span v-else></span>
            <div style="display:flex;gap:10px;align-items:center">
              <button class="btn btn-secondary" @click="closeRegister">Cancel</button>
              <!-- Test connection button on step 1 -->
              <button v-if="currentStep === 1" class="btn btn-secondary" @click="runConnTest" :disabled="connTest.testing || !canProceed">
                <div v-if="connTest.testing" class="spinner-circle sm"></div>
                <svg v-else viewBox="0 0 20 20" fill="none"><path d="M3 10a7 7 0 1014 0 7 7 0 00-14 0M10 7v3l2 2" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
                {{ connTest.testing ? 'Testing...' : 'Test Connection' }}
              </button>
              <button v-if="currentStep < 2" class="btn btn-primary" @click="nextStep" :disabled="!canProceed">
                Next →
              </button>
              <button v-else class="btn btn-primary" @click="doRegister" :disabled="registering">
                <svg v-if="!registering" viewBox="0 0 20 20" fill="none"><path d="M16 10a6 6 0 11-6-6M16 4v4h-4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
                <div v-else class="spinner-circle sm"></div>
                {{ registering ? 'Registering...' : 'Register Adapter' }}
              </button>
            </div>
          </div>
        </div>
      </div>
    </Transition>

  </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, reactive } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import { useAdaptersStore, getDefaultContainerName, getDefaultEndpoint, getDefaultMetricsEndpoint, type Adapter } from '@/stores/adapters'
import client from '@/api/client'
import { ADAPTER_CATALOG, getCatalogEntry, defaultVersion } from '@/data/adapterCatalog'

const store = useAdaptersStore()

// Toast system
const toasts = ref<{ id: number; type: string; title: string; body?: string }[]>([])
let toastId = 0
function toast(type: string, title: string, body?: string) {
  const id = ++toastId
  toasts.value.push({ id, type, title, body })
  setTimeout(() => { toasts.value = toasts.value.filter(t => t.id !== id) }, type === 'error' ? 7000 : 5000)
}

const adapterTypes = ADAPTER_CATALOG.map((e) => ({ value: e.value, label: e.label, description: e.description }))
const versionsForType = computed(() => (form.type ? (getCatalogEntry(form.type)?.versions || []) : []))

// Delete
const deleteTarget = ref<Adapter | null>(null)
const deleting = ref(false)
function confirmDelete(a: Adapter) { deleteTarget.value = a }

const openMenu = ref<string | null>(null)
function toggleMenu(id: string) { openMenu.value = openMenu.value === id ? null : id }

// Close dropdown on outside click
if (typeof window !== 'undefined') {
  window.addEventListener('click', () => { openMenu.value = null })
}

const actionBusy = ref<Record<string, boolean>>({})
async function lifecycle(action: 'start' | 'stop' | 'restart', a: Adapter) {
  actionBusy.value[a.id] = true
  try {
    if (action === 'start') await store.start(a.id)
    else if (action === 'stop') await store.stop(a.id)
    else await store.restart(a.id)
    const labels = { start: 'Starting', stop: 'Stopped', restart: 'Restarting' }
    toast('success', `${labels[action]}: ${a.name}`)
  } catch (e: any) {
    toast('error', `${action} failed`, e.response?.data?.detail || e.message)
  } finally {
    actionBusy.value[a.id] = false
  }
}

function openEdit(a: Adapter) {
  toast('info', 'Edit', 'Edit adapter config — coming soon')
}

const errorsTarget = ref<Adapter | null>(null)
const errorsLoading = ref(false)
const errorsData = ref<{ logs: string; last_error: string | null; error_count: number; docker_status: string; container: string } | null>(null)

async function openErrors(a: Adapter) {
  errorsTarget.value = a
  errorsData.value = null
  errorsLoading.value = true
  try {
    errorsData.value = await store.fetchLogs(a.id)
  } catch (e: any) {
    toast('error', 'Failed to load logs', e.response?.data?.detail || e.message)
  } finally {
    errorsLoading.value = false
  }
}
async function refreshErrors() {
  if (!errorsTarget.value) return
  await openErrors(errorsTarget.value)
}
function closeErrors() { errorsTarget.value = null; errorsData.value = null }
async function doDelete() {
  if (!deleteTarget.value) return
  deleting.value = true
  try {
    await store.remove(deleteTarget.value.id)
    toast('success', 'Adapter removed', deleteTarget.value.name)
    deleteTarget.value = null
  } catch (e: any) {
    toast('error', 'Remove failed', e.response?.data?.detail || e.message)
  } finally { deleting.value = false }
}

// Register wizard
const showRegister = ref(false)
const currentStep = ref(0)
const registering = ref(false)

const connTest = reactive({ testing: false, ran: false, ok: false, message: '', detail: '' })

async function runConnTest() {
  connTest.testing = true
  connTest.ran = false
  try {
    const res = await client.post('/adapters/test-connection', {
      type: form.type,
      credentials: buildCredentials(),
    })
    connTest.ok = res.data.ok
    connTest.message = res.data.message
    connTest.detail = res.data.detail || ''
  } catch (e: any) {
    connTest.ok = false
    connTest.message = e.response?.data?.detail || e.message
    connTest.detail = ''
  } finally {
    connTest.testing = false
    connTest.ran = true
  }
}
const steps = ['Basic Info', 'Connection Config', 'Review & Register']

const form = reactive({
  name: '',
  type: '',
  container_name: '',
  endpoint: '',
  metrics_endpoint: '',
  reconcile_interval_seconds: 300,
})

const creds = reactive<Record<string, any>>({
  auth_method: 'token',
  verify_ssl: false,
  devices: [],
  default_device_type: 'cisco_ios',
  port: null,
})

function openRegister() {
  showRegister.value = true
  currentStep.value = 0
  Object.assign(form, { name: '', type: '', container_name: '', endpoint: '', metrics_endpoint: '', reconcile_interval_seconds: 300 })
  Object.assign(creds, { auth_method: 'token', verify_ssl: false, devices: [], default_device_type: 'cisco_ios', port: null, host: '', username: '', password: '', token: '', kubeconfig: '', api_server: '', endpoint: '' })
  Object.assign(connTest, { testing: false, ran: false, ok: false, message: '', detail: '' })
}
function closeRegister() { showRegister.value = false }
function nextStep() {
  if (currentStep.value === 1) {
    Object.assign(connTest, { testing: false, ran: false, ok: false, message: '', detail: '' })
  }
  currentStep.value++
}

function onTypeChange() {
  form.container_name = getDefaultContainerName(form.type)
  autoEndpoints()
  // Set default port
  const portDefaults: Record<string, number> = { veeam: 9419, vmware: 443 }
  if (portDefaults[form.type]) creds.port = portDefaults[form.type]
  // Set default version from catalog
  creds.api_version = defaultVersion(form.type)
}
function autoFill() {
  if (form.type) {
    form.container_name = getDefaultContainerName(form.type)
    autoEndpoints()
  }
}
function autoEndpoints() {
  form.endpoint = getDefaultEndpoint(form.type, form.container_name)
  form.metrics_endpoint = getDefaultMetricsEndpoint(form.type, form.container_name)
}

function addDevice() {
  creds.devices = [...(creds.devices || []), { hostname: '', host: '', username: '', password: '', device_type: creds.default_device_type }]
}
function removeDevice(i: number) {
  creds.devices = creds.devices.filter((_: any, idx: number) => idx !== i)
}

const canProceed = computed(() => {
  if (currentStep.value === 0) {
    const versionOk = !versionsForType.value.length || !!creds.api_version
    return !!(form.name.trim() && form.type && versionOk && form.container_name.trim() && form.endpoint.trim())
  }
  if (currentStep.value === 1) {
    if (!form.type) return false
    if (form.type === 'vmware') return !!(creds.host && creds.username && creds.password)
    if (form.type === 'kubernetes') return !!(creds.api_server)
    if (form.type === 'netapp') return !!(creds.host && creds.username && creds.password)
    if (form.type === 'network') return creds.devices?.length > 0
    if (form.type === 'veeam') return !!(creds.host && creds.username && creds.password)
    if (form.type === 'k10') return !!(creds.endpoint && creds.token)
    if (form.type === 'commvault') return !!(creds.host && creds.username && creds.password)
    return true
  }
  return true
})

function stepCircleClass(i: number) {
  if (i < currentStep.value) return 'step-circle-done'
  if (i === currentStep.value) return 'step-circle-active'
  return 'step-circle-pending'
}
function stepLabelClass(i: number) {
  if (i < currentStep.value) return 'step-label-done'
  if (i === currentStep.value) return 'step-label-active'
  return 'step-label-pending'
}

const maskedCreds = computed(() => {
  const out: Record<string, string> = {}
  for (const [k, v] of Object.entries(creds)) {
    if (v === null || v === undefined || v === '' || v === false) continue
    if (Array.isArray(v)) { out[k] = `[${v.length} items]`; continue }
    if (typeof v === 'object') continue
    const lower = k.toLowerCase()
    out[k] = (lower.includes('password') || lower.includes('token') || lower.includes('secret'))
      ? '••••••••' : String(v)
  }
  return out
})

function buildCredentials(): Record<string, any> {
  const clean: Record<string, any> = {}
  for (const [k, v] of Object.entries(creds)) {
    if (v !== null && v !== undefined && v !== '' && v !== false) clean[k] = v
  }
  return clean
}

async function doRegister() {
  registering.value = true
  try {
    // Clean up creds
    const cleanCreds: Record<string, any> = {}
    for (const [k, v] of Object.entries(creds)) {
      if (v !== null && v !== undefined && v !== '' && v !== false) cleanCreds[k] = v
    }

    const adapter = await store.register({
      name: form.name,
      type: form.type,
      container_name: form.container_name,
      endpoint: form.endpoint,
      metrics_endpoint: form.metrics_endpoint,
      reconcile_interval_seconds: form.reconcile_interval_seconds,
      credentials: cleanCreds,
    })

    toast('success', `Adapter registered: ${form.name}`,
      `ADAPTER_ID=${adapter.id} — start the container: docker compose up -d ${form.container_name}`)
    closeRegister()
  } catch (e: any) {
    toast('error', 'Registration failed', e.response?.data?.detail || e.message)
  } finally {
    registering.value = false
  }
}

function formatInterval(s: number) {
  if (s < 60) return `${s}s`
  if (s < 3600) return `${Math.floor(s/60)}m`
  return `${Math.floor(s/3600)}h`
}

function stateBadge(state: string) {
  const m: Record<string,string> = { active: 'badge-success', degraded: 'badge-degraded', failed: 'badge-danger', connecting: 'badge-info', recovering: 'badge-info', reconciling: 'badge-info', disconnected: 'badge-muted' }
  return m[state] || 'badge-muted'
}
function healthColor(s: number) { return s >= 0.8 ? '#2bb573' : s >= 0.5 ? '#f5a623' : '#e2231a' }
function relTime(ts: string) {
  const m = Math.floor((Date.now() - new Date(ts).getTime()) / 60000)
  if (m < 1) return 'just now'; if (m < 60) return `${m}m ago`; return `${Math.floor(m/60)}h ago`
}

onMounted(() => store.startPolling(15000))
onUnmounted(() => store.stopPolling())
</script>

<style scoped>
.adapters-page { display:flex; flex-direction:column; gap:16px; }
.page-header { display:flex; align-items:flex-start; justify-content:space-between; }
.page-title { font-size:22px; font-weight:700; color:#1a2332; margin:0 0 4px; }
.page-sub { font-size:12px; color:#6b7a8f; margin:0; }
.ok-text { color:#2bb573; font-weight:500; }
.warn-text { color:#f5a623; font-weight:500; }
.err-text { color:#e2231a; font-weight:500; }
.info-banner { display:flex; align-items:flex-start; gap:10px; background:#e6f5fb; border:1px solid #b3dff0; border-radius:4px; padding:10px 14px; font-size:12px; color:#0376a0; line-height:1.5; }
.info-banner svg { width:16px; height:16px; flex-shrink:0; margin-top:1px; }
.info-banner code { background:rgba(3,118,160,0.12); padding:1px 4px; border-radius:3px; font-size:11px; }
.loading-state { display:flex; align-items:center; gap:12px; padding:32px; color:#6b7a8f; font-size:13px; }
.empty-state { display:flex; flex-direction:column; align-items:center; gap:12px; padding:48px; color:#9aa5b4; }
.empty-state svg { width:64px; height:64px; }
.empty-state p { font-size:13px; color:#6b7a8f; margin:0; }
.adapter-row:hover { background:#f8fbfd; }
.adapter-name { font-size:13px; font-weight:600; color:#1a2332; }
.adapter-id { font-size:11px; color:#9aa5b4; font-family:monospace; margin-top:2px; }
.endpoint-cell { font-family:monospace; font-size:11px; color:#6b7a8f; max-width:180px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.health-row { display:flex; align-items:center; gap:6px; }
.health-pct { font-size:11px; font-weight:600; }
.errors-cell { color:#6b7a8f; }
.errors-cell.has-errors { color:#e2231a; font-weight:600; }
.muted-cell { color:#9aa5b4; font-size:12px; }
.action-row { display:flex; align-items:center; gap:4px; }
.danger-hover:hover { color:#e2231a !important; }
.success-hover:hover { color:#2bb573 !important; }
.warn-hover:hover { color:#f5a623 !important; }
.btn:disabled { opacity: 0.45; cursor: not-allowed; pointer-events: none; }

/* Actions dropdown */
/* Errors modal */
.errors-modal .modal-dialog { max-width: 780px; }
.errors-modal .modal-header { align-items: center; }
.errors-state-badge { margin-left: 10px; font-size: 11px; padding: 2px 8px; border-radius: 10px; background: var(--color-bg); border: 1px solid var(--color-border); color: var(--color-text-muted); vertical-align: middle; }
.errors-body { padding: 0; display: flex; flex-direction: column; }
.errors-stats { display: flex; gap: 0; border-bottom: 1px solid var(--color-border); }
.estat { flex: 1; padding: 14px 20px; border-right: 1px solid var(--color-border); }
.estat:last-child { border-right: none; }
.estat-label { font-size: 11px; font-weight: 600; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.06em; margin-bottom: 4px; }
.estat-val { font-size: 14px; font-weight: 600; color: var(--color-text); font-family: 'Courier New', monospace; }
.ok-text { color: #2bb573 !important; }
.err-text { color: #e2231a !important; }
.errors-section { padding: 16px 20px; border-bottom: 1px solid var(--color-border); }
.errors-section:last-child { border-bottom: none; flex: 1; }
.errors-section-label { font-size: 11px; font-weight: 700; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.08em; margin-bottom: 10px; }
.error-msg { background: #fdecea; border: 1px solid #f5b4b0; border-radius: 4px; padding: 10px 14px; font-size: 12px; color: #c0392b; font-family: 'Courier New', monospace; white-space: pre-wrap; word-break: break-all; }
.no-errors { display: flex; align-items: center; gap: 8px; font-size: 13px; color: #2bb573; }
.no-errors svg { width: 16px; height: 16px; flex-shrink: 0; }
.log-loading { display: flex; align-items: center; gap: 10px; font-size: 13px; color: var(--color-text-muted); padding: 20px 0; }
.log-pre { background: #0d1117; color: #c9d1d9; font-family: 'Courier New', monospace; font-size: 11px; line-height: 1.5; padding: 14px; border-radius: 4px; overflow: auto; max-height: 380px; white-space: pre; margin: 0; }
.dd-badge { margin-left: auto; background: #e2231a; color: #fff; font-size: 10px; font-weight: 700; padding: 1px 6px; border-radius: 10px; }

/* Connectivity test banner */
.conn-test-banner {
  display: flex; align-items: flex-start; gap: 10px;
  margin: 0 24px 0; padding: 10px 14px; border-radius: 6px;
  font-size: 13px; border: 1px solid;
}
.conn-ok { background: #edf8f3; border-color: #a3dfc0; color: #1a7a4a; }
.conn-fail { background: #fdecea; border-color: #f5b4b0; color: #c0392b; }
.conn-test-banner svg { width: 16px; height: 16px; flex-shrink: 0; margin-top: 1px; }
.conn-msg { font-weight: 500; line-height: 1.4; }
.conn-detail { font-size: 11px; margin-top: 3px; opacity: 0.75; word-break: break-all; }

.action-menu-wrap { position: relative; display: inline-block; }
.action-menu-trigger {
  width: 28px; height: 28px; display: flex; align-items: center; justify-content: center;
  background: none; border: 1px solid transparent; border-radius: 4px; cursor: pointer;
  color: var(--color-text-muted); transition: all 0.12s;
}
.action-menu-trigger:hover, .action-menu-trigger.active {
  background: var(--color-bg); border-color: var(--color-border); color: var(--color-text);
}
.action-menu-trigger svg { width: 14px; height: 14px; }

.action-dropdown {
  position: absolute; right: 0; top: calc(100% + 4px); z-index: 200;
  background: #fff; border: 1px solid var(--color-border); border-radius: 6px;
  box-shadow: 0 4px 16px rgba(0,0,0,0.12); min-width: 148px; padding: 4px;
}
.dd-item {
  display: flex; align-items: center; gap: 8px; width: 100%;
  padding: 7px 10px; background: none; border: none; border-radius: 4px;
  font-size: 13px; color: var(--color-text); cursor: pointer; text-align: left;
  transition: background 0.1s;
}
.dd-item:hover { background: var(--color-bg); }
.dd-item:disabled { opacity: 0.4; cursor: not-allowed; }
.dd-item svg { width: 14px; height: 14px; flex-shrink: 0; color: var(--color-text-muted); }
.dd-start { color: #2bb573; }
.dd-start svg { color: #2bb573; }
.dd-stop { color: #f5a623; }
.dd-stop svg { color: #f5a623; }
.dd-danger { color: #e2231a; }
.dd-danger svg { color: #e2231a; }
.dd-divider { height: 1px; background: var(--color-border); margin: 4px 0; }
.type-chip { font-size:11px; font-weight:600; letter-spacing:0.04em; text-transform:uppercase; padding:2px 8px; border-radius:4px; background:#f0f2f5; color:#6b7a8f; }

/* Toast */
.toast-container { position:fixed; top:16px; right:16px; z-index:99999; display:flex; flex-direction:column; gap:8px; pointer-events:none; max-width:400px; }
.toast { display:flex; align-items:flex-start; gap:10px; background:#fff; border:1px solid #dde3ea; border-radius:6px; padding:12px 14px; box-shadow:0 4px 16px rgba(0,0,0,0.12); pointer-events:all; animation:toastIn 0.2s ease; }
.toast-success { border-left:3px solid #2bb573; }
.toast-error   { border-left:3px solid #e2231a; }
.toast-info    { border-left:3px solid #049fd4; }
.toast-title { font-size:13px; font-weight:600; color:#1a2332; }
.toast-body { font-size:12px; color:#6b7a8f; margin-top:3px; word-break:break-all; }
@keyframes toastIn { from { opacity:0; transform:translateX(16px); } to { opacity:1; transform:none; } }

/* Modal */
.modal-overlay { position:fixed; inset:0; background:rgba(0,0,0,0.4); z-index:1000; display:flex; align-items:center; justify-content:center; padding:24px; }
.modal-dialog { background:#fff; border-radius:6px; box-shadow:0 20px 60px rgba(0,0,0,0.2); display:flex; flex-direction:column; max-height:90vh; }
.modal-sm { width:420px; }
.modal-xl { width:780px; }
.modal-header { display:flex; align-items:center; justify-content:space-between; padding:16px 24px; border-bottom:1px solid #edf0f4; flex-shrink:0; }
.modal-title { font-size:15px; font-weight:700; color:#1a2332; }
.modal-close { background:none; border:none; font-size:20px; color:#9aa5b4; cursor:pointer; line-height:1; padding:0 4px; }
.modal-close:hover { color:#1a2332; }
.modal-body { flex:1; overflow-y:auto; padding:20px 24px; }
.modal-footer { display:flex; align-items:center; justify-content:space-between; padding:14px 24px; border-top:1px solid #edf0f4; flex-shrink:0; }

.step-heading { font-size:15px; font-weight:700; color:#1a2332; margin:0 0 4px; }
.step-sub { font-size:12px; color:#6b7a8f; margin:0 0 20px; }
.form-grid-2 { display:grid; grid-template-columns:1fr 1fr; gap:16px; }
.form-group { display:flex; flex-direction:column; gap:5px; }
.field-hint { font-size:11px; color:#9aa5b4; margin:3px 0 0; }
.slider-row { display:flex; align-items:center; gap:12px; }
.slider { flex:1; accent-color:#049fd4; }
.slider-val { font-size:13px; font-weight:600; color:#049fd4; min-width:36px; text-align:right; }
.creds-form { display:flex; flex-direction:column; gap:16px; }
.toggle-row { display:flex; align-items:center; gap:10px; font-size:13px; color:#1a2332; }
.radio-group { display:flex; gap:20px; flex-wrap:wrap; }
.radio-label { display:flex; align-items:center; gap:6px; font-size:13px; color:#1a2332; cursor:pointer; }
.devices-section { border:1px solid #dde3ea; border-radius:4px; overflow:hidden; }
.devices-header { display:flex; align-items:center; justify-content:space-between; padding:10px 12px; background:#f8f9fb; border-bottom:1px solid #dde3ea; }
.device-table { width:100%; border-collapse:collapse; }
.device-table th { padding:8px 10px; font-size:11px; font-weight:600; color:#6b7a8f; letter-spacing:0.04em; text-transform:uppercase; background:#f8f9fb; border-bottom:1px solid #edf0f4; }
.device-table td { padding:6px 8px; border-bottom:1px solid #f0f2f5; }
.device-empty { padding:20px; text-align:center; font-size:12px; color:#9aa5b4; }
.no-type-selected { display:flex; flex-direction:column; align-items:center; gap:12px; padding:40px; color:#9aa5b4; }
.no-type-selected svg { width:48px; height:48px; }
.vault-notice { display:flex; align-items:flex-start; gap:10px; background:#edf8f3; border:1px solid #a8dfc2; border-radius:4px; padding:12px 14px; font-size:13px; color:#1a6640; margin-bottom:20px; }
.vault-notice svg { width:18px; height:18px; flex-shrink:0; margin-top:1px; }
.review-grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; margin-bottom:20px; }
.review-section { background:#f8f9fb; border:1px solid #edf0f4; border-radius:4px; overflow:hidden; }
.review-title { font-size:11px; font-weight:700; letter-spacing:0.06em; text-transform:uppercase; color:#6b7a8f; padding:10px 14px; border-bottom:1px solid #edf0f4; background:#fff; }
.review-row { display:flex; align-items:center; justify-content:space-between; gap:12px; padding:8px 14px; border-bottom:1px solid #f5f7fa; font-size:12px; }
.review-row span { color:#6b7a8f; }
.review-row strong { color:#1a2332; font-weight:600; }
.review-row code { font-family:monospace; font-size:11px; background:#edf0f4; padding:2px 5px; border-radius:3px; color:#1a2332; max-width:200px; overflow:hidden; text-overflow:ellipsis; }
.docker-hint { background:#f0f8ff; border:1px solid #b3dff0; border-radius:4px; padding:14px 16px; }
.docker-hint-title { display:flex; align-items:center; gap:8px; font-size:12px; font-weight:600; color:#0376a0; margin-bottom:8px; }
.docker-hint-title svg { width:16px; height:16px; }
.code-block { background:#1b2a38; color:#e2e8f0; font-family:monospace; font-size:12px; padding:10px 14px; border-radius:4px; margin:0 0 8px; white-space:pre; overflow-x:auto; }
.hint-sub { font-size:11px; color:#6b7a8f; margin:0; }
.spinner-circle { width:16px; height:16px; border:2px solid rgba(255,255,255,0.3); border-top-color:#fff; border-radius:50%; animation:spin 0.7s linear infinite; }
.spinner-circle.sm { width:14px; height:14px; }
@keyframes spin { to { transform:rotate(360deg); } }
.modal-enter-active, .modal-leave-active { transition:opacity 0.15s; }
.modal-enter-from, .modal-leave-to { opacity:0; }
</style>
