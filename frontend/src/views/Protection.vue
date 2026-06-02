<template>
  <AppLayout>
    <div class="protection-page">

      <!-- Header -->
      <div class="page-header">
        <div>
          <h1 class="page-title">Data Protection</h1>
          <p class="page-sub">Last refreshed {{ lastRefreshed }}</p>
        </div>
        <div class="header-actions">
          <span v-if="loading" class="loading-hint">Refreshing…</span>
          <button class="btn btn-secondary" @click="loadAll">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M13.5 8A5.5 5.5 0 112 8M13.5 3v3h-3" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
            Refresh
          </button>
          <router-link to="/backup" class="btn btn-secondary">
            <svg viewBox="0 0 16 16" fill="none" class="btn-icon"><path d="M8 3v6M5 7l3 3 3-3M3 11v2.5h10V11" stroke="currentColor" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
            All Jobs
          </router-link>
        </div>
      </div>

      <!-- Stat cards -->
      <div class="stats-grid">
        <div class="stat-card card">
          <div class="stat-icon-wrap" style="background:var(--color-info-bg)">
            <svg viewBox="0 0 20 20" fill="none"><path d="M10 2l7 3v5c0 4-3 7-7 8-4-1-7-4-7-8V5l7-3z" stroke="var(--color-info)" stroke-width="1.5" stroke-linejoin="round"/></svg>
          </div>
          <div class="stat-body">
            <div class="stat-value">{{ totalJobs }}</div>
            <div class="stat-label">Total Jobs</div>
          </div>
        </div>
        <div class="stat-card card">
          <div class="stat-icon-wrap" style="background:var(--color-success-bg)">
            <svg viewBox="0 0 20 20" fill="none"><path d="M5 10l4 4 6-6" stroke="var(--color-success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
          </div>
          <div class="stat-body">
            <div class="stat-value" style="color:var(--color-success)">{{ healthyJobs }}</div>
            <div class="stat-label">Healthy</div>
          </div>
        </div>
        <div class="stat-card card">
          <div class="stat-icon-wrap" style="background:var(--color-warning-bg)">
            <svg viewBox="0 0 20 20" fill="none"><path d="M10 3L17 16H3L10 3z" stroke="var(--color-warning)" stroke-width="1.5" stroke-linejoin="round"/><path d="M10 8v4M10 13.5v.5" stroke="var(--color-warning)" stroke-width="1.5" stroke-linecap="round"/></svg>
          </div>
          <div class="stat-body">
            <div class="stat-value" style="color:var(--color-warning)">{{ warningJobs }}</div>
            <div class="stat-label">Warning</div>
          </div>
        </div>
        <div class="stat-card card">
          <div class="stat-icon-wrap" style="background:var(--color-danger-bg)">
            <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="7" stroke="var(--color-danger)" stroke-width="1.5"/><path d="M10 7v4M10 12.5v.5" stroke="var(--color-danger)" stroke-width="1.5" stroke-linecap="round"/></svg>
          </div>
          <div class="stat-body">
            <div class="stat-value" style="color:var(--color-danger)">{{ failedJobs }}</div>
            <div class="stat-label">Failed</div>
          </div>
        </div>
        <div class="stat-card card">
          <div class="stat-icon-wrap" style="background:#f0f4ff">
            <svg viewBox="0 0 20 20" fill="none"><circle cx="10" cy="10" r="3" stroke="#4f6ef5" stroke-width="1.5"/><path d="M10 3v2M10 15v2M3 10h2M15 10h2" stroke="#4f6ef5" stroke-width="1.5" stroke-linecap="round"/></svg>
          </div>
          <div class="stat-body">
            <div class="stat-value" style="color:#4f6ef5">{{ runningJobs }}</div>
            <div class="stat-label">Running Now</div>
          </div>
        </div>
        <div class="stat-card card">
          <div class="stat-icon-wrap" style="background:var(--color-surface-2)">
            <svg viewBox="0 0 20 20" fill="none"><rect x="3" y="5" width="14" height="10" rx="1.5" stroke="var(--color-text-muted)" stroke-width="1.5"/><path d="M7 5V3.5M13 5V3.5M3 9h14" stroke="var(--color-text-muted)" stroke-width="1.5" stroke-linecap="round"/></svg>
          </div>
          <div class="stat-body">
            <div class="stat-value">{{ totalRestorePoints }}</div>
            <div class="stat-label">Restore Points</div>
          </div>
        </div>
      </div>

      <!-- Middle row: coverage + adapter health -->
      <div class="mid-row">

        <!-- Coverage card -->
        <div class="card coverage-card">
          <div class="section-title">Protection Coverage</div>
          <div class="coverage-body">
            <div class="coverage-gauge-wrap">
              <svg class="gauge-svg" viewBox="0 0 120 70">
                <path d="M10 65 A50 50 0 0 1 110 65" fill="none" stroke="var(--color-border)" stroke-width="10" stroke-linecap="round"/>
                <path d="M10 65 A50 50 0 0 1 110 65" fill="none"
                  :stroke="coverageColor"
                  stroke-width="10"
                  stroke-linecap="round"
                  :stroke-dasharray="coverageDash"
                  stroke-dashoffset="0"/>
                <text x="60" y="58" text-anchor="middle" font-size="18" font-weight="700" :fill="coverageColor">{{ coveragePct }}%</text>
                <text x="60" y="68" text-anchor="middle" font-size="8" fill="var(--color-text-muted)">COVERED</text>
              </svg>
            </div>
            <div class="coverage-stats">
              <div class="cov-row">
                <span class="cov-dot" style="background:var(--color-success)"></span>
                <span class="cov-label">Protected assets</span>
                <span class="cov-val">{{ totalProtectedObjects }}</span>
              </div>
              <div class="cov-row">
                <span class="cov-dot" style="background:var(--color-border)"></span>
                <span class="cov-label">Total VMs</span>
                <span class="cov-val">{{ totalVMs }}</span>
              </div>
              <div class="cov-row">
                <span class="cov-dot" style="background:var(--color-danger)"></span>
                <span class="cov-label">Potentially unprotected</span>
                <span class="cov-val" :style="unprotectedVMs > 0 ? 'color:var(--color-danger);font-weight:600' : ''">{{ unprotectedVMs }}</span>
              </div>
            </div>
          </div>
        </div>

        <!-- Adapter health -->
        <div class="card adapter-card">
          <div class="section-title">Backup Adapters</div>
          <div v-if="!backupAdapters.length" class="empty-small">No backup adapters connected</div>
          <div v-for="a in backupAdapters" :key="a.id" class="adapter-row">
            <div class="adapter-row-left">
              <span class="adapter-type-pill">{{ a.type.toUpperCase() }}</span>
              <span class="adapter-name">{{ a.name }}</span>
            </div>
            <div class="adapter-row-right">
              <div class="adapter-health-bar">
                <div class="adapter-health-fill" :style="{ width: (a.health_score * 100) + '%', background: a.health_score > 0.7 ? 'var(--color-success)' : a.health_score > 0.3 ? 'var(--color-warning)' : 'var(--color-danger)' }"></div>
              </div>
              <span class="adapter-state-badge" :class="'state-' + a.state">{{ a.state }}</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Replication section -->
      <div class="section-block">
        <div class="sm-section-title">
          <svg viewBox="0 0 20 20" fill="none"><path d="M4 10h12M13 6l4 4-4 4M7 6L3 10l4 4" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
          SnapMirror Replication
        </div>

        <div v-if="!replJobs.length" class="card repl-empty">
          <svg viewBox="0 0 24 24" fill="none"><path d="M4 12h16M12 4l8 8-8 8" stroke="var(--color-text-light)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <span>No replication relationships found. Connect a NetApp adapter to track SnapMirror replication.</span>
        </div>

        <template v-else>
          <!-- Overview stat cards -->
          <div class="sm-stats-row">
            <div class="card sm-stat">
              <div class="sm-stat-top">
                <span class="sm-stat-val">{{ replJobs.length }}</span>
                <span class="sm-stat-icon" style="background:var(--color-info-bg)">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M3 8h10M9 4l4 4-4 4M7 4L3 8l4 4" stroke="var(--color-info)" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
                </span>
              </div>
              <div class="sm-stat-label">Total Relationships</div>
            </div>
            <div class="card sm-stat">
              <div class="sm-stat-top">
                <span class="sm-stat-val" style="color:var(--color-success)">{{ replActive }}</span>
                <span class="sm-stat-icon" style="background:var(--color-success-bg)">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M3 8l3 3 7-7" stroke="var(--color-success)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/></svg>
                </span>
              </div>
              <div class="sm-stat-label">Active</div>
            </div>
            <div class="card sm-stat">
              <div class="sm-stat-top">
                <span class="sm-stat-val" :style="replBroken ? 'color:var(--color-danger)' : ''">{{ replBroken }}</span>
                <span class="sm-stat-icon" :style="replBroken ? 'background:var(--color-danger-bg)' : 'background:var(--color-surface-2)'">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M5 5l6 6M11 5l-6 6" :stroke="replBroken ? 'var(--color-danger)' : 'var(--color-text-light)'" stroke-width="1.5" stroke-linecap="round"/></svg>
                </span>
              </div>
              <div class="sm-stat-label">Broken</div>
            </div>
            <div class="card sm-stat">
              <div class="sm-stat-top">
                <span class="sm-stat-val" :style="lagCriticalCount ? 'color:var(--color-danger)' : lagWarnCount ? 'color:var(--color-warning)' : 'color:var(--color-success)'">
                  {{ lagCriticalCount + lagWarnCount === 0 ? 'OK' : lagCriticalCount + lagWarnCount }}
                </span>
                <span class="sm-stat-icon" :style="lagCriticalCount ? 'background:var(--color-danger-bg)' : lagWarnCount ? 'background:var(--color-warning-bg)' : 'background:var(--color-success-bg)'">
                  <svg viewBox="0 0 16 16" fill="none"><circle cx="8" cy="8" r="6" :stroke="lagCriticalCount ? 'var(--color-danger)' : lagWarnCount ? 'var(--color-warning)' : 'var(--color-success)'" stroke-width="1.3"/><path d="M8 5v3.5L10.5 11" :stroke="lagCriticalCount ? 'var(--color-danger)' : lagWarnCount ? 'var(--color-warning)' : 'var(--color-success)'" stroke-width="1.3" stroke-linecap="round"/></svg>
                </span>
              </div>
              <div class="sm-stat-label">High Lag (&gt;2h)</div>
            </div>
            <div class="card sm-stat">
              <div class="sm-stat-top">
                <span class="sm-stat-val" :class="lagClass(maxLagMinutes)">{{ formatLag(maxLagMinutes) }}</span>
                <span class="sm-stat-icon" style="background:var(--color-surface-2)">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M8 2v6l4 2" stroke="var(--color-text-muted)" stroke-width="1.3" stroke-linecap="round"/><circle cx="8" cy="8" r="6" stroke="var(--color-text-muted)" stroke-width="1.3"/></svg>
                </span>
              </div>
              <div class="sm-stat-label">Max Lag</div>
            </div>
            <div class="card sm-stat">
              <div class="sm-stat-top">
                <span class="sm-stat-val" :class="lagClass(avgLagMinutes)">{{ formatLag(avgLagMinutes) }}</span>
                <span class="sm-stat-icon" style="background:var(--color-surface-2)">
                  <svg viewBox="0 0 16 16" fill="none"><path d="M2 10l3-4 3 3 3-5 3 3" stroke="var(--color-text-muted)" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
                </span>
              </div>
              <div class="sm-stat-label">Avg Lag</div>
            </div>
          </div>

          <!-- Lag distribution bar -->
          <div class="card lag-dist-card">
            <div class="lag-dist-header">
              <span class="section-title" style="margin-bottom:0">Lag Distribution</span>
              <div class="lag-legend">
                <span class="lag-leg-item"><span class="lag-leg-dot" style="background:var(--color-success)"></span>&lt;30m</span>
                <span class="lag-leg-item"><span class="lag-leg-dot" style="background:var(--color-warning)"></span>30m–2h</span>
                <span class="lag-leg-item"><span class="lag-leg-dot" style="background:var(--color-danger)"></span>&gt;2h</span>
                <span class="lag-leg-item"><span class="lag-leg-dot" style="background:var(--color-text-light)"></span>No data</span>
              </div>
            </div>
            <div class="lag-dist-bar-wrap">
              <div class="lag-dist-bar">
                <div class="lag-seg" :style="{ width: lagOkPct + '%', background: 'var(--color-success)' }" :title="lagOkCount + ' relationships < 30m'"></div>
                <div class="lag-seg" :style="{ width: lagWarnPct + '%', background: 'var(--color-warning)' }" :title="lagWarnCount + ' relationships 30m–2h'"></div>
                <div class="lag-seg" :style="{ width: lagCritPct + '%', background: 'var(--color-danger)' }" :title="lagCriticalCount + ' relationships > 2h'"></div>
                <div class="lag-seg" :style="{ width: lagNoPct + '%', background: 'var(--color-border)' }" :title="lagNoDataCount + ' no lag data'"></div>
              </div>
              <div class="lag-dist-labels">
                <span v-if="lagOkCount" class="lag-dist-count ok">{{ lagOkCount }}</span>
                <span v-if="lagWarnCount" class="lag-dist-count warn">{{ lagWarnCount }}</span>
                <span v-if="lagCriticalCount" class="lag-dist-count crit">{{ lagCriticalCount }}</span>
              </div>
            </div>
          </div>

          <!-- Relationships table + unreplicated grid -->
          <div class="repl-grid">
            <!-- Relationships table -->
            <div class="card repl-table-card">
              <div class="section-title">Relationships</div>
              <table class="issues-table">
                <thead>
                  <tr>
                    <th>Source</th>
                    <th>Destination</th>
                    <th>State</th>
                    <th>Lag</th>
                    <th>Policy</th>
                    <th>Health</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="r in replJobsSorted" :key="r.id" :class="{ 'row-issue': r.status === 'error' }">
                    <td class="repl-path">{{ r.metadata?.source_volume || r.metadata?.source_path || '—' }}</td>
                    <td class="repl-path repl-path-dest">{{ r.metadata?.destination_volume || r.metadata?.destination_path || '—' }}</td>
                    <td>
                      <span class="issue-badge" :class="replStateBadge(r.metadata?.state)">
                        {{ r.metadata?.state || '—' }}
                      </span>
                    </td>
                    <td>
                      <div class="lag-cell">
                        <span class="lag-val" :class="lagClass(r.metadata?.lag_minutes)">
                          {{ formatLag(r.metadata?.lag_minutes) }}
                        </span>
                        <div class="lag-bar-mini">
                          <div class="lag-bar-fill" :style="lagBarStyle(r.metadata?.lag_minutes)"></div>
                        </div>
                      </div>
                    </td>
                    <td class="repl-policy">{{ r.metadata?.policy || '—' }}</td>
                    <td>
                      <svg v-if="r.metadata?.healthy" viewBox="0 0 14 14" fill="none" class="health-icon"><circle cx="7" cy="7" r="6" fill="var(--color-success-bg)"/><path d="M4 7l2 2 4-4" stroke="var(--color-success)" stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round"/></svg>
                      <svg v-else viewBox="0 0 14 14" fill="none" class="health-icon"><circle cx="7" cy="7" r="6" fill="var(--color-danger-bg)"/><path d="M5 5l4 4M9 5l-4 4" stroke="var(--color-danger)" stroke-width="1.3" stroke-linecap="round"/></svg>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

          <!-- Not replicated volumes -->
          <div class="card repl-unprotected-card">
            <div class="section-header-row">
              <span class="section-title">Volumes Not Replicated</span>
              <span class="count-chip" v-if="unreplicatedVolumes.length">{{ unreplicatedVolumes.length }}</span>
            </div>
            <div v-if="!unreplicatedVolumes.length" class="empty-small">
              <svg viewBox="0 0 32 32" fill="none"><circle cx="16" cy="16" r="13" stroke="var(--color-success)" stroke-width="1.5"/><path d="M10 16l4 4 8-8" stroke="var(--color-success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
              <span>All volumes are replicated</span>
            </div>
            <div v-else class="unprotected-list">
              <div v-for="v in unreplicatedVolumes" :key="v.id" class="unprotected-row">
                <svg viewBox="0 0 14 14" fill="none" class="up-icon"><circle cx="7" cy="7" r="6" stroke="var(--color-warning)" stroke-width="1.2"/><path d="M7 4v3.5M7 9v.5" stroke="var(--color-warning)" stroke-width="1.2" stroke-linecap="round"/></svg>
                <span class="up-name">{{ v.name }}</span>
                <span class="up-meta">{{ v.metadata?.svm }} · {{ v.metadata?.size_gb }} GB</span>
              </div>
            </div>
          </div>
        </div><!-- /repl-grid -->
        </template>
      </div><!-- /section-block -->

      <!-- Recent issues — own row -->
      <div class="card issues-card">
        <div class="section-header-row">
          <span class="section-title">Recent Issues</span>
          <router-link to="/backup" class="view-all-link">View all →</router-link>
        </div>
        <div v-if="!issueJobs.length" class="empty-small">
          <svg viewBox="0 0 32 32" fill="none"><circle cx="16" cy="16" r="13" stroke="var(--color-success)" stroke-width="1.5"/><path d="M10 16l4 4 8-8" stroke="var(--color-success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
          <span>All jobs healthy</span>
        </div>
        <table v-else class="issues-table">
          <thead><tr><th>Job</th><th>Source</th><th>Status</th><th>Last Run</th></tr></thead>
          <tbody>
            <tr v-for="j in issueJobs" :key="j.id">
              <td class="job-name">{{ j.name }}</td>
              <td class="job-src">{{ j.metadata?.job_type || j.type }}</td>
              <td>
                <span class="issue-badge" :class="j.status === 'error' ? 'ib-error' : 'ib-warn'">
                  {{ j.metadata?.last_run_status || j.status }}
                </span>
              </td>
              <td class="job-time">{{ formatTime(j.metadata?.last_run_time) }}</td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Protection cards — VM + NetApp side-by-side -->
      <div class="bottom-row">

        <!-- Workload protection status -->
        <div class="card unprotected-card">
          <div class="section-header-row">
            <span class="section-title">Virtual Machines Protection</span>
            <div class="prot-tabs">
              <button class="prot-tab" :class="{ active: protTab === 'all' }"        @click="protTab = 'all'">All <span class="prot-tab-count">{{ workloadProtection.length }}</span></button>
              <button class="prot-tab" :class="{ active: protTab === 'unprotected' }" @click="protTab = 'unprotected'">Unprotected <span class="prot-tab-count danger" v-if="unprotectedList.length">{{ unprotectedList.length }}</span></button>
              <button class="prot-tab" :class="{ active: protTab === 'protected' }"   @click="protTab = 'protected'">Protected <span class="prot-tab-count ok" v-if="protectedList.length">{{ protectedList.length }}</span></button>
            </div>
          </div>
          <div v-if="!visibleProtection.length" class="empty-small">
            <svg viewBox="0 0 32 32" fill="none"><path d="M16 3l11 4.5v7c0 6-4.5 10.5-11 12-6.5-1.5-11-6-11-12v-7L16 3z" stroke="var(--color-success)" stroke-width="1.5" stroke-linejoin="round"/><path d="M10 16l4 4 8-8" stroke="var(--color-success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <span>{{ protTab === 'unprotected' ? 'All VMs appear covered' : 'No VMs to show' }}</span>
          </div>
          <div v-else class="unprotected-list">
            <div v-for="w in visibleProtection" :key="w.vm?.id || w.name" class="unprotected-row" :class="{ 'row-protected': w.protected }">
              <span class="up-name">{{ w.name }}<span v-if="!w.vm" class="up-meta" title="Not present in VM inventory (no vCenter adapter linked)">·  no inventory</span></span>

              <!-- Backup shield + count -->
              <span class="prot-icon" :class="w.backupCount ? 'pi-on-backup' : 'pi-off-red'"
                    :title="w.backupCount ? `${w.backupCount} backup restore point${w.backupCount===1?'':'s'}` : 'No backups'">
                <svg viewBox="0 0 14 14" fill="none">
                  <path d="M7 1l5 2v3.5c0 2.8-2.1 5.2-5 6-2.9-0.8-5-3.2-5-6V3l5-2z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" fill="none"/>
                  <path v-if="w.backupCount" d="M4.5 7l1.7 1.7L9.5 5.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </span>
              <span class="prot-count" :class="{ 'pc-on': w.backupCount }">{{ w.backupCount || '—' }}</span>

              <!-- Replica shield + count -->
              <span class="prot-icon" :class="w.replicaCount ? 'pi-on-replica' : 'pi-off-red'"
                    :title="w.replicaCount ? `${w.replicaCount} replica${w.replicaCount===1?'':'s'}` : 'No replicas'">
                <svg viewBox="0 0 14 14" fill="none">
                  <path d="M7 1l5 2v3.5c0 2.8-2.1 5.2-5 6-2.9-0.8-5-3.2-5-6V3l5-2z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" fill="none"/>
                  <path v-if="w.replicaCount" d="M4.5 7l1.7 1.7L9.5 5.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </span>
              <span class="prot-count" :class="{ 'pc-on': w.replicaCount }">{{ w.replicaCount || '—' }}</span>
            </div>
          </div>
        </div>
        <!-- NetApp Volumes Protection -->
        <div class="card unprotected-card" v-if="volumes.length">
          <div class="section-header-row">
            <span class="section-title">NetApp Volumes Protection</span>
            <div class="prot-tabs">
              <button class="prot-tab" :class="{ active: volTab === 'all' }"         @click="volTab = 'all'">All <span class="prot-tab-count">{{ volumeProtection.length }}</span></button>
              <button class="prot-tab" :class="{ active: volTab === 'unprotected' }" @click="volTab = 'unprotected'">Unprotected <span class="prot-tab-count danger" v-if="volumesUnprotected.length">{{ volumesUnprotected.length }}</span></button>
              <button class="prot-tab" :class="{ active: volTab === 'protected' }"   @click="volTab = 'protected'">Protected <span class="prot-tab-count ok" v-if="volumesProtected.length">{{ volumesProtected.length }}</span></button>
            </div>
          </div>
          <div v-if="!visibleVolumes.length" class="empty-small">
            <svg viewBox="0 0 32 32" fill="none"><path d="M16 3l11 4.5v7c0 6-4.5 10.5-11 12-6.5-1.5-11-6-11-12v-7L16 3z" stroke="var(--color-success)" stroke-width="1.5" stroke-linejoin="round"/><path d="M10 16l4 4 8-8" stroke="var(--color-success)" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>
            <span>{{ volTab === 'unprotected' ? 'All volumes are protected' : 'No volumes to show' }}</span>
          </div>
          <div v-else class="unprotected-list">
            <div v-for="v in visibleVolumes" :key="v.volume.id" class="unprotected-row" :class="{ 'row-protected': v.protected }">
              <span class="up-name">{{ v.volume.name }}<span class="up-meta">{{ v.volume.metadata?.svm }} · {{ v.volume.metadata?.size_gb }} GB</span></span>

              <!-- Snapshot shield + count -->
              <span class="prot-icon" :class="v.snapshotCount ? 'pi-on-backup' : 'pi-off-red'"
                    :title="v.snapshotCount ? `${v.snapshotCount} snapshot${v.snapshotCount===1?'':'s'}` : 'No snapshots'">
                <svg viewBox="0 0 14 14" fill="none">
                  <path d="M7 1l5 2v3.5c0 2.8-2.1 5.2-5 6-2.9-0.8-5-3.2-5-6V3l5-2z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" fill="none"/>
                  <path v-if="v.snapshotCount" d="M4.5 7l1.7 1.7L9.5 5.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </span>
              <span class="prot-count" :class="{ 'pc-on': v.snapshotCount }">{{ v.snapshotCount || '—' }}</span>

              <!-- SnapMirror shield + count -->
              <span class="prot-icon" :class="v.snapmirrorCount ? 'pi-on-replica' : 'pi-off-red'"
                    :title="v.snapmirrorCount ? `${v.snapmirrorCount} SnapMirror relationship${v.snapmirrorCount===1?'':'s'}` : 'No SnapMirror'">
                <svg viewBox="0 0 14 14" fill="none">
                  <path d="M7 1l5 2v3.5c0 2.8-2.1 5.2-5 6-2.9-0.8-5-3.2-5-6V3l5-2z" stroke="currentColor" stroke-width="1.3" stroke-linejoin="round" fill="none"/>
                  <path v-if="v.snapmirrorCount" d="M4.5 7l1.7 1.7L9.5 5.3" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>
                </svg>
              </span>
              <span class="prot-count" :class="{ 'pc-on': v.snapmirrorCount }">{{ v.snapmirrorCount || '—' }}</span>
            </div>
          </div>
        </div>
      </div>

    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import AppLayout from '@/components/shared/AppLayout.vue'
