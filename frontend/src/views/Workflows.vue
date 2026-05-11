<template>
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
        <button :class="['tab-btn', activeTab === 'builtin' && 'active']" @click="activeTab = 'builtin'; loadBuiltins()">
          <svg viewBox="0 0 16 16" fill="none" style="width:13px;height:13px;margin-right:4px;vertical-align:middle"><path d="M8 1.5l1.8 3.6 4 .6-2.9 2.8.7 4L8 10.4l-3.6 1.9.7-4L2.2 5.7l4-.6z" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/></svg>
          Built-in
        </button>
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

      <!-- Built-in Workflows Tab -->
      <div v-if="activeTab === 'builtin'" class="content-card">
        <div class="builtin-header">
          <div>
            <div class="builtin-title">Integrated Workflows</div>
            <div class="builtin-sub">Pre-built workflows that integrate directly with your connected adapters. No scripting required.</div>
          </div>
        </div>

        <!-- VMware: Deploy VMs from Template -->
        <div class="builtin-card">
          <div class="builtin-card-head">
            <div class="builtin-icon builtin-icon-vmware">
              <svg viewBox="0 0 20 20" fill="none"><rect x="2" y="4" width="16" height="12" rx="1.5" stroke="currentColor" stroke-width="1.5"/><path d="M7 10h6M10 7v6" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg>
            </div>
            <div>
              <div class="builtin-name">Deploy VMs from Template</div>
              <div class="builtin-desc">Clone one or more VMs from a vCenter template. Select template, count, datastore, and resource pool.</div>
            </div>
            <button class="btn btn-primary btn-sm builtin-run-btn" @click="openDeploy">Run Workflow</button>
          </div>
          <div class="builtin-meta">
            <span class="meta-chip">VMware vCenter</span>
            <span class="meta-chip">Compute</span>
            <span class="meta-chip">Day-2</span>
          </div>
        </div>

        <div v-if="!vmwareAdapters.length" class="builtin-no-adapters">
          <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="#f5a623" stroke-width="1.2"/><path d="M8 5v4M8 11.5v.5" stroke="#f5a623" stroke-width="1.2" stroke-linecap="round"/></svg>
          No VMware adapters active. Register and connect a VMware vCenter adapter to use built-in workflows.
        </div>
      </div>

      <!-- Deploy VMs Modal -->
      <Teleport to="body">
        <div v-if="showDeploy" class="modal-backdrop" @click.self="showDeploy = false">
          <div class="modal-lg">
            <div class="modal-head">
              <span class="modal-title">Deploy VMs from Template</span>
              <button class="modal-x" @click="showDeploy = false">&#x2715;</button>
            </div>
            <div class="modal-body">

              <!-- Step 1: Adapter selection -->
              <div class="deploy-section">
                <div class="deploy-section-title">1. vCenter Source</div>
                <div class="field">
                  <label class="field-label">VMware Adapter</label>
                  <select v-model="deploy.adapterId" class="field-select" @change="onAdapterChange">
                    <option value="">— Select adapter —</option>
                    <option v-for="a in vmwareAdapters" :key="a.id" :value="a.id">{{ a.name }}</option>
                  </select>
                </div>
              </div>

              <!-- Step 2: Template -->
              <div class="deploy-section" v-if="deploy.adapterId">
                <div class="deploy-section-title">2. VM Template</div>
                <div v-if="deploy.loadingTemplates" class="loading-inline">
                  <div class="spinner-sm"></div> Loading templates from vCenter…
                </div>
                <div v-else-if="!deploy.templates.length" class="warn-inline">No templates found in this vCenter.</div>
                <div v-else class="template-grid">
                  <div
                    v-for="t in deploy.templates"
                    :key="t.moref"
                    :class="['template-card', deploy.templateMoref === t.moref && 'template-selected']"
                    @click="deploy.templateMoref = t.moref; deploy.templateName = t.name"
                  >
                    <div class="template-name">{{ t.name }}</div>
                    <div class="template-meta">{{ t.guest_os }}</div>
                    <div class="template-meta">{{ t.cpu_count }} vCPU · {{ (t.memory_mb / 1024).toFixed(0) }} GB RAM</div>
                  </div>
                </div>
              </div>

              <!-- Step 3: Deploy config -->
              <div class="deploy-section" v-if="deploy.templateMoref">
                <div class="deploy-section-title">3. Deployment Configuration</div>
                <div class="deploy-grid">
                  <div class="field span-2">
                    <label class="field-label">VM Name Prefix</label>
                    <input v-model="deploy.namePrefix" class="field-input" placeholder="e.g. web-prod" />
                    <div class="field-hint">VMs will be named: {{ deploy.namePrefix }}-1, {{ deploy.namePrefix }}-2, …</div>
                  </div>
                  <div class="field">
                    <label class="field-label">Count</label>
                    <div class="count-row">
                      <button class="count-btn" @click="deploy.count = Math.max(1, deploy.count - 1)">−</button>
                      <input v-model.number="deploy.count" type="number" min="1" max="20" class="field-input count-input" />
                      <button class="count-btn" @click="deploy.count = Math.min(20, deploy.count + 1)">+</button>
                    </div>
                    <div class="field-hint">Max 20 per run</div>
                  </div>
                  <div class="field">
                    <label class="field-label">Power On after deploy</label>
                    <label class="toggle-label">
                      <input v-model="deploy.powerOn" type="checkbox" class="form-check" />
                      Power on VMs automatically
                    </label>
                  </div>
                  <div class="field span-2">
                    <label class="field-label">Datastore</label>
                    <select v-model="deploy.datastoreMoref" class="field-select">
                      <option value="">— Same as template —</option>
                      <option v-for="ds in deploy.datastores" :key="ds.moref" :value="ds.moref">
                        {{ ds.name }} ({{ ds.free_gb }} GB free)
                      </option>
                    </select>
                  </div>
                  <div class="field span-2">
                    <label class="field-label">Resource Pool</label>
                    <select v-model="deploy.resourcePoolMoref" class="field-select">
                      <option value="">— Default resource pool —</option>
                      <option v-for="rp in deploy.resourcePools" :key="rp.moref" :value="rp.moref">
                        {{ rp.parent ? rp.parent + ' / ' : '' }}{{ rp.name }}
                      </option>
                    </select>
                  </div>
                </div>
              </div>

              <!-- Summary -->
              <div v-if="deploy.templateMoref && deploy.namePrefix" class="deploy-summary">
                <div class="summary-title">Summary</div>
                <div class="summary-row">Will deploy <strong>{{ deploy.count }}</strong> VM{{ deploy.count > 1 ? 's' : '' }} from template <strong>{{ deploy.templateName }}</strong></div>
                <div class="summary-row">Names: <span class="mono-sm">{{ previewNames }}</span></div>
                <div class="summary-row" v-if="deploy.powerOn">VMs will be powered on after deployment</div>
              </div>

              <div v-if="deployError" class="form-err">{{ deployError }}</div>
            </div>
            <div class="modal-foot">
              <button class="btn btn-secondary" @click="showDeploy = false">Cancel</button>
              <button class="btn btn-primary" :disabled="!canDeploy || deploying" @click="runDeploy">
                <span v-if="deploying" class="spinner-sm spinner-white"></span>
                {{ deploying ? `Deploying ${deployProgress}…` : `Deploy ${deploy.count} VM${deploy.count > 1 ? 's' : ''}` }}
              </button>
            </div>
          </div>
        </div>
      </Teleport>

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
      <div v-if="activeTab === 'executions'" class="exec-pane">
        <!-- Left: execution list -->
        <div class="exec-list">
          <div class="exec-list-toolbar">
            <span class="exec-list-title">Recent Executions</span>
            <button class="btn btn-sm btn-secondary" @click="loadExecutions">
              <svg viewBox="0 0 16 16" fill="none" style="width:12px;height:12px;margin-right:4px"><path d="M3 8a5 5 0 1 0 5-5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/><path d="M3 4v4h4" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/></svg>
              Refresh
            </button>
          </div>
          <div v-if="loadingExecs" class="empty-state"><div class="spinner"></div></div>
          <div v-else-if="executions.length === 0" class="empty-state"><p class="empty-text">No executions yet</p></div>
          <div v-else class="exec-rows">
            <div
              v-for="e in executions" :key="e.id"
              :class="['exec-row', selectedExec?.id === e.id && 'exec-row-active']"
              @click="selectExec(e)"
            >
              <div class="exec-row-top">
                <span :class="execStatusBadge(e.status)" style="margin-right:6px">{{ e.status }}</span>
                <span v-if="e._source === 'operation'" class="exec-row-source-chip">op</span>
                <span v-else class="exec-row-source-chip wf-chip">wf</span>
                <span class="exec-row-time text-muted">{{ formatDate(e.started_at) }}</span>
              </div>
              <div class="exec-row-label">{{ e._label || e.workflow_id.slice(0, 16) }}</div>
              <div class="exec-row-dur text-muted">{{ calcDuration(e) }}</div>
            </div>
          </div>
        </div>

        <!-- Right: log panel -->
        <div class="exec-log-pane">
          <div v-if="!selectedExec" class="empty-state">
            <svg viewBox="0 0 48 48" fill="none" class="empty-icon"><rect x="8" y="8" width="32" height="32" rx="2" stroke="#9ba8b8" stroke-width="1.5"/><path d="M16 18h16M16 24h12M16 30h8" stroke="#9ba8b8" stroke-width="1.5" stroke-linecap="round"/></svg>
            <p class="empty-text">Select an execution</p>
            <p class="empty-sub">Click any execution on the left to view its task log</p>
          </div>
          <template v-else>
            <div class="log-header">
              <div class="log-header-left">
                <span :class="execStatusBadge(selectedExec.status)">{{ selectedExec.status }}</span>
                <span class="log-id mono">{{ selectedExec.id }}</span>
              </div>
              <div class="log-header-right">
                <span class="text-muted">{{ formatDate(selectedExec.started_at) }}</span>
                <span class="text-muted">·</span>
                <span class="text-muted">{{ calcDuration(selectedExec) }}</span>
                <button v-if="selectedExec.status === 'running'" class="btn btn-sm btn-secondary" @click="startLogPolling">
                  <span class="spinner-sm"></span> Live
                </button>
              </div>
            </div>
            <div v-if="selectedExec.error" class="log-error">
              <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" stroke="currentColor" stroke-width="1.2"/><path d="M8 5v4M8 11.5v.5" stroke="currentColor" stroke-width="1.2" stroke-linecap="round"/></svg>
              {{ selectedExec.error }}
            </div>
            <div class="log-body" ref="logBodyEl">
              <div v-if="!selectedExec.results?.length && !logLines.length" class="log-empty">No task output available</div>

              <!-- Step results (orchestration workflows) -->
              <template v-if="selectedExec.results?.length">
                <div v-for="(r, i) in selectedExec.results" :key="i" class="log-step">
                  <div class="log-step-head">
                    <span class="log-step-num">Step {{ i + 1 }}</span>
                    <span :class="execStatusBadge(r.status)">{{ r.status }}</span>
                    <span v-if="r.duration_ms" class="text-muted" style="font-size:11px">{{ r.duration_ms }}ms</span>
                  </div>
                  <pre v-if="r.result?.output" class="log-output">{{ r.result.output }}</pre>
                  <div v-if="r.error" class="log-step-error">{{ r.error }}</div>
                </div>
              </template>

              <!-- Operation log lines (built-in deploy workflow) -->
              <template v-if="logLines.length">
                <div v-for="(line, i) in logLines" :key="i" class="log-line" :class="`log-${line.level}`">
                  <span class="log-time">{{ line.time }}</span>
                  <span class="log-level-badge" :class="`lvl-${line.level}`">{{ line.level.toUpperCase() }}</span>
                  <span class="log-msg">{{ line.msg }}</span>
                </div>
              </template>
            </div>
          </template>
        </div>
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
import { ref, reactive, computed, onMounted } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import axios from 'axios'
import { useAuthStore } from '@/stores/auth'

