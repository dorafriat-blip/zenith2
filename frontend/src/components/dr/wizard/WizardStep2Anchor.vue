<template>
  <div class="step2">

    <div class="card anchor-card">
      <h3 class="card-title">Recovery anchor</h3>
      <p class="card-sub">Choose the target point in time. We'll find the closest available recovery point per workload.</p>

      <div class="presets">
        <button v-for="p in PRESETS" :key="p.label" class="preset-btn"
                :class="{ active: activePreset === p.label }"
                @click="applyPreset(p)">
          {{ p.label }}
        </button>
      </div>

      <div class="time-row">
        <div class="time-field">
          <label>Target recovery time</label>
          <input type="datetime-local" v-model="tsLocal" :max="nowMax" />
        </div>
        <div class="time-display">
          <div class="td-label">RPO target</div>
          <div class="td-value">{{ rpoText }}</div>
        </div>
      </div>

      <div class="timeline-wrap">
        <div class="tl-axis">
          <div class="tl-tick" v-for="t in TIMELINE_TICKS" :key="t.value" :style="{ left: tickPosition(t.value) }">
            <div class="tl-mark"></div>
            <div class="tl-label">{{ t.label }}</div>
          </div>
          <div class="tl-anchor" :style="{ left: anchorPosition }">
            <svg viewBox="0 0 14 14" fill="none"><path d="M7 1l1.5 4 4.5.5-3.5 3 1 4.5L7 11l-3.5 2 1-4.5-3.5-3 4.5-.5L7 1z" fill="#049fd4"/></svg>
            <span>Selected</span>
          </div>
          <div class="tl-now"></div>
        </div>
      </div>
    </div>

    <!-- Workload summary -->
    <div class="card summary-card">
      <div class="summary-stat">
        <div class="ss-label">Workloads in plan</div>
        <div class="ss-value">{{ workloadCount }}</div>
      </div>
      <div class="summary-stat">
        <div class="ss-label">Anchor timestamp</div>
        <div class="ss-value">{{ humanTs }}</div>
      </div>
      <div v-if="earliestCommon" class="summary-stat">
        <div class="ss-label">Earliest common consistent point</div>
        <div class="ss-value">{{ humanCommon }}</div>
      </div>
    </div>

    <!-- Footer -->
    <div class="step-footer">
      <button class="btn btn-secondary" @click="$emit('back')">← Back</button>
      <button class="btn btn-primary" :disabled="!tsLocal" @click="$emit('next')">
        Next: Recovery Preview →
      </button>
    </div>

  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = defineProps<{
  timestamp: string
  workloadCount: number
  earliestCommon: string | null
}>()

const emit = defineEmits<{
  (e: 'update:timestamp', v: string): void
  (e: 'back'): void
  (e: 'next'): void
}>()

const tsLocal = computed({
  get: () => props.timestamp,
  set: (v) => emit('update:timestamp', v),
})