import client from '@/api/client'
import { useAdaptersStore } from '@/stores/adapters'

interface Job    { id: string; name: string; type: string; status: string; source_adapter_id: string; metadata: Record<string,any> }
interface VM     { id: string; name: string; status: string; source_adapter_id: string; metadata: Record<string,any> }
interface ReplJob{ id: string; name: string; status: string; source_adapter_id: string; metadata: Record<string,any> }
interface Volume { id: string; name: string; status: string; source_adapter_id: string; metadata: Record<string,any> }

const adapterStore = useAdaptersStore()

const jobs         = ref<Job[]>([])
const restorePoints= ref<any[]>([])
const vms          = ref<VM[]>([])
const replJobs     = ref<ReplJob[]>([])
const volumes      = ref<Volume[]>([])
const loading      = ref(false)
const lastRefreshed= ref('—')
let   _timer: ReturnType<typeof setInterval> | null = null

// ── Computed ─────────────────────────────────────────────────────────────────

const totalJobs     = computed(() => jobs.value.length)
const totalRestorePoints = computed(() => restorePoints.value.length)

const healthyJobs = computed(() =>
  jobs.value.filter(j => ['Success', 'success'].includes(j.metadata?.last_run_status ?? '') && j.status !== 'error').length
)
const warningJobs = computed(() =>
  jobs.value.filter(j => ['Warning', 'warning'].includes(j.metadata?.last_run_status ?? '')).length
)
const failedJobs  = computed(() =>
  jobs.value.filter(j => j.status === 'error' || ['Failed', 'failed'].includes(j.metadata?.last_run_status ?? '')).length
)
const runningJobs = computed(() =>
  jobs.value.filter(j => ['Running', 'running', 'InProgress'].includes(j.metadata?.last_run_status ?? '')).length
)