const authStore = useAuthStore()

interface Script { id: string; name: string; language: string; description: string; content: string; size: number; created_at: string; updated_at: string }
interface Workflow { id: string; name: string; description?: string; trigger_type: string; trigger_config: Record<string, any>; steps: any[]; enabled: boolean; created_at: string; updated_at: string }
interface Execution {
  id: string
  workflow_id: string
  status: string
  started_at: string
  completed_at?: string
  results: any[]
  error?: string
  // operation-sourced fields
  _source?: 'workflow' | 'operation'
  _label?: string
  _type?: string
}

const activeTab = ref<'builtin' | 'scripts' | 'workflows' | 'executions'>('builtin')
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
  try {
    const [wfExecs, ops] = await Promise.allSettled([
      axios.get('/api/v1/executions'),
      axios.get('/api/v1/operations?limit=50'),
    ])

    const wfList: Execution[] = wfExecs.status === 'fulfilled'
      ? (wfExecs.value.data || []).map((e: any) => ({ ...e, _source: 'workflow', _label: 'Workflow' }))
      : []

    const opList: Execution[] = ops.status === 'fulfilled'
      ? (ops.value.data || []).map((op: any) => ({
          id: op.id,
          workflow_id: op.target_adapter_id || '',
          status: op.status === 'completed' ? 'completed' : op.status === 'failed' ? 'failed' : op.status === 'running' ? 'running' : 'pending',
          started_at: op.created_at,
          completed_at: op.completed_at,
          results: op.result ? [{ status: op.status, result: { output: JSON.stringify(op.result, null, 2) }, error: op.error_message }] : [],
          error: op.error_message,
          _source: 'operation',
          _label: op.type,
          _type: op.type,
          _params: op.parameters,
        }))
      : []

    // Merge and sort by started_at descending
    const all = [...wfList, ...opList].sort(
      (a, b) => new Date(b.started_at).getTime() - new Date(a.started_at).getTime()
    )
    executions.value = all
  } catch { }
  finally { loadingExecs.value = false }
}