function localDtLocal(d: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const nowMax = computed(() => {
  const d = new Date()
  d.setSeconds(0, 0)
  return localDtLocal(d)
})

const PRESETS = [
  { label: 'Now',         offsetMin: 0 },
  { label: '15 min ago',  offsetMin: 15 },
  { label: '1h ago',      offsetMin: 60 },
  { label: '4h ago',      offsetMin: 240 },
  { label: '24h ago',     offsetMin: 1440 },
  { label: '7d ago',      offsetMin: 10080 },
]
const activePreset = ref<string | null>(null)

function applyPreset(p: { label: string; offsetMin: number }) {
  const d = new Date(Date.now() - p.offsetMin * 60_000)
  d.setSeconds(0, 0)
  tsLocal.value = localDtLocal(d)
  activePreset.value = p.label
}

watch(tsLocal, () => { activePreset.value = null })

const rpoText = computed(() => {
  if (!tsLocal.value) return '—'
  const lagMs = Date.now() - new Date(tsLocal.value).getTime()
  if (lagMs < 60_000) return '< 1 min'
  if (lagMs < 3_600_000) return `${Math.floor(lagMs / 60_000)} minutes`
  if (lagMs < 86_400_000) return `${Math.floor(lagMs / 3_600_000)} hours`
  return `${Math.floor(lagMs / 86_400_000)} days`
})

const humanTs = computed(() => tsLocal.value ? new Date(tsLocal.value).toLocaleString() : '—')
const humanCommon = computed(() => props.earliestCommon ? new Date(props.earliestCommon).toLocaleString() : '—')

const TIMELINE_TICKS = [
  { value: 10080, label: '7d ago' },
  { value: 1440,  label: '24h' },
  { value: 240,   label: '4h' },
  { value: 60,    label: '1h' },
  { value: 0,     label: 'now' },
]

// Timeline shows log-scale of minutes-ago. 0..10080.
function tickPosition(min: number): string {
  // map [10080, 0] → [0%, 100%], log scale
  const lin = Math.log10(min + 1) / Math.log10(10080 + 1)
  return `${(1 - lin) * 100}%`
}

const anchorPosition = computed(() => {
  if (!tsLocal.value) return '100%'
  const minAgo = Math.max(0, (Date.now() - new Date(tsLocal.value).getTime()) / 60_000)
  const lin = Math.log10(Math.min(10080, minAgo) + 1) / Math.log10(10080 + 1)
  return `${(1 - lin) * 100}%`
})
</script>

<style scoped>
.step2 { display:flex; flex-direction:column; gap:14px; }
.card-title { font-size:14px; margin:0 0 4px; font-weight:600; }
.card-sub { font-size:12px; color:var(--color-text-muted); margin:0 0 14px; }
.anchor-card { padding:18px; }

.presets { display:flex; gap:6px; flex-wrap:wrap; margin-bottom:12px; }
.preset-btn { padding:5px 12px; font-size:12px; border:1px solid var(--color-border); background:var(--color-surface); border-radius:14px; cursor:pointer; color:var(--color-text-muted); transition:all 0.12s; }
.preset-btn:hover { color:var(--color-text); border-color:var(--color-text-light); }
.preset-btn.active { background:#049fd4; color:#fff; border-color:#049fd4; }

.time-row { display:flex; gap:14px; margin-bottom:18px; }
.time-field { flex:1; display:flex; flex-direction:column; gap:4px; }
.time-field label { font-size:11px; font-weight:600; text-transform:uppercase; letter-spacing:0.04em; color:var(--color-text-muted); }
.time-field input { padding:8px 10px; border:1px solid var(--color-border); border-radius:5px; background:var(--color-bg); color:var(--color-text); font-size:14px; }
.time-display { display:flex; flex-direction:column; gap:4px; min-width:140px; align-items:flex-end; justify-content:center; }
.td-label { font-size:11px; color:var(--color-text-muted); text-transform:uppercase; letter-spacing:0.04em; }
.td-value { font-size:18px; font-weight:700; color:var(--color-info); }

.timeline-wrap { padding:30px 12px 8px; background:var(--color-surface-2); border-radius:6px; position:relative; }
.tl-axis { position:relative; height:50px; }
.tl-tick { position:absolute; transform:translateX(-50%); top:8px; }
.tl-mark { width:1px; height:14px; background:var(--color-border); margin:0 auto; }
.tl-label { font-size:10px; color:var(--color-text-muted); margin-top:3px; text-align:center; white-space:nowrap; }
.tl-anchor { position:absolute; top:-22px; transform:translateX(-50%); display:flex; flex-direction:column; align-items:center; gap:2px; font-size:10px; color:#049fd4; font-weight:600; }
.tl-anchor svg { width:14px; height:14px; }
.tl-now { position:absolute; right:0; top:8px; width:2px; height:14px; background:var(--color-success); }

.summary-card { padding:14px 18px; display:flex; gap:30px; flex-wrap:wrap; }
.summary-stat { display:flex; flex-direction:column; gap:2px; }
.ss-label { font-size:11px; color:var(--color-text-muted); text-transform:uppercase; letter-spacing:0.04em; }
.ss-value { font-size:14px; font-weight:600; color:var(--color-text); }

.step-footer { display:flex; justify-content:space-between; align-items:center; padding:12px 0; }
</style>