const issueJobs = computed(() =>
  jobs.value
    .filter(j => j.status === 'error' || ['Failed', 'Warning'].includes(j.metadata?.last_run_status ?? ''))
    .slice(0, 8)
)

const totalProtectedObjects = computed(() =>
  jobs.value.reduce((sum, j) => sum + (j.metadata?.protected_objects ?? 0), 0)
)
const totalVMs = computed(() => vms.value.length)

const unprotectedVMs = computed(() => Math.max(0, totalVMs.value - totalProtectedObjects.value))

const coveragePct = computed(() => {
  if (!totalVMs.value) return totalProtectedObjects.value > 0 ? 100 : 0
  return Math.min(100, Math.round((totalProtectedObjects.value / totalVMs.value) * 100))
})

const coverageColor = computed(() =>
  coveragePct.value >= 80 ? 'var(--color-success)'
  : coveragePct.value >= 50 ? 'var(--color-warning)'
  : 'var(--color-danger)'
)

// Arc length for a semicircle (r=50, half circumference ≈ 157)
const coverageDash = computed(() => {
  const arc = 157
  const filled = (coveragePct.value / 100) * arc
  return `${filled} ${arc}`
})

// Per-VM protection counts derived from restore points + protected_vm_names
interface VmProtection { name: string; vm: VM | null; backupCount: number; replicaCount: number; protected: boolean }