onMounted(() => { loadScripts(); loadWorkflows(); loadBuiltins() })

// ── Built-in Workflows ────────────────────────────────────────────────────────

interface AdapterRow { id: string; name: string; type: string; state: string }
interface TemplateRow { moref: string; name: string; guest_os: string; cpu_count: number; memory_mb: number }
interface DSRow { moref: string; name: string; free_gb: number; capacity_gb: number }
interface RPRow { moref: string; name: string; parent: string }

const vmwareAdapters = ref<AdapterRow[]>([])

async function loadBuiltins() {
  try {
    const adapters = (await axios.get('/api/v1/adapters')).data
    vmwareAdapters.value = adapters.filter((a: AdapterRow) => a.type === 'vmware' && a.state === 'active')
  } catch { vmwareAdapters.value = [] }
}

// Deploy modal state
const showDeploy = ref(false)
const deploying = ref(false)
const deployProgress = ref('')
const deployError = ref('')

const deploy = reactive({
  adapterId: '',
  templateMoref: '',
  templateName: '',
  namePrefix: '',
  count: 1,
  powerOn: true,
  datastoreMoref: '',
  resourcePoolMoref: '',
  loadingTemplates: false,
  templates: [] as TemplateRow[],
  datastores: [] as DSRow[],
  resourcePools: [] as RPRow[],
})

const previewNames = computed(() => {
  const names = Array.from({ length: Math.min(deploy.count, 3) }, (_, i) => `${deploy.namePrefix}-${i + 1}`)
  return deploy.count > 3 ? names.join(', ') + ` … -${deploy.count}` : names.join(', ')
})

const canDeploy = computed(() =>
  deploy.adapterId && deploy.templateMoref && deploy.namePrefix.trim() && deploy.count >= 1 && deploy.count <= 20
)

async function openDeploy() {
  Object.assign(deploy, {
    adapterId: vmwareAdapters.value[0]?.id || '',
    templateMoref: '', templateName: '', namePrefix: '', count: 1, powerOn: true,
    datastoreMoref: '', resourcePoolMoref: '', templates: [], datastores: [], resourcePools: [],
  })
  deployError.value = ''
  showDeploy.value = true
  if (deploy.adapterId) await onAdapterChange()
}

async function onAdapterChange() {
  if (!deploy.adapterId) return
  deploy.loadingTemplates = true
  deploy.templates = []
  deploy.templateMoref = ''
  deploy.templateName = ''
  deploy.datastores = []
  deploy.resourcePools = []
  try {
    const [tpl, ds, rp] = await Promise.all([
      axios.get(`/api/v1/inventory/adapters/${deploy.adapterId}/templates`),
      axios.get(`/api/v1/inventory/adapters/${deploy.adapterId}/datastores`),
      axios.get(`/api/v1/inventory/adapters/${deploy.adapterId}/resource-pools`),
    ])
    deploy.templates = tpl.data
    deploy.datastores = ds.data
    deploy.resourcePools = rp.data.filter((rp: RPRow) => rp.name !== 'Resources')
  } catch (e: any) {
    deployError.value = e.response?.data?.detail || 'Failed to load vCenter data'
  } finally { deploy.loadingTemplates = false }
}