// Strip common job-name suffixes Veeam appends (e.g. "-test", "-backup", "-replication", "_replica")
function normalizeWorkloadName(raw: string): string {
  return raw
    .toLowerCase()
    .replace(/[-_\s]+(test|backup|replica|replication|copy|job|tier\d*|prod|dev)$/g, '')
    .trim()
}

const workloadProtection = computed<VmProtection[]>(() => {
  // Build VM inventory index first (we resolve incoming names against it)
  const vmByKey: Record<string, VM> = {}
  const vmKeys: string[] = []
  vms.value.forEach(vm => {
    const k = vm.name.toLowerCase()
    vmByKey[k] = vm
    vmKeys.push(k)
  })

  // Resolve a raw name (from a job or restore point) to a canonical key,
  // preferring an exact match against VM inventory, then substring match
  // (either direction), then a suffix-stripped normalized form.
  const resolve = (raw: string): { key: string; display: string } => {
    const k = raw.toLowerCase()
    if (vmByKey[k]) return { key: k, display: vmByKey[k].name }
    for (const vk of vmKeys) {
      if (vk && (k.includes(vk) || vk.includes(k))) return { key: vk, display: vmByKey[vk].name }
    }
    const norm = normalizeWorkloadName(raw)
    if (norm && vmByKey[norm]) return { key: norm, display: vmByKey[norm].name }
    for (const vk of vmKeys) {
      if (vk && (norm.includes(vk) || vk.includes(norm))) return { key: vk, display: vmByKey[vk].name }
    }
    return { key: norm || k, display: raw }
  }

  const backupCount: Record<string, number> = {}
  const replicaCount: Record<string, number> = {}
  const displayName: Record<string, string> = {}

  const bump = (raw: string, isReplica: boolean) => {
    if (!raw) return
    const { key, display } = resolve(raw)
    if (!key) return
    if (!(key in displayName)) displayName[key] = display
    if (isReplica) replicaCount[key] = (replicaCount[key] || 0) + 1
    else           backupCount[key]  = (backupCount[key]  || 0) + 1
  }

  // 1. Restore points — object_name = VM
  for (const rp of restorePoints.value) {
    const name = String(rp.metadata?.object_name || rp.name || '')
    if (!name) continue
    const algo = String(rp.metadata?.algorithm || '').toLowerCase()
    bump(name, algo.includes('replica'))
  }

  // 2. Jobs — protected_vm_names list (adapter-populated)
  jobs.value.forEach(j => {
    const names: string[] = j.metadata?.protected_vm_names || []
    const isReplica = String(j.metadata?.job_type || j.type || '').toLowerCase().includes('replic')
    names.forEach(n => bump(String(n), isReplica))
  })

  // Union: every VM in inventory + every resolved name from jobs/restore-points
  const allKeys = new Set<string>([
    ...Object.keys(vmByKey),
    ...Object.keys(displayName),
  ])

  return Array.from(allKeys)
    .map((k): VmProtection => {
      const vm = vmByKey[k] || null
      const name = vm?.name || displayName[k] || k
      const bc = backupCount[k] || 0
      const rc = replicaCount[k] || 0
      return { name, vm, backupCount: bc, replicaCount: rc, protected: bc + rc > 0 }
    })
    .sort((a, b) => {
      if (a.protected !== b.protected) return a.protected ? 1 : -1
      return (a.backupCount + a.replicaCount) - (b.backupCount + b.replicaCount)
    })
})