async function runDeploy() {
  if (!canDeploy.value) return
  deploying.value = true
  deployError.value = ''
  const results: string[] = []
  const authStore = useAuthStore()

  for (let i = 1; i <= deploy.count; i++) {
    const vmName = `${deploy.namePrefix}-${i}`
    deployProgress.value = `${i}/${deploy.count} (${vmName})`
    try {
      await axios.post('/api/v1/operations', {
        type: 'vm.deploy_from_template',
        target_entity_id: '00000000-0000-0000-0000-000000000000',  // placeholder — adapter uses template_moref from params
        target_adapter_id: deploy.adapterId,
        parameters: {
          template_moref: deploy.templateMoref,
          vm_name: vmName,
          datastore_moref: deploy.datastoreMoref || null,
          resource_pool_moref: deploy.resourcePoolMoref || null,
          power_on: deploy.powerOn,
        },
        requested_by: authStore.userId || '00000000-0000-0000-0000-000000000000',
        idempotency_key: `deploy-${deploy.templateMoref}-${vmName}-${Date.now()}`,
      })
      results.push(vmName)
    } catch (e: any) {
      deployError.value = `Failed on ${vmName}: ${e.response?.data?.detail || e.message}`
      break
    }
  }
  deploying.value = false
  if (!deployError.value) {
    showDeploy.value = false
    activeTab.value = 'executions'
    await loadExecutions()
  }
}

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

// ── Execution log panel ───────────────────────────────────────────────────────

interface LogLine { time: string; level: 'info' | 'warn' | 'error' | 'success'; msg: string }

const selectedExec = ref<Execution | null>(null)
const logLines = ref<LogLine[]>([])
const logBodyEl = ref<HTMLElement | null>(null)
let logPollTimer: ReturnType<typeof setInterval> | null = null

async function selectExec(e: Execution) {
  selectedExec.value = e
  logLines.value = []
  if (logPollTimer) { clearInterval(logPollTimer); logPollTimer = null }

  if (e._source === 'operation') {
    buildOpLogLines(e)
    return
  }
  await refreshExecDetail(e.id)
  if (selectedExec.value?.status === 'running') {
    logPollTimer = setInterval(() => refreshExecDetail(e.id), 3000)
  }
}

function buildOpLogLines(e: Execution) {
  const lines: LogLine[] = []
  const ts = (iso?: string) => iso ? new Date(iso).toLocaleTimeString() : '—'

  lines.push({ time: ts(e.started_at), level: 'info', msg: `▶ ${e._type || e._label}` })
  lines.push({ time: ts(e.started_at), level: 'info', msg: `  ID: ${e.id}` })

  // Show operation parameters
  const params = (e as any)._params
  if (params && typeof params === 'object') {
    for (const [k, v] of Object.entries(params)) {
      if (v !== null && v !== undefined && v !== '') {
        lines.push({ time: ts(e.started_at), level: 'info', msg: `  ${k}: ${v}` })
      }
    }
  }

  lines.push({ time: ts(e.started_at), level: 'info', msg: 'Dispatched to adapter…' })

  if (e.status === 'completed') {
    lines.push({ time: ts(e.completed_at), level: 'success', msg: '✓ Operation completed' })
    if (e.results?.[0]?.result?.output) {
      const out = e.results[0].result.output
      const parsed = (() => { try { return JSON.parse(out) } catch { return null } })()
      if (parsed && typeof parsed === 'object') {
        for (const [k, v] of Object.entries(parsed)) {
          lines.push({ time: ts(e.completed_at), level: 'info', msg: `  ${k}: ${v}` })
        }
      } else {
        lines.push({ time: ts(e.completed_at), level: 'info', msg: String(out) })
      }
    }
  } else if (e.status === 'failed') {
    const errMsg = e.error || 'Operation failed'
    // Strip boilerplate HTTP error suffix for readability
    const cleaned = errMsg
      .replace(/\nFor more information check:.*$/s, '')
      .replace(/Server error '5\d\d [^']+' for url '[^']+'\n?/g, '')
      .trim()
    lines.push({ time: ts(e.completed_at || e.started_at), level: 'error', msg: `✗ ${cleaned}` })
  } else if (e.status === 'pending') {
    lines.push({ time: ts(e.started_at), level: 'warn', msg: 'Pending — waiting for adapter to pick up' })
  } else {
    lines.push({ time: ts(e.started_at), level: 'info', msg: `Status: ${e.status}` })
  }
  logLines.value = lines
}