const unprotectedList = computed(() => workloadProtection.value.filter(w => !w.protected))
const protectedList   = computed(() => workloadProtection.value.filter(w => w.protected))

const protTab = ref<'all' | 'unprotected' | 'protected'>('unprotected')
const visibleProtection = computed(() => {
  if (protTab.value === 'unprotected') return workloadProtection.value.filter(w => !w.protected)
  if (protTab.value === 'protected')   return workloadProtection.value.filter(w => w.protected)
  return workloadProtection.value
})

// ── Volume protection (snapshots + SnapMirror) ──────────────────────────────
interface VolumeProtection { volume: Volume; snapshotCount: number; snapmirrorCount: number; protected: boolean }

const volumeProtection = computed<VolumeProtection[]>(() => {
  // Build a name index of SnapMirror endpoints — a volume that appears as
  // either source or destination is considered "protected by SnapMirror".
  const smByName: Record<string, number> = {}
  replJobs.value.forEach(r => {
    const src = String(r.metadata?.source_volume || '').toLowerCase()
    const dst = String(r.metadata?.destination_volume || '').toLowerCase()
    if (src) smByName[src] = (smByName[src] || 0) + 1
    if (dst) smByName[dst] = (smByName[dst] || 0) + 1
  })

  return volumes.value
    .map((volume): VolumeProtection => {
      const snap = Number(volume.metadata?.snapshot_count || 0)
      const sm   = smByName[volume.name.toLowerCase()] || 0
      // Protected only when BOTH snapshot and SnapMirror protection exist.
      return { volume, snapshotCount: snap, snapmirrorCount: sm, protected: snap > 0 && sm > 0 }
    })
    .sort((a, b) => {
      if (a.protected !== b.protected) return a.protected ? 1 : -1
      return (a.snapshotCount + a.snapmirrorCount) - (b.snapshotCount + b.snapmirrorCount)
    })
})

const volumesUnprotected = computed(() => volumeProtection.value.filter(v => !v.protected))
const volumesProtected   = computed(() => volumeProtection.value.filter(v =>  v.protected))

const volTab = ref<'all' | 'unprotected' | 'protected'>('unprotected')
const visibleVolumes = computed(() => {
  if (volTab.value === 'unprotected') return volumesUnprotected.value
  if (volTab.value === 'protected')   return volumesProtected.value
  return volumeProtection.value
})

const backupAdapters = computed(() =>
  adapterStore.adapters.filter(a => ['veeam','k10','commvault'].includes(a.type))
)

// ── Replication ────────────────────────────────────────────────────────────

const replActive  = computed(() => replJobs.value.filter(r => r.status === 'active').length)
const replBroken  = computed(() => replJobs.value.filter(r => r.status === 'error').length)
const replPaused  = computed(() => replJobs.value.filter(r => r.status === 'inactive').length)
const replUnknown = computed(() => replJobs.value.filter(r => r.status === 'unknown' || r.status === 'maintenance').length)

// Volumes whose names don't appear as SnapMirror sources or destinations
const replicatedVolumeNames = computed(() => {
  const names = new Set<string>()
  replJobs.value.forEach(r => {
    if (r.metadata?.source_volume)      names.add(r.metadata.source_volume)
    if (r.metadata?.destination_volume) names.add(r.metadata.destination_volume)
  })
  return names
})

const unreplicatedVolumes = computed(() =>
  volumes.value.filter(v => v.status === 'active' && !replicatedVolumeNames.value.has(v.name))
)

// Lag thresholds: OK < 30m, warn 30-120m, critical > 120m
const lagOkCount       = computed(() => replJobs.value.filter(r => (r.metadata?.lag_minutes ?? -1) >= 0 && (r.metadata?.lag_minutes ?? 9999) < 30).length)
const lagWarnCount     = computed(() => replJobs.value.filter(r => (r.metadata?.lag_minutes ?? -1) >= 30 && (r.metadata?.lag_minutes ?? 0) < 120).length)
const lagCriticalCount = computed(() => replJobs.value.filter(r => (r.metadata?.lag_minutes ?? -1) >= 120).length)
const lagNoDataCount   = computed(() => replJobs.value.filter(r => r.metadata?.lag_minutes == null).length)

const lagTotal = computed(() => replJobs.value.length || 1)
const lagOkPct   = computed(() => Math.round((lagOkCount.value   / lagTotal.value) * 100))
const lagWarnPct = computed(() => Math.round((lagWarnCount.value / lagTotal.value) * 100))
const lagCritPct = computed(() => Math.round((lagCriticalCount.value / lagTotal.value) * 100))
const lagNoPct   = computed(() => Math.round((lagNoDataCount.value   / lagTotal.value) * 100))

const maxLagMinutes = computed(() => {
  const mins = replJobs.value.map(r => r.metadata?.lag_minutes).filter((m): m is number => m != null)
  return mins.length ? Math.max(...mins) : null
})
const avgLagMinutes = computed(() => {
  const mins = replJobs.value.map(r => r.metadata?.lag_minutes).filter((m): m is number => m != null)
  return mins.length ? Math.round(mins.reduce((a, b) => a + b, 0) / mins.length) : null
})

// Sort: broken first, then by lag descending
const replJobsSorted = computed(() =>
  [...replJobs.value].sort((a, b) => {
    if (a.status === 'error' && b.status !== 'error') return -1
    if (b.status === 'error' && a.status !== 'error') return  1
    return (b.metadata?.lag_minutes ?? 0) - (a.metadata?.lag_minutes ?? 0)
  })
)

function lagClass(minutes: number | undefined | null): string {
  if (minutes == null) return 'lag-none'
  if (minutes >= 120) return 'lag-crit'
  if (minutes >= 30)  return 'lag-warn'
  return 'lag-ok'
}

function lagBarStyle(minutes: number | undefined | null): Record<string, string> {
  if (minutes == null) return { width: '0%', background: 'var(--color-border)' }
  const pct = Math.min(100, (minutes / 240) * 100)
  const color = minutes >= 120 ? 'var(--color-danger)' : minutes >= 30 ? 'var(--color-warning)' : 'var(--color-success)'
  return { width: pct + '%', background: color }
}

function replStateBadge(state: string | undefined): string {
  if (!state) return 'ib-warn'
  if (state === 'snapmirrored') return 'ib-ok'
  if (state === 'broken_off')   return 'ib-error'
  if (state === 'paused')       return 'ib-warn'
  return 'ib-muted'
}

function formatLag(minutes: number | undefined | null): string {
  if (minutes == null) return '—'
  if (minutes < 60)    return `${minutes}m`
  if (minutes < 1440)  return `${Math.floor(minutes / 60)}h ${minutes % 60}m`
  return `${Math.floor(minutes / 1440)}d`
}

// ── Data loading ──────────────────────────────────────────────────────────────

async function loadAll() {
  loading.value = true
  try {
    const [jobsRes, rpRes, vmRes, replRes, volRes] = await Promise.allSettled([
      client.get('/inventory/backup/jobs'),
      client.get('/inventory/backup/restore-points'),
      client.get('/inventory/vms'),
      client.get('/inventory/replication/jobs'),
      client.get('/inventory/storage/volumes'),
    ])
    if (jobsRes.status === 'fulfilled') jobs.value  = jobsRes.value.data
    if (rpRes.status   === 'fulfilled') restorePoints.value = rpRes.value.data
    if (vmRes.status   === 'fulfilled') vms.value   = vmRes.value.data
    if (replRes.status === 'fulfilled') replJobs.value = replRes.value.data
    if (volRes.status  === 'fulfilled') volumes.value  = volRes.value.data
    adapterStore.fetch()
    lastRefreshed.value = new Date().toLocaleTimeString()
  } finally {
    loading.value = false
  }
}