async function refreshExecDetail(execId: string) {
  try {
    const data = (await axios.get(`/api/v1/workflows/executions/${execId}`)).data
    if (selectedExec.value?.id === execId) {
      selectedExec.value = { ...data, _source: 'workflow', _label: 'Workflow' }
      const lines: LogLine[] = []
      const ts = (iso: string) => new Date(iso).toLocaleTimeString()
      lines.push({ time: ts(data.started_at), level: 'info', msg: `Execution started (${data.id.slice(0,8)})` })
      for (const r of (data.results || [])) {
        const stepNum = data.results.indexOf(r) + 1
        lines.push({ time: ts(data.started_at), level: 'info', msg: `Step ${stepNum}: starting` })
        if (r.result?.output) {
          for (const line of String(r.result.output).split('\n').filter(Boolean)) {
            lines.push({ time: ts(data.started_at), level: 'info', msg: line })
          }
        }
        if (r.error) lines.push({ time: ts(data.started_at), level: 'error', msg: `Step ${stepNum} error: ${r.error}` })
        lines.push({ time: ts(data.started_at), level: r.status === 'completed' ? 'success' : 'error', msg: `Step ${stepNum}: ${r.status}` })
      }
      if (data.status === 'completed') lines.push({ time: ts(data.completed_at || data.started_at), level: 'success', msg: '✓ Execution completed' })
      if (data.status === 'failed') lines.push({ time: ts(data.completed_at || data.started_at), level: 'error', msg: '✗ Execution failed' })
      logLines.value = lines
      if (data.status !== 'running' && logPollTimer) { clearInterval(logPollTimer); logPollTimer = null }
    }
  } catch { }
}

function startLogPolling() {
  if (selectedExec.value && !logPollTimer) {
    logPollTimer = setInterval(() => refreshExecDetail(selectedExec.value!.id), 3000)
  }
}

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