function formatTime(iso: string | undefined) {
  if (!iso) return '—'
  try {
    const d = new Date(iso)
    const diff = Date.now() - d.getTime()
    const h = Math.floor(diff / 3600000)
    if (h < 1) return Math.floor(diff / 60000) + 'm ago'
    if (h < 24) return h + 'h ago'
    return Math.floor(h / 24) + 'd ago'
  } catch { return iso }
}

onMounted(() => {
  loadAll()
  _timer = setInterval(loadAll, 30000)
})
onUnmounted(() => { if (_timer) clearInterval(_timer) })
</script>

<style scoped>
.protection-page { display: flex; flex-direction: column; gap: 20px; }

.page-header { display: flex; align-items: flex-start; justify-content: space-between; }
.page-title  { font-size: 20px; font-weight: 700; color: var(--color-text); margin: 0; }
.page-sub    { font-size: 12px; color: var(--color-text-muted); margin: 3px 0 0; }
.header-actions { display: flex; align-items: center; gap: 8px; }
.loading-hint { font-size: 12px; color: var(--color-text-muted); }
.btn-icon { width: 14px; height: 14px; }

/* ── Stat cards ─────────────────────────────────────────────── */
.stats-grid { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }
@media (max-width: 1100px) { .stats-grid { grid-template-columns: repeat(3, 1fr); } }

.stat-card { display: flex; align-items: center; gap: 12px; padding: 14px 16px; }
.stat-icon-wrap { width: 36px; height: 36px; border-radius: 8px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.stat-icon-wrap svg { width: 18px; height: 18px; }
.stat-value  { font-size: 24px; font-weight: 700; color: var(--color-text); line-height: 1; }
.stat-label  { font-size: 11px; color: var(--color-text-muted); margin-top: 2px; }

/* ── Middle row ─────────────────────────────────────────────── */
.mid-row { display: grid; grid-template-columns: 320px 1fr; gap: 16px; }
@media (max-width: 900px) { .mid-row { grid-template-columns: 1fr; } }

.coverage-card, .adapter-card { padding: 18px 20px; }
.section-title { font-size: 13px; font-weight: 600; color: var(--color-text); margin-bottom: 14px; }

.coverage-body { display: flex; align-items: center; gap: 20px; }
.gauge-svg { width: 140px; height: 84px; }
.coverage-stats { display: flex; flex-direction: column; gap: 10px; flex: 1; }
.cov-row  { display: flex; align-items: center; gap: 8px; font-size: 12px; }
.cov-dot  { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.cov-label{ color: var(--color-text-muted); flex: 1; }
.cov-val  { font-weight: 600; color: var(--color-text); }

.adapter-row { display: flex; align-items: center; justify-content: space-between; padding: 9px 0; border-bottom: 1px solid var(--color-border-light); gap: 12px; }
.adapter-row:last-child { border-bottom: none; }
.adapter-row-left { display: flex; align-items: center; gap: 8px; min-width: 0; }
.adapter-type-pill { font-size: 10px; font-weight: 700; background: var(--color-surface-2); color: var(--color-text-muted); padding: 2px 6px; border-radius: 3px; letter-spacing: 0.04em; flex-shrink: 0; }
.adapter-name { font-size: 13px; color: var(--color-text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.adapter-row-right { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.adapter-health-bar { width: 80px; height: 5px; background: var(--color-border-light); border-radius: 3px; overflow: hidden; }
.adapter-health-fill { height: 100%; border-radius: 3px; transition: width 0.4s; }
.adapter-state-badge { font-size: 11px; font-weight: 600; padding: 2px 8px; border-radius: 10px; }
.state-active   { color: var(--color-success);  background: var(--color-success-bg); }
.state-degraded { color: var(--color-warning);  background: var(--color-warning-bg); }
.state-failed   { color: var(--color-danger);   background: var(--color-danger-bg);  }
.state-connecting { color: var(--color-info);   background: var(--color-info-bg);    }
.state-disconnected { color: var(--color-text-muted); background: var(--color-surface-2); }

/* ── Bottom row ─────────────────────────────────────────────── */
.bottom-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
@media (max-width: 900px) { .bottom-row { grid-template-columns: 1fr; } }

.issues-card, .unprotected-card { padding: 18px 20px; }
.section-header-row { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
.view-all-link { font-size: 12px; color: var(--color-blue); text-decoration: none; }
.view-all-link:hover { text-decoration: underline; }
.count-chip { font-size: 11px; font-weight: 700; background: var(--color-danger-bg); color: var(--color-danger); padding: 2px 8px; border-radius: 10px; }

.empty-small { display: flex; align-items: center; gap: 10px; padding: 20px 0; color: var(--color-text-muted); font-size: 13px; }
.empty-small svg { width: 28px; height: 28px; flex-shrink: 0; }

.issues-table { width: 100%; border-collapse: collapse; font-size: 12px; }
.issues-table th { text-align: left; padding: 6px 10px; font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.05em; color: var(--color-text-muted); border-bottom: 1px solid var(--color-border); background: var(--color-surface-2); }
.issues-table td { padding: 8px 10px; border-bottom: 1px solid var(--color-border-light); vertical-align: middle; }
.issues-table tbody tr:last-child td { border-bottom: none; }
.issues-table tbody tr:hover { background: var(--color-surface-2); }
.job-name { font-weight: 500; color: var(--color-text); }
.job-src  { color: var(--color-text-muted); }
.job-time { color: var(--color-text-muted); white-space: nowrap; }
.issue-badge { display: inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.ib-error { color: var(--color-danger);  background: var(--color-danger-bg); }
.ib-warn  { color: var(--color-warning); background: var(--color-warning-bg); }

.unprotected-list { display: flex; flex-direction: column; gap: 1px; max-height: 420px; overflow-y: auto; padding-right: 4px; }
/* thin scrollbar */
.unprotected-list::-webkit-scrollbar { width: 6px; }
.unprotected-list::-webkit-scrollbar-thumb { background: var(--color-border); border-radius: 3px; }
.unprotected-list::-webkit-scrollbar-thumb:hover { background: var(--color-text-light); }
.unprotected-row { display: flex; align-items: center; gap: 8px; padding: 6px 4px; border-radius: 3px; }
.unprotected-row:hover { background: var(--color-surface-2); }
.up-icon { width: 13px; height: 13px; flex-shrink: 0; }
.up-name { font-size: 13px; color: var(--color-text); font-weight: 500; flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.up-meta { font-size: 11px; color: var(--color-text-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 140px; }
.up-overflow { font-size: 12px; color: var(--color-text-muted); padding: 6px 4px; }

/* ── Replication ─────────────────────────────────────────────── */
.section-block { display: flex; flex-direction: column; gap: 16px; }
.sm-section-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 700; color: var(--color-text); }
.sm-section-title svg { width: 18px; height: 18px; color: var(--color-blue); }

/* SnapMirror stat cards */
.sm-stats-row { display: grid; grid-template-columns: repeat(6, 1fr); gap: 12px; }
@media (max-width: 1100px) { .sm-stats-row { grid-template-columns: repeat(3, 1fr); } }
.sm-stat { padding: 12px 14px; }
.sm-stat-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 6px; }
.sm-stat-val { font-size: 22px; font-weight: 700; color: var(--color-text); }
.sm-stat-icon { width: 30px; height: 30px; border-radius: 7px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.sm-stat-icon svg { width: 14px; height: 14px; }
.sm-stat-label { font-size: 11px; color: var(--color-text-muted); }

/* Lag distribution */
.lag-dist-card { padding: 14px 18px; }
.lag-dist-header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.lag-legend { display: flex; gap: 14px; align-items: center; }
.lag-leg-item { display: flex; align-items: center; gap: 5px; font-size: 11px; color: var(--color-text-muted); }
.lag-leg-dot { width: 8px; height: 8px; border-radius: 50%; }
.lag-dist-bar-wrap { display: flex; flex-direction: column; gap: 6px; }
.lag-dist-bar { display: flex; height: 14px; border-radius: 7px; overflow: hidden; background: var(--color-border-light); gap: 2px; }
.lag-seg { height: 100%; transition: width 0.4s ease; min-width: 0; }
.lag-seg:first-child { border-radius: 7px 0 0 7px; }
.lag-seg:last-child  { border-radius: 0 7px 7px 0; }
.lag-dist-labels { display: flex; gap: 6px; }
.lag-dist-count { font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 8px; }
.lag-dist-count.ok   { color: var(--color-success);  background: var(--color-success-bg);  }
.lag-dist-count.warn { color: var(--color-warning);  background: var(--color-warning-bg);  }
.lag-dist-count.crit { color: var(--color-danger);   background: var(--color-danger-bg);   }

/* Lag cell in table */
.lag-cell { display: flex; flex-direction: column; gap: 3px; min-width: 70px; }
.lag-val  { font-size: 12px; font-weight: 600; }
.lag-ok   { color: var(--color-success); }
.lag-warn { color: var(--color-warning); }
.lag-crit { color: var(--color-danger);  }
.lag-none { color: var(--color-text-muted); font-weight: 400; }
.lag-bar-mini { height: 3px; background: var(--color-border-light); border-radius: 2px; overflow: hidden; }
.lag-bar-fill { height: 100%; border-radius: 2px; transition: width 0.4s; }

.repl-path-dest { color: var(--color-text-muted); }
.repl-policy { font-size: 11px; color: var(--color-text-muted); }

.repl-stats { display: flex; gap: 8px; align-items: center; }
.repl-chip { font-size: 11px; font-weight: 600; padding: 3px 10px; border-radius: 10px; }
.repl-ok    { color: var(--color-success); background: var(--color-success-bg); }
.repl-error { color: var(--color-danger);  background: var(--color-danger-bg);  }
.repl-warn  { color: var(--color-warning); background: var(--color-warning-bg); }
.repl-muted { color: var(--color-text-muted); background: var(--color-surface-2); }

.repl-empty { display: flex; align-items: center; gap: 12px; padding: 20px; color: var(--color-text-muted); font-size: 13px; }
.repl-empty svg { width: 22px; height: 22px; flex-shrink: 0; }

.repl-grid { display: grid; grid-template-columns: 1fr 300px; gap: 16px; }
@media (max-width: 1000px) { .repl-grid { grid-template-columns: 1fr; } }

.repl-table-card, .repl-unprotected-card { padding: 18px 20px; }
.repl-path { font-size: 12px; font-family: 'Consolas', monospace; color: var(--color-text); max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.repl-lag  { font-size: 12px; color: var(--color-text-muted); }
.lag-warn  { color: var(--color-warning) !important; font-weight: 600; }
.health-icon { width: 16px; height: 16px; }
.row-issue td { background: color-mix(in srgb, var(--color-danger-bg) 40%, transparent); }
.ib-ok   { color: var(--color-success); background: var(--color-success-bg); display:inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }
.ib-muted{ color: var(--color-text-muted); background: var(--color-surface-2); display:inline-block; padding: 2px 8px; border-radius: 10px; font-size: 11px; font-weight: 600; }

/* ── Workload protection panel ─────────────────────────────────── */
.prot-tabs { display: flex; gap: 4px; }
.prot-tab { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px; font-size: 11px; font-weight: 600; color: var(--color-text-muted); background: transparent; border: 1px solid var(--color-border); border-radius: 12px; cursor: pointer; transition: all 0.12s; }
.prot-tab:hover { color: var(--color-text); background: var(--color-surface-2); }
.prot-tab.active { color: var(--color-text); background: var(--color-surface-2); border-color: var(--color-text-light); }
.prot-tab-count { font-size: 10px; font-weight: 700; padding: 0 5px; border-radius: 8px; background: var(--color-border-light); color: var(--color-text-muted); }
.prot-tab-count.danger { background: var(--color-danger-bg); color: var(--color-danger); }
.prot-tab-count.ok     { background: var(--color-success-bg); color: var(--color-success); }

.row-protected { opacity: 0.95; }
.prot-icon { display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 20px; border-radius: 5px; flex-shrink: 0; transition: all 0.12s; }
.prot-icon svg { width: 12px; height: 12px; }
.pi-on-backup  { background: var(--color-success-bg); color: var(--color-success); }
.pi-on-replica { background: var(--color-info-bg);    color: var(--color-info); }
.pi-off-red    { background: var(--color-danger-bg);  color: var(--color-danger); }
.prot-count { font-size: 12px; font-weight: 700; font-variant-numeric: tabular-nums; min-width: 18px; text-align: right; color: var(--color-text-light); }
.prot-count.pc-on { color: var(--color-text); }
</style>