/* Built-in workflows */
.builtin-header { padding: 16px 20px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; }
.builtin-title { font-size: 14px; font-weight: 600; color: var(--color-text); }
.builtin-sub { font-size: 12px; color: var(--color-text-muted); margin-top: 2px; }
.builtin-card { margin: 16px 20px; background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; padding: 16px; }
.builtin-card-head { display: flex; align-items: flex-start; gap: 14px; }
.builtin-icon { width: 40px; height: 40px; border-radius: 8px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.builtin-icon svg { width: 20px; height: 20px; }
.builtin-icon-vmware { background: #e6f5fb; color: #049fd4; border: 1px solid #b8e4f5; }
.builtin-name { font-size: 14px; font-weight: 600; color: var(--color-text); margin-bottom: 4px; }
.builtin-desc { font-size: 12px; color: var(--color-text-muted); line-height: 1.5; max-width: 480px; }
.builtin-run-btn { margin-left: auto; flex-shrink: 0; }
.builtin-meta { display: flex; gap: 6px; margin-top: 10px; padding-top: 10px; border-top: 1px solid #f0f2f5; }
.meta-chip { background: #f0f2f5; color: #6b7a8f; font-size: 11px; padding: 2px 8px; border-radius: 10px; font-weight: 500; }
.builtin-no-adapters { display: flex; align-items: center; gap: 8px; margin: 12px 20px; padding: 10px 14px; background: #fef8ee; border: 1px solid #fcd3a0; border-radius: 5px; font-size: 13px; color: #92400e; }
.builtin-no-adapters svg { width: 16px; height: 16px; flex-shrink: 0; }

/* Deploy modal */
.modal-lg { background: #fff; border-radius: 6px; box-shadow: 0 8px 32px rgba(0,0,0,0.18); width: 680px; max-width: 96vw; max-height: 90vh; display: flex; flex-direction: column; }
.modal-head { display: flex; align-items: center; justify-content: space-between; padding: 16px 20px; border-bottom: 1px solid var(--color-border); }
.modal-title { font-size: 15px; font-weight: 700; color: var(--color-text); }
.modal-x { background: none; border: none; font-size: 15px; color: var(--color-text-muted); cursor: pointer; padding: 2px 6px; border-radius: 3px; }
.modal-x:hover { background: #f0f2f5; }
.modal-body { padding: 0; overflow-y: auto; flex: 1; }
.modal-foot { padding: 14px 20px; border-top: 1px solid var(--color-border); display: flex; justify-content: flex-end; gap: 8px; }

.deploy-section { padding: 16px 20px; border-bottom: 1px solid #f0f2f5; }
.deploy-section:last-child { border-bottom: none; }
.deploy-section-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; color: var(--color-text-muted); margin-bottom: 12px; }
.deploy-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.span-2 { grid-column: span 2; }
.field { display: flex; flex-direction: column; gap: 5px; }
.field-label { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.04em; color: var(--color-text-muted); }
.field-input { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; box-sizing: border-box; width: 100%; }
.field-input:focus { outline: none; border-color: var(--color-blue); }
.field-select { padding: 7px 10px; font-size: 13px; border: 1px solid var(--color-border); border-radius: 4px; color: var(--color-text); background: #fff; width: 100%; }
.field-hint { font-size: 11px; color: var(--color-text-muted); }

.template-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
.template-card { border: 1px solid var(--color-border); border-radius: 5px; padding: 12px; cursor: pointer; transition: all 0.12s; }
.template-card:hover { border-color: var(--color-blue); background: #f0f8fd; }
.template-selected { border-color: var(--color-blue) !important; background: #e6f5fb !important; box-shadow: 0 0 0 2px rgba(4,159,212,0.2); }
.template-name { font-size: 13px; font-weight: 600; color: var(--color-text); margin-bottom: 4px; }
.template-meta { font-size: 11px; color: var(--color-text-muted); }

.count-row { display: flex; align-items: center; gap: 6px; }
.count-btn { width: 28px; height: 28px; border: 1px solid var(--color-border); border-radius: 4px; background: #fff; cursor: pointer; font-size: 16px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.count-btn:hover { background: #f5f7fa; }
.count-input { width: 60px; text-align: center; }
.toggle-label { display: flex; align-items: center; gap: 8px; font-size: 13px; cursor: pointer; padding: 8px 0; }
.form-check { width: 14px; height: 14px; accent-color: var(--color-blue); }

.deploy-summary { margin: 0 20px 16px; padding: 12px 16px; background: #f0f8fd; border: 1px solid #b8e4f5; border-radius: 5px; }
.summary-title { font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; color: #0369a1; margin-bottom: 8px; }
.summary-row { font-size: 13px; color: var(--color-text); margin-bottom: 4px; }
.summary-row:last-child { margin-bottom: 0; }

.loading-inline { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--color-text-muted); padding: 8px 0; }
.warn-inline { font-size: 13px; color: #92400e; padding: 8px 0; }
.form-err { margin: 0 20px 12px; padding: 9px 12px; background: #fff5f5; border: 1px solid #fcd3d1; border-radius: 4px; font-size: 13px; color: #e2231a; }
.spinner-sm { width: 14px; height: 14px; border: 2px solid rgba(0,0,0,0.15); border-top-color: var(--color-blue); border-radius: 50%; animation: spin 0.7s linear infinite; display: inline-block; }
.spinner-white { border-color: rgba(255,255,255,0.3); border-top-color: #fff; }

/* Executions split pane */
.exec-pane { display: flex; flex: 1; min-height: 0; margin: 16px 28px; background: var(--color-surface); border: 1px solid var(--color-border); border-radius: 6px; overflow: hidden; }
.exec-list { width: 280px; flex-shrink: 0; border-right: 1px solid var(--color-border); display: flex; flex-direction: column; overflow: hidden; }
.exec-list-toolbar { display: flex; align-items: center; justify-content: space-between; padding: 10px 12px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; }
.exec-list-title { font-size: 12px; font-weight: 700; color: var(--color-text-muted); text-transform: uppercase; letter-spacing: 0.05em; }
.exec-rows { flex: 1; overflow-y: auto; }
.exec-row { padding: 10px 12px; border-bottom: 1px solid #f0f2f5; cursor: pointer; }
.exec-row:hover { background: #f5f7fa; }
.exec-row-active { background: #e6f5fb !important; border-left: 3px solid var(--color-blue); }
.exec-row-top { display: flex; align-items: center; gap: 6px; margin-bottom: 3px; }
.exec-row-id { font-size: 11px; color: var(--color-text-muted); flex: 1; }
.exec-row-time { font-size: 11px; color: var(--color-text-muted); }
.exec-row-wf { font-size: 11px; }
.exec-row-label { font-size: 12px; font-weight: 500; color: var(--color-text); margin-bottom: 2px; word-break: break-word; }
.exec-row-dur { font-size: 11px; }
.exec-row-source-chip { display: inline-block; padding: 1px 5px; border-radius: 3px; font-size: 10px; font-weight: 700; background: #f0f2f5; color: #6b7a8f; margin-right: 4px; }
.wf-chip { background: #e6f5fb; color: #0369a1; }

/* Log pane */
.exec-log-pane { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.log-header { display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; border-bottom: 1px solid var(--color-border); background: #f8f9fb; }
.log-header-left { display: flex; align-items: center; gap: 10px; }
.log-header-right { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.log-id { font-size: 11px; color: var(--color-text-muted); }
.log-error { margin: 8px 16px; padding: 8px 12px; background: #fff5f5; border: 1px solid #fcd3d1; border-radius: 4px; font-size: 13px; color: #e2231a; }
.log-body { flex: 1; overflow-y: auto; padding: 8px 0; background: #0d1117; font-family: 'Consolas', monospace; font-size: 12px; }
.log-empty { padding: 20px 16px; color: #6e7681; font-size: 12px; }
.log-line { display: flex; align-items: flex-start; gap: 8px; padding: 2px 12px; line-height: 1.5; }
.log-line:hover { background: rgba(255,255,255,0.04); }
.log-time { color: #484f58; flex-shrink: 0; font-size: 11px; padding-top: 1px; }
.log-level-badge { font-size: 10px; font-weight: 700; padding: 1px 5px; border-radius: 3px; flex-shrink: 0; }
.lvl-info .log-level-badge, .log-line.log-info .log-level-badge { background: #1f6feb20; color: #58a6ff; }
.lvl-warn .log-level-badge, .log-line.log-warn .log-level-badge { background: #b3892020; color: #d29922; }
.lvl-error .log-level-badge, .log-line.log-error .log-level-badge { background: #e2231a20; color: #f85149; }
.lvl-success .log-level-badge, .log-line.log-success .log-level-badge { background: #2bb57320; color: #3fb950; }
.log-msg { color: #c9d1d9; flex: 1; word-break: break-word; }
.log-line.log-error .log-msg { color: #f85149; }
.log-line.log-success .log-msg { color: #3fb950; }
.log-line.log-warn .log-msg { color: #d29922; }

.log-step { padding: 10px 16px; border-bottom: 1px solid #1c2128; }
.log-step-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.log-step-num { font-size: 11px; font-weight: 700; color: #58a6ff; }
.log-output { background: #161b22; color: #c9d1d9; font-size: 11px; padding: 8px 10px; border-radius: 4px; margin: 0; overflow-x: auto; white-space: pre-wrap; max-height: 300px; overflow-y: auto; }
.log-step-error { color: #f85149; font-size: 12px; padding: 4px 0; }
</style>
